"""Newline-delimited JSON over TCP on 127.0.0.1, one server per Designer.

Request:  {"id": 1, "token": "...", "op": "ping", "args": {...},
           "wait_s": 10, "timeout_s": 120}
Success:  {"id": 1, "ok": true, "result": ..., "main_thread": true}
Failure:  {"id": 1, "ok": false,
           "error": {"code": "BUSY", "message": "...", "retry_after_s": 2}}

Each running bridge registers itself as <state dir>/sessions/<id>.json so a
client can find every Designer that is up and pick one. The id is the
process id.

Designer's API must be called from its main thread. When Qt is importable,
requests are queued and run by a QTimer on the main thread. If not (for
example when testing outside Designer), they run on the connection thread and
the response says so with "main_thread": false.

One request runs at a time. A request that arrives while another is running
waits up to wait_s seconds for its turn, then fails with BUSY and a
retry_after_s hint, without having run.
"""

import json
import os
import queue
import secrets
import socket
import threading
import time
import traceback

from . import handlers

HOST = "127.0.0.1"
MAX_LINE = 4 * 1024 * 1024
DEFAULT_WAIT_S = 10.0
DEFAULT_TIMEOUT_S = 120.0
BUSY_RETRY_S = 2

try:
    from PySide6 import QtCore
except ImportError:
    try:
        from PySide2 import QtCore
    except ImportError:
        QtCore = None


def state_dir():
    """Where the bridge keeps its session files and captures.

    SD_MCP_STATE_DIR overrides the default so tests never touch a live
    Designer's files."""
    return os.environ.get("SD_MCP_STATE_DIR") or os.path.join(os.path.expanduser("~"), ".sd_bridge")


def sessions_dir():
    return os.path.join(state_dir(), "sessions")


def error_code_for(exc):
    if isinstance(exc, TypeError) and "argument" in str(exc):
        return "BAD_ARGS"
    if isinstance(exc, FileExistsError):
        return "EXISTS"
    if isinstance(exc, FileNotFoundError):
        return "NOT_FOUND"
    if isinstance(exc, ValueError):
        return "INVALID"
    return "INTERNAL"


class BridgeServer:
    def __init__(self, port=None, session_id=None):
        self.port = int(port if port is not None else os.environ.get("SD_BRIDGE_PORT", 0))
        self.token = None
        self.id = str(session_id or os.getpid())
        self._sock = None
        self._thread = None
        self._stop = threading.Event()
        self._jobs = queue.Queue()
        self._slot = threading.Lock()  # one request at a time
        self._timer = None
        self._registry_file = None

    # lifecycle
    def start(self):
        os.makedirs(sessions_dir(), exist_ok=True)
        self.token = secrets.token_hex(16)
        self._sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        # No SO_REUSEADDR: on Windows it would let a second Designer share
        # the first one's port. A second bridge must get its own.
        self._sock.bind((HOST, self.port))
        self.port = self._sock.getsockname()[1]
        self._sock.listen(5)
        self._sock.settimeout(0.5)
        self._write_registry()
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
        if self._registry_file:
            try:
                os.remove(self._registry_file)
            except OSError:
                pass

    def _write_registry(self):
        info = {
            "id": self.id,
            "pid": os.getpid(),
            "port": self.port,
            "token": self.token,
            "started": time.strftime("%Y-%m-%dT%H:%M:%S"),
        }
        path = os.path.join(sessions_dir(), self.id + ".json")
        tmp = path + ".tmp"
        with open(tmp, "w") as f:
            json.dump(info, f)
        os.replace(tmp, path)
        self._registry_file = path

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
                    conn.sendall((json.dumps(self._err(None, "TOO_LARGE", "request exceeds %d bytes" % MAX_LINE)) + "\n").encode("utf-8"))
                    return
                while b"\n" in buf:
                    line, buf = buf.split(b"\n", 1)
                    if line.strip():
                        resp = self._handle_line(line)
                        conn.sendall((json.dumps(resp) + "\n").encode("utf-8"))

    # dispatch
    @staticmethod
    def _err(rid, code, message, **extra):
        return {"id": rid, "ok": False, "error": dict({"code": code, "message": message}, **extra)}

    def _handle_line(self, line):
        try:
            req = json.loads(line.decode("utf-8"))
            if not isinstance(req, dict):
                raise ValueError("request must be an object")
        except ValueError:
            return self._err(None, "BAD_JSON", "request is not valid JSON")
        rid = req.get("id")
        if not secrets.compare_digest(str(req.get("token", "")), self.token):
            return self._err(rid, "BAD_TOKEN", "bad token")
        op = req.get("op")
        fn = handlers.OPS.get(op)
        if fn is None:
            return self._err(rid, "UNKNOWN_OP", "unknown op: %s" % op)
        args = req.get("args") or {}
        if not isinstance(args, dict):
            return self._err(rid, "BAD_ARGS", "args must be an object")
        try:
            wait_s = float(req.get("wait_s", DEFAULT_WAIT_S))
            timeout_s = float(req.get("timeout_s", DEFAULT_TIMEOUT_S))
        except (TypeError, ValueError):
            return self._err(rid, "BAD_ARGS", "wait_s and timeout_s must be numbers")

        if not self._slot.acquire(timeout=max(0.0, wait_s)):
            return self._err(rid, "BUSY", "Designer is busy with another request",
                             retry_after_s=BUSY_RETRY_S)
        try:
            box = {}
            on_main = self._timer is not None
            if on_main:
                done = threading.Event()
                self._jobs.put((fn, args, box, done))
                if not done.wait(timeout=timeout_s):
                    box["cancelled"] = True
                    if box.get("started"):
                        return self._err(rid, "TIMEOUT", "still running after %.0f s; it may finish later" % timeout_s)
                    return self._err(rid, "TIMEOUT", "Designer's main thread did not pick the request up within %.0f s; it was cancelled" % timeout_s)
            else:
                self._run(fn, args, box)
        finally:
            self._slot.release()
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
            if box.get("cancelled"):
                done.set()
                continue
            box["started"] = True
            self._run(fn, args, box)
            done.set()

    @staticmethod
    def _run(fn, args, box):
        try:
            box["result"] = fn(**args)
        except Exception as exc:
            code = error_code_for(exc)
            err = {"code": code, "message": str(exc) or type(exc).__name__, "type": type(exc).__name__}
            if code == "INTERNAL":
                err["traceback"] = traceback.format_exc()[-2000:]
            box["error"] = err
