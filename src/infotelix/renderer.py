"""Centered ANSI renderer for the 40x25 Minitel display."""
import shutil
import sys
from .emulator import COLORS, COLS, ROWS, mosaic_pattern


def terminal_size():
    return shutil.get_terminal_size((80, 30))


# Terminal cells are much taller than they are wide. Doubling each source
# column makes the rendered page landscape, close to the 320x250 Minitel ratio.
DISPLAY_COLS = COLS * 2


def viewport_origin(center=True):
    size = terminal_size()
    if not center:
        return 0, 0
    return max(0, (size.lines - ROWS) // 2), max(0, (size.columns - DISPLAY_COLS) // 2)


def size_ok():
    size = terminal_size()
    return size.columns >= DISPLAY_COLS and size.lines >= ROWS


def _rgb(code, foreground=True):
    r, g, b = COLORS.get(code, COLORS[7] if foreground else COLORS[0])
    return f"\x1b[{38 if foreground else 48};2;{r};{g};{b}m"


def _cell_glyph(cell):
    if cell.conceal:
        return ' '
    if cell.mosaic:
        pattern = mosaic_pattern(cell.code, cell.separated)
        return chr(0x1FB00 + pattern) if pattern else ' '
    return cell.char


def render(screen, center=True):
    """Paint every cell at an absolute position to avoid terminal scrolling."""
    top, left = viewport_origin(center)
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
            out.append(style + (_cell_glyph(cell) * 2))
    out.append('\x1b[0m')
    if screen.cursor_visible:
        out.append(f'\x1b[{top + screen.y + 1};{left + screen.x * 2 + 1}H\x1b[?25h')
    else:
        out.append('\x1b[?25l')
    sys.stdout.write(''.join(out))
    sys.stdout.flush()


def show_too_small():
    sys.stdout.write('\x1b[0m\x1b[2J\x1b[HTerminal trop petit pour Info Télix CLI.\r\n')
    sys.stdout.write(f'Agrandissez la fenêtre à au moins {DISPLAY_COLS} colonnes x {ROWS} lignes.\r\n')
    sys.stdout.flush()
