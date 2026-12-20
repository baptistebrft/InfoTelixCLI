# -*- mode: python ; coding: utf-8 -*-
"""Programme d'installation d'Info Télix (PyInstaller).

    INFOTELIX_PAYLOAD=build/payload pyinstaller packaging/setup.spec

Variables d'environnement :
  INFOTELIX_PAYLOAD    dossier produit par make_payload.py (obligatoire)
  INFOTELIX_SETUP_NOM  nom du fichier produit (défaut : InfoTelix-Setup)
  INFOTELIX_BINAIRES   bibliothèques à ajouter, séparées par « : » (Linux)

Windows et Linux : un seul fichier exécutable. macOS : « Installer Info Telix.app ».
L'assistant n'utilise que QtCore, QtGui et QtWidgets : on retire le reste pour
alléger le téléchargement (thème GTK, traductions, réseau, SSL).
"""
import os
import sys

depot = os.path.abspath(os.path.join(SPECPATH, '..'))
payload = os.path.abspath(os.environ['INFOTELIX_PAYLOAD'])
nom = os.environ.get('INFOTELIX_SETUP_NOM', 'InfoTelix-Setup')
binaires = [(b, '.') for b in os.environ.get('INFOTELIX_BINAIRES', '').split(':') if b]

a = Analysis(
    [os.path.join(depot, 'packaging', 'setup_launcher.py')],
    pathex=[os.path.join(depot, 'src')],
    binaries=binaires,
    datas=[
        (payload, 'infotelix_setup/payload'),
        (os.path.join(depot, 'packaging', 'icon.png'), 'infotelix_setup/data'),
        (os.path.join(depot, 'LICENSE'), 'infotelix_setup/data'),
    ],
    excludes=['PySide6.QtNetwork', 'PySide6.QtOpenGL', 'PySide6.QtQml', 'PySide6.QtQuick',
              'PySide6.QtSvg', 'PySide6.QtDBus', 'ssl', '_ssl', 'unittest', 'pydoc', 'tkinter',
              'websocket', 'certifi', 'infotelix.app', 'infotelix.window', 'infotelix.connection'],
    noarchive=False,
)

# Fichiers inutiles à l'assistant.
INUTILES = (
    'qt/translations/', 'platformthemes/', 'libqt6network', 'libqt6opengl',
    'libgtk-3', 'libgdk-3', 'libgdk_pixbuf', 'libatk-1', 'libatk-bridge', 'libatspi', 'libcairo',
    'libpango', 'libepoxy', 'libcrypto', 'libssl', 'libgcrypt', 'librsvg', 'libtiff', 'libwebp',
    'libjbig', 'libdeflate', 'liblerc', 'libsharpyuv', 'libthai', 'libdatrie', 'libfribidi',
    'libcloudproviders', 'libtracker', 'libcolord', 'liblcms2', 'libjson-glib', 'libsoup',
    'libqsvg', 'libqtiff', 'libqwebp', 'libqicns', 'libqtga', 'libqwbmp', 'libqpdf',
    'opengl32sw', 'qt6network', 'qt6pdf', 'qt6svg', 'qt6opengl',
)


def garder(entree):
    chemin = entree[0].replace('\\', '/').lower()
    return not any(motif in chemin for motif in INUTILES)


a.binaries = [b for b in a.binaries if garder(b)]
a.datas = [d for d in a.datas if garder(d)]
pyz = PYZ(a.pure)
icone = os.path.join(depot, 'packaging', 'icon.png')

if sys.platform == 'darwin':
    exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name=nom, console=False,
              upx=False, icon=icone)
    coll = COLLECT(exe, a.binaries, a.datas, name=nom, upx=False)
    app = BUNDLE(coll, name='Installer Info Telix.app', icon=icone,
                 bundle_identifier='fr.infotelix.installer',
                 info_plist={'CFBundleDisplayName': 'Installer Info Télix',
                             'NSHighResolutionCapable': True})
else:
    exe = EXE(pyz, a.scripts, a.binaries, a.datas, [], name=nom, console=False,
              upx=False, icon=icone, runtime_tmpdir=None)
