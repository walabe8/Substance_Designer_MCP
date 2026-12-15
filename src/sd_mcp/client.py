"""Talk to the bridge plugin running inside Designer.

Every running bridge registers a file in <state dir>/sessions/. This module
lists them, drops the stale ones, picks one, and sends it a request.
"""

import json
import os
import socket
import time


def state_dir():
    """Same folder the bridge writes to; SD_MCP_STATE_DIR overrides it."""
    return os.environ.get("SD_MCP_STATE_DIR") or os.path.join(os.path.expanduser("~"), ".sd_bridge")


def sessions_dir():
    return os.path.join(state_dir(), "sessions")


class BridgeUnavailable(Exception):
    """No Designer bridge could be reached."""


class AmbiguousSession(Exception):
    """More than one Designer is running and none was chosen."""


class BridgeError(RuntimeError):
    """The bridge answered with an error."""

    def __init__(self, code, message, retry_after_s=None, details=None):
        super().__init__("[%s] %s" % (code, message))
        self.code = code
        self.message = message
        self.retry_after_s = retry_after_s
        self.details = details or {}


def _alive(info, timeout=0.5):
    try:
        with socket.create_connection(("127.0.0.1", int(info["port"])), timeout=timeout):
            return True
    except (OSError, KeyError, ValueError):
        return False


def list_sessions(prune=True):
    """Registered bridges that still accept connections, oldest first.

    A file whose port is closed belongs to a Designer that crashed or was
    killed; with prune=True it is removed."""
    d = sessions_dir()
    found = []
    try:
        names = sorted(os.listdir(d))
    except OSError:
        return found
    for name in names:
        if not name.endswith(".json"):
            continue
        path = os.path.join(d, name)
        try:
            with open(path) as f:
                info = json.load(f)
        except (OSError, ValueError):
            continue
        if _alive(info):
            found.append(info)
        elif prune:
            try:
                os.remove(path)
            except OSError:
                pass
    return sorted(found, key=lambda i: i.get("started", ""))


def pick_session(session=None):
    sessions = list_sessions()
    if session is not None:
        want = str(session)
        matches = [s for s in sessions if str(s["id"]) == want or str(s["pid"]) == want]
        if not matches:
            raise BridgeUnavailable("No running Designer with session %r. Running: %s" % (want, [s["id"] for s in sessions] or "none"))
        return matches[0]
    if not sessions:
        raise BridgeUnavailable(
            "No Designer bridge found. Start Substance 3D Designer, and check "
            "the plugin is installed with `sd-mcp bridge status`."
        )
    if len(sessions) > 1:
        raise AmbiguousSession(
            "%d Designers are running (session ids: %s). Pass session to choose one; sd_sessions lists them."
            % (len(sessions), ", ".join(str(s["id"]) for s in sessions))
        )
    return sessions[0]


def call(op, args=None, session=None, wait_s=None, timeout_s=None, host="127.0.0.1"):
    info = pick_session(session)
    req = {"id": 1, "token": info["token"], "op": op, "args": args or {}}
    if wait_s is not None:
        req["wait_s"] = wait_s
    if timeout_s is not None:
        req["timeout_s"] = timeout_s
    sock_timeout = float(timeout_s if timeout_s is not None else 120) + float(wait_s if wait_s is not None else 10) + 10
    try:
        with socket.create_connection((host, int(info["port"])), timeout=sock_timeout) as s:
            s.sendall((json.dumps(req) + "\n").encode("utf-8"))
            buf = b""
            while b"\n" not in buf:
                chunk = s.recv(65536)
                if not chunk:
                    break
                buf += chunk
    except OSError as e:
        raise BridgeUnavailable("Designer session %s did not answer (%s). Is it still running?" % (info["id"], e))
    if not buf.strip():
        raise BridgeUnavailable("Designer session %s closed the connection without answering." % info["id"])
    resp = json.loads(buf.decode("utf-8"))
    if not resp.get("ok"):
        err = resp.get("error") or {}
        if isinstance(err, str):  # a bridge older than structured errors
            err = {"code": "ERROR", "message": err}
        extra = {k: v for k, v in err.items() if k not in ("code", "message", "retry_after_s")}
        raise BridgeError(err.get("code", "ERROR"), err.get("message", "bridge error"), err.get("retry_after_s"), extra)
    return resp.get("result")


def describe_sessions():
    """Every running Designer with what it reports about itself."""
    out = []
    for info in list_sessions():
        entry = {"id": info["id"], "pid": info["pid"], "port": info["port"], "started": info.get("started")}
        try:
            entry.update(call("ping", session=info["id"], wait_s=1, timeout_s=5))
        except Exception as e:
            entry["error"] = str(e)
        out.append(entry)
    return out
