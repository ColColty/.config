"""Minimal Marionette client (protocol: '<len>:<json>' frames; commands are [0, id, name, params])."""
import json
import socket
import time


class Marionette:
    def __init__(self, port=2829, timeout=60):
        deadline = time.time() + timeout
        while True:
            try:
                self.sock = socket.create_connection(("127.0.0.1", port), timeout=5)
                break
            except OSError:
                if time.time() > deadline:
                    raise
                time.sleep(0.5)
        self.sock.settimeout(120)
        self.buf = b""
        self.msg_id = 0
        self._read()  # handshake
        # "ignore": never auto-accept/dismiss the user's dialogs (the default dismisses them)
        self.call("WebDriver:NewSession", {"capabilities": {"alwaysMatch": {"unhandledPromptBehavior": "ignore"}}})
        self.call("Marionette:SetContext", {"value": "chrome"})

    def _read(self):
        while b":" not in self.buf:
            self.buf += self.sock.recv(65536)
        length, rest = self.buf.split(b":", 1)
        length = int(length)
        while len(rest) < length:
            rest += self.sock.recv(65536)
        self.buf = rest[length:]
        return json.loads(rest[:length])

    def call(self, name, params=None):
        self.msg_id += 1
        payload = json.dumps([0, self.msg_id, name, params or {}]).encode()
        self.sock.sendall(str(len(payload)).encode() + b":" + payload)
        while True:
            msg = self._read()
            if isinstance(msg, list) and msg[0] == 1 and msg[1] == self.msg_id:
                if msg[2]:
                    raise RuntimeError(json.dumps(msg[2])[:2000])
                return msg[3]

    def js(self, script, args=None, async_=False, timeout_ms=30000):
        cmd = "WebDriver:ExecuteAsyncScript" if async_ else "WebDriver:ExecuteScript"
        self.call("WebDriver:SetTimeouts", {"script": timeout_ms})
        res = self.call(cmd, {"script": script, "args": args or [], "sandbox": "system"})
        return res.get("value") if isinstance(res, dict) else res

    def quit(self):
        try:
            self.call("Marionette:Quit", {"flags": ["eForceQuit"]})
        except Exception:
            pass
