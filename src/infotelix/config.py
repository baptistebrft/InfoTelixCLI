"""Runtime configuration."""
import os

DEFAULT_SERVER = "wss://cli.kozo.ovh:8181/"
SCREEN_COLUMNS = 40
SCREEN_ROWS = 24
MIN_TERM_COLUMNS = 80
MIN_TERM_ROWS = 25

def server_url() -> str:
    return os.environ.get("INFOTELIX_SERVER", DEFAULT_SERVER).strip()
