"""Convertit LICENSE en RTF pour l'assistant du paquet MSI.

    python packaging/msi/licence_rtf.py LICENSE build/msi/licence.rtf
"""
import sys
from pathlib import Path


def rtf(texte):
    out = []
    for ch in texte:
        if ch in '\\{}':
            out.append('\\' + ch)
        elif ch == '\n':
            out.append('\\par\n')
        elif ord(ch) > 127:
            out.append(f'\\u{ord(ch)}?')
        else:
            out.append(ch)
    return '{\\rtf1\\ansi\\deff0{\\fonttbl{\\f0 Segoe UI;}}\\f0\\fs18\n' + ''.join(out) + '}\n'


source, cible = Path(sys.argv[1]), Path(sys.argv[2])
cible.parent.mkdir(parents=True, exist_ok=True)
cible.write_text(rtf(source.read_text(encoding='utf-8')), encoding='ascii')
