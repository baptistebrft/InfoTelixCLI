"""Minitel/Videotex screen model and reference-driven incremental decoder.

The state machine is ported from the MiniPavi reference emulator's published
Videotex automaton. The terminal renderer keeps a 40x25 logical screen.
"""
import unicodedata
from collections import deque
from dataclasses import dataclass, field, replace
from typing import Optional

COLS, ROWS = 40, 25
COLORS = {
    0: (0, 0, 0), 1: (255, 0, 0), 2: (0, 255, 0),
    3: (255, 255, 0), 4: (0, 0, 255), 5: (255, 0, 255),
    6: (0, 255, 255), 7: (255, 255, 255),
}

# G2 : caractères directs et accents (l'accent précède la lettre de base).
G2_DIRECT = {0x23: '£', 0x24: '$', 0x26: '#', 0x27: '§', 0x2C: '←', 0x2D: '↑',
             0x2E: '→', 0x2F: '↓', 0x30: '°', 0x31: '±', 0x38: '÷',
             0x3C: '¼', 0x3D: '½', 0x3E: '¾', 0x6A: 'Œ', 0x7A: 'œ', 0x7B: 'ß'}
# valeur = combining character Unicode
G2_ACCENTS = {0x41: 0x0300, 0x42: 0x0301, 0x43: 0x0302, 0x48: 0x0308, 0x4B: 0x0327}

G0_SPECIAL = {
    0x03: '£', 0x01: 'Â', 0x02: 'É', 0x04: 'â', 0x05: 'Ç',
    0x06: 'Ë', 0x07: 'À', 0x08: 'ù', 0x09: 'È', 0x0A: 'Œ',
    0x0B: 'Ê', 0x0C: '←', 0x0D: 'î', 0x0E: '→', 0x0F: '↓',
    0x10: '°', 0x11: '±', 0x12: 'é', 0x13: 'ë', 0x14: 'ï',
    0x15: 'ç', 0x16: 'û', 0x17: 'à', 0x18: '÷', 0x19: 'è',
    0x1A: 'œ', 0x1B: 'ê', 0x1C: '¼', 0x1D: '½', 0x1E: '¾', 0x1F: 'ô',
}


def mosaic_pattern(code: int, separated: bool = False) -> int:
    """Return the six mosaic bits (sextant order) of a stored G1 code.

    G1 codes are stored normalised: 0x40-0x7F (continuous) or 0x00-0x3F
    (separated), so the pattern is always the low six bits.
    """
    return code & 0x3F


def sextant_char(pattern: int) -> str:
    """Unicode glyph for a 2x3 pattern (the Unicode block skips 0/21/42/63)."""
    pattern &= 0x3F
    if pattern == 0:
        return ' '
    if pattern == 0x15:
        return '\u258c'   # left half block
    if pattern == 0x2A:
        return '\u2590'   # right half block
    if pattern == 0x3F:
        return '\u2588'   # full block
    offset = pattern - 1 - (pattern > 0x15) - (pattern > 0x2A)
    return chr(0x1FB00 + offset)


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
    drcs_pattern: Optional[int] = None
    width: int = 1
    height: int = 1
    part_x: int = 0   # colonne dans un caractère double largeur (0 = gauche)
    part_y: int = 0   # ligne dans un caractère double hauteur (0 = haut)


@dataclass
class Screen:
    cells: list = field(default_factory=lambda: [[Cell() for _ in range(COLS)] for _ in range(ROWS)])
    x: int = 0
    y: int = 1
    fg: int = 7
    bg: int = 0
    flash: bool = False
    conceal: bool = False
    mosaic: bool = False
    separated: bool = False
    underline: bool = False
    invert: bool = False
    cursor_visible: bool = False
    width: int = 1
    height: int = 1

    def blank_cell(self):
        return Cell(fg=self.fg, bg=self.bg, flash=self.flash,
                    conceal=self.conceal, separated=self.separated,
                    underline=self.underline, invert=self.invert)

    def clear(self):
        self.x, self.y = 0, 1
        self.fg, self.bg = 7, 0
        self.flash = self.conceal = self.mosaic = False
        self.separated = self.underline = self.invert = False
        self.width = self.height = 1
        self.cursor_visible = False
        self.cells = [[Cell() for _ in range(COLS)] for _ in range(ROWS)]

    def put(self, code: int, *, mosaic=False, char_override=None, drcs_pattern=None):
        if not (0 <= self.x < COLS and 0 <= self.y < ROWS):
            return
        if char_override is not None:
            char = char_override
        elif mosaic:
            char = ' '
        else:
            char = G0_SPECIAL.get(code, chr(code) if 0x20 <= code <= 0x7E else ' ')
        cell = Cell(char=char, code=code, fg=self.fg, bg=self.bg,
                    flash=self.flash, conceal=self.conceal, mosaic=mosaic,
                    separated=self.separated, underline=self.underline,
                    invert=self.invert, drcs_pattern=drcs_pattern,
                    width=self.width, height=self.height)
        for dy in range(self.height):
            for dx in range(self.width):
                xx, yy = self.x + dx, self.y - dy
                if 0 <= xx < COLS and 0 <= yy < ROWS:
                    self.cells[yy][xx] = replace(cell, part_x=dx,
                                                 part_y=self.height - 1 - dy)

    def erase_to_eol(self):
        for col in range(self.x, COLS):
            self.cells[self.y][col] = self.blank_cell()

    def erase_to_eos(self):
        self.erase_to_eol()
        for row in range(self.y + 1, ROWS):
            self.cells[row] = [self.blank_cell() for _ in range(COLS)]


class VideotexParser:
    """Incremental finite-state decoder based on MiniPavi's protocol table."""
    def __init__(self, screen=None):
        self.screen = screen or Screen()
        self.state = 'start'
        self.previous = deque(maxlen=128)
        self.char_code = 0x20
        self.waiting = {'bgColor': None, 'underline': None, 'mask': None}
        self.global_mask = False
        self.page_mode = True
        self.drcs = {'charset': 'G0', 'start': 0x20, 'count': 0, 'g0': False, 'g1': False,
                     'g0_chars': {}, 'g1_chars': {}}
        self.saved_status = None

    def feed(self, data):
        if isinstance(data, str):
            data = data.encode('latin-1', 'replace')
        for byte in data:
            self._decode(byte)
        return self.screen

    def _reset_current(self):
        s = self.screen
        s.fg, s.bg = 7, 0
        s.flash = s.conceal = s.mosaic = False
        s.separated = s.underline = s.invert = False
        s.width = s.height = 1
        self.waiting = {'bgColor': None, 'underline': None, 'mask': None}

    def _move(self, direction):
        s = self.screen
        if direction == 'char':
            s.x += s.width
            if s.x >= COLS:
                if s.y == 0:
                    s.x = COLS - 1
                else:
                    s.x = 0
                    self._move('down')
        elif direction == 'left':
            s.x -= 1
            if s.x < 0:
                s.x = COLS - 1
                self._move('up')
        elif direction == 'right':
            s.x += 1
            if s.x >= COLS:
                s.x = 0
                self._move('down')
        elif direction == 'up':
            if s.y == 0: return
            s.y -= 1
            if s.y == 0:
                if self.page_mode: s.y = ROWS - 1
                else: s.y = 1
        elif direction == 'down':
            if s.y == 0:
                if self.saved_status:
                    self._restore_status()
                return
            s.y += 1
            if s.y >= ROWS:
                if self.page_mode: s.y = 1
                else:
                    s.cells.pop(1)
                    s.cells.append([Cell() for _ in range(COLS)])
                    s.y = ROWS - 1
        elif direction == 'firstColumn':
            s.x = 0
        elif direction == 'home':
            s.x, s.y = 0, 1
            self._reset_current()

    def _save_status(self):
        s = self.screen
        self.saved_status = (s.fg, s.bg, s.flash, s.conceal, s.mosaic, s.separated,
                             s.underline, s.invert, s.width, s.height, s.x, s.y)

    def _restore_status(self):
        if self.saved_status:
            (self.screen.fg, self.screen.bg, self.screen.flash, self.screen.conceal,
             self.screen.mosaic, self.screen.separated, self.screen.underline,
             self.screen.invert, self.screen.width, self.screen.height,
             self.screen.x, self.screen.y) = self.saved_status
            self.saved_status = None

    def _clear(self, which):
        s = self.screen
        if which == 'page':
            status_row = s.cells[0]
            s.clear()
            s.cells[0] = status_row
            self._reset_current()
        elif which == 'status':
            s.cells[0] = [Cell(mosaic=True, code=0x40) for _ in range(COLS)]
        elif which == 'eol': s.erase_to_eol()
        elif which == 'endofscreen': s.erase_to_eos()
        elif which == 'startofscreen':
            for y in range(1, s.y): s.cells[y] = [Cell() for _ in range(COLS)]
            for x in range(s.x + 1): s.cells[s.y][x] = Cell()
        elif which == 'startofline':
            for x in range(s.x + 1): s.cells[s.y][x] = Cell()
        elif which == 'completescreen':
            s.cells = [[Cell() for _ in range(COLS)] for _ in range(ROWS)]
        elif which == 'completeline': s.cells[s.y] = [Cell() for _ in range(COLS)]

    def _set_char_type(self, page):
        s = self.screen
        s.separated = s.invert = False
        s.width = s.height = 1
        if page == 'G0': s.mosaic = False
        elif page == 'G1':
            s.mosaic = True
            s.underline = False
            if self.waiting['bgColor'] is not None:
                s.bg = self.waiting['bgColor']; self.waiting['bgColor'] = None

    def _set_bg(self, color):
        s = self.screen
        if s.mosaic: s.bg = color
        else: self.waiting['bgColor'] = color

    def _set_underline(self, enabled):
        if self.screen.mosaic: self.screen.separated = enabled
        else: self.waiting['underline'] = enabled

    def _print_delimiter(self, code):
        s = self.screen
        bg = self.waiting['bgColor'] if self.waiting['bgColor'] is not None else s.bg
        underline = self.waiting['underline'] if self.waiting['underline'] is not None else s.underline
        conceal = self.waiting['mask'] if self.waiting['mask'] is not None else s.conceal
        s.put(code, char_override=' ')
        cell = s.cells[s.y][s.x]
        cell.bg, cell.underline, cell.conceal = bg, underline, conceal
        s.bg, s.underline, s.conceal = bg, underline, conceal
        self.waiting = {'bgColor': None, 'underline': None, 'mask': None}

    def _print_g1(self, code):
        s = self.screen
        value = code
        drcs_enabled = self.drcs['g1'] and s.y != 0
        if 0x20 <= value <= 0x5F and not drcs_enabled:
            value += 0x20
        if s.separated: value -= 0x40
        pattern = None
        if drcs_enabled:
            bitmap = self.drcs['g1_chars'].get(value)
            if bitmap: pattern = self._bitmap_to_sextant(bitmap)
        s.put(value, mosaic=True, drcs_pattern=pattern)

    def _print_g0(self, code):
        s = self.screen
        drcs_enabled = self.drcs['g0'] and s.y != 0
        pattern = None
        if drcs_enabled:
            bitmap = self.drcs['g0_chars'].get(code)
            if bitmap: pattern = self._bitmap_to_sextant(bitmap)
        s.put(code, drcs_pattern=pattern)

    @staticmethod
    def _bitmap_to_sextant(bitmap):
        # Reference DRCS definitions are 8x10 pixels; reduce to six terminal
        # subpixels (2x3) while retaining the visual silhouette.
        bits = 0
        for sy in range(3):
            for sx in range(2):
                x0, x1 = sx * 4, (sx + 1) * 4
                y0, y1 = sy * 3, (sy + 1) * 3 if sy < 2 else 10
                total = count = 0
                for y in range(y0, min(y1, 10)):
                    for x in range(x0, x1):
                        total += (bitmap[y] >> (7 - x)) & 1
                        count += 1
                if count and total * 2 >= count: bits |= 1 << (sy + sx * 3)
        return bits

    def _repeat_last(self):
        if self.char_code > 0x7F:
            self._print_text(chr(self.char_code))
        else:
            self._print(self.char_code)

    def _print_text(self, char):
        """Print an already-resolved Unicode character (G2 results)."""
        s = self.screen
        if s.mosaic:
            # G2 is not available in mosaic mode: show a blank like a Minitel.
            s.put(0x20, mosaic=False, char_override=' ')
        else:
            s.put(ord(char[0]), char_override=char)
        self.char_code = ord(char[0])
        self._move('char')

    def _print(self, code):
        s = self.screen
        if s.mosaic:
            self._print_g1(code)
        elif code == 0x20 and any(v is not None for v in self.waiting.values()):
            self._print_delimiter(code)
        else:
            self._print_g0(code)
        self.char_code = code
        self._move('char')

    def _drcs_define_char(self):
        # 14 six-bit transport values encode ten 8-bit rows.
        vals = [(b - 0x40) & 0x3F for b in list(self.previous)[-(self.drcs['count'] + 1):-1]]
        if len(vals) < 14:
            return
        vals = vals[:14]
        raw = [
            (vals[0] << 2) | (vals[1] >> 4),
            ((vals[1] & 15) << 4) | (vals[2] >> 2),
            ((vals[2] & 3) << 6) | vals[3],
            (vals[4] << 2) | (vals[5] >> 4),
            ((vals[5] & 15) << 4) | (vals[6] >> 2),
            ((vals[6] & 3) << 6) | vals[7],
            (vals[8] << 2) | (vals[9] >> 4),
            ((vals[9] & 15) << 4) | (vals[10] >> 2),
            ((vals[10] & 3) << 6) | vals[11],
            (vals[12] << 2) | (vals[13] >> 4),
        ]
        key = self.drcs['start']
        target = self.drcs['g0_chars'] if self.drcs['charset'] == 'G0' else self.drcs['g1_chars']
        target[key] = raw
        self.drcs['start'] += 1
        self.drcs['count'] = 0

    def _locate(self, y, x):
        s = self.screen
        if y in (0x30, 0x31, 0x32):
            y = 10 * (y - 0x30) + (x - 0x30); x = 1
        else:
            x -= 0x40; y -= 0x40
        if not (1 <= x <= COLS and 0 <= y < ROWS): return
        if y == 0:
            self._save_status(); s.cursor_visible = False
        s.x, s.y = x - 1, y
        self._reset_current()

    def _action(self, action):
        if 'func' not in action:
            return
        name = action['func']
        if 'arg' in action:
            args = action['arg'] if isinstance(action['arg'], list) else [action['arg']]
        elif 'dynarg' in action:
            n = action['dynarg']; args = list(self.previous)[-n:]
        else: args = []
        s = self.screen
        a = args[0] if args else None
        if name == 'moveCursor': self._move(a)
        elif name == 'clear': self._clear(a)
        elif name == 'setPageMode': self.page_mode = bool(a)
        elif name == 'beep': pass
        elif name == 'getVersion': pass
        elif name in ('setSpeed', 'setColor', 'setUppercaseMode', 'setExtendedMode', 'setCursorKeys', 'setExtendedKeyboard', 'setCursorKeyboard', 'setSwitch'): pass
        elif name == 'setCharType': self._set_char_type(a)
        elif name == 'showCursor': s.cursor_visible = bool(a)
        elif name == 'setFgColor': s.fg = int(a)
        elif name == 'setBgColor': self._set_bg(int(a))
        elif name == 'setSize':
            sizes = {'normalSize': (1,1), 'doubleWidth': (2,1), 'doubleHeight': (1,2), 'doubleSize': (2,2)}
            if s.y != 0 and not s.mosaic and a in sizes:
                s.width, s.height = sizes[a]
                if s.y == 1 and s.height == 2: s.width = s.height = 1
        elif name == 'setBlink': s.flash = bool(a)
        elif name == 'setMask': self.waiting['mask'] = bool(a)
        elif name == 'setGlobalMask': self.global_mask = bool(a)
        elif name == 'setUnderline': self._set_underline(bool(a))
        elif name == 'setInvert':
            if not s.mosaic: s.invert = bool(a)
        elif name == 'locate': self._locate(args[0], args[1])
        elif name == 'printDelimiter': self._print_delimiter(a)
        elif name == 'printG0Char': self._print_g0(a)
        elif name == 'printG1Char': self._print_g1(a)
        elif name == 'print': self._print(int(a))
        elif name == 'repeat':
            count = max(0, min(63, int(a) - 0x40))
            for _ in range(count): self._repeat_last()
        elif name == 'drcsDefineCharset': self.drcs['charset'] = a
        elif name == 'drcsSetStartChar': self.drcs['start'] = int(a)
        elif name == 'drcsStart': self.drcs['count'] = 0
        elif name == 'drcsInc': self.drcs['count'] += 1
        elif name == 'drcsDefineChar': self._drcs_define_char()
        elif name == 'drcsUseG0': self.drcs['g0'] = bool(a)
        elif name == 'drcsUseG1': self.drcs['g1'] = bool(a)

    def _decode(self, byte):
        """Consume one Videotex octet; state survives WebSocket frame splits."""
        if byte == 0:
            return
        if byte >= 0xA0:      # bit de parité d'un flux 7 bits + parité
            byte &= 0x7F
            if byte == 0:
                return
        self.previous.append(byte)
        state = self.state

        # Eight-bit C1 forms of the ESC attributes and CSI.
        if 0x80 <= byte <= 0x9F:
            if byte == 0x8E:  # SS2 / G2
                self.state = 'g2'
                return
            if byte == 0x8F:  # SS3 / G3 (not part of the French base set)
                self.state = 'start'
                return
            self.state = 'esc'
            self._decode(byte - 0x40)
            return

        # Parameterized states are handled before ordinary control bytes.
        if state == 'us-coord':
            self.coord.append(byte)
            if len(self.coord) == 2:
                self._action({'func': 'locate', 'arg': [self.coord[0], self.coord[1]]})
                self.coord.clear()
                self.state = 'start'
            return
        if state == 'repeat':
            count = max(0, min(63, byte - 0x40))
            for _ in range(count):
                self._repeat_last()
            self.state = 'start'
            return
        if state == 'g3':
            self.state = 'start'
            return
        if state == 'g2':
            if byte in G2_DIRECT:
                self._print_text(G2_DIRECT[byte]); self.state = 'start'
            elif byte in G2_ACCENTS:
                self.state = 'g2-' + chr(G2_ACCENTS[byte])
            else:
                self._print_text('_'); self.state = 'start'
            return
        if state.startswith('g2-'):
            composed = unicodedata.normalize('NFC', chr(byte) + state[3:])
            self._print_text(composed if len(composed) == 1 else chr(byte))
            self.state = 'start'
            return
        if state == 'esc':
            if byte == 0x23: self.state = 'mask-global'
            elif byte == 0x28: self.state = 'drcs-g0-use'
            elif byte == 0x29: self.state = 'drcs-g1-use'
            elif byte == 0x39: self.state = 'pro1'
            elif byte == 0x3A: self.state = 'pro2'
            elif byte == 0x3B: self.state = 'pro3'
            elif 0x40 <= byte <= 0x47: self._action({'func':'setFgColor','arg':byte-0x40}); self.state='start'
            elif byte == 0x48: self._action({'func':'setBlink','arg':True}); self.state='start'
            elif byte == 0x49: self._action({'func':'setBlink','arg':False}); self.state='start'
            elif byte == 0x4C: self._action({'func':'setSize','arg':'normalSize'}); self.state='start'
            elif byte == 0x4D: self._action({'func':'setSize','arg':'doubleHeight'}); self.state='start'
            elif byte == 0x4E: self._action({'func':'setSize','arg':'doubleWidth'}); self.state='start'
            elif byte == 0x4F: self._action({'func':'setSize','arg':'doubleSize'}); self.state='start'
            elif 0x50 <= byte <= 0x57: self._action({'func':'setBgColor','arg':byte-0x50}); self.state='start'
            elif byte == 0x58: self._action({'func':'setMask','arg':True}); self.state='start'
            elif byte == 0x59: self._action({'func':'setUnderline','arg':False}); self.state='start'
            elif byte == 0x5A: self._action({'func':'setUnderline','arg':True}); self.state='start'
            elif byte == 0x5B: self.state='csi'
            elif byte == 0x5C: self._action({'func':'setInvert','arg':False}); self.state='start'
            elif byte == 0x5D: self._action({'func':'setInvert','arg':True}); self.state='start'
            elif byte == 0x5F: self._action({'func':'setMask','arg':False}); self.state='start'
            else: self.state='start'
            return
        if state == 'mask-global':
            self.state = 'mask-global-value' if byte == 0x20 else 'start'
            return
        if state == 'mask-global-value':
            if byte == 0x58: self.global_mask = True
            elif byte == 0x5F: self.global_mask = False
            self.state = 'start'; return
        if state == 'drcs-g0-use':
            if byte == 0x40: self.drcs['g0'] = False; self.state='start'
            elif byte == 0x20: self.state='drcs-g0-enable'
            else: self.state='start'
            return
        if state == 'drcs-g0-enable':
            if byte == 0x42: self.drcs['g0'] = True
            self.state='start'; return
        if state == 'drcs-g1-use':
            if byte == 0x63: self.drcs['g1'] = False; self.state='start'
            elif byte == 0x20: self.state='drcs-g1-enable'
            else: self.state='start'
            return
        if state == 'drcs-g1-enable':
            if byte == 0x43: self.drcs['g1'] = True
            self.state='start'; return
        if state == 'csi':
            if byte == 0x4A: self._clear('endofscreen'); self.state='start'
            elif byte == 0x31: self.state='csi-clear-start'
            elif byte == 0x32: self.state='csi-clear-all'
            else: self.state='csi-ignore'
            return
        if state == 'csi-clear-start':
            if byte == 0x4A: self._clear('startofscreen')
            elif byte == 0x4B: self._clear('startofline')
            self.state='start'; return
        if state == 'csi-clear-all':
            if byte == 0x4A: self._clear('completescreen')
            elif byte == 0x4B: self._clear('completeline')
            self.state='start'; return
        if state == 'csi-ignore':
            if 0x40 <= byte <= 0x7E: self.state='start'
            return
        if state == 'pro1':
            if byte == 0x7B: pass  # version request has no terminal-side reply
            self.state='start'; return
        if state == 'pro2':
            self.pro2_command = byte
            if byte == 0x69: self.state='pro2-start-function'
            elif byte == 0x6A: self.state='pro2-stop-function'
            elif byte == 0x10: self.state='pro2-speed'
            elif byte == 0x11: self.state='pro2-color'
            else: self.state='start'
            return
        if state in ('pro2-start-function', 'pro2-stop-function'):
            enabled = state == 'pro2-start-function'
            if byte == 0x43: self.page_mode = not enabled
            elif byte == 0x45: pass  # terminal keyboard uppercase mode
            self.state='start'; return
        if state == 'pro2-speed':
            self.state='start'; return
        if state == 'pro2-color':
            self.state='start'; return
        if state == 'pro3':
            if byte in (0x60, 0x61): self.pro3_switch = byte == 0x61; self.state='pro3-switch-x'
            elif byte in (0x69, 0x6A): self.pro3_start = byte == 0x69; self.state='pro3-keyboard-y'
            else: self.state='pro3-2'
            return
        if state == 'pro3-2': self.state='pro3-3'; return
        if state == 'pro3-3': self.state='start'; return
        if state == 'pro3-switch-x':
            self.state='pro3-switch-q' if byte == 0x58 else 'pro3-3'; return
        if state == 'pro3-switch-q': self.state='start'; return
        if state == 'pro3-keyboard-y':
            self.state='pro3-keyboard-function' if byte == 0x59 else 'pro3-3'; return
        if state == 'pro3-keyboard-function': self.state='start'; return
        if state == 'sep': self.state='start'; return
        if state == 'drcs-define':
            if byte == 0x20: self.state='drcs-define-2'
            else: self.drcs['start']=byte; self.state='drcs-start'
            return
        if state == 'drcs-define-2': self.state='drcs-define-3' if byte == 0x20 else 'start'; return
        if state == 'drcs-define-3': self.state='drcs-define-gselect' if byte == 0x20 else 'start'; return
        if state == 'drcs-define-gselect':
            self.state='drcs-define-g0' if byte == 0x42 else ('drcs-define-g1' if byte == 0x43 else 'start'); return
        if state in ('drcs-define-g0','drcs-define-g1'):
            if byte == 0x49: self.drcs['charset'] = 'G0' if state.endswith('g0') else 'G1'
            self.state='start'; return
        if state == 'drcs-start':
            if byte == 0x30: self.drcs['count']=0; self.state='drcs-read'
            else: self.state='start'
            return
        if state == 'drcs-read':
            if byte == 0x30: self._drcs_define_char()
            elif byte == 0x1F: self._drcs_define_char(); self.state='us'
            else: self.drcs['count'] += 1
            return

        # Initial state: C0 controls and printable characters.
        if state == 'start':
            if byte == 0x07: pass
            elif byte == 0x08: self._move('left')
            elif byte == 0x09: self._move('right')
            elif byte == 0x0A: self._move('down')
            elif byte == 0x0B: self._move('up')
            elif byte == 0x0C: self._clear('page')
            elif byte == 0x0D: self._move('firstColumn')
            elif byte == 0x0E: self._set_char_type('G1')
            elif byte == 0x0F: self._set_char_type('G0')
            elif byte == 0x11: self.screen.cursor_visible=True
            elif byte == 0x12: self.state='repeat'
            elif byte == 0x13: self.state='sep'
            elif byte == 0x14: self.screen.cursor_visible=False
            elif byte in (0x16, 0x19): self.state='g2'
            elif byte == 0x18: self._clear('eol')
            elif byte == 0x1A: self._print(0x7F)
            elif byte == 0x1B: self.state='esc'
            elif byte == 0x1E: self._move('home')
            elif byte == 0x1F: self.state='us'
            elif 0x20 <= byte <= 0x7F: self._print(byte)
            return
        if state == 'us':
            if byte == 0x23: self.state='drcs-define'
            else: self.coord=bytearray([byte]); self.state='us-coord'
            return
        # Any unexpected byte inside an incomplete command is swallowed.
        self.state='start'
