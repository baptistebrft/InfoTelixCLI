"""Pages Vidéotex produites localement par le terminal (accueil, messages)."""
from .videotex import encode_text

FF, SO, SI, CAN, LF, REP = b'\x0c', b'\x0e', b'\x0f', b'\x18', b'\x0a', b'\x12'


def esc(code):
    return bytes([0x1B, code])


def at(row, col):
    """Positionnement US (rangée 0-24, colonne 1-40)."""
    return bytes([0x1F, 0x40 + row, 0x40 + col])


def fg(color):
    return esc(0x40 + color)


def bg(color):
    return esc(0x50 + color)


def band(row, color):
    """Rangée entière de pavés mosaïques unis."""
    return at(row, 1) + SO + bg(color) + b' ' + REP + bytes([0x40 + 39])


def text(s):
    return encode_text(s)


def centered(row, s, color=7, size=None):
    width = len(s) * (2 if size in (0x4E, 0x4F) else 1)
    col = max(1, (40 - width) // 2 + 1)
    out = at(row, col) + fg(color)
    if size:
        out += esc(size)
    return out + text(s)


def welcome_page(server, version):
    blue, cyan, yellow, white, black = 4, 6, 3, 7, 0
    p = bytearray(b'\x14' + FF)
    for row in (1, 2, 3, 4):
        p += band(row, blue)
    # Titre double taille sur la bande bleue.
    title = 'INFO TÉLIX'
    p += at(3, (40 - 2 * len(title)) // 2 + 1) + SI + fg(white) + esc(0x4F) + text(title)
    p += centered(6, 'Émulateur de terminal Vidéotex', cyan)
    p += at(8, 1) + fg(cyan) + b'\x60' + REP + bytes([0x40 + 39])

    p += at(10, 3) + text('Pour appeler le service, appuyez sur')
    key = ' Connexion/Fin '
    p += at(12, (40 - len(key) - 6) // 2 + 1) + fg(white) + esc(0x5D) + text(key)
    p += esc(0x5C) + text('  (F9)')
    shown = server if len(server) <= 36 else server[:35] + '…'
    p += at(14, 3) + fg(white) + text('Service :')
    p += at(15, 3) + fg(yellow) + text(shown.replace('…', '.'))

    rows = [
        ('Envoi', 'Entrée'), ('Retour', 'Pg Préc'),
        ('Répétition', 'F3'), ('Guide', 'Fin'),
        ('Annulation', 'Échap'), ('Sommaire', 'Début'),
        ('Correction', 'Ret.Arr'), ('Suite', 'Pg Suiv'),
    ]
    for i, (name, keys) in enumerate(rows):
        r = 17 + i // 2
        c = 2 if i % 2 == 0 else 22
        p += at(r, c) + fg(cyan) + text(name.ljust(11)) + fg(white) + text(keys)
    p += band(23, blue) + band(24, blue)
    p += at(24, 2) + SI + bg(blue) + b' ' + fg(white) + text(f'Info Télix {version}')
    return bytes(p)


def status_message(message):
    """Message sur la ligne de service (rangée 0), comme le terminal."""
    return at(0, 1) + text(message[:37]) + CAN + LF
