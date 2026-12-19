"""Runtime configuration for Info Télix."""
import os

# Adresse demandée pour l'installation Info Télix.
DEFAULT_SERVER = "wss://cli.kozo.ovh:8181/"
SCREEN_COLUMNS = 40
SCREEN_ROWS = 24
MIN_TERM_COLUMNS = 40
MIN_TERM_ROWS = 24


def server_url() -> str:
    return os.environ.get("INFOTELIX_SERVER", DEFAULT_SERVER).strip()
