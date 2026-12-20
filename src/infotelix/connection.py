"""Liaison WebSocket avec une passerelle Vidéotex (MiniPavi et compatibles).

La réception tourne dans un thread dédié ; les octets reçus sont remis au
thread de l'interface par des signaux Qt.
"""
import ssl
import threading

import websocket
from PySide6.QtCore import QObject, Signal

try:
    import certifi
    _CA_FILE = certifi.where()
except ImportError:  # pragma: no cover
    _CA_FILE = None


def _to_bytes(data):
    if isinstance(data, (bytes, bytearray)):
        return bytes(data)
    # Trame texte : les passerelles transportent les octets Vidéotex en
    # Latin-1 (ou en UTF-8 pour les codes C1 selon les implémentations).
    if all(ord(ch) <= 0xFF for ch in data):
        return data.encode('latin-1')
    return data.encode('utf-8', 'replace')


class Connection(QObject):
    received = Signal(bytes)
    connected = Signal()
    disconnected = Signal(str)       # motif ('' si fermeture normale)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._ws = None
        self._thread = None
        self._closing = False
        self._lock = threading.Lock()

    @property
    def is_open(self):
        return self._ws is not None

    def open(self, url):
        if self._thread and self._thread.is_alive():
            return
        self._closing = False
        self._thread = threading.Thread(target=self._run, args=(url,), daemon=True)
        self._thread.start()

    def close(self):
        self._closing = True
        with self._lock:
            ws = self._ws
        if ws is not None:
            try:
                ws.close(timeout=1)
            except Exception:
                pass

    def send(self, data):
        with self._lock:
            ws = self._ws
        if ws is None or not data:
            return False
        try:
            ws.send(bytes(data), opcode=websocket.ABNF.OPCODE_BINARY)
            return True
        except Exception:
            return False

    def _run(self, url):
        reason = ''
        try:
            sslopt = {'cert_reqs': ssl.CERT_REQUIRED}
            if _CA_FILE:
                sslopt['ca_certs'] = _CA_FILE
            ws = websocket.create_connection(url, timeout=15, sslopt=sslopt,
                                             enable_multithread=True)
            ws.settimeout(None)
            with self._lock:
                self._ws = ws
            self.connected.emit()
            while True:
                opcode, data = ws.recv_data(control_frame=False)
                if opcode == websocket.ABNF.OPCODE_CLOSE:
                    break
                if opcode in (websocket.ABNF.OPCODE_TEXT, websocket.ABNF.OPCODE_BINARY):
                    if opcode == websocket.ABNF.OPCODE_TEXT:
                        data = _to_bytes(data.decode('utf-8', 'replace'))
                    if data:
                        self.received.emit(bytes(data))
        except websocket.WebSocketConnectionClosedException:
            pass
        except Exception as exc:
            if not self._closing:
                reason = _describe(exc)
        finally:
            with self._lock:
                ws, self._ws = self._ws, None
            if ws is not None:
                try:
                    ws.close(timeout=1)
                except Exception:
                    pass
            self.disconnected.emit(reason)


def _describe(exc):
    if isinstance(exc, ssl.SSLError):
        return f'erreur TLS ({exc.reason or exc})'
    if isinstance(exc, (ConnectionRefusedError,)):
        return 'connexion refusée'
    if isinstance(exc, TimeoutError) or 'timed out' in str(exc):
        return "délai d'attente dépassé"
    if isinstance(exc, OSError) and getattr(exc, 'strerror', None):
        return exc.strerror
    if isinstance(exc, websocket.WebSocketBadStatusException):
        return f'refus du serveur ({exc.status_code})'
    return str(exc) or exc.__class__.__name__
