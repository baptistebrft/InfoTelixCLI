import unittest

from infotelix.font import GLYPHS, glyph
from infotelix.videotex import (DELIM, MOSAIC, FUNCTION_KEYS, ROM_IDENTIFICATION,
                                Terminal, encode_text, mosaic_bits)

ESC, SO, SI, US, REP = b'\x1b', b'\x0e', b'\x0f', b'\x1f', b'\x12'


def at(row, col):
    return US + bytes([0x40 + row, 0x40 + col])


class Base(unittest.TestCase):
    def setUp(self):
        self.sent = []
        self.t = Terminal(send=self.sent.append)

    def feed(self, data):
        self.t.feed(data)
        return self.t


class TestText(Base):
    def test_plain_text_and_cursor(self):
        self.feed(b'\x0cBonjour')
        self.assertEqual(self.t.text(1)[:7], 'Bonjour')
        self.assertEqual((self.t.x, self.t.y), (7, 1))

    def test_positioning(self):
        self.feed(at(12, 5) + b'X')
        self.assertEqual(self.t.cells[12][4].char, 'X')

    def test_positioning_decimal_form(self):
        self.feed(US + b'\x31\x35' + b'Y')       # rangée 15, colonne 1
        self.assertEqual(self.t.cells[15][0].char, 'Y')

    def test_wrap_to_next_row(self):
        self.feed(at(3, 40) + b'AB')
        self.assertEqual(self.t.cells[3][39].char, 'A')
        self.assertEqual(self.t.cells[4][0].char, 'B')

    def test_page_mode_wraps_to_row_one(self):
        self.feed(at(24, 1) + b'\x0aZ')
        self.assertEqual(self.t.cells[1][0].char, 'Z')

    def test_scroll_mode(self):
        self.feed(ESC + b':iC')                   # PRO2 START rouleau
        self.assertFalse(self.t.page_mode)
        self.feed(at(2, 1) + b'L2' + at(24, 1) + b'\x0a')
        self.assertEqual(self.t.text(1)[:2], 'L2')

    def test_repeat(self):
        self.feed(at(5, 1) + b'-' + REP + b'\x49')  # 1 + 9 répétitions
        self.assertEqual(self.t.text(5)[:11], '----------' + ' ')

    def test_g2_accents(self):
        self.feed(at(1, 1) + b'\x19\x42e\x19\x41a\x19\x4bc\x19\x43o\x19\x23')
        self.assertEqual(self.t.text(1)[:5], 'éàçô£')

    def test_g0_line_drawing_codes(self):
        self.feed(at(1, 1) + b'`~|_')
        self.assertEqual(self.t.text(1)[:4], '─‾│_')

    def test_cancel_clears_to_end_of_row(self):
        self.feed(at(4, 1) + b'ABCDEF' + at(4, 3) + b'\x18')
        self.assertEqual(self.t.text(4)[:6], 'AB    ')
        self.assertEqual((self.t.x, self.t.y), (2, 4))

    def test_form_feed_keeps_status_row(self):
        self.feed(at(0, 1) + b'STATUT\x0a' + at(3, 1) + b'X\x0c')
        self.assertEqual(self.t.text(0)[:6], 'STATUT')
        self.assertEqual(self.t.text(3).strip(), '')
        self.assertEqual((self.t.x, self.t.y), (0, 1))

    def test_status_row_restores_position(self):
        self.feed(at(10, 10) + at(0, 1) + b'S\x0a')
        self.assertEqual((self.t.x, self.t.y), (9, 10))

    def test_split_sequence_across_frames(self):
        self.feed(US)
        self.feed(b'\x45')
        self.feed(b'\x43Q')
        self.assertEqual(self.t.cells[5][2].char, 'Q')


class TestAttributes(Base):
    def test_foreground_color(self):
        self.feed(at(1, 1) + ESC + b'A' + b'R')
        self.assertEqual(self.t.cells[1][0].fg, 1)

    def test_background_needs_delimiter_in_text_mode(self):
        self.feed(at(1, 1) + ESC + b'T' + b'A B')
        view = self.t.row_view(1)
        self.assertEqual(view[0][2], 0)            # avant le délimiteur : noir
        self.assertEqual(view[1][0].kind, DELIM)
        self.assertEqual(view[1][2], 4)            # délimiteur bleu
        self.assertEqual(view[2][2], 4)            # zone bleue

    def test_rewriting_delimiter_changes_zone(self):
        self.feed(at(1, 1) + ESC + b'Q' + b' ABC')
        self.assertEqual(self.t.row_view(1)[3][2], 1)
        self.feed(at(1, 1) + ESC + b'R' + b' ')
        self.assertEqual(self.t.row_view(1)[3][2], 2)

    def test_mosaic_background_is_immediate(self):
        self.feed(at(2, 1) + SO + ESC + b'S' + b'\x7f' + SI + b'X')
        view = self.t.row_view(2)
        self.assertEqual(view[0][0].kind, MOSAIC)
        self.assertEqual(view[0][2], 3)
        self.assertEqual(view[1][2], 3)            # le texte hérite du fond

    def test_invert(self):
        self.feed(at(1, 1) + ESC + b']' + b'I')
        cell, front, back, _, _ = self.t.row_view(1)[0]
        self.assertEqual((front, back), (0, 7))

    def test_blink(self):
        self.feed(at(1, 1) + ESC + b'H' + b'B')
        self.assertTrue(self.t.cells[1][0].blink)

    def test_underline_zone(self):
        self.feed(at(1, 1) + ESC + b'Z' + b' AB')
        self.assertTrue(self.t.row_view(1)[1][4])

    def test_mask_and_global_unmask(self):
        self.feed(at(1, 1) + ESC + b'X' + b' SECRET')
        self.assertTrue(self.t.row_view(1)[2][3])
        self.feed(ESC + b'# _')                    # démasquage global
        self.assertFalse(self.t.row_view(1)[2][3])

    def test_double_height(self):
        self.feed(at(5, 1) + ESC + b'M' + b'H')
        self.assertEqual(self.t.cells[5][0].char, 'H')
        self.assertEqual(self.t.cells[4][0].char, 'H')
        self.assertEqual((self.t.cells[4][0].py, self.t.cells[5][0].py), (0, 1))

    def test_double_size_advances_two_columns(self):
        self.feed(at(5, 1) + ESC + b'O' + b'AB')
        self.assertEqual(self.t.cells[5][2].char, 'B')
        self.assertEqual(self.t.cells[4][3].px, 1)

    def test_no_double_height_on_first_row(self):
        self.feed(at(1, 1) + ESC + b'M' + b'H')
        self.assertEqual(self.t.cells[1][0].h, 1)

    def test_attributes_reset_by_positioning(self):
        self.feed(at(1, 1) + ESC + b'A' + at(2, 1) + b'X')
        self.assertEqual(self.t.cells[2][0].fg, 7)


class TestMosaics(Base):
    def test_mosaic_bits(self):
        self.assertEqual(mosaic_bits(0x20), 0)
        self.assertEqual(mosaic_bits(0x7F), 0x3F)
        self.assertEqual(mosaic_bits(0x21), 0b000001)
        self.assertEqual(mosaic_bits(0x60), 0b100000)
        self.assertEqual(mosaic_bits(0x46), mosaic_bits(0x66))

    def test_separated_mosaic(self):
        self.feed(at(1, 1) + SO + ESC + b'Z' + b'\x7f')
        self.assertTrue(self.t.cells[1][0].separated)

    def test_repeat_mosaic(self):
        self.feed(at(3, 1) + SO + b'\x7f' + REP + b'\x43')
        self.assertTrue(all(self.t.cells[3][i].kind == MOSAIC for i in range(4)))
        self.assertEqual(self.t.cells[3][4].code, 0x20)


class TestCsiAndProtocol(Base):
    def test_csi_cursor_moves(self):
        self.feed(at(10, 10) + ESC + b'[3A' + ESC + b'[2D')
        self.assertEqual((self.t.x, self.t.y), (7, 7))

    def test_csi_position(self):
        self.feed(ESC + b'[12;20H' + b'P')
        self.assertEqual(self.t.cells[12][19].char, 'P')

    def test_csi_clear_screen(self):
        self.feed(at(3, 1) + b'ABC' + at(20, 1) + b'XYZ' + ESC + b'[2J')
        self.assertEqual(self.t.text(3).strip() + self.t.text(20).strip(), '')

    def test_csi_delete_and_insert_chars(self):
        self.feed(at(1, 1) + b'ABCDEF' + at(1, 2) + ESC + b'[2P')
        self.assertEqual(self.t.text(1)[:4], 'ADEF')
        self.feed(at(1, 2) + ESC + b'[1@')
        self.assertEqual(self.t.text(1)[:5], 'A DEF')

    def test_enqrom_reply(self):
        self.feed(ESC + b'9{')
        self.assertEqual(self.sent, [ROM_IDENTIFICATION])

    def test_cursor_position_request(self):
        self.feed(at(5, 7) + ESC + b'a')
        self.assertEqual(self.sent, [bytes([0x1F, 0x45, 0x47])])

    def test_local_echo_switch(self):
        self.assertTrue(self.t.local_echo)
        self.feed(ESC + b';`XQ')
        self.assertFalse(self.t.local_echo)
        self.feed(ESC + b';aXQ')
        self.assertTrue(self.t.local_echo)

    def test_lowercase_mode(self):
        self.feed(ESC + b':iE')
        self.assertTrue(self.t.lowercase)
        self.feed(ESC + b':jE')
        self.assertFalse(self.t.lowercase)

    def test_cursor_visibility(self):
        self.feed(b'\x11')
        self.assertTrue(self.t.cursor_visible)
        self.feed(b'\x14')
        self.assertFalse(self.t.cursor_visible)

    def test_eight_bit_c1_attribute(self):
        self.feed(at(1, 1) + b'\x82' + b'G')        # C1 0x82 = ESC B (vert)
        self.assertEqual(self.t.cells[1][0].fg, 2)

    def test_drcs_definition_and_use(self):
        # Définition d'un caractère G0 plein en 0x41, puis utilisation.
        data = bytes([0x7F] * 13 + [0x70])
        self.feed(US + b'# \x20\x20\x42\x49' + US + b'#A0' + data + at(1, 1)
                  + ESC + b'( B' + b'A' + ESC + b'(@' + b'A')
        self.assertEqual(self.t.drcs_glyphs['G0'][0x41], (0xFF,) * 10)
        self.assertTrue(self.t.cells[1][0].drcs)
        self.assertFalse(self.t.cells[1][1].drcs)


class TestKeyboardEncoding(unittest.TestCase):
    def test_ascii(self):
        self.assertEqual(encode_text('Abc 1'), b'Abc 1')

    def test_accents_use_g2(self):
        self.assertEqual(encode_text('é'), b'\x19\x42e')
        self.assertEqual(encode_text('À'), b'\x19\x41A')
        self.assertEqual(encode_text('ç'), b'\x19\x4bc')
        self.assertEqual(encode_text('£'), b'\x19\x23')

    def test_function_keys(self):
        self.assertEqual(FUNCTION_KEYS['Envoi'], b'\x13A')
        self.assertEqual(FUNCTION_KEYS['Connexion/Fin'], b'\x13I')
        self.assertEqual(len(FUNCTION_KEYS), 9)

    def test_round_trip_through_terminal(self):
        t = Terminal()
        t.feed(at(1, 1) + encode_text('Noël à Évry'))
        self.assertEqual(t.text(1)[:11], 'Noël à Évry')


class TestFunctionSpots(unittest.TestCase):
    def spots(self, data):
        t = Terminal()
        t.feed(data)
        return [(r, a, b, n) for r, a, b, n in t.function_spots()]

    def test_uppercase_word(self):
        self.assertEqual(self.spots(b'\x0c\x1f\x45\x41Tapez SUITE'),
                         [(5, 6, 10, 'Suite')])

    def test_lowercase_ignored(self):
        self.assertEqual(self.spots(b'\x0c\x1f\x45\x41par la suite'), [])

    def test_inverse_video(self):
        self.assertEqual(self.spots(b'\x0c\x1f\x45\x41\x1b\x5dEnvoi'),
                         [(5, 0, 4, 'Envoi')])

    def test_not_inside_word(self):
        self.assertEqual(self.spots(b'\x0c\x1f\x45\x41ENSUITE'), [])

    def test_accent_and_double_width(self):
        # « RÉPÉTITION » (É via G2) puis ENVOI en double largeur.
        data = (b'\x0c\x1f\x45\x41R\x19\x42EP\x19\x42ETITION'
                b'\x1f\x47\x41\x1b\x4eENVOI')
        spots = self.spots(data)
        self.assertIn((5, 0, 9, 'Répétition'), spots)
        self.assertIn((7, 0, 9, 'Envoi'), spots)


class TestFont(unittest.TestCase):
    def test_printable_ascii_is_covered(self):
        for code in range(0x20, 0x7F):
            self.assertIn(chr(code), GLYPHS, hex(code))

    def test_glyph_size(self):
        for ch, bm in GLYPHS.items():
            self.assertEqual(len(bm), 10, ch)

    def test_french_letters(self):
        for ch in 'éèêëàâäîïôöùûüçÉÈÊÀÇŒœ':
            self.assertIn(ch, GLYPHS)
        self.assertNotEqual(glyph('é'), glyph('e'))


if __name__ == '__main__':
    unittest.main()
