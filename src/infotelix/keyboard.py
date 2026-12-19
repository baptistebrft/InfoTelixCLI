"""Cross-platform keyboard reader translating common keys to Minitel codes."""
import os, sys

SPECIAL = {
    "A": b"\x0b", "B": b"\x0a", "C": b"\x09", "D": b"\x08",
    "P": b"\x13A", "Q": b"\x13B", "R": b"\x13C", "S": b"\x13D",
}

class Keyboard:
    def __enter__(self):
        self.windows = os.name == "nt"
        if self.windows:
            import msvcrt
            self.msvcrt = msvcrt
        else:
            import termios, tty
            self.termios = termios
            self.fd = sys.stdin.fileno()
            self.old = termios.tcgetattr(self.fd)
            tty.setraw(self.fd)
        return self

    def read(self):
        if self.windows:
            if not self.msvcrt.kbhit():
                return None
            ch = self.msvcrt.getwch()
            if ch in ("\x00", "\xe0"):
                code = self.msvcrt.getwch()
                # Windows extended-key scan codes: arrows + F1..F4.
                return {"H": b"\x0b", "P": b"\x0a", "M": b"\x09", "K": b"\x08",
                        ";": b"\x13A", "<": b"\x13B", "=": b"\x13C", ">": b"\x13D"}.get(code, b"")
            if ch in ("\r", "\n"):
                return b"\x13A"  # Envoi
            if ch == "\x08":
                return b"\x08"
            return ch.encode("cp850", errors="replace")
        import select
        ready, _, _ = select.select([sys.stdin], [], [], 0)
        if not ready:
            return None
        ch = os.read(self.fd, 1)
        if ch in (b"\r", b"\n"):
            return b"\x13A"
        if ch == b"\x1b":
            # Read a short terminal escape sequence without forwarding ANSI bytes.
            seq = b""
            for _ in range(5):
                r, _, _ = select.select([sys.stdin], [], [], 0.015)
                if not r: break
                seq += os.read(self.fd, 1)
            if seq.startswith(b"[") and seq[-1:] in (b"A", b"B", b"C", b"D"):
                return SPECIAL[seq[-1:].decode()]
            if seq in (b"OP", b"OQ", b"OR", b"OS"):
                return SPECIAL[seq[-1:].decode()]
            return b""
        return ch

    def __exit__(self, *_):
        if not self.windows:
            self.termios.tcsetattr(self.fd, self.termios.TCSADRAIN, self.old)
