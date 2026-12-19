"""MiniPAVI WebSocket byte-stream transport."""
import websocket


class MiniPaviConnection:
    def __init__(self, url, timeout=12):
        self.url = url
        self.timeout = timeout
        self.ws = None

    def connect(self):
        self.ws = websocket.create_connection(
            self.url, timeout=self.timeout, enable_multithread=True,
            origin="https://www.minipavi.fr", suppress_origin=False,
        )
        self.ws.settimeout(0.15)
        return self

    def receive(self):
        try:
            data = self.ws.recv()
        except websocket.WebSocketTimeoutException:
            return None
        if data is None:
            return None
        if isinstance(data, str):
            # Videotex gateways may expose C1 bytes as Unicode C1 code points
            # in a text frame. Latin-1 round-trips those values exactly. If a
            # gateway sends genuine Unicode text outside Latin-1, retain it as
            # UTF-8 instead of silently replacing it with question marks.
            if all(ord(char) <= 0xFF for char in data):
                return data.encode("latin-1")
            return data.encode("utf-8")
        return bytes(data)

    def send(self, data: bytes):
        if self.ws and data:
            self.ws.send_binary(data)

    def close(self):
        if self.ws:
            try:
                self.ws.close()
            finally:
                self.ws = None
