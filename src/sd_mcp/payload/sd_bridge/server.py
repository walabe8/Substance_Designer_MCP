"""Newline-delimited JSON over TCP on 127.0.0.1.

Request:  {"id": 1, "token": "...", "op": "ping", "args": {...}}
Response: {"id": 1, "ok": true, "result": ...} or {"id": 1, "ok": false, "error": "..."}

Designer's API must be called from its main thread. When Qt is importable,
requests are queued and run by a QTimer on the main thread. If not (for
example when testing outside Designer), they run on the connection thread and
the response says so with "main_thread": false.
"""

import json
import os
import queue
import secrets
import socket
import threading
import traceback

from . import handlers

HOST = "127.0.0.1"
DEFAULT_PORT = 8765
def state_dir():
    """Where the bridge keeps its token, port and captures.

    SD_MCP_STATE_DIR overrides the default so tests never touch a live
    Designer's files."""
    return os.environ.get("SD_MCP_STATE_DIR") or os.path.join(os.path.expanduser("~"), ".sd_bridge")


def token_file():
    return os.path.join(state_dir(), "token")


def port_file():
    return os.path.join(state_dir(), "port")
MAX_LINE = 4 * 1024 * 1024

try:
    from PySide6 import QtCore
except ImportError:
    try:
        from PySide2 import QtCore
    except ImportError:
        QtCore = None


class BridgeServer:
    def __init__(self, port=None):
        self.port = int(port or os.environ.get("SD_BRIDGE_PORT", DEFAULT_PORT))
        self.token = None
        self._sock = None
        self._thread = None
        self._stop = threading.Event()
        self._jobs = queue.Queue()
        self._timer = None

    # lifecycle
    def start(self):
        os.makedirs(state_dir(), exist_ok=True)
        self.token = secrets.token_hex(16)
        with open(token_file(), "w") as f:
            f.write(self.token)
        self._sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self._sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self._sock.bind((HOST, self.port))
        self.port = self._sock.getsockname()[1]
        with open(port_file(), "w") as f:
            f.write(str(self.port))
        self._sock.listen(5)
        self._sock.settimeout(0.5)
        self._thread = threading.Thread(target=self._accept_loop, daemon=True)
        self._thread.start()
        if QtCore is not None and QtCore.QCoreApplication.instance() is not None:
            self._timer = QtCore.QTimer()
            self._timer.timeout.connect(self._drain)
            self._timer.start(30)

    def stop(self):
        self._stop.set()
        if self._timer is not None:
            self._timer.stop()
            self._timer = None
        if self._sock is not None:
            try:
                self._sock.close()
            except OSError:
                pass
        for path in (token_file(), port_file()):
            try:
                os.remove(path)
            except OSError:
                pass

    # networking
    def _accept_loop(self):
        while not self._stop.is_set():
            try:
                conn, _ = self._sock.accept()
            except socket.timeout:
                continue
            except OSError:
                break
            threading.Thread(target=self._serve, args=(conn,), daemon=True).start()

    def _serve(self, conn):
        buf = b""
        conn.settimeout(1.0)
        with conn:
            while not self._stop.is_set():
                try:
                    chunk = conn.recv(65536)
                except socket.timeout:
                    continue
                except OSError:
                    return
                if not chunk:
                    return
                buf += chunk
                if len(buf) > MAX_LINE:
                    return
                while b"\n" in buf:
                    line, buf = buf.split(b"\n", 1)
                    if line.strip():
                        resp = self._handle_line(line)
                        conn.sendall((json.dumps(resp) + "\n").encode("utf-8"))

    # dispatch
    def _handle_line(self, line):
        try:
            req = json.loads(line.decode("utf-8"))
        except ValueError:
            return {"id": None, "ok": False, "error": "bad json"}
        rid = req.get("id")
        if not secrets.compare_digest(str(req.get("token", "")), self.token):
            return {"id": rid, "ok": False, "error": "bad token"}
        op = req.get("op")
        fn = handlers.OPS.get(op)
        if fn is None:
            return {"id": rid, "ok": False, "error": "unknown op: %s" % op}
        args = req.get("args") or {}
        on_main = self._timer is not None
        if on_main:
            done = threading.Event()
            box = {}
            self._jobs.put((fn, args, box, done))
            if not done.wait(timeout=float(args.get("timeout_s", 120))):
                return {"id": rid, "ok": False, "error": "timed out waiting for Designer main thread"}
        else:
            box = {}
            self._run(fn, args, box)
        if "error" in box:
            return {"id": rid, "ok": False, "error": box["error"]}
        return {"id": rid, "ok": True, "result": box.get("result"), "main_thread": on_main}

    def _drain(self):
        # Runs on Designer's main thread via QTimer.
        for _ in range(8):
            try:
                fn, args, box, done = self._jobs.get_nowait()
            except queue.Empty:
                return
            self._run(fn, args, box)
            done.set()

    @staticmethod
    def _run(fn, args, box):
        try:
            box["result"] = fn(**args)
        except Exception:
            box["error"] = traceback.format_exc()
