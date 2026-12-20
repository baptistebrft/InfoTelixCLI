"""Point d'entrée de l'application."""
import argparse
import os
import sys

from . import __version__


def main():
    parser = argparse.ArgumentParser(prog='infotelix', description='Émulateur de terminal Minitel')
    parser.add_argument('--server', help='adresse WebSocket du service (ws:// ou wss://)')
    parser.add_argument('--connect', action='store_true', help='appeler le service au démarrage')
    parser.add_argument('--mono', action='store_true', help='écran monochrome (Minitel 1B)')
    parser.add_argument('vdt', nargs='?', help='page Vidéotex (.vdt) à afficher')
    parser.add_argument('--version', action='version', version=f'Info Télix {__version__}')
    args = parser.parse_args()

    server = args.server or os.environ.get('INFOTELIX_SERVER') or None
    _check_linux_display()
    _quiet_linux_environment()

    from PySide6.QtWidgets import QApplication
    from . import skin
    from .window import MainWindow, app_icon

    app = QApplication(sys.argv[:1])
    app.setApplicationName('Info Télix')
    app.setOrganizationName('InfoTelix')
    app.setApplicationVersion(__version__)
    app.setStyle('Fusion')
    skin.apply_palette(app)
    app.setWindowIcon(app_icon())
    window = MainWindow(server=server, autoconnect=True if args.connect else None,
                        color=False if args.mono else None, vdt=args.vdt)
    window.show()
    sys.exit(app.exec())


def _quiet_linux_environment():
    """Évite les messages GTK/GIO parasites au lancement sous Linux.

    L'exécutable embarque ses propres bibliothèques : charger le thème GTK du
    système y mélange des versions de GLib incompatibles (modules gvfs, xapp).
    L'application a son propre style, le thème GTK ne lui apporte rien.
    """
    if not sys.platform.startswith('linux'):
        return
    rules = os.environ.get('QT_LOGGING_RULES', '')
    os.environ['QT_LOGGING_RULES'] = ';'.join(
        r for r in (rules, 'qt.accessibility.atspi=false') if r)
    if getattr(sys, 'frozen', False):
        os.environ.setdefault('QT_QPA_PLATFORMTHEME', 'generic')


def _check_linux_display():
    """Qt 6 exige libxcb-cursor sous X11 ; bascule sur Wayland ou explique."""
    if not sys.platform.startswith('linux') or os.environ.get('QT_QPA_PLATFORM'):
        return
    if getattr(sys, 'frozen', False):
        return                      # bibliothèque fournie avec l'exécutable
    import ctypes.util
    if ctypes.util.find_library('xcb-cursor'):
        return
    if os.environ.get('WAYLAND_DISPLAY'):
        os.environ['QT_QPA_PLATFORM'] = 'wayland'
        return
    sys.stderr.write(
        "Info Télix : la bibliothèque système libxcb-cursor est absente.\n"
        "Installez-la puis relancez :\n"
        "  Debian / Ubuntu : sudo apt install libxcb-cursor0\n"
        "  Fedora          : sudo dnf install xcb-util-cursor\n"
        "  Arch            : sudo pacman -S xcb-util-cursor\n")
    sys.exit(1)


if __name__ == '__main__':
    main()
