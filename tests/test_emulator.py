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
        p.feed(b"\x1bQ\x1bH Hi")
        self.assertEqual(''.join(c.char for c in p.screen.cells[1][:3]), ' Hi')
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
        self.assertEqual(mosaic_pattern(0x40), 0)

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
        p.feed(b'X' + bytes([0x12, 0x43]))
        self.assertEqual(''.join(c.char for c in p.screen.cells[1][:4]), 'XXXX')

    def test_cursor_position_includes_status_row(self):
        p = VideotexParser()
        p.feed(bytes([0x1f, 0x42, 0x45]) + b'X')
        self.assertEqual(p.screen.cells[2][4].char, 'X')

    def test_clear_screen_resets_to_first_content_row(self):
        p = VideotexParser()
        p.feed(b'ABC\x0cZ')
        self.assertEqual(p.screen.cells[1][0].char, 'Z')
        self.assertEqual((p.screen.x, p.screen.y), (1, 1))

    def test_csi_clear_screen(self):
        p = VideotexParser()
        p.feed(b'ABC\x1b[2JZ')
        self.assertEqual(p.screen.cells[1][3].char, 'Z')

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
        renderer.set_mode('wide')
        old = renderer.terminal_size
        renderer.terminal_size = lambda: Size()
        try:
            self.assertEqual(viewport_origin(True), (10, 10))
            self.assertEqual(viewport_origin(False), (0, 0))
        finally:
            renderer.terminal_size = old
            renderer.set_mode('wide')

    def test_mosaic_renderer_emits_sextant_glyphs(self):
        p = VideotexParser()
        p.feed(b'\x0e\x7f')
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            render(p.screen)
        self.assertIn('\u2588', output.getvalue())  # 0x7f = bloc plein

    def test_reference_drcs_control_sequences_do_not_leak(self):
        p = VideotexParser()
        p.feed(bytes([0x1B, 0x28, 0x20, 0x42, 0x1B, 0x29, 0x20, 0x43]) + b'OK')
        self.assertEqual(''.join(c.char for c in p.screen.cells[1][:2]), 'OK')

    def test_pro3_keyboard_negotiation_is_consumed_exactly(self):
        p = VideotexParser()
        p.feed(bytes([0x1B, 0x3B, 0x69, 0x59, 0x41]) + b'OK')
        self.assertEqual(''.join(c.char for c in p.screen.cells[1][:2]), 'OK')

    def test_8bit_c1_background_uses_pending_delimiter(self):
        p = VideotexParser()
        p.feed(bytes([0x90, ord(' '), ord('A')]))
        self.assertEqual(p.screen.cells[1][0].bg, 0)
        self.assertEqual(p.screen.cells[1][1].char, 'A')

    def test_decoder_is_incremental_for_drcs_header(self):
        p = VideotexParser()
        p.feed(bytes([0x1F, 0x23, 0x20]))
        p.feed(bytes([0x20, 0x20, 0x42, 0x49]))
        self.assertEqual(p.state, 'start')
        p.feed(b'Z')
        self.assertEqual(p.screen.cells[1][0].char, 'Z')

    def test_drcs_character_definition_and_selection(self):
        p = VideotexParser()
        sequence = (bytes([0x1F, 0x23, 0x20, 0x20, 0x20, 0x42, 0x49,
                           0x1F, 0x23, 0x41, 0x30])
                    + bytes([0x40] * 14)
                    + bytes([0x1F, 0x41, 0x41, 0x1B, 0x28, 0x20, 0x42, 0x41]))
        p.feed(sequence)
        cell = p.screen.cells[1][0]
        self.assertEqual(cell.code, 0x41)
        self.assertEqual(cell.drcs_pattern, 0)
        self.assertTrue(p.drcs['g0'])

    def test_mosaic_bit_order_matches_videotex_code(self):
        p = VideotexParser()
        p.feed(bytes([0x0E, 0x21, 0x22, 0x24, 0x28, 0x30, 0x60]))
        patterns = [mosaic_pattern(c.code, c.separated) for c in p.screen.cells[1][:6]]
        self.assertEqual(patterns, [1, 2, 4, 8, 16, 32])

    def test_sextant_glyphs_skip_half_and_full_blocks(self):
        from infotelix.emulator import sextant_char
        self.assertEqual(sextant_char(0), ' ')
        self.assertEqual(sextant_char(1), chr(0x1FB00))
        self.assertEqual(sextant_char(20), chr(0x1FB13))
        self.assertEqual(sextant_char(21), '\u258c')
        self.assertEqual(sextant_char(22), chr(0x1FB14))
        self.assertEqual(sextant_char(42), '\u2590')
        self.assertEqual(sextant_char(62), chr(0x1FB3B))
        self.assertEqual(sextant_char(63), '\u2588')
        self.assertEqual(len({sextant_char(i) for i in range(64)}), 64)

    def test_g2_all_french_accents(self):
        p = VideotexParser()
        data = b''
        for accent, base in [(0x42, 'e'), (0x41, 'e'), (0x43, 'o'), (0x48, 'i'), (0x4B, 'c'),
                             (0x43, 'O'), (0x43, 'U'), (0x48, 'U'), (0x42, 'E')]:
            data += bytes([0x19, accent, ord(base)])
        data += bytes([0x19, 0x6A, 0x19, 0x7A, 0x19, 0x7B, 0x19, 0x2D])
        p.feed(data)
        self.assertEqual(''.join(c.char for c in p.screen.cells[1][:13]), 'éèôïçÔÛÜÉŒœß↑')

    def test_repeat_of_accented_character(self):
        p = VideotexParser()
        p.feed(bytes([0x19, 0x42, 0x65, 0x12, 0x42]))
        self.assertEqual(''.join(c.char for c in p.screen.cells[1][:3]), 'ééé')

    def test_parity_bit_is_ignored(self):
        p = VideotexParser()
        p.feed(bytes([0xC1, 0xC2]))
        self.assertEqual(''.join(c.char for c in p.screen.cells[1][:2]), 'AB')

    def _render_text(self, text, mode):
        import re
        import infotelix.renderer as r
        r.set_mode(mode)
        p = VideotexParser(); p.feed(text)
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            render(p.screen)
        r.set_mode('wide')
        return re.sub(r'\x1b\[[0-9;?]*[A-Za-z]', '', output.getvalue())

    def test_wide_mode_uses_fullwidth_letters_without_echo(self):
        out = self._render_text(b'Bonjour', 'wide')
        self.assertIn('\uff22\uff4f\uff4e\uff4a\uff4f\uff55\uff52', out)   # Ｂｏｎｊｏｕｒ
        self.assertNotIn('BBoo', out)

    def test_compact_mode_plain_text(self):
        self.assertIn('Bonjour', self._render_text(b'Bonjour', 'compact'))

    def test_spaced_mode(self):
        self.assertIn('B o n j o u r', self._render_text(b'Bonjour', 'spaced'))

    def test_keybar_is_drawn_when_terminal_is_tall_enough(self):
        import infotelix.renderer as r
        class Size:
            columns = 100; lines = 40
        old = r.terminal_size; r.terminal_size = lambda: Size()
        try:
            out = self._render_text(b'', 'wide')
        finally:
            r.terminal_size = old
        for label in ('F1 Envoi', 'F6 Sommaire', 'F9 Cnx/Fin'):
            self.assertIn(label, out)

    def test_function_key_sequences(self):
        from infotelix.keyboard import translate_escape
        self.assertEqual(translate_escape(b'OP'), (b'\x13A', 'Envoi'))
        self.assertEqual(translate_escape(b'[15~'), (b'\x13E', 'Annulation'))
        self.assertEqual(translate_escape(b'[20~'), (b'\x13I', 'Cnx/Fin'))
        self.assertEqual(translate_escape(b'[A'), (b'\x0b', None))
        self.assertEqual(translate_escape(b'[6~'), (b'\x13H', 'Suite'))
        self.assertEqual(translate_escape(b'[3~'), (b'\x13G', 'Correction'))

    def test_double_height_text_is_drawn_once_on_the_bottom_row(self):
        p = VideotexParser()
        p.feed(bytes([0x1F, 0x42, 0x41, 0x1B, 0x4D]) + b'Hi')
        self.assertEqual(p.screen.cells[2][0].char, 'H')
        self.assertEqual((p.screen.cells[1][0].part_y, p.screen.cells[2][0].part_y), (0, 1))
        out = self._render_text(bytes([0x1F, 0x42, 0x41, 0x1B, 0x4D]) + b'Hi', 'wide')
        self.assertEqual(out.count('\uff28'), 1)      # H une seule fois

    def test_drawing_characters_have_no_gaps(self):
        self.assertIn('----', self._render_text(b'--', 'wide'))
        self.assertIn('____', self._render_text(b'__', 'wide'))

    def test_page_clear_preserves_status_row(self):
        p = VideotexParser()
        p.screen.cells[0][0].char = 'S'
        p.feed(b'ABC\x0c')
        self.assertEqual(p.screen.cells[0][0].char, 'S')
        self.assertEqual(p.screen.cells[1][0].char, ' ')


if __name__ == '__main__':
    unittest.main()
