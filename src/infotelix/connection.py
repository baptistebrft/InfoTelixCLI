"""WebSocket transport. The server payload is treated as a byte stream."""
import time
import websocket

class MiniPaviConnection:
    def __init__(self, url, timeout=12):
        self.url = url
        self.timeout = timeout
        self.ws = None

    def connect(self):
        self.ws = websocket.create_connection(
            self.url, timeout=self.timeout, enable_multithread=True,
            origin="https://www.minipavi.fr"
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
            # Some WebSocket implementations expose text frames; retain their
            # UTF-8 bytes rather than printing protocol content.
            return data.encode("utf-8")
        return data

    def send(self, data: bytes):
        if self.ws and data:
            self.ws.send_binary(data)

    def close(self):
        if self.ws:
            try:
                self.ws.close()
            finally:
                self.ws = None
