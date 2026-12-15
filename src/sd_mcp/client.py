"""Talk to the bridge plugin running inside Designer."""

import json
import os
import socket

def state_dir():
    """Same folder the bridge writes to; SD_MCP_STATE_DIR overrides it."""
    return os.environ.get("SD_MCP_STATE_DIR") or os.path.join(os.path.expanduser("~"), ".sd_bridge")


class BridgeUnavailable(Exception):
    pass


def call(op, args=None, host="127.0.0.1", timeout=130):
    try:
        with open(os.path.join(state_dir(), "token")) as f:
            token = f.read().strip()
        with open(os.path.join(state_dir(), "port")) as f:
            port = int(f.read().strip())
    except OSError:
        raise BridgeUnavailable(
            "No Designer bridge found. Start Substance 3D Designer, and check "
            "the plugin is installed with `sd-mcp bridge status`."
        )
    req = {"id": 1, "token": token, "op": op, "args": args or {}}
    try:
        with socket.create_connection((host, port), timeout=timeout) as s:
            s.sendall((json.dumps(req) + "\n").encode("utf-8"))
            buf = b""
            while b"\n" not in buf:
                chunk = s.recv(65536)
                if not chunk:
                    break
                buf += chunk
    except OSError as e:
        raise BridgeUnavailable("Designer bridge did not answer (%s). Is Designer still running?" % e)
    resp = json.loads(buf.decode("utf-8"))
    if not resp.get("ok"):
        raise RuntimeError(resp.get("error", "bridge error"))
    return resp.get("result")
