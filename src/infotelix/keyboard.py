"""Correspondance clavier PC -> clavier Minitel."""
from PySide6.QtCore import Qt

from .videotex import encode_text

# Touches du clavier PC associées aux touches de fonction Minitel.
FUNCTION_SHORTCUTS = {
    'Envoi': ('F1', 'Entrée'),
    'Retour': ('F2', 'Page préc.'),
    'Répétition': ('F3', ''),
    'Guide': ('F4', 'Fin'),
    'Annulation': ('F5', 'Échap'),
    'Sommaire': ('F6', 'Début'),
    'Correction': ('F7', 'Retour arr.'),
    'Suite': ('F8', 'Page suiv.'),
    'Connexion/Fin': ('F9', ''),
}

_FKEYS = {
    Qt.Key_F1: 'Envoi', Qt.Key_F2: 'Retour', Qt.Key_F3: 'Répétition',
    Qt.Key_F4: 'Guide', Qt.Key_F5: 'Annulation', Qt.Key_F6: 'Sommaire',
    Qt.Key_F7: 'Correction', Qt.Key_F8: 'Suite', Qt.Key_F9: 'Connexion/Fin',
    Qt.Key_Return: 'Envoi', Qt.Key_Enter: 'Envoi',
    Qt.Key_PageUp: 'Retour', Qt.Key_PageDown: 'Suite',
    Qt.Key_Home: 'Sommaire', Qt.Key_End: 'Guide',
    Qt.Key_Backspace: 'Correction', Qt.Key_Delete: 'Correction',
    Qt.Key_Escape: 'Annulation',
}

# Touches de direction : séquences CSI émises par le Minitel 1B.
ARROWS = {
    Qt.Key_Up: b'\x1b[A', Qt.Key_Down: b'\x1b[B',
    Qt.Key_Right: b'\x1b[C', Qt.Key_Left: b'\x1b[D',
}


def translate(event):
    """Retourne ('function', nom), ('bytes', octets) ou None."""
    key = event.key()
    mods = event.modifiers()
    if mods & (Qt.ControlModifier | Qt.MetaModifier) and key not in _FKEYS:
        return None
    if key in _FKEYS:
        return ('function', _FKEYS[key])
    if key in ARROWS:
        return ('bytes', ARROWS[key])
    text = event.text()
    if text:
        data = encode_text(text)
        if data:
            return ('bytes', data)
    return None
