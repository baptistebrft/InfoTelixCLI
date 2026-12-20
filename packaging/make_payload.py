"""Prépare l'archive embarquée dans le programme d'installation.

    python packaging/make_payload.py SOURCE EXECUTABLE SORTIE

SOURCE est l'application compilée par PyInstaller : un dossier (Windows,
Linux), dont le contenu est archivé, ou un paquet « .app » (macOS), archivé
avec son nom. EXECUTABLE est le chemin, relatif au dossier d'installation, du
programme à lancer. SORTIE reçoit payload.tar.xz et manifest.json.
"""

import json
import re
import sys
import tarfile
from pathlib import Path

DEPOT = Path(__file__).resolve().parent.parent


def version():
    texte = (DEPOT / 'src' / 'infotelix' / '__init__.py').read_text(encoding='utf-8')
    return re.search(r"__version__ = '([^']+)'", texte).group(1)


def main():
    source, executable, sortie = Path(sys.argv[1]), sys.argv[2], Path(sys.argv[3])
    sortie.mkdir(parents=True, exist_ok=True)
    archive = sortie / 'payload.tar.xz'
    paquet = source.suffix == '.app'
    octets = fichiers = 0
    with tarfile.open(archive, 'w:xz', preset=6) as tar:
        racine = source.parent if paquet else source
        for chemin in sorted([source] + list(source.rglob('*')) if paquet else source.rglob('*')):
            nom = chemin.relative_to(racine).as_posix()
            tar.add(chemin, arcname=nom, recursive=False)
            if chemin.is_file() and not chemin.is_symlink():
                octets += chemin.stat().st_size
                fichiers += 1
    manifeste = {
        'version': version(),
        'archive': archive.name,
        'executable': executable,
        'octets': octets,
        'fichiers': fichiers,
    }
    (sortie / 'manifest.json').write_text(json.dumps(manifeste, indent=2), encoding='utf-8')
    print(f'{archive} : {fichiers} fichiers, {octets / 1048576:.1f} Mo -> {archive.stat().st_size / 1048576:.1f} Mo')


if __name__ == '__main__':
    main()
