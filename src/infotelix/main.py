"""Info Télix CLI entry point."""
import argparse, sys, time
from .config import server_url
from .connection import MiniPaviConnection
from .emulator import VideotexParser
from .keyboard import Keyboard
from .renderer import render, size_ok, show_too_small

QUIT_KEYS = {b"\x03", b"\x1d"}  # Ctrl-C / Ctrl-]

def run(url, center=True):
    print("\x1b[2J\x1b[HINFO TÉLIX CLI")
    print("Connexion au serveur MiniPAVI…")
    print("Échap Ctrl+] ou Ctrl+C pour quitter.")
    conn = MiniPaviConnection(url)
    try:
        conn.connect()
    except Exception as exc:
        print(f"\nConnexion impossible : {exc}")
        print("Vérifiez l'adresse, le réseau et le certificat TLS.")
        return 2

    parser = VideotexParser()
    last_draw = 0.0
    try:
        with Keyboard() as keyboard:
            while True:
                if not size_ok():
                    show_too_small()
                    time.sleep(0.4)
                    continue
                try:
                    data = conn.receive()
                    if data:
                        parser.feed(data)
                        render(parser.screen, center=center)
                        last_draw = time.monotonic()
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
    finally:
        conn.close()
        sys.stdout.write("\x1b[0m\x1b[?25h\x1b[2J\x1b[H")
        sys.stdout.flush()
    return 0

def main():
    ap = argparse.ArgumentParser(prog="infotelix", description="Client Minitel dans le terminal")
    ap.add_argument("--server", default=server_url(), help="URL WebSocket MiniPAVI")
    ap.add_argument("--no-center", action="store_true", help="Afficher la page en haut à gauche")
    args = ap.parse_args()
    sys.stdout.write("\x1b[?25l")
    try:
        raise SystemExit(run(args.server, center=not args.no_center))
    finally:
        sys.stdout.write("\x1b[0m\x1b[?25h")
        sys.stdout.flush()

if __name__ == "__main__":
    main()
