"""Mémoire d'écran et décodeur Vidéotex (norme Télétel, Minitel 1B).

Le décodeur est incrémental : il consomme les octets un par un et conserve
son état entre deux trames réseau. Il ne dépend d'aucune bibliothèque
graphique, ce qui permet de le tester isolément.

Modèle d'affichage
------------------
L'écran compte 25 rangées de 40 colonnes. La rangée 0 est la ligne de
service. Chaque cellule est d'un des trois types suivants :

* ``CHAR``   caractère alphanumérique (jeu G0 ou G2, ou DRCS G0) ;
* ``MOSAIC`` caractère semi-graphique (jeu G1 ou DRCS G1) ;
* ``DELIM``  délimiteur : espace qui valide les attributs de zone en attente.

Les attributs de zone (couleur de fond, lignage, masquage) se propagent de
gauche à droite le long d'une rangée, à partir de chaque délimiteur ou
caractère mosaïque. Ce calcul est fait à l'affichage par :meth:`Terminal.row_view`,
exactement comme sur le terminal : réécrire un délimiteur modifie donc
toute la zone qui le suit.
"""
import re
import unicodedata

COLS, ROWS = 40, 25

CHAR, MOSAIC, DELIM = 0, 1, 2

# Couleurs Vidéotex (index 0 à 7) et niveaux de gris du Minitel monochrome.
PALETTE_COLOR = [
    (0x00, 0x00, 0x00), (0xEF, 0x25, 0x25), (0x2E, 0xD1, 0x3B), (0xF2, 0xE6, 0x2F),
    (0x2B, 0x47, 0xE8), (0xD9, 0x3D, 0xD9), (0x2F, 0xD6, 0xD6), (0xF4, 0xF4, 0xF0),
]
# Sur Minitel 1B : noir, rouge 50 %, vert 70 %, jaune 90 %, bleu 40 %,
# magenta 60 %, cyan 80 %, blanc 100 %.
_GRAY_LEVELS = [0.0, 0.50, 0.70, 0.90, 0.40, 0.60, 0.80, 1.0]
PALETTE_GRAY = [(int(round(l * 0xF2)),) * 3 for l in _GRAY_LEVELS]

SEP = 0x13
# Touches de fonction : nom -> octets émis (SEP + lettre)
FUNCTION_KEYS = {
    'Envoi': bytes([SEP, 0x41]),
    'Retour': bytes([SEP, 0x42]),
    'Répétition': bytes([SEP, 0x43]),
    'Guide': bytes([SEP, 0x44]),
    'Annulation': bytes([SEP, 0x45]),
    'Sommaire': bytes([SEP, 0x46]),
    'Correction': bytes([SEP, 0x47]),
    'Suite': bytes([SEP, 0x48]),
    'Connexion/Fin': bytes([SEP, 0x49]),
}

# Réponse à l'identification PRO1 ENQROM : SOH, fabricant, modèle, version, EOT.
ROM_IDENTIFICATION = b'\x01Cu;\x04'

# Jeu G2 : caractères directs.
G2_DIRECT = {
    0x23: '£', 0x24: '$', 0x26: '#', 0x27: '§', 0x2C: '←', 0x2D: '↑',
    0x2E: '→', 0x2F: '↓', 0x30: '°', 0x31: '±', 0x38: '÷', 0x3C: '¼',
    0x3D: '½', 0x3E: '¾', 0x6A: 'Œ', 0x7A: 'œ', 0x7B: 'ß',
}
# Jeu G2 : diacritiques (suivis de la lettre de base).
G2_ACCENTS = {0x41: '\u0300', 0x42: '\u0301', 0x43: '\u0302', 0x48: '\u0308', 0x4B: '\u0327'}

# Encodage clavier des caractères accentués (inverse de G2).
_KEY_G2 = {v: bytes([0x19, k]) for k, v in G2_DIRECT.items() if k not in (0x24, 0x26)}
_ACCENT_CODE = {v: k for k, v in G2_ACCENTS.items()}


# Codes du jeu G0 dont le dessin diffère de l'ASCII sur le terminal.
G0_SPECIAL = {0x5E: '↑', 0x60: '─', 0x7B: '▕', 0x7C: '│', 0x7D: '▏', 0x7E: '‾', 0x7F: '\x7f'}


def encode_text(text):
    """Convertit du texte Unicode en octets émis par un clavier Minitel."""
    out = bytearray()
    for ch in text:
        o = ord(ch)
        if 0x20 <= o <= 0x7E:
            out.append(o)
        elif ch in _KEY_G2:
            out += _KEY_G2[ch]
        else:
            decomposed = unicodedata.normalize('NFD', ch)
            if len(decomposed) == 2 and decomposed[1] in _ACCENT_CODE and ord(decomposed[0]) < 0x7F:
                out += bytes([0x19, _ACCENT_CODE[decomposed[1]], ord(decomposed[0])])
    return bytes(out)


def mosaic_bits(code):
    """Six sous-pavés (gauche/droite x haut/milieu/bas) d'un code G1 0x20-0x7F.

    Ordre du résultat : bit 0 haut gauche, 1 haut droite, 2 milieu gauche,
    3 milieu droite, 4 bas gauche, 5 bas droite.
    """
    return (code & 0x1F) | ((code & 0x40) >> 1)


class Cell:
    __slots__ = ('kind', 'char', 'code', 'fg', 'bg', 'blink', 'invert', 'w', 'h',
                 'px', 'py', 'separated', 'underline', 'mask', 'drcs')

    def __init__(self, kind=MOSAIC, char=' ', code=0x20, fg=7, bg=0):
        self.kind = kind
        self.char = char          # CHAR / DELIM : caractère Unicode affiché
        self.code = code          # MOSAIC : code G1 ; DRCS : code d'origine
        self.fg = fg
        self.bg = bg              # MOSAIC / DELIM : fond de zone
        self.blink = False
        self.invert = False
        self.w = 1                # multiplicateurs de taille
        self.h = 1
        self.px = 0               # partie d'un grand caractère (colonne)
        self.py = 0               # partie d'un grand caractère (rangée, 0 = haut)
        self.separated = False    # MOSAIC : mosaïque disjointe
        self.underline = False    # DELIM : lignage de zone
        self.mask = False         # DELIM : masquage de zone
        self.drcs = False

    def copy(self):
        c = Cell.__new__(Cell)
        for name in Cell.__slots__:
            setattr(c, name, getattr(self, name))
        return c

    def __repr__(self):
        kind = ('CHAR', 'MOSAIC', 'DELIM')[self.kind]
        return f'<Cell {kind} {self.char!r} 0x{self.code:02X} fg={self.fg} bg={self.bg}>'


_SPOT_NAMES = {
    'ENVOI': 'Envoi', 'RETOUR': 'Retour', 'REPETITION': 'Répétition', 'GUIDE': 'Guide',
    'ANNULATION': 'Annulation', 'SOMMAIRE': 'Sommaire', 'CORRECTION': 'Correction',
    'SUITE': 'Suite', 'CONNEXION/FIN': 'Connexion/Fin', 'CNX/FIN': 'Connexion/Fin',
}
_SPOT_RE = re.compile(r'(?<![A-Z0-9])(' + '|'.join(
    sorted(map(re.escape, _SPOT_NAMES), key=len, reverse=True)) + r')(?![A-Z0-9])')


def _strip_accents(text):
    """Retire les accents caractère par caractère (même longueur)."""
    return ''.join(unicodedata.normalize('NFD', c)[0] for c in text)


def blank_cell():
    return Cell()


class _Attrs:
    __slots__ = ('fg', 'bg', 'blink', 'invert', 'w', 'h', 'separated',
                 'underline', 'mask', 'mosaic')

    def __init__(self):
        self.fg, self.bg = 7, 0
        self.blink = self.invert = self.separated = False
        self.underline = self.mask = self.mosaic = False
        self.w = self.h = 1

    def copy(self):
        a = _Attrs()
        for name in _Attrs.__slots__:
            setattr(a, name, getattr(self, name))
        return a


class Terminal:
    """Écran Minitel : mémoire de page + automate Vidéotex.

    ``send`` reçoit les octets que le terminal émet de lui-même (réponses aux
    demandes d'identification ou de position). ``bell`` est appelé sur BEL.
    """

    def __init__(self, send=None, bell=None):
        self.send = send or (lambda data: None)
        self.bell = bell or (lambda: None)
        self.reset()

    # ------------------------------------------------------------------ état
    def reset(self):
        self.cells = [[blank_cell() for _ in range(COLS)] for _ in range(ROWS)]
        self.x, self.y = 0, 1
        self.cursor_visible = False
        self.page_mode = True
        self.insert_mode = False
        self.global_mask = True
        self.local_echo = True
        self.lowercase = False        # PRO2 START minuscules
        self.drcs_g0 = self.drcs_g1 = False
        self.drcs_glyphs = {'G0': {}, 'G1': {}}
        self.saved = None
        self.last_char = None
        self.dirty = True
        self._reset_attrs()
        self._state = None
        self._args = bytearray()

    def _reset_attrs(self):
        self.attr = _Attrs()
        self.waiting = {}

    def _save_state(self):
        self.saved = (self.x, self.y, self.attr.copy(), dict(self.waiting), self.cursor_visible)

    def _restore_state(self):
        if self.saved:
            self.x, self.y, self.attr, self.waiting, self.cursor_visible = self.saved
            self.saved = None

    # --------------------------------------------------------------- entrée
    def feed(self, data):
        for byte in data:
            self._byte(byte)
        self.dirty = True

    def _byte(self, b):
        b &= 0x7F if b >= 0xA0 else 0xFF      # bit de parité éventuel
        if b == 0x00:
            return
        if 0x80 <= b <= 0x9F:                   # C1 sur 8 bits = ESC + (b - 0x40)
            self._state, self._args = None, bytearray()
            if b == 0x8E:
                self._state = 'ss2'
            elif b == 0x8F:
                self._state = 'skip1'
            else:
                self._esc(b - 0x40)
            return

        state = self._state
        if state is None:
            self._ground(b)
            return
        # Un code de commande C0 interrompt toujours une séquence en cours,
        # sauf dans les états qui attendent explicitement des données brutes.
        if b < 0x20 and state not in ('drcs-data',):
            if b == 0x18 or b == 0x1A:
                self._state = None
                return
            self._state, self._args = None, bytearray()
            self._ground(b)
            return
        handler = getattr(self, '_st_' + state.replace('-', '_'))
        handler(b)

    # États ---------------------------------------------------------------
    def _ground(self, b):
        if b >= 0x20:
            self._print(b)
            return
        if b == 0x07:
            self.bell()
        elif b == 0x08:
            self._move_left()
        elif b == 0x09:
            self._move_right()
        elif b == 0x0A:
            self._move_down()
        elif b == 0x0B:
            self._move_up()
        elif b == 0x0C:
            self._clear_page()
        elif b == 0x0D:
            self.x = 0
        elif b == 0x0E:
            self._set_mosaic(True)
        elif b == 0x0F:
            self._set_mosaic(False)
        elif b == 0x11:
            self.cursor_visible = True
        elif b == 0x12:
            self._state = 'rep'
        elif b == SEP:
            self._state = 'skip1'
        elif b == 0x14:
            self.cursor_visible = False
        elif b == 0x18:
            self._erase_to_eol()
        elif b == 0x19:
            self._state = 'ss2'
        elif b == 0x1A:
            self._print_char('\ufffd')
        elif b == 0x1B:
            self._state = 'esc'
        elif b == 0x1D:
            self._state = 'skip1'
        elif b == 0x1E:
            self.x, self.y = 0, 1
            self._reset_attrs()
        elif b == 0x1F:
            self._state, self._args = 'us', bytearray()

    def _st_skip1(self, b):
        self._state = None

    def _st_rep(self, b):
        self._state = None
        if self.last_char is None:
            return
        for _ in range(max(0, b - 0x40)):
            kind, value = self.last_char
            if kind == 'g2':
                self._print_char(value)
            else:
                self._print(value)

    def _st_ss2(self, b):
        self._state = None
        if b in G2_ACCENTS:
            self._state = 'ss2-accent'
            self._args = bytearray([b])
        elif b in G2_DIRECT:
            self._print_char(G2_DIRECT[b])
        else:
            self._print_char('\ufffd')

    def _st_ss2_accent(self, b):
        self._state = None
        accent = G2_ACCENTS[self._args[0]]
        base = chr(b)
        composed = unicodedata.normalize('NFC', base + accent)
        self._print_char(composed if len(composed) == 1 else base)

    def _st_esc(self, b):
        self._state = None
        self._esc(b)

    def _esc(self, b):
        a = self.attr
        if 0x40 <= b <= 0x47:
            a.fg = b - 0x40
        elif b == 0x48:
            a.blink = True
        elif b == 0x49:
            a.blink = False
        elif b in (0x4C, 0x4D, 0x4E, 0x4F):
            self._set_size(b)
        elif 0x50 <= b <= 0x57:
            if a.mosaic:
                a.bg = b - 0x50
            else:
                self.waiting['bg'] = b - 0x50
        elif b == 0x58:
            self.waiting['mask'] = True
        elif b == 0x5F:
            self.waiting['mask'] = False
        elif b in (0x59, 0x5A):
            if a.mosaic:
                a.separated = b == 0x5A
            else:
                self.waiting['underline'] = b == 0x5A
        elif b == 0x5C:
            a.invert = False
        elif b == 0x5D:
            if not a.mosaic:
                a.invert = True
        elif b == 0x5B:
            self._state, self._args = 'csi', bytearray()
        elif b == 0x23:
            self._state, self._args = 'mask-global', bytearray()
        elif b == 0x28:
            self._state = 'g0-designate'
        elif b == 0x29:
            self._state = 'g1-designate'
        elif b == 0x39:
            self._state, self._args = 'pro1', bytearray()
        elif b == 0x3A:
            self._state, self._args = 'pro2', bytearray()
        elif b == 0x3B:
            self._state, self._args = 'pro3', bytearray()
        elif b == 0x61:
            # Demande de position du curseur : réponse US rangée colonne.
            self.send(bytes([0x1F, 0x40 + self.y, 0x40 + self.x + 1]))

    def _st_mask_global(self, b):
        self._args.append(b)
        if len(self._args) == 2:
            self._state = None
            if self._args[0] == 0x20:
                if b == 0x58:
                    self.global_mask = True
                elif b == 0x5F:
                    self.global_mask = False

    def _st_g0_designate(self, b):
        if b == 0x20:
            self._state = 'g0-drcs'
            return
        self._state = None
        if b == 0x40:
            self.drcs_g0 = False

    def _st_g0_drcs(self, b):
        self._state = None
        if b == 0x42:
            self.drcs_g0 = True

    def _st_g1_designate(self, b):
        if b == 0x20:
            self._state = 'g1-drcs'
            return
        self._state = None
        if b == 0x63:
            self.drcs_g1 = False

    def _st_g1_drcs(self, b):
        self._state = None
        if b == 0x43:
            self.drcs_g1 = True

    # PRO1 / PRO2 / PRO3 ---------------------------------------------------
    def _st_pro1(self, b):
        self._state = None
        if b == 0x7B:                       # ENQROM
            self.send(ROM_IDENTIFICATION)
        elif b == 0x7F:                     # RESET
            send, bell = self.send, self.bell
            self.reset()
            self.send, self.bell = send, bell

    def _st_pro2(self, b):
        self._args.append(b)
        if len(self._args) < 2:
            return
        self._state = None
        cmd, arg = self._args
        if cmd in (0x69, 0x6A):             # START / STOP
            start = cmd == 0x69
            if arg == 0x43:                 # mode rouleau
                self.page_mode = not start
            elif arg == 0x45:               # minuscules
                self.lowercase = start

    def _st_pro3(self, b):
        self._args.append(b)
        if len(self._args) < 3:
            return
        self._state = None
        cmd, receiver, emitter = self._args
        if cmd in (0x60, 0x61) and receiver == 0x58 and emitter == 0x51:
            # Aiguillage clavier -> écran : écho local.
            self.local_echo = cmd == 0x61

    # CSI ------------------------------------------------------------------
    def _st_csi(self, b):
        if 0x30 <= b <= 0x3F:
            self._args.append(b)
            return
        self._state = None
        text = self._args.decode('ascii', 'replace')
        params = [int(p) if p.isdigit() else None for p in text.split(';')] if text else []
        first = params[0] if params and params[0] is not None else None
        n = first if first else 1
        if b == 0x41:
            self.y = max(1, self.y - n) if self.y else 0
        elif b == 0x42:
            if self.y:
                self.y = min(ROWS - 1, self.y + n)
        elif b == 0x43:
            self.x = min(COLS - 1, self.x + n)
        elif b == 0x44:
            self.x = max(0, self.x - n)
        elif b in (0x48, 0x66):
            row = params[0] if params and params[0] else 1
            col = params[1] if len(params) > 1 and params[1] else 1
            self.y = max(1, min(ROWS - 1, row))
            self.x = max(0, min(COLS - 1, col - 1))
        elif b == 0x4A:
            mode = first or 0
            if mode == 0:
                self._erase_to_eol(blank=True)
                for row in range(self.y + 1, ROWS):
                    self.cells[row] = [blank_cell() for _ in range(COLS)]
            elif mode == 1:
                for row in range(1, self.y):
                    self.cells[row] = [blank_cell() for _ in range(COLS)]
                for col in range(0, self.x + 1):
                    self.cells[self.y][col] = blank_cell()
            elif mode == 2:
                for row in range(1, ROWS):
                    self.cells[row] = [blank_cell() for _ in range(COLS)]
        elif b == 0x4B:
            mode = first or 0
            row = self.cells[self.y]
            if mode == 0:
                self._erase_to_eol(blank=True)
            elif mode == 1:
                for col in range(0, self.x + 1):
                    row[col] = blank_cell()
            elif mode == 2:
                self.cells[self.y] = [blank_cell() for _ in range(COLS)]
        elif b == 0x50:                     # suppression de n caractères
            row = self.cells[self.y]
            n = min(n, COLS - self.x)
            del row[self.x:self.x + n]
            row.extend(blank_cell() for _ in range(n))
        elif b == 0x40:                     # insertion de n caractères
            row = self.cells[self.y]
            n = min(n, COLS - self.x)
            for _ in range(n):
                row.insert(self.x, blank_cell())
            del row[COLS:]
        elif b == 0x4D:                     # suppression de n rangées
            if self.y:
                n = min(n, ROWS - self.y)
                del self.cells[self.y:self.y + n]
                for _ in range(n):
                    self.cells.append([blank_cell() for _ in range(COLS)])
        elif b == 0x4C:                     # insertion de n rangées
            if self.y:
                n = min(n, ROWS - self.y)
                for _ in range(n):
                    self.cells.insert(self.y, [blank_cell() for _ in range(COLS)])
                del self.cells[ROWS:]
        elif b in (0x68, 0x6C) and first == 4:
            self.insert_mode = b == 0x68

    # US : positionnement et DRCS -----------------------------------------
    def _st_us(self, b):
        self._args.append(b)
        if len(self._args) < 2:
            return
        row, col = self._args
        if row == 0x23:
            # Définition DRCS : « US # 20 20 20 42|43 49 » ou « US # c 30 ... »
            if col == 0x20:
                self._state, self._args = 'drcs-header', bytearray()
            else:
                self._drcs_char = col
                self._state = 'drcs-start'
            return
        self._state = None
        if 0x30 <= row <= 0x32 and 0x30 <= col <= 0x39:
            y, x = (row - 0x30) * 10 + (col - 0x30), 1
        else:
            y, x = row - 0x40, col - 0x40
        self._locate(y, x)

    def _locate(self, y, x):
        if not (0 <= y < ROWS and 1 <= x <= COLS):
            return
        if y == 0 and self.y != 0:
            self._save_state()
            self.cursor_visible = False
        self.x, self.y = x - 1, y
        self._reset_attrs()

    def _st_drcs_header(self, b):
        self._args.append(b)
        if len(self._args) < 4:
            return
        self._state = None
        a = self._args
        if a[0] == 0x20 and a[1] == 0x20 and a[3] == 0x49:
            if a[2] == 0x42:
                self._drcs_set = 'G0'
            elif a[2] == 0x43:
                self._drcs_set = 'G1'

    def _st_drcs_start(self, b):
        if b == 0x30:
            self._drcs_data = []
            self._state = 'drcs-data'
        else:
            self._state = None

    def _st_drcs_data(self, b):
        if 0x40 <= b <= 0x7F:
            self._drcs_data.append(b - 0x40)
            if len(self._drcs_data) == 14:
                pass                         # attend 0x30 ou US
            return
        if b == 0x30:
            self._drcs_commit()
            return
        self._drcs_commit()
        self._state = None
        if b < 0x20:
            self._ground(b)

    def _drcs_commit(self):
        vals = (self._drcs_data + [0] * 14)[:14]
        bits = 0
        for v in vals:
            bits = (bits << 6) | v
        bits >>= 4                            # 84 bits transmis, 80 utiles
        rows = tuple((bits >> (8 * (9 - i))) & 0xFF for i in range(10))
        target = getattr(self, '_drcs_set', 'G0')
        if 0x20 <= self._drcs_char <= 0x7F:
            self.drcs_glyphs[target][self._drcs_char] = rows
        self._drcs_char += 1
        self._drcs_data = []

    # ----------------------------------------------------------- affichage
    def _set_mosaic(self, on):
        a = self.attr
        a.mosaic = on
        a.separated = a.invert = False
        a.w = a.h = 1
        if on:
            a.underline = False
            if 'bg' in self.waiting:
                a.bg = self.waiting.pop('bg')

    def _set_size(self, b):
        a = self.attr
        if a.mosaic or self.y == 0:
            return
        w, h = {0x4C: (1, 1), 0x4D: (1, 2), 0x4E: (2, 1), 0x4F: (2, 2)}[b]
        if self.y == 1 and h == 2:
            return
        a.w, a.h = w, h

    def _place(self, cell, w, h):
        """Pose une cellule (éventuellement agrandie) à la position courante."""
        if self.insert_mode and self.y:
            row = self.cells[self.y]
            for _ in range(w):
                row.insert(self.x, blank_cell())
            del row[COLS:]
        for j in range(h):
            yy = self.y - j
            if yy < 0 or (self.y > 0 and yy == 0):
                continue
            for i in range(w):
                xx = self.x + i
                if xx >= COLS:
                    continue
                c = cell.copy() if (w > 1 or h > 1) else cell
                c.px, c.py = i, h - 1 - j
                self.cells[yy][xx] = c

    def _print(self, code):
        a = self.attr
        if a.mosaic:
            self._print_g1(code)
            self.last_char = ('code', code)
            self._advance(1, 1)
            return
        if code == 0x20 and self.waiting:
            self._print_delimiter()
        else:
            self._print_g0(code)
        self.last_char = ('code', code)
        self._advance(a.w, a.h)

    def _print_char(self, ch):
        """Caractère déjà résolu (G2 accentué, symbole)."""
        a = self.attr
        if a.mosaic:
            # Les caractères G2 ne s'affichent pas en mode semi-graphique.
            self._advance(1, 1)
            return
        cell = self._new_char(ch)
        self._place(cell, a.w, a.h)
        self.last_char = ('g2', ch)
        self._advance(a.w, a.h)

    def _new_char(self, ch, code=0x20, drcs=False):
        a = self.attr
        cell = Cell(CHAR, ch, code, a.fg, 0)
        cell.blink, cell.invert = a.blink, a.invert
        cell.w, cell.h = a.w, a.h
        cell.drcs = drcs
        return cell

    def _print_g0(self, code):
        drcs = self.drcs_g0 and self.y != 0 and code in self.drcs_glyphs['G0']
        ch = G0_SPECIAL.get(code) or chr(code)
        cell = self._new_char(ch, code, drcs)
        self._place(cell, self.attr.w, self.attr.h)

    def _print_g1(self, code):
        a = self.attr
        drcs = self.drcs_g1 and self.y != 0 and code in self.drcs_glyphs['G1']
        cell = Cell(MOSAIC, ' ', code, a.fg, a.bg)
        cell.blink = a.blink
        cell.separated = a.separated
        cell.drcs = drcs
        # Hors DRCS, les colonnes 4-5 (0x40-0x5F) donnent les mêmes motifs
        # que les colonnes 6-7 : voir mosaic_bits().
        self._place(cell, 1, 1)

    def _print_delimiter(self):
        a, w = self.attr, self.waiting
        cell = Cell(DELIM, ' ', 0x20, a.fg, w.get('bg', a.bg))
        a.bg = cell.bg
        cell.underline = w.get('underline', a.underline)
        a.underline = cell.underline
        cell.mask = w.get('mask', a.mask)
        a.mask = cell.mask
        cell.invert = a.invert
        cell.w, cell.h = a.w, a.h
        self.waiting = {}
        self._place(cell, a.w, a.h)

    # Curseur ---------------------------------------------------------------
    def _advance(self, w, h):
        self.x += w
        if self.x >= COLS:
            if self.y == 0:
                self.x = COLS - 1
            else:
                self.x = 0
                for _ in range(h):
                    self._move_down()

    def _move_left(self):
        self.x -= 1
        if self.x < 0:
            self.x = COLS - 1
            self._move_up()

    def _move_right(self):
        self.x += 1
        if self.x >= COLS:
            self.x = 0
            self._move_down()

    def _move_up(self):
        if self.y == 0:
            return
        self.y -= 1
        if self.y == 0:
            if self.page_mode:
                self.y = ROWS - 1
            else:
                self.y = 1
                self._scroll(down=True)

    def _move_down(self):
        if self.y == 0:
            self._restore_state()
            return
        self.y += 1
        if self.y >= ROWS:
            if self.page_mode:
                self.y = 1
            else:
                self.y = ROWS - 1
                self._scroll(down=False)

    def _scroll(self, down):
        if down:
            self.cells.insert(1, [blank_cell() for _ in range(COLS)])
            del self.cells[ROWS:]
        else:
            del self.cells[1]
            self.cells.append([blank_cell() for _ in range(COLS)])

    # Effacements -------------------------------------------------------
    def _clear_page(self):
        status = self.cells[0]
        self.cells = [status] + [[blank_cell() for _ in range(COLS)] for _ in range(ROWS - 1)]
        if self.y == 0:
            self.saved = None
        self.x, self.y = 0, 1
        self._reset_attrs()

    def _erase_to_eol(self, blank=False):
        """CAN : espaces avec les attributs courants jusqu'à la fin de rangée."""
        if blank:
            for col in range(self.x, COLS):
                self.cells[self.y][col] = blank_cell()
            return
        x, y, w, h, insert = self.x, self.y, self.attr.w, self.attr.h, self.insert_mode
        self.attr.w = self.attr.h = 1
        self.insert_mode = False
        for col in range(x, COLS):
            self.x = col
            if self.attr.mosaic:
                self._print_g1(0x20)
            elif self.waiting:
                self._print_delimiter()
            else:
                self._print_g0(0x20)
        self.x, self.y = x, y
        self.attr.w, self.attr.h = w, h
        self.insert_mode = insert

    # ------------------------------------------------------------ lecture
    def row_view(self, row):
        """Attributs effectifs d'une rangée : liste de (cellule, avant-plan,
        fond, masqué, souligné), après propagation des attributs de zone."""
        out = []
        bg, mask, underline = 0, False, False
        for cell in self.cells[row]:
            if cell.kind != CHAR:
                bg = cell.bg
                underline = False
            if cell.kind != MOSAIC and cell.invert:
                front, back = bg, cell.fg
            else:
                front, back = cell.fg, bg
            out.append((cell, front, back, mask, underline))
            if cell.kind == DELIM:
                mask = self.global_mask and cell.mask
                underline = cell.underline
        return out

    def text(self, row):
        """Texte brut d'une rangée (tests, copier)."""
        return ''.join(c.char if c.kind != MOSAIC else ' ' for c in self.cells[row])

    def function_spots(self):
        """Noms de touches de fonction affichés sur la page, à rendre cliquables.

        Un mot compte s'il est écrit en capitales ou en vidéo inverse, comme les
        services Minitel présentent leurs touches (« Tapez SUITE », « ENVOI »).
        Renvoie des tuples (rangée, première colonne, dernière colonne, touche).
        """
        spots = []
        for row in range(1, ROWS):
            chars, cols, inv = [], [], []
            for col, c in enumerate(self.cells[row]):
                if c.kind == MOSAIC or c.px:
                    if c.px and cols:
                        cols[-1] = (cols[-1][0], col)
                        continue
                    ch = ' '
                else:
                    ch = c.char or ' '
                chars.append(ch)
                cols.append((col, col))
                inv.append(c.invert)
            text = ''.join(chars)
            plain = _strip_accents(text).upper()
            for m in _SPOT_RE.finditer(plain):
                a, b = m.start(), m.end() - 1
                word = text[a:b + 1]
                if word != word.upper() and not all(inv[a:b + 1]):
                    continue
                spots.append((row, cols[a][0], cols[b][1], _SPOT_NAMES[m.group(1)]))
        return spots

    def has_blink(self):
        return any(c.blink for r in self.cells for c in r)
