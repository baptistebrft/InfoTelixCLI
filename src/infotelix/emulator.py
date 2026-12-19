"""Minitel/Videotex screen model and incremental protocol decoder.

The display follows the reference MiniPavi emulator: 40 columns x 25 rows
(including the status row), serial attributes do not consume display cells,
G0/G1 locking shifts and G2 single shifts are supported.
"""
from dataclasses import dataclass, field

COLS, ROWS = 40, 25
COLORS = {
    0: (0, 0, 0), 1: (255, 0, 0), 2: (0, 255, 0),
    3: (255, 255, 0), 4: (0, 0, 255), 5: (255, 0, 255),
    6: (0, 255, 255), 7: (255, 255, 255),
}

# G2 accents and symbols, based on the MiniPavi reference decoder.
G2_DIRECT = {
    0x23: '£', 0x24: '$', 0x26: '#', 0x2C: '←', 0x2D: '↑',
    0x2E: '→', 0x2F: '↓', 0x30: '°', 0x31: '±', 0x38: '÷',
    0x3C: '¼', 0x3D: '½', 0x3E: '¾', 0x6A: 'Œ', 0x7A: 'œ',
}
G2_ACCENTS = {
    (0x41, 0x41): 'À', (0x41, 0x61): 'à',
    (0x41, 0x45): 'È', (0x41, 0x65): 'è', (0x41, 0x75): 'ù',
    (0x42, 0x45): 'É', (0x42, 0x65): 'é',
    (0x43, 0x41): 'Â', (0x43, 0x61): 'â',
    (0x43, 0x45): 'Ê', (0x43, 0x65): 'ê', (0x43, 0x75): 'û',
    (0x43, 0x69): 'î', (0x43, 0x6F): 'ô',
    (0x48, 0x45): 'Ë', (0x48, 0x65): 'ë', (0x48, 0x69): 'ï',
    (0x4B, 0x43): 'Ç', (0x4B, 0x63): 'ç',
}
G0_SPECIAL = {
    0x03: '£', 0x01: 'Â', 0x02: 'É', 0x04: 'â', 0x05: 'Ç',
    0x06: 'Ë', 0x07: 'À', 0x08: 'ù', 0x09: 'È', 0x0A: 'Œ',
    0x0B: 'Ê', 0x0C: '←', 0x0D: 'î', 0x0E: '→', 0x0F: '↓',
    0x10: '°', 0x11: '±', 0x12: 'é', 0x13: 'ë', 0x14: 'ï',
    0x15: 'ç', 0x16: 'û', 0x17: 'à', 0x18: '÷', 0x19: 'è',
    0x1A: 'œ', 0x1B: 'ê', 0x1C: '¼', 0x1D: '½', 0x1E: '¾',
    0x1F: 'ô',
}


def mosaic_pattern(code: int, separated: bool = False) -> int:
    """Convert a Videotex G1 code to a six-bit 2x3 mosaic pattern."""
    # The source G1 byte itself carries five low bits and, in the
    # 0x60..0x7f range, the sixth mosaic bit in bit 6.
    raw = code & 0x1F
    if code & 0x40:
        raw |= 0x20
    # Unicode sextant bit order matches the six Videotex mosaic cells.
    return raw & 0x3F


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
    y: int = 1  # row zero is the Minitel status row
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
        self.x, self.y = 0, 1
        self.fg, self.bg = 7, 0
        self.flash = self.conceal = self.mosaic = False
        self.separated = self.underline = self.invert = False
        self.cursor_visible = False
        self.cells = [[Cell() for _ in range(COLS)] for _ in range(ROWS)]

    def put(self, code: int, force_g2: bool = False, char_override=None):
        if not (0 <= self.x < COLS and 0 <= self.y < ROWS):
            return
        is_mosaic = (not force_g2 and self.mosaic and
                     (0x20 <= code <= 0x7F))
        if char_override is not None:
            char = char_override
        elif is_mosaic:
            char = ' '
        elif force_g2:
            char = G2_DIRECT.get(code, '_')
        else:
            char = G0_SPECIAL.get(code, chr(code) if 0x20 <= code <= 0x7E else ' ')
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
    """Incremental decoder for the standard MiniPavi 7-bit Videotex stream."""
    def __init__(self, screen=None):
        self.screen = screen or Screen()
        self.state = 'normal'
        self.cursor_bytes = bytearray()
        self.repeat_count = 1
        self.g2_next = False
        self.g2_accent = None
        self.esc_intermediates = bytearray()
        self.csi_buffer = bytearray()
        self.last_char = (0x20, False)
        self.drcs_mode = False

    def feed(self, data: bytes):
        for byte in data:
            self._byte(byte)
        return self.screen

    def _reset_character_attributes(self):
        s = self.screen
        s.separated = False
        s.invert = False
        s.underline = False if s.mosaic else s.underline

    def _set_charset(self, mosaic):
        s = self.screen
        s.separated = False
        s.invert = False
        s.mosaic = mosaic
        if mosaic:
            s.underline = False

    def _serial_attribute(self, code):
        """ESC attribute: changes rendition but never advances the cursor."""
        s = self.screen
        if 0x40 <= code <= 0x47:
            s.fg = code - 0x40
        elif 0x50 <= code <= 0x57:
            s.bg = code - 0x50
        elif code == 0x48: s.flash = True
        elif code == 0x49: s.flash = False
        elif code == 0x58: s.conceal = True
        elif code == 0x5F: s.conceal = False
        elif code == 0x59: s.underline = False
        elif code == 0x5A: s.underline = True
        elif code == 0x5C: s.invert = False
        elif code == 0x5D: s.invert = True
        elif code == 0x4C: pass  # normal size; terminal fallback
        elif code in (0x4D, 0x4E, 0x4F): pass  # double-size fallback

    def _csi(self, final):
        s = self.screen
        try:
            raw = self.csi_buffer.decode('ascii')
            params = [int(p) if p else 0 for p in raw.split(';')]
        except (ValueError, UnicodeDecodeError):
            params = []
        n = params[0] if params and params[0] else 1
        if final in (0x48, 0x66):  # H/f, 1-based row and column
            row = params[0] if len(params) > 0 and params[0] else 1
            col = params[1] if len(params) > 1 and params[1] else 1
            s.y = max(0, min(ROWS - 1, row - 1))
            s.x = max(0, min(COLS - 1, col - 1))
        elif final == 0x41: s.y = max(0, s.y - n)
        elif final == 0x42: s.y = min(ROWS - 1, s.y + n)
        elif final == 0x43: s.x = min(COLS - 1, s.x + n)
        elif final == 0x44: s.x = max(0, s.x - n)
        elif final == 0x4A:
            if not params or params[0] == 2: s.clear()
            else: s.erase_to_eos()
        elif final == 0x4B: s.erase_to_eol()
        self.csi_buffer.clear()
        self.state = 'normal'

    def _print(self, code, force_g2=False):
        s = self.screen
        s.put(code, force_g2=force_g2)
        self.last_char = (code, force_g2)

    def _print_unicode(self, char):
        self.screen.put(0x20, char_override=char)
        self.last_char = (0x20, False)

    def _byte(self, b):
        s = self.screen
        # Parser sub-states must consume their parameter bytes before C1 handling.
        if self.state == 'us':
            if b == 0x23:
                self.drcs_header_count = 0
                self.state = 'drcs_header'
            else:
                self.cursor_bytes = bytearray([b])
                self.state = 'cursor'
            return
        if self.state == 'drcs_header':
            self.drcs_header_count += 1
            if self.drcs_header_count == 1 and b != 0x20:
                self.state = 'drcs_start'
            elif self.drcs_header_count >= 5:
                self.state = 'drcs_start'
            return
        if self.state == 'drcs_start':
            if b == 0x30:
                self.state = 'drcs_read'
            return
        if self.state == 'drcs_read':
            if b == 0x1F:
                self.state = 'us'
            elif b == 0x30:
                # End of one character definition; next definition follows.
                self.state = 'drcs_read'
            return
        if self.state == 'cursor':
            self.cursor_bytes.append(b)
            if len(self.cursor_bytes) == 2:
                row, col = self.cursor_bytes
                # Minitel US coordinates are 0x40-based and include status row.
                s.y = max(0, min(ROWS - 1, row - 0x40))
                s.x = max(0, min(COLS - 1, col - 0x41))
                self.cursor_bytes.clear()
                self.state = 'normal'
            return
        if self.state == 'repeat_count':
            self.repeat_count = max(1, min(63, b - 0x40))
            self.state = 'repeat_char'
            return
        if self.state == 'repeat_char':
            code = b
            for _ in range(self.repeat_count):
                if self.last_char[1]: self._print(code, True)
                else: self._print(code, False)
            self.state = 'normal'
            return
        if self.state == 'csi':
            if 0x30 <= b <= 0x3F and len(self.csi_buffer) < 16:
                self.csi_buffer.append(b)
            elif 0x40 <= b <= 0x7E:
                self._csi(b)
            else:
                self.csi_buffer.clear(); self.state = 'normal'
            return
        if self.state == 'esc':
            if b == 0x5B:
                self.csi_buffer.clear(); self.state = 'csi'
            elif b == 0x23:
                self.state = 'mask_global'
            elif b == 0x28:
                self.state = 'drcs_g0'
            elif b == 0x29:
                self.state = 'drcs_g1'
            elif b in (0x39, 0x3A, 0x3B):
                self.state = {0x39: 'pro1', 0x3A: 'pro2', 0x3B: 'pro3'}[b]
            elif 0x40 <= b <= 0x5F:
                self._serial_attribute(b)
                self.state = 'normal'
            else:
                self.state = 'normal'
            return
        if self.state == 'mask_global':
            self.state = 'mask_global_2' if b == 0x20 else 'normal'
            return
        if self.state == 'mask_global_2':
            self.state = 'normal'
            return
        if self.state == 'drcs_g0':
            self.state = 'drcs_g0_2' if b == 0x20 else 'normal'
            return
        if self.state == 'drcs_g0_2':
            self.state = 'normal'
            return
        if self.state == 'drcs_g1':
            self.state = 'drcs_g1_2' if b == 0x20 else 'normal'
            return
        if self.state == 'drcs_g1_2':
            self.state = 'normal'
            return
        if self.state == 'pro1':
            self.state = 'normal'
            return
        if self.state == 'pro2':
            self.pro2_command = b
            self.state = 'pro2_operand'
            return
        if self.state == 'pro2_operand':
            self.state = 'normal'
            return
        if self.state == 'pro3':
            self.pro3_count = 1
            self.state = 'pro3_payload'
            return
        if self.state == 'pro3_payload':
            self.pro3_count += 1
            if b < 0x20 or self.pro3_count >= 3:
                self.state = 'normal'
            return
        if self.state == 'g2':
            if b in (0x41, 0x42, 0x43, 0x48, 0x4B):
                self.g2_accent = b
                self.state = 'g2_accent'
            else:
                self._print(b, True)
                self.state = 'normal'
            return
        if self.state == 'g2_accent':
            self._print_unicode(G2_ACCENTS.get((self.g2_accent, b), '?'))
            self.state = 'normal'; self.g2_accent = None
            return

        # Eight-bit C1 controls are equivalent to their ESC-prefixed form.
        if 0x80 <= b <= 0x9F:
            c1 = b - 0x40
            if c1 == 0x5B:
                self.csi_buffer.clear(); self.state = 'csi'
            else:
                self._serial_attribute(c1)
            return
        if b == 0x00: return
        if b < 0x20:
            if b == 0x07: pass  # bell
            elif b == 0x08: s.x = max(0, s.x - 1)
            elif b == 0x09: s.x = min(COLS - 1, s.x + 1)
            elif b == 0x0A: s.y = min(ROWS - 1, s.y + 1)
            elif b == 0x0B: s.y = max(0, s.y - 1)
            elif b == 0x0C: s.clear()
            elif b == 0x0D: s.x = 0
            elif b == 0x0E: self._set_charset(True)
            elif b == 0x0F: self._set_charset(False)
            elif b == 0x11: s.cursor_visible = True
            elif b == 0x12: self.state = 'repeat_count'
            elif b == 0x13: self.state = 'separator'
            elif b == 0x14: s.cursor_visible = False
            elif b == 0x16 or b == 0x19: self.state = 'g2'
            elif b == 0x18: s.erase_to_eol()
            elif b == 0x1A: self._print(0x7F)
            elif b == 0x1B: self.state = 'esc'
            elif b == 0x1E: s.x, s.y = 0, 1
            elif b == 0x1F: self.cursor_bytes.clear(); self.state = 'us'
            return
        if b <= 0x7F:
            if self.state == 'separator':
                # Unsupported PRO separator command: safely consume one byte.
                self.state = 'normal'; return
            if self.g2_next:
                self._print(b, True); self.g2_next = False
            elif s.mosaic and b == 0x20:
                self._print(b)
            else:
                self._print(b)
        elif b >= 0xA0:
            # GR graphic bytes map to the corresponding 7-bit graphic position.
            self._print(b & 0x7F)
