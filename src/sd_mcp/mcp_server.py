"""A minimal MCP server over stdio (newline-delimited JSON-RPC 2.0).

No third-party dependencies, so the first start under uvx is quick.
"""

import base64
import json
import sys

from . import __version__, client
from .tools import COMMON, TOOLS

BY_NAME = {t["name"]: t for t in TOOLS}
SUPPORTED = ("2025-06-18", "2025-03-26", "2024-11-05")


def _allowed(tool):
    """Hide tools the bridge's policy would refuse. If the policy cannot be
    read here, show everything: the bridge still enforces it."""
    if tool["op"] is None:
        return True
    try:
        from .payload.sd_bridge import policy
        return policy.visible(tool["op"])
    except Exception:
        return True


def _public(tool):
    """What tools/list shows: the tool plus the options every tool takes."""
    schema = json.loads(json.dumps(tool["inputSchema"]))
    if tool["op"] is not None:
        schema["properties"].update(COMMON)
    return {"name": tool["name"], "description": tool["description"], "inputSchema": schema}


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
        _result(rid, {"tools": [_public(t) for t in TOOLS if _allowed(t)]})
    elif method == "tools/call":
        params = msg.get("params") or {}
        tool = BY_NAME.get(params.get("name"))
        if tool is None:
            _error(rid, -32602, "unknown tool: %s" % params.get("name"))
            return
        try:
            args = dict(params.get("arguments") or {})
            session = args.pop("session", None)
            wait_s = args.pop("wait_s", None)
            if tool["op"] is None:
                out = client.describe_sessions()
            else:
                for_s = args.get("for_s")
                out = client.call(tool["op"], args, session=session, wait_s=wait_s,
                                  timeout_s=float(for_s) + 5 if for_s else None)
            content = [{"type": "text", "text": json.dumps(out, indent=1)}]
            path = out.get("path") if isinstance(out, dict) else None
            if path and path.lower().endswith(".png"):
                try:
                    with open(path, "rb") as f:
                        content.append({"type": "image", "data": base64.b64encode(f.read()).decode("ascii"), "mimeType": "image/png"})
                except OSError:
                    pass
            _result(rid, {"content": content})
        except client.BridgeError as e:
            text = str(e)
            if e.retry_after_s:
                text += " (retry after %s s, or pass a larger wait_s to queue)" % e.retry_after_s
            if e.details.get("traceback"):
                text += "\n" + e.details["traceback"]
            _result(rid, {"isError": True, "content": [{"type": "text", "text": text}]})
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
