"""Info Télix CLI entry point."""
import argparse, sys, time
from . import __version__
from .config import server_url
from .connection import MiniPaviConnection
from .emulator import VideotexParser
from .keyboard import Keyboard
from .renderer import render, size_ok, show_too_small, set_mode, terminal_size
from . import splash

QUIT_KEYS = {b"\x03", b"\x1d"}  # Ctrl-C / Ctrl-]
HIGHLIGHT_SECONDS = 0.18


def run(url, center=True, dump=None, animate=True):
    animate = animate and splash.interactive()
    conn = MiniPaviConnection(url)
    if animate:
        splash.intro(__version__)
        _, error = splash.run_with_spinner("Appel du serveur MiniPAVI…", conn.connect)
    else:
        print("\x1b[2J\x1b[HINFO TÉLIX CLI")
        print("Connexion au serveur MiniPAVI…")
        print("Échap Ctrl+] ou Ctrl+C pour quitter.")
        error = None
        try:
            conn.connect()
        except Exception as exc:
            error = exc
    if error:
        print(f"\n\x1b[91mConnexion impossible : {error}\x1b[0m")
        print("Vérifiez l'adresse, le réseau et le certificat TLS.")
        sys.stdout.write("\x1b[?25h")
        return 2
    if animate:
        print("\n  Ctrl+] ou Ctrl+C pour quitter · F1…F9 = touches Minitel")
        time.sleep(0.8)
        sys.stdout.write("\x1b[2J")

    parser = VideotexParser()
    dump_file = open(dump, 'ab') if dump else None
    pressed, pressed_until, last_size = None, 0.0, None
    try:
        with Keyboard() as keyboard:
            while True:
                if not size_ok():
                    show_too_small()
                    last_size = None
                    time.sleep(0.4)
                    continue
                size = tuple(terminal_size())
                if size != last_size:
                    sys.stdout.write("\x1b[0m\x1b[2J")
                    last_size = size
                    render(parser.screen, center=center, pressed=pressed)
                try:
                    data = conn.receive()
                    if data:
                        if dump_file:
                            dump_file.write(data); dump_file.flush()
                        parser.feed(data)
                        render(parser.screen, center=center, pressed=pressed)
                except Exception as exc:
                    print(f"\x1b[0m\r\nConnexion interrompue : {exc}")
                    return 1
                key = keyboard.read()
                if key:
                    if key in QUIT_KEYS:
                        break
                    try:
                        conn.send(key)
                    except Exception as exc:
                        print(f"\x1b[0m\r\nEnvoi impossible : {exc}")
                        return 1
                    if keyboard.last:
                        pressed = keyboard.last
                        pressed_until = time.monotonic() + HIGHLIGHT_SECONDS
                        render(parser.screen, center=center, pressed=pressed)
                if pressed and time.monotonic() >= pressed_until:
                    pressed = None
                    render(parser.screen, center=center, pressed=None)
    finally:
        if dump_file:
            dump_file.close()
        conn.close()
        sys.stdout.write("\x1b[0m\x1b[?25h\x1b[2J\x1b[H")
        sys.stdout.flush()
    if animate:
        splash.outro()
    return 0


def main():
    ap = argparse.ArgumentParser(prog="infotelix", description="Client Minitel dans le terminal")
    ap.add_argument("--server", default=server_url(), help="URL WebSocket MiniPAVI")
    ap.add_argument("--no-center", action="store_true", help="Afficher la page en haut à gauche")
    ap.add_argument("--dump", metavar="FICHIER", help="Enregistrer les octets bruts reçus (diagnostic)")
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument("--compact", action="store_true", help="Une cellule = une colonne (page de 40 colonnes)")
    mode.add_argument("--spaced", action="store_true", help="Lettres espacées au lieu de pleine chasse")
    ap.add_argument("--no-splash", action="store_true", help="Sans animation d'accueil")
    ap.add_argument("--version", action="version", version=f"infotelix {__version__}")
    args = ap.parse_args()
    set_mode('compact' if args.compact else 'spaced' if args.spaced else 'wide')
    sys.stdout.write("\x1b[?25l")
    try:
        raise SystemExit(run(args.server, center=not args.no_center, dump=args.dump,
                             animate=not args.no_splash))
    finally:
        sys.stdout.write("\x1b[0m\x1b[?25h")
        sys.stdout.flush()

if __name__ == "__main__":
    main()
