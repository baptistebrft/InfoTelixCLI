"""Stateful 40x24 Minitel/Videotex screen and conservative byte parser.

Implements the commonly documented C0 controls, cursor addressing and a subset
of ESC/# display attributes. Unsupported sequences are consumed, never leaked.
"""
from dataclasses import dataclass, field

COLS, ROWS = 40, 24
COLORS = {
    0: (0, 0, 0), 1: (255, 0, 0), 2: (0, 255, 0),
    3: (255, 255, 0), 4: (0, 0, 255), 5: (255, 0, 255),
    6: (0, 255, 255), 7: (255, 255, 255),
}

@dataclass
class Cell:
    char: str = " "
    fg: int = 7
    bg: int = 0
    flash: bool = False
    conceal: bool = False
    mosaic: bool = False
    separated: bool = False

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
    cursor_visible: bool = True

    def clear(self):
        self.cells = [[Cell(fg=self.fg, bg=self.bg) for _ in range(COLS)] for _ in range(ROWS)]
        self.x = self.y = 0

    def put(self, char):
        if 0 <= self.x < COLS and 0 <= self.y < ROWS:
            self.cells[self.y][self.x] = Cell(
                char=char, fg=self.fg, bg=self.bg, flash=self.flash,
                conceal=self.conceal, mosaic=self.mosaic, separated=self.separated)
            self.x += 1
            if self.x >= COLS:
                self.x = 0
                self.y = min(ROWS - 1, self.y + 1)

    def erase_to_eol(self):
        for col in range(self.x, COLS):
            self.cells[self.y][col] = Cell(fg=self.fg, bg=self.bg)

class VideotexParser:
    """Incremental parser for Minitel C0 controls and selected attributes."""
    def __init__(self, screen=None):
        self.screen = screen or Screen()
        self.state = "normal"
        self.repeat_count = 0
        self.attr_global = None

    def feed(self, data: bytes):
        for b in data:
            self._byte(b)
        return self.screen

    def _apply_attr(self, b):
        s = self.screen
        if 0x40 <= b <= 0x47:       # foreground
            s.fg = b - 0x40
        elif b == 0x48:
            s.flash = True
        elif b == 0x49:
            s.flash = False
        elif 0x50 <= b <= 0x57:     # background
            s.bg = b - 0x50
        elif b == 0x58:
            s.conceal = True
        elif b == 0x5F:
            s.conceal = False
        elif b == 0x59:
            s.separated = False
        elif b == 0x5A:
            s.separated = True
        elif b == 0x5C:
            s.bg = 0
        elif b == 0x5D:
            s.fg, s.bg = s.bg, s.fg

    def _byte(self, b):
        s = self.screen
        if self.state == "cursor":
            self._cursor_bytes.append(b)
            if len(self._cursor_bytes) == 2:
                s.y = max(0, min(ROWS - 1, self._cursor_bytes[0] - 0x40))
                s.x = max(0, min(COLS - 1, self._cursor_bytes[1] - 0x40))
                self._cursor_bytes.clear()
                self.state = "normal"
            return
        if self.state == "repeat":
            self.repeat_count = max(1, b - 0x40)
            self.state = "normal"
            return
        if self.state == "special":
            # 13 XX carries Minitel function keys / terminal commands.
            self.state = "normal"
            return
        if self.state == "esc":
            if b == 0x23:
                self.state = "attribute"
            elif b in (0x28, 0x29, 0x35, 0x36, 0x37):
                self.state = "esc_arg"
            else:
                self.state = "normal"
            return
        if self.state == "attribute":
            if b in (0x20, 0x21):
                self.attr_global = b
                self.state = "attribute_arg"
            else:
                self._apply_attr(b)
                self.state = "normal"
            return
        if self.state == "attribute_arg":
            self._apply_attr(b)
            if self.attr_global == 0x20:
                # Validate attribute over the complete current page.
                for row in s.cells:
                    for cell in row:
                        if b in range(0x40, 0x48): cell.fg = b - 0x40
                        elif b in range(0x50, 0x58): cell.bg = b - 0x50
                        elif b == 0x48: cell.flash = True
                        elif b == 0x49: cell.flash = False
                        elif b == 0x58: cell.conceal = True
                        elif b == 0x5F: cell.conceal = False
            self.attr_global = None
            self.state = "normal"
            return
        if self.state == "esc_arg":
            self.state = "normal"
            return

        # C0 and Minitel-specific controls
        if b == 0x1B:
            self.state = "esc"
        elif b == 0x1F:
            self._cursor_bytes = bytearray()
            self.state = "cursor"
        elif b == 0x12:
            self.state = "repeat"
        elif b == 0x13:
            self.state = "special"
        elif b == 0x08:
            s.x = max(0, s.x - 1)
        elif b == 0x09:
            s.x = min(COLS - 1, s.x + 1)
        elif b == 0x0A:
            s.y = min(ROWS - 1, s.y + 1)
        elif b == 0x0B:
            s.y = max(0, s.y - 1)
        elif b == 0x0C:
            s.clear()
        elif b == 0x0D:
            s.x = 0
        elif b == 0x0E:
            s.mosaic = True
        elif b == 0x0F:
            s.mosaic = False
        elif b == 0x11:
            s.cursor_visible = True
        elif b == 0x14:
            s.cursor_visible = False
        elif b == 0x18:
            s.erase_to_eol()
        elif b == 0x19:
            pass  # G2 character set: retained as an unsupported selector.
        elif b == 0x1E:
            s.x = s.y = 0
        elif 0x20 <= b <= 0x7F:
            count = self.repeat_count or 1
            self.repeat_count = 0
            char = bytes([b]).decode("latin-1")
            for _ in range(count):
                s.put(char)
        # Other control bytes are intentionally ignored.
