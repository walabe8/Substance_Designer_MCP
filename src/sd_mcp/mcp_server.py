"""A minimal MCP server over stdio (newline-delimited JSON-RPC 2.0).

No third-party dependencies, so the first start under uvx is quick.
"""

import base64
import json
import sys

from . import __version__, client
from .tools import TOOLS

BY_NAME = {t["name"]: t for t in TOOLS}
SUPPORTED = ("2025-06-18", "2025-03-26", "2024-11-05")


def _send(msg):
    sys.stdout.write(json.dumps(msg) + "\n")
    sys.stdout.flush()


def _result(rid, result):
    _send({"jsonrpc": "2.0", "id": rid, "result": result})


def _error(rid, code, message):
    _send({"jsonrpc": "2.0", "id": rid, "error": {"code": code, "message": message}})


def handle(msg):
    method = msg.get("method")
    rid = msg.get("id")
    if method == "initialize":
        asked = (msg.get("params") or {}).get("protocolVersion")
        _result(rid, {
            "protocolVersion": asked if asked in SUPPORTED else SUPPORTED[0],
            "capabilities": {"tools": {}},
            "serverInfo": {"name": "substance-designer", "version": __version__},
        })
    elif method == "tools/list":
        _result(rid, {"tools": [
            {k: t[k] for k in ("name", "description", "inputSchema")} for t in TOOLS
        ]})
    elif method == "tools/call":
        params = msg.get("params") or {}
        tool = BY_NAME.get(params.get("name"))
        if tool is None:
            _error(rid, -32602, "unknown tool: %s" % params.get("name"))
            return
        try:
            out = client.call(tool["op"], params.get("arguments") or {})
            content = [{"type": "text", "text": json.dumps(out, indent=1)}]
            path = out.get("path") if isinstance(out, dict) else None
            if path and path.lower().endswith(".png"):
                try:
                    with open(path, "rb") as f:
                        content.append({"type": "image", "data": base64.b64encode(f.read()).decode("ascii"), "mimeType": "image/png"})
                except OSError:
                    pass
            _result(rid, {"content": content})
        except Exception as e:  # tool errors are results, not protocol errors
            _result(rid, {"isError": True, "content": [{"type": "text", "text": str(e)}]})
    elif method == "ping":
        _result(rid, {})
    elif rid is not None:
        _error(rid, -32601, "method not found: %s" % method)
    # notifications (no id) need no reply


def serve():
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            handle(json.loads(line))
        except ValueError:
            _error(None, -32700, "parse error")
