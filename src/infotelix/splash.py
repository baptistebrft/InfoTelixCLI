"""Écran d'accueil animé, connexion animée et message de sortie."""
import os
import shutil
import sys
import threading
import time

LOGO = [
    r" ___ _   _ _____ ___    _____ _____ _     _____  __",
    r"|_ _| \ | |  ___/ _ \  |_   _| ____| |   |_ _\ \/ /",
    r" | ||  \| | |_ | | | |   | | |  _| | |    | | \  / ",
    r" | || |\  |  _|| |_| |   | | | |___| |___ | | /  \ ",
    "|___|_| \\_|_|   \\___/    |_| |_____|_____|___/_/\\_\\",
]
ACCENT = "                                ´"        # accent aigu sur le E

SPINNER = "⠋⠙⠹⠸⠼⠴⠦⠧⠇⠏"
RESET = "\x1b[0m"


def enable_ansi():
    if os.name == "nt":
        os.system("")          # active le mode VT de la console Windows


def _fg(r, g, b):
    return f"\x1b[38;2;{r};{g};{b}m"


def _mix(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def _out(text):
    sys.stdout.write(text)
    sys.stdout.flush()


def _margin(width):
    return " " * max(0, (shutil.get_terminal_size((80, 24)).columns - width) // 2)


def interactive():
    return sys.stdout.isatty()


def _pause(seconds, fast):
    if not fast:
        time.sleep(seconds)


def _bar(done, total=24):
    filled = int(total * done)
    return "█" * filled + "░" * (total - filled)


def intro(version, fast=False):
    """Animated logo and boot sequence."""
    enable_ansi()
    pad = _margin(len(LOGO[0]))
    _out("\x1b[?25l\x1b[2J\x1b[H\n")
    yellow, cyan = (255, 215, 0), (0, 210, 255)
    _out(pad + _fg(150, 150, 150) + ACCENT + RESET + "\n")
    for i, line in enumerate(LOGO):
        color = _mix(yellow, cyan, i / (len(LOGO) - 1))
        # apparition caractère par caractère, comme un affichage Minitel
        for n in range(0, len(line) + 1, 6):
            _out("\r" + pad + _fg(*color) + line[:n] + RESET)
            _pause(0.004, fast)
        _out("\r" + pad + _fg(*color) + line + RESET + "\n")
    sub = f"Client Minitel / Vidéotex dans le terminal  ·  v{version}"
    _out("\n" + _margin(len(sub)) + _fg(190, 190, 190) + sub + RESET + "\n\n")

    steps = ["Décodeur Vidéotex 40×25", "Jeux de caractères G0 · G1 · G2",
             "Clavier Minitel (F1 … F9)"]
    pad2 = _margin(58)
    for label in steps:
        for k in range(0, 25):
            _out(f"\r{pad2}{_fg(0, 210, 255)}[{_bar(k / 24)}]{RESET} {label:<34}")
            _pause(0.012, fast)
        _out(f"\r{pad2}{_fg(0, 255, 120)}[{_bar(1)}] ✔{RESET} {label:<34}\n")
    _out("\n")


def run_with_spinner(label, func):
    """Run func() in a thread while a spinner turns; return (value, error)."""
    result = {}

    def work():
        try:
            result["value"] = func()
        except Exception as exc:       # noqa: BLE001 - reported to the caller
            result["error"] = exc

    thread = threading.Thread(target=work, daemon=True)
    thread.start()
    pad = _margin(58)
    i = 0
    while thread.is_alive():
        _out(f"\r{pad}{_fg(255, 215, 0)}{SPINNER[i % len(SPINNER)]}{RESET} {label}")
        time.sleep(0.08)
        i += 1
    thread.join()
    error = result.get("error")
    if error:
        _out(f"\r{pad}{_fg(255, 70, 70)}✘{RESET} {label}\x1b[K\n")
    else:
        _out(f"\r{pad}{_fg(0, 255, 120)}✔{RESET} {label}\x1b[K\n")
    return result.get("value"), error


def outro():
    enable_ansi()
    msg = ["┌──────────────────────────────┐",
           "│   À bientôt sur le 3615 !    │",
           "└──────────────────────────────┘"]
    _out(RESET + "\x1b[2J\x1b[H\x1b[?25h\n")
    for i, line in enumerate(msg):
        _out(_margin(len(line)) + _fg(*_mix((255, 215, 0), (0, 210, 255), i / 2)) + line + RESET + "\n")
    _out("\n")
