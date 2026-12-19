import unittest
from infotelix.emulator import VideotexParser, COLS, ROWS

class ParserTests(unittest.TestCase):
    def test_renderer_smoke(self):
        import contextlib, io
        from infotelix.renderer import render
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            render(VideotexParser().screen)
        self.assertIn("\x1b[H", output.getvalue())

    def test_mosaic_renderer_uses_pattern_glyph(self):
        import contextlib, io
        from infotelix.renderer import render
        p = VideotexParser()
        p.feed(bytes([0x0E, 0x21]))  # mosaic mode, first block
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            render(p.screen)
        self.assertIn(chr(0x2801), output.getvalue())
        self.assertNotIn("▦", output.getvalue())

    def test_grid_size(self):
        p = VideotexParser()
        self.assertEqual(len(p.screen.cells), ROWS)
        self.assertEqual(len(p.screen.cells[0]), COLS)

    def test_text_and_carriage_return(self):
        p = VideotexParser()
        p.feed(b"ABC\rZ")
        self.assertEqual(p.screen.cells[0][0].char, "Z")
        self.assertEqual(p.screen.cells[0][1].char, "B")

    def test_color_attributes(self):
        p = VideotexParser()
        p.feed(bytes([0x1B, 0x23, 0x41, 0x1B, 0x23, 0x54]) + b"R")
        cell = p.screen.cells[0][0]
        self.assertEqual(cell.fg, 1)
        self.assertEqual(cell.bg, 4)
        self.assertEqual(cell.char, "R")

    def test_clear(self):
        p = VideotexParser()
        p.feed(b"ABC\x0c")
        self.assertEqual(p.screen.cells[0][0].char, " ")
        self.assertEqual((p.screen.x, p.screen.y), (0, 0))

    def test_repeat(self):
        p = VideotexParser()
        p.feed(bytes([0x12, 0x43, ord("X")]))
        self.assertEqual("".join(c.char for c in p.screen.cells[0][:3]), "XXX")

    def test_cursor_position(self):
        p = VideotexParser()
        p.feed(bytes([0x1f, 0x42, 0x45]) + b"X")
        self.assertEqual(p.screen.cells[2][5].char, "X")

if __name__ == "__main__":
    unittest.main()
