"""Cross-platform keyboard reader translating keys to Minitel codes.

Minitel function keys are sent as SEP (0x13) followed by a letter.
"""
import os, sys

SEP = b"\x13"

# (touche du PC, nom long, nom court, octets envoyés)
FUNCTION_KEYS = [
    ("F1", "Envoi",      "Envoi",   SEP + b"A"),
    ("F2", "Retour",     "Retour",  SEP + b"B"),
    ("F3", "Répétition", "Répét.",  SEP + b"C"),
    ("F4", "Guide",      "Guide",   SEP + b"D"),
    ("F5", "Annulation", "Annul.",  SEP + b"E"),
    ("F6", "Sommaire",   "Somm.",   SEP + b"F"),
    ("F7", "Correction", "Correc.", SEP + b"G"),
    ("F8", "Suite",      "Suite",   SEP + b"H"),
    ("F9", "Cnx/Fin",    "Cnx/Fin", SEP + b"I"),
]
_BY_NAME = {k[0]: k for k in FUNCTION_KEYS}
_BY_LONG = {k[1]: k for k in FUNCTION_KEYS}


def _fkey(name):
    return _BY_NAME[name][3], _BY_NAME[name][1]


def _long(name):
    return _BY_LONG[name][3], name


# Séquences d'échappement Unix -> (octets Minitel, nom de touche ou None)
CURSOR = {"A": b"\x0b", "B": b"\x0a", "C": b"\x09", "D": b"\x08"}
ESC_KEYS = {
    "OP": _fkey("F1"), "OQ": _fkey("F2"), "OR": _fkey("F3"), "OS": _fkey("F4"),
    "[11~": _fkey("F1"), "[12~": _fkey("F2"), "[13~": _fkey("F3"), "[14~": _fkey("F4"),
    "[15~": _fkey("F5"), "[17~": _fkey("F6"), "[18~": _fkey("F7"),
    "[19~": _fkey("F8"), "[20~": _fkey("F9"),
    "[3~": _long("Correction"),   # Suppr
    "[5~": _long("Retour"),       # Page haut
    "[6~": _long("Suite"),        # Page bas
    "[H": _long("Sommaire"), "[1~": _long("Sommaire"), "OH": _long("Sommaire"),
    "[F": _long("Guide"), "[4~": _long("Guide"), "OF": _long("Guide"),
}
for _k, _v in CURSOR.items():
    ESC_KEYS["[" + _k] = (_v, None)
    ESC_KEYS["O" + _k] = (_v, None)

# Windows : code étendu renvoyé après \x00 ou \xe0
WIN_KEYS = {
    ";": _fkey("F1"), "<": _fkey("F2"), "=": _fkey("F3"), ">": _fkey("F4"),
    "?": _fkey("F5"), "@": _fkey("F6"), "A": _fkey("F7"), "B": _fkey("F8"),
    "C": _fkey("F9"),
    "H": (CURSOR["A"], None), "P": (CURSOR["B"], None),
    "M": (CURSOR["C"], None), "K": (CURSOR["D"], None),
    "S": _long("Correction"), "I": _long("Retour"), "Q": _long("Suite"),
    "G": _long("Sommaire"), "O": _long("Guide"),
}


def translate_escape(seq):
    """Translate the bytes following ESC to (minitel_bytes, key_name)."""
    return ESC_KEYS.get(seq.decode("latin-1"), (b"", None))


class Keyboard:
    last = None   # nom de la dernière touche de fonction (pour l'affichage)

    def __enter__(self):
        self.windows = os.name == "nt"
        if self.windows:
            import msvcrt
            self.msvcrt = msvcrt
        else:
            import termios, tty
            self.termios = termios
            self.fd = sys.stdin.fileno()
            self.old = termios.tcgetattr(self.fd)
            tty.setraw(self.fd)
        return self

    def read(self):
        self.last = None
        if self.windows:
            return self._read_windows()
        return self._read_unix()

    def _result(self, pair):
        data, name = pair
        self.last = name
        return data

    def _read_windows(self):
        if not self.msvcrt.kbhit():
            return None
        ch = self.msvcrt.getwch()
        if ch in ("\x00", "\xe0"):
            return self._result(WIN_KEYS.get(self.msvcrt.getwch(), (b"", None)))
        if ch in ("\r", "\n"):
            return self._result(_fkey("F1"))
        if ch == "\x08":
            return self._result(_long("Correction"))
        return ch.encode("cp850", errors="replace")

    def _read_unix(self):
        import select
        ready, _, _ = select.select([sys.stdin], [], [], 0)
        if not ready:
            return None
        ch = os.read(self.fd, 1)
        if ch in (b"\r", b"\n"):
            return self._result(_fkey("F1"))
        if ch == b"\x7f":
            return self._result(_long("Correction"))
        if ch == b"\x1b":
            seq = b""
            for _ in range(8):
                r, _, _ = select.select([sys.stdin], [], [], 0.02)
                if not r:
                    break
                seq += os.read(self.fd, 1)
                if len(seq) == 1 and seq not in (b"[", b"O"):
                    break
                if seq[:1] == b"O" and len(seq) == 2:
                    break
                if seq[:1] == b"[" and len(seq) > 1 and 0x40 <= seq[-1] <= 0x7E:
                    break
            return self._result(translate_escape(seq))
        return ch

    def __exit__(self, *_):
        if not self.windows:
            self.termios.tcsetattr(self.fd, self.termios.TCSADRAIN, self.old)
