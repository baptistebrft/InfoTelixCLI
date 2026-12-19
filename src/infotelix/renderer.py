"""ANSI renderer: one terminal cell per 40x24 Videotex character cell."""
import shutil
import sys
from .emulator import COLORS, COLS, ROWS, mosaic_pattern


def terminal_size():
    return shutil.get_terminal_size((80, 25))


def size_ok():
    size = terminal_size()
    return size.columns >= COLS and size.lines >= ROWS


def _fg(index):
    r, g, b = COLORS.get(index, COLORS[7])
    return f"\x1b[38;2;{r};{g};{b}m"


def _bg(index):
    r, g, b = COLORS.get(index, COLORS[0])
    return f"\x1b[48;2;{r};{g};{b}m"


def _cell_glyph(cell):
    if cell.conceal:
        return ' '
    if cell.mosaic:
        pattern = mosaic_pattern(cell.code)
        # Sextant block U+1FB00..U+1FB3F represents the actual 2x3 mosaic.
        return chr(0x1FB00 + pattern) if pattern else ' '
    return cell.char


def render(screen):
    """Render exactly 40 columns by 24 rows; no artificial doubled cells."""
    out = ['\x1b[H\x1b[?25l']
    for row_index, row in enumerate(screen.cells):
        for cell in row:
            fg, bg = (cell.bg, cell.fg) if cell.invert else (cell.fg, cell.bg)
            # Reset every cell: otherwise flash/underline/inverse SGR modes
            # leak into following cells and produce visual corruption.
            style = '\x1b[0m' + _fg(fg) + _bg(bg)
            if cell.flash: style += '\x1b[5m'
            if cell.underline: style += '\x1b[4m'
            glyph = _cell_glyph(cell)
            # Unicode sextant characters are single terminal columns on
            # compatible fonts; preserving one cell keeps the 40x24 geometry.
            out.append(style + glyph)
        if row_index != ROWS - 1:
            out.append('\x1b[0m\r\n')
    out.append('\x1b[0m')
    if screen.cursor_visible:
        out.append(f'\x1b[{screen.y + 1};{screen.x + 1}H\x1b[?25h')
    else:
        out.append('\x1b[?25l')
    sys.stdout.write(''.join(out))
    sys.stdout.flush()


def show_too_small():
    sys.stdout.write('\x1b[2J\x1b[HTerminal trop petit pour Info Télix CLI.\r\n')
    sys.stdout.write('Agrandissez la fenêtre à au moins 40 colonnes x 24 lignes.\r\n')
    sys.stdout.flush()
