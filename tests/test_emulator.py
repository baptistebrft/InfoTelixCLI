import contextlib
import io
import unittest

from infotelix.emulator import VideotexParser, COLS, ROWS, mosaic_pattern
from infotelix.renderer import render, viewport_origin


class ParserTests(unittest.TestCase):
    def test_reference_grid_is_40_by_25_including_status_row(self):
        p = VideotexParser()
        self.assertEqual((len(p.screen.cells[0]), len(p.screen.cells)), (40, 25))
        self.assertEqual((p.screen.x, p.screen.y), (0, 1))

    def test_text_starts_on_first_content_row(self):
        p = VideotexParser()
        p.feed(b"ABC")
        self.assertEqual(''.join(c.char for c in p.screen.cells[1][:3]), 'ABC')

    def test_serial_foreground_attribute_does_not_consume_a_cell(self):
        p = VideotexParser()
        p.feed(b"\x1bAABC")
        self.assertEqual([p.screen.cells[1][i].char for i in range(3)], list('ABC'))
        self.assertEqual(p.screen.cells[1][0].fg, 1)
        self.assertEqual(p.screen.x, 3)

    def test_background_and_blink_attributes_do_not_consume_cells(self):
        p = VideotexParser()
        p.feed(b"\x1bQ\x1bHHi")
        self.assertEqual(''.join(c.char for c in p.screen.cells[1][:2]), 'Hi')
        self.assertEqual((p.screen.cells[1][0].bg, p.screen.cells[1][0].flash), (1, True))

    def test_8bit_c1_is_equivalent_to_escape_attribute(self):
        p = VideotexParser()
        p.feed(bytes([0x81]) + b'OK')
        self.assertEqual(''.join(c.char for c in p.screen.cells[1][:2]), 'OK')
        self.assertEqual(p.screen.cells[1][0].fg, 1)
        self.assertEqual(p.screen.x, 2)

    def test_mosaic_mode_and_pattern(self):
        p = VideotexParser()
        p.feed(b'\x0e\x21\x3f\x7f')
        row = p.screen.cells[1]
        self.assertTrue(all(c.mosaic for c in row[:3]))
        self.assertEqual(mosaic_pattern(0x7f), 0x3f)
        self.assertEqual(mosaic_pattern(0x20), 0)

    def test_g0_shift_restores_alphanumeric_mode(self):
        p = VideotexParser()
        p.feed(b'\x0e\x21\x0fA')
        self.assertTrue(p.screen.cells[1][0].mosaic)
        self.assertEqual(p.screen.cells[1][1].char, 'A')

    def test_g2_accented_french_character(self):
        p = VideotexParser()
        p.feed(bytes([0x19, 0x42, 0x65]))  # SS2 acute e
        self.assertEqual(p.screen.cells[1][0].char, 'é')
        self.assertEqual(p.screen.x, 1)

    def test_g2_symbol(self):
        p = VideotexParser()
        p.feed(bytes([0x19, 0x23]))
        self.assertEqual(p.screen.cells[1][0].char, '£')

    def test_repeat(self):
        p = VideotexParser()
        p.feed(bytes([0x12, 0x43, ord('X')]))
        self.assertEqual(''.join(c.char for c in p.screen.cells[1][:3]), 'XXX')

    def test_cursor_position_includes_status_row(self):
        p = VideotexParser()
        p.feed(bytes([0x1f, 0x42, 0x45]) + b'X')
        self.assertEqual(p.screen.cells[2][4].char, 'X')

    def test_clear_screen_resets_to_first_content_row(self):
        p = VideotexParser()
        p.feed(b'ABC\x0cZ')
        self.assertEqual(p.screen.cells[1][0].char, 'Z')
        self.assertEqual((p.screen.x, p.screen.y), (1, 1))

    def test_csi_cursor_position(self):
        p = VideotexParser()
        p.feed(b'\x1b[3;6HX')
        self.assertEqual(p.screen.cells[2][5].char, 'X')

    def test_split_escape_sequence_across_frames(self):
        p = VideotexParser()
        p.feed(b'\x1b')
        p.feed(b'AR')
        self.assertEqual(p.screen.cells[1][0].char, 'R')
        self.assertEqual(p.screen.cells[1][0].fg, 1)


    def test_pro_commands_are_not_leaked_as_screen_text(self):
        p = VideotexParser()
        p.feed(bytes([0x1B, 0x39, 0x7B, 0x1B, 0x3A, 0x69, 0x43,
                      0x1B, 0x3A, 0x10, 0x41, 0x1B, 0x3B, 0x61, 0x58, 0x51]) + b'OK')
        visible = ''.join(c.char for row in p.screen.cells for c in row)
        self.assertNotIn('i', visible)
        self.assertNotIn('Q', visible)
        self.assertEqual(''.join(c.char for c in p.screen.cells[1][:2]), 'OK')
        self.assertEqual(p.screen.x, 2)

    def test_drcs_selection_sequence_is_consumed(self):
        p = VideotexParser()
        p.feed(bytes([0x1B, 0x28, 0x20, 0x42]) + b'OK')
        self.assertEqual(''.join(c.char for c in p.screen.cells[1][:2]), 'OK')

    def test_drcs_definition_does_not_move_cursor_or_leak_data(self):
        p = VideotexParser()
        p.feed(bytes([0x1F, 0x23, 0x20, 0x20, 0x20, 0x42, 0x49,
                      0x30, 0x41, 0x42, 0x43, 0x1F, 0x41, 0x41]) + b'Z')
        self.assertEqual(p.screen.cells[1][0].char, 'Z')

    def test_renderer_smoke_and_all_25_rows(self):
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            render(VideotexParser().screen)
        rendered = output.getvalue()
        self.assertIn('\x1b[25;', rendered)
        self.assertIn('\x1b[3;', rendered)

    def test_renderer_centers_40_by_25(self):
        import infotelix.renderer as renderer
        class Size:
            columns = 100
            lines = 45
        old = renderer.terminal_size
        renderer.terminal_size = lambda: Size()
        try:
            self.assertEqual(viewport_origin(True), (10, 10))
            self.assertEqual(viewport_origin(False), (0, 0))
        finally:
            renderer.terminal_size = old

    def test_mosaic_renderer_emits_sextant_glyphs(self):
        p = VideotexParser()
        p.feed(b'\x0e\x3f')
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            render(p.screen)
        self.assertIn(chr(0x1FB00 + mosaic_pattern(0x3f)), output.getvalue())


if __name__ == '__main__':
    unittest.main()
