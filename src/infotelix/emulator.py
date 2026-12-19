"""Videotex/Minitel screen model and incremental 7/8-bit stream parser.

Implements the alpha-mosaic profile used by classic French Minitel terminals.
C1 controls are accepted both as 8-bit bytes (80-9F) and as ESC-prefixed
7-bit controls (1B 40-5F).
"""
from dataclasses import dataclass, field

COLS, ROWS = 40, 24
COLORS = {
    0: (0, 0, 0), 1: (255, 0, 0), 2: (0, 255, 0),
    3: (255, 255, 0), 4: (0, 0, 255), 5: (255, 0, 255),
    6: (0, 255, 255), 7: (255, 255, 255),
}

# Unicode Symbols for Legacy Computing: 64 sextant blocks, in column-major
# order (left top/middle/bottom, then right top/middle/bottom).
def mosaic_pattern(code: int) -> int:
    raw = code & 0x1F
    if code & 0x40:
        raw |= 0x20
    return (((raw >> 0) & 1) << 0) | (((raw >> 2) & 1) << 1) | \
           (((raw >> 4) & 1) << 2) | (((raw >> 1) & 1) << 3) | \
           (((raw >> 3) & 1) << 4) | (((raw >> 5) & 1) << 5)


# French Videotex G0 repertoire (the ordinary Latin letters remain ASCII).
G0_SPECIAL = {
    0x23: '£', 0x24: '$', 0x40: 'à', 0x5B: '°', 0x5C: 'ç',
    0x5D: '§', 0x5E: '↑', 0x5F: '←', 0x60: 'ù',
    0x7B: 'é', 0x7C: 'è', 0x7D: '¨', 0x7E: 'ö', 0x7F: 'ü',
}

# Frequently used G2 punctuation/symbols. Unknown G2 positions are rendered
# as their corresponding Latin-1 character rather than lost.
G2_SPECIAL = {
    0x20: ' ', 0x21: '¡', 0x22: '¢', 0x23: '£', 0x24: '$',
    0x25: '¥', 0x26: '#', 0x27: '§', 0x28: '¤', 0x29: '‘',
    0x2A: '“', 0x2B: '«', 0x2C: '←', 0x2D: '↑', 0x2E: '→',
    0x2F: '↓', 0x30: '°', 0x31: '±', 0x32: '²', 0x33: '³',
    0x34: '×', 0x35: 'µ', 0x36: '¶', 0x37: '·', 0x38: '÷',
    0x39: '’', 0x3A: '”', 0x3B: '»', 0x3C: '¼', 0x3D: '½',
    0x3E: '¾', 0x3F: '¿', 0x40: '`', 0x41: '´', 0x42: '¨',
    0x43: 'ˆ', 0x44: '¸', 0x45: 'ˇ', 0x46: '˘', 0x47: '˙',
    0x48: '˚', 0x49: '˝', 0x4A: '˛', 0x4B: '˜', 0x4C: '¯',
}


def g0_character(code: int) -> str:
    if code in G0_SPECIAL:
        return G0_SPECIAL[code]
    if 0x20 <= code <= 0x7E:
        return chr(code)
    return ' '


@dataclass
class Cell:
    char: str = ' '
    code: int = 0x20
    fg: int = 7
    bg: int = 0
    flash: bool = False
    conceal: bool = False
    mosaic: bool = False
    separated: bool = False
    underline: bool = False
    invert: bool = False


@dataclass
class Screen:
    cells: list = field(default_factory=lambda: [[Cell() for _ in range(COLS)] for _ in range(ROWS)])
    x: int = 0
    y: int = 0
    fg: int = 7
    bg: int = 0
    flash: bool = False
    conceal: bool = False
    mosaic: bool = False
    separated: bool = False
    underline: bool = False
    invert: bool = False
    cursor_visible: bool = False

    def _blank_cell(self):
        return Cell(fg=self.fg, bg=self.bg, flash=self.flash,
                    conceal=self.conceal, mosaic=False,
                    separated=self.separated, underline=self.underline,
                    invert=self.invert)

    def clear(self):
        self.x = self.y = 0
        self.fg, self.bg = 7, 0
        self.flash = self.conceal = self.mosaic = False
        self.separated = self.underline = self.invert = False
        self.cursor_visible = False
        self.cells = [[self._blank_cell() for _ in range(COLS)] for _ in range(ROWS)]

    def put(self, code: int, force_g2: bool = False):
        if not (0 <= self.x < COLS and 0 <= self.y < ROWS):
            return
        is_mosaic = (not force_g2 and self.mosaic and
                     (0x21 <= code <= 0x3F or 0x60 <= code <= 0x7F))
        if is_mosaic:
            char = ' '
        elif force_g2:
            char = G2_SPECIAL.get(code, chr(code) if 0x20 <= code <= 0x7E else ' ')
        else:
            char = g0_character(code)
        self.cells[self.y][self.x] = Cell(
            char=char, code=code, fg=self.fg, bg=self.bg,
            flash=self.flash, conceal=self.conceal, mosaic=is_mosaic,
            separated=self.separated, underline=self.underline,
            invert=self.invert)
        self.x += 1
        if self.x >= COLS:
            self.x = 0
            self.y = min(ROWS - 1, self.y + 1)

    def erase_to_eol(self):
        for col in range(self.x, COLS):
            self.cells[self.y][col] = self._blank_cell()

    def erase_to_eos(self):
        self.erase_to_eol()
        for row in range(self.y + 1, ROWS):
            self.cells[row] = [self._blank_cell() for _ in range(COLS)]


class VideotexParser:
    """Incremental parser for Minitel alpha-mosaic streams."""
    def __init__(self, screen=None):
        self.screen = screen or Screen()
        self.state = 'normal'
        self.cursor_bytes = bytearray()
        self.repeat_count = 1
        self.g2_next = False
        self.escape_intermediates = bytearray()
        self.c1_mode = 'serial'
        self.csi_buffer = bytearray()
        self.hold_mosaic = False
        self.held_mosaic_code = None

    def feed(self, data: bytes):
        for byte in data:
            self._byte(byte)
        return self.screen

    def _apply_c1(self, code: int):
        """Apply one C1 attribute using the currently designated C1 set."""
        s = self.screen
        if self.c1_mode == 'parallel':
            if 0x40 <= code <= 0x47: s.fg = code - 0x40
            elif 0x50 <= code <= 0x57: s.bg = code - 0x50
            elif code == 0x48: s.flash = True
            elif code == 0x49: s.flash = False
            elif code == 0x58: s.conceal = True
            elif code == 0x59: s.underline = False
            elif code == 0x5A: s.underline = True
            elif code == 0x5B:
                self.csi_buffer.clear()
                self.state = 'csi'
            elif code == 0x5C: s.invert = False
            elif code == 0x5D: s.invert = True
            elif code == 0x5E: s.bg = 0  # transparent background fallback
            elif code == 0x5F: s.conceal = False
            return

        if code == 0x5B:  # CSI introduces a parameterised control sequence
            self.csi_buffer.clear()
            self.state = 'csi'
            return

        # Serial C1 controls also perform a locking shift between alpha G0
        # and mosaic G1. The control occupies one display position.
        if 0x40 <= code <= 0x47:
            s.fg = code - 0x40
            s.mosaic = False
        elif 0x50 <= code <= 0x57:
            s.fg = code - 0x50
            s.mosaic = True
        elif code == 0x48: s.flash = True
        elif code == 0x49: s.flash = False
        elif code == 0x58: s.conceal = True
        elif code == 0x59: s.underline = False
        elif code == 0x5A: s.underline = True
        elif code == 0x5C: s.bg = 0
        elif code == 0x5D: s.bg = s.fg
        elif code == 0x5E: self.hold_mosaic = True
        elif code == 0x5F: self.hold_mosaic = False
        elif code == 0x4A: pass  # END BOX
        elif code == 0x4B: pass  # START BOX
        elif code == 0x4C: pass  # NORMAL SIZE
        elif code == 0x4D: pass  # DOUBLE HEIGHT (terminal fallback)
        elif code == 0x4E: pass  # DOUBLE WIDTH (terminal fallback)
        elif code == 0x4F: pass  # DOUBLE SIZE (terminal fallback)
        # Serial attribute controls advance one character cell, leaving a
        # space in the newly selected rendition.
        s.put(0x20)

    def _control(self, b: int):
        s = self.screen
        if b == 0x08: s.x = max(0, s.x - 1)          # BS
        elif b == 0x09: s.x = min(COLS - 1, s.x + 1) # HT
        elif b == 0x0A: s.y = min(ROWS - 1, s.y + 1) # LF
        elif b == 0x0B: s.y = max(0, s.y - 1)        # VT
        elif b == 0x0C: s.clear()                    # FF
        elif b == 0x0D: s.x = 0                      # CR
        elif b == 0x0E: s.mosaic = True              # SO / G1
        elif b == 0x0F: s.mosaic = False             # SI / G0
        elif b == 0x11: s.cursor_visible = True
        elif b == 0x12: self.state = 'repeat_count'
        elif b == 0x14: s.cursor_visible = False
        elif b == 0x18: s.erase_to_eol()
        elif b == 0x19: self.g2_next = True          # SS2
        elif b == 0x1B: self.state = 'esc'
        elif b == 0x1E: s.x = s.y = 0               # home
        elif b == 0x1F:
            self.cursor_bytes.clear(); self.state = 'cursor'

    def _byte(self, b: int):
        s = self.screen
        # 8-bit C1 controls. Do NOT mask every byte with 0x7F: doing so turns
        # these controls into unrelated C0 commands and corrupts the page.
        if 0x80 <= b <= 0x9F:
            self._apply_c1(b - 0x40)
            return
        # GR graphic bytes: retain their 7-bit graphic position.
        if 0xA0 <= b <= 0xFF:
            b &= 0x7F
            if self.g2_next:
                s.put(b, force_g2=True); self.g2_next = False
            else:
                s.put(b)
            return

        if self.state == 'csi':
            if 0x30 <= b <= 0x3F and len(self.csi_buffer) < 16:
                self.csi_buffer.append(b)
            elif 0x40 <= b <= 0x7E:
                try:
                    params = [int(x) if x else 0 for x in self.csi_buffer.decode('ascii').split(';') if x is not None]
                except ValueError:
                    params = []
                n = params[0] if params and params[0] else 1
                if b in (0x48, 0x66):  # H/f: cursor position, 1-based
                    row = params[0] if len(params) > 0 and params[0] else 1
                    col = params[1] if len(params) > 1 and params[1] else 1
                    s.y = max(0, min(ROWS - 1, row - 1))
                    s.x = max(0, min(COLS - 1, col - 1))
                elif b == 0x41: s.y = max(0, s.y - n)
                elif b == 0x42: s.y = min(ROWS - 1, s.y + n)
                elif b == 0x43: s.x = min(COLS - 1, s.x + n)
                elif b == 0x44: s.x = max(0, s.x - n)
                elif b == 0x4A: s.clear() if not params or params[0] == 2 else s.erase_to_eos()
                elif b == 0x4B: s.erase_to_eol()
                self.csi_buffer.clear()
                self.state = 'normal'
            else:
                self.csi_buffer.clear()
                self.state = 'normal'
            return

        if self.state == 'cursor':
            self.cursor_bytes.append(b)
            if len(self.cursor_bytes) == 2:
                # CUP: row and column, both offset by 0x40.
                s.y = max(0, min(ROWS - 1, self.cursor_bytes[0] - 0x40))
                s.x = max(0, min(COLS - 1, self.cursor_bytes[1] - 0x40))
                self.cursor_bytes.clear(); self.state = 'normal'
            return
        if self.state == 'repeat_count':
            self.repeat_count = max(1, min(63, b - 0x40))
            self.state = 'repeat_char'
            return
        if self.state == 'repeat_char':
            count = self.repeat_count
            for _ in range(count): s.put(b)
            self.state = 'normal'
            return
        if self.state == 'esc':
            if 0x40 <= b <= 0x5F:
                self._apply_c1(b)
                if self.state == 'esc':
                    self.state = 'normal'
            elif 0x20 <= b <= 0x3F:
                self.escape_intermediates = bytearray([b])
                self.state = 'esc_intermediate'
            else:
                self.state = 'normal'
            return
        if self.state == 'esc_intermediate':
            if 0x20 <= b <= 0x2F:
                self.escape_intermediates.append(b)
            else:
                # ISO 2022 designation: ESC 2/2 4/0 selects serial C1,
                # ESC 2/2 4/1 selects parallel C1.
                if self.escape_intermediates == bytearray([0x22]) and b in (0x40, 0x41):
                    self.c1_mode = 'serial' if b == 0x40 else 'parallel'
                self.state = 'normal'
                self.escape_intermediates.clear()
            return

        if b < 0x20:
            self._control(b)
            return
        if b <= 0x7F:
            if self.g2_next:
                s.put(b, force_g2=True)
                self.g2_next = False
            elif s.mosaic and 0x21 <= b <= 0x7F:
                self.held_mosaic_code = b
                s.put(b)
            elif s.mosaic and b == 0x20 and self.hold_mosaic and self.held_mosaic_code is not None:
                s.put(self.held_mosaic_code)
            else:
                s.put(b)

