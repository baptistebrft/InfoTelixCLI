"""Centered ANSI renderer for the 40x25 Minitel display, with a key bar."""
import shutil
import sys
import time
from .emulator import COLORS, COLS, ROWS, mosaic_pattern, sextant_char
from .keyboard import FUNCTION_KEYS


def terminal_size():
    return shutil.get_terminal_size((80, 30))


# Modes d'affichage :
#   wide    : 1 cellule = 2 colonnes, lettres « pleine chasse » (proportions
#             Minitel standard, texte collé) ;
#   spaced  : 1 cellule = 2 colonnes, lettre suivie d'une espace ;
#   compact : 1 cellule = 1 colonne (page étroite de 40 colonnes).
CELL_W = 2
FULLWIDTH = True
DISPLAY_COLS = COLS * CELL_W


def set_mode(mode):
    global CELL_W, FULLWIDTH, DISPLAY_COLS
    CELL_W = 1 if mode == 'compact' else 2
    FULLWIDTH = mode == 'wide'
    DISPLAY_COLS = COLS * CELL_W


def keybar_layout():
    """Return a list of rows; each row is a list of (key, text, width)."""
    per_row = 5 if CELL_W == 2 else 3
    cell = DISPLAY_COLS // per_row
    use_long = cell - 1 >= 14
    rows, row = [], []
    for key in FUNCTION_KEYS:
        row.append((key, f"{key[0]} {key[1] if use_long else key[2]}", cell))
        if len(row) == per_row:
            rows.append(row); row = []
    if row:
        rows.append(row)
    return rows


def keybar_height():
    return len(keybar_layout())


def bar_fits():
    return terminal_size().lines >= ROWS + 1 + keybar_height()


def viewport_origin(center=True, with_bar=False):
    size = terminal_size()
    if not center:
        return 0, 0
    height = ROWS + (1 + keybar_height() if with_bar else 0)
    return max(0, (size.lines - height) // 2), max(0, (size.columns - DISPLAY_COLS) // 2)


def size_ok():
    size = terminal_size()
    return size.columns >= DISPLAY_COLS and size.lines >= ROWS


def _rgb(code, foreground=True):
    r, g, b = COLORS.get(code, COLORS[7] if foreground else COLORS[0])
    return f"\x1b[{38 if foreground else 48};2;{r};{g};{b}m"


def _cell_glyph(cell):
    if cell.conceal:
        return ' '
    if cell.drcs_pattern is not None:
        return sextant_char(cell.drcs_pattern)
    if cell.mosaic:
        return sextant_char(mosaic_pattern(cell.code, cell.separated))
    return cell.char


# Caractères de tracé : répétés (sans trou) plutôt qu'en pleine chasse.
LINE_CHARS = set("_-=~|+/\\*#<>^`")


def _is_filler(cell):
    """Hidden half of a double-height / double-width character."""
    return (cell.height > 1 and cell.part_y == 0) or (cell.width > 1 and cell.part_x > 0)


def _wide(cell, glyph):
    """Glyph(s) filling the cell width in the current mode."""
    if CELL_W == 1:
        return glyph
    if cell.mosaic or cell.drcs_pattern is not None or glyph == ' ' or glyph in LINE_CHARS:
        return glyph * 2
    if FULLWIDTH and len(glyph) == 1 and 0x21 <= ord(glyph) <= 0x7E:
        return chr(ord(glyph) + 0xFEE0)     # lettre « pleine chasse »
    return glyph + ' '


KEY_BG, KEY_FG = (126, 98, 70), (255, 255, 255)
KEY_ENVOI_BG = (150, 140, 60)
KEY_ACTIVE_BG, KEY_ACTIVE_FG = (255, 170, 50), (0, 0, 0)


def _keybar(top, left, pressed):
    out = []
    for r, row in enumerate(keybar_layout()):
        out.append(f'\x1b[{top + ROWS + 2 + r};{left + 1}H')
        for key, text, width in row:
            if pressed == key[1]:
                bg, fg = KEY_ACTIVE_BG, KEY_ACTIVE_FG
            else:
                bg, fg = (KEY_ENVOI_BG if key[1] == 'Envoi' else KEY_BG), KEY_FG
            label = text[:width - 1].center(width - 1)
            out.append(f'\x1b[0m\x1b[38;2;{fg[0]};{fg[1]};{fg[2]}m'
                       f'\x1b[48;2;{bg[0]};{bg[1]};{bg[2]}m{label}\x1b[0m ')
    return ''.join(out)


def render(screen, center=True, pressed=None):
    """Paint every cell at an absolute position to avoid terminal scrolling."""
    show_bar = bar_fits()
    top, left = viewport_origin(center, with_bar=show_bar)
    out = ['\x1b[?25l']
    for row_index, row in enumerate(screen.cells):
        out.append(f'\x1b[{top + row_index + 1};{left + 1}H')
        for cell in row:
            fg, bg = (cell.bg, cell.fg) if cell.invert else (cell.fg, cell.bg)
            style = '\x1b[0m' + _rgb(fg, True) + _rgb(bg, False)
            if cell.flash:
                style += '\x1b[5m'
            if cell.underline and not cell.mosaic:
                style += '\x1b[4m'
            if _is_filler(cell):
                glyph = ' '
            else:
                glyph = _cell_glyph(cell)
                if cell.width > 1 or cell.height > 1:
                    style += '\x1b[1m'     # grande taille : approchée par le gras
            out.append(style + _wide(cell, glyph))
    out.append('\x1b[0m')
    if show_bar:
        out.append(_keybar(top, left, pressed))
    if screen.cursor_visible:
        out.append(f'\x1b[{top + screen.y + 1};{left + screen.x * CELL_W + 1}H\x1b[?25h')
    else:
        out.append('\x1b[?25l')
    sys.stdout.write(''.join(out))
    sys.stdout.flush()


def show_too_small():
    sys.stdout.write('\x1b[0m\x1b[2J\x1b[HTerminal trop petit pour Info Télix CLI.\r\n')
    sys.stdout.write(f'Agrandissez la fenêtre à au moins {DISPLAY_COLS} colonnes x {ROWS} lignes\r\n')
    sys.stdout.write('(ou lancez infotelix --compact pour une page de 40 colonnes).\r\n')
    sys.stdout.flush()
