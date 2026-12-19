import contextlib
import io
import unittest

from infotelix.emulator import VideotexParser, COLS, ROWS, mosaic_pattern
from infotelix.renderer import render


class ParserTests(unittest.TestCase):
    def test_grid_size(self):
        p = VideotexParser()
        self.assertEqual(len(p.screen.cells), ROWS)
        self.assertEqual(len(p.screen.cells[0]), COLS)

    def test_text_and_carriage_return(self):
        p = VideotexParser()
        p.feed(b"ABC\rZ")
        self.assertEqual(p.screen.cells[0][0].char, "Z")
        self.assertEqual(p.screen.cells[0][1].char, "B")

    def test_standard_escape_color_attributes(self):
        p = VideotexParser()
        p.feed(bytes([0x1B, 0x41, 0x1B, 0x54]) + b"R")
        cell = p.screen.cells[0][2]
        self.assertEqual((cell.fg, cell.bg, cell.char), (4, 0, "R"))
        self.assertEqual(p.screen.x, 3)

    def test_mosaic_mode_keeps_original_code(self):
        p = VideotexParser()
        p.feed(b"\x0e\x21\x7f")
        self.assertTrue(p.screen.cells[0][0].mosaic)
        self.assertEqual(p.screen.cells[0][0].code, 0x21)
        self.assertTrue(p.screen.cells[0][1].mosaic)
        self.assertEqual(p.screen.cells[0][1].code, 0x7f)

    def test_mosaic_pattern_has_six_bits(self):
        for code in list(range(0x21, 0x40)) + list(range(0x60, 0x7F)):
            self.assertGreaterEqual(mosaic_pattern(code), 0)
            self.assertLessEqual(mosaic_pattern(code), 0x3f)
        self.assertEqual(mosaic_pattern(0x7f), 0x3f)
        self.assertEqual(mosaic_pattern(0x20), 0)

    def test_mosaic_renderer_uses_sextant_not_braille_placeholder(self):
        p = VideotexParser()
        p.feed(b"\x0e\x3f")
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            render(p.screen)
        self.assertIn(chr(0x1FB00 + mosaic_pattern(0x3f)), output.getvalue())
        self.assertNotIn("⠿", output.getvalue())
        self.assertNotIn("▦", output.getvalue())


    def test_8bit_c1_controls_are_not_masked_into_c0(self):
        p = VideotexParser()
        p.feed(bytes([0x81, 0x94]) + b"R")  # alpha red, then mosaic blue, then R
        cell = p.screen.cells[0][2]
        self.assertEqual((cell.fg, cell.bg, cell.char), (4, 0, "R"))
        self.assertEqual(p.screen.x, 3)

    def test_8bit_graphic_byte_keeps_graphic_position(self):
        p = VideotexParser()
        p.feed(bytes([0xC1]))
        self.assertEqual(p.screen.cells[0][0].char, "A")


    def test_serial_colour_controls_advance_and_shift_character_set(self):
        p = VideotexParser()
        p.feed(b"\x1bAABC\x1bT\x21")
        self.assertEqual(p.screen.cells[0][1].char, "A")
        self.assertEqual(p.screen.cells[0][2].char, "B")
        self.assertEqual(p.screen.cells[0][3].char, "C")
        self.assertTrue(p.screen.cells[0][5].mosaic)


    def test_parallel_c1_set_is_designated_and_does_not_consume_a_cell(self):
        p = VideotexParser()
        p.feed(bytes([0x1B, 0x22, 0x41, 0x91]) + b"R")
        cell = p.screen.cells[0][0]
        self.assertEqual((cell.fg, cell.bg, cell.char), (7, 1, "R"))
        self.assertEqual(p.screen.x, 1)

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

    def test_renderer_smoke(self):
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            render(VideotexParser().screen)
        self.assertIn("\x1b[H", output.getvalue())

    def test_renderer_resets_attributes_between_cells(self):
        p = VideotexParser()
        p.feed(bytes([0x1B, 0x48]) + b"AB")  # flash attribute then two cells
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            render(p.screen)
        rendered = output.getvalue()
        # Every cell begins with a reset so SGR modes cannot leak.
        self.assertIn("\x1b[0m\x1b[38;2;", rendered)

    def test_mosaic_hold_repeats_last_mosaic_over_spaces(self):
        p = VideotexParser()
        p.feed(b"\x0e\x21\x1b^ ")
        self.assertTrue(p.screen.cells[0][0].mosaic)
        self.assertTrue(p.screen.cells[0][2].mosaic)
        self.assertEqual(p.screen.cells[0][0].code, p.screen.cells[0][2].code)

    def test_parser_handles_data_split_across_frames(self):
        p = VideotexParser()
        p.feed(b"\x1b")
        p.feed(b"AHELLO")
        self.assertEqual(p.screen.cells[0][1].char, "H")
        self.assertEqual(p.screen.cells[0][1].fg, 1)


if __name__ == "__main__":
    unittest.main()
