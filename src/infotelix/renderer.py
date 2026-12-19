"""ANSI terminal renderer for a fixed 40x24 Videotex grid."""
import shutil
import sys
from .emulator import COLORS, COLS, ROWS

def terminal_size():
    return shutil.get_terminal_size((80, 25))

def size_ok():
    size = terminal_size()
    return size.columns >= 80 and size.lines >= 25

def _ansi_fg(index):
    r, g, b = COLORS.get(index, COLORS[7])
    return f"\x1b[38;2;{r};{g};{b}m"

def _ansi_bg(index):
    r, g, b = COLORS.get(index, COLORS[0])
    return f"\x1b[48;2;{r};{g};{b}m"

def render(screen):
    """Render without scaling: each Minitel cell occupies exactly 2 terminal columns.

    Two terminal columns per source cell preserve the 40-column aspect grid
    across ordinary monospace terminal fonts.
    """
    out = ["\x1b[H"]
    for row in screen.cells:
        for cell in row:
            ch = " " if cell.conceal else cell.char
            if cell.mosaic:
                # Videotex G1 mosaics use five low bits plus bit 6 for the
                # sixth 2x3 block. Unicode Braille has the same 2x3 layout
                # in its first six dots, so it provides a real per-cell
                # approximation instead of the old one-glyph placeholder.
                code = ord(cell.char) if cell.char else 0x20
                mask = (code & 0x1F) | (0x20 if code & 0x40 else 0)
                ch = chr(0x2800 + mask)
            style = _ansi_fg(cell.fg) + _ansi_bg(cell.bg)
            if cell.flash:
                style += "\x1b[5m"
            out.append(style + ch + " ")
        out.append("\x1b[0m\r\n")
    out.append("\x1b[0m")
    if screen.cursor_visible:
        out.append(f"\x1b[{screen.y + 1};{screen.x * 2 + 1}H\x1b[?25h")
    else:
        out.append("\x1b[?25l")
    sys.stdout.write("".join(out))
    sys.stdout.flush()

def show_too_small():
    sys.stdout.write("\x1b[2J\x1b[HTerminal trop petit pour Info Télix CLI.\r\n")
    sys.stdout.write("Agrandissez la fenêtre à au moins 80 colonnes x 25 lignes.\r\n")
    sys.stdout.flush()
