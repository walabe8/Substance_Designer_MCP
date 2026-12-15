"""What the bridge will do, and a record of what it was asked to do.

The bridge runs inside Designer with the user's rights, and `python` runs any
code. This module is the one place that says which ops are allowed. The
bridge checks it on every request, so the rules hold whatever client asks. The
MCP server reads the same rules to hide tools that would be refused.

Rules come from <state dir>/config.json, re-read on every request so a change
applies at once, with environment variables on top:

    {"allow_python": true, "read_only": false, "allowed_ops": null}

    SD_MCP_ALLOW_PYTHON=0     turn off the python op
    SD_MCP_READ_ONLY=1        allow only ops that read
    SD_MCP_ALLOWED_OPS=a,b    allow only these ops (plus ping and jobs)

A config file that cannot be read or has the wrong types fails closed: python
off and read only, with the reason in every refusal.
"""

import json
import os
import time

# Ops that do not change a package. capture adds and removes a temporary
# output node, and compare writes only into the captures folder.
READ_OPS = frozenset({"ping", "inspect", "capture", "compare", "node_types", "node_type"})
# Always available. jobs is checked against the op it would start.
ALWAYS_OPS = frozenset({"ping", "jobs", "rotate_token"})
CODE_OPS = frozenset({"python"})

DEFAULTS = {"allow_python": True, "read_only": False, "allowed_ops": None}
CONFIG_NAME = "config.json"
AUDIT_NAME = "audit.log"
AUDIT_MAX_BYTES = 1024 * 1024
AUDIT_ARG_CHARS = 200


def _state_dir():
    from .server import state_dir  # imported late: server imports this module
    return state_dir()


def config_path():
    return os.path.join(_state_dir(), CONFIG_NAME)


def audit_path():
    return os.path.join(_state_dir(), AUDIT_NAME)


def _bool(text):
    return str(text).strip().lower() in ("1", "true", "yes", "on")


def load():
    """Return (rules, problems). problems is a list of strings."""
    rules = dict(DEFAULTS)
    problems = []
    try:
        with open(config_path(), encoding="utf-8") as f:
            data = json.load(f)
        if not isinstance(data, dict):
            raise ValueError("config must be an object")
        for key in DEFAULTS:
            if key in data:
                rules[key] = data[key]
        if not isinstance(rules["allow_python"], bool) or not isinstance(rules["read_only"], bool):
            raise ValueError("allow_python and read_only must be true or false")
        ops = rules["allowed_ops"]
        if ops is not None and not (isinstance(ops, list) and all(isinstance(o, str) for o in ops)):
            raise ValueError("allowed_ops must be null or a list of op names")
    except FileNotFoundError:
        pass
    except (OSError, ValueError) as exc:
        problems.append("config.json is not usable (%s)" % exc)
        rules = dict(DEFAULTS, allow_python=False, read_only=True)

    env = os.environ
    if "SD_MCP_ALLOW_PYTHON" in env:
        rules["allow_python"] = _bool(env["SD_MCP_ALLOW_PYTHON"])
    if "SD_MCP_READ_ONLY" in env:
        rules["read_only"] = _bool(env["SD_MCP_READ_ONLY"])
    if "SD_MCP_ALLOWED_OPS" in env:
        names = [n.strip() for n in env["SD_MCP_ALLOWED_OPS"].split(",") if n.strip()]
        rules["allowed_ops"] = names
    return rules, problems


def check(op, args=None):
    """None if the op may run, otherwise the reason it may not."""
    if op == "jobs":
        a = args or {}
        if a.get("action") == "start" and a.get("target"):
            return check(a["target"])
        return None
    if op in ALWAYS_OPS:
        return None
    rules, problems = load()
    note = (" (" + "; ".join(problems) + ")") if problems else ""
    if rules["read_only"] and op not in READ_OPS:
        return "op %r changes things and the bridge is read only%s. Turn it off with `sd-mcp security set --writable`." % (op, note)
    if op in CODE_OPS and not rules["allow_python"]:
        return "running Python is turned off%s. Turn it on with `sd-mcp security set --allow-python`." % note
    allowed = rules["allowed_ops"]
    if allowed is not None and op not in allowed:
        return "op %r is not in allowed_ops%s." % (op, note)
    return None


def visible(op):
    return check(op) is None


def write_config(**changes):
    """Merge changes into config.json, atomically. Returns the file's contents."""
    path = config_path()
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        if not isinstance(data, dict):
            data = {}
    except (OSError, ValueError):
        data = {}
    for key, value in changes.items():
        if key not in DEFAULTS:
            raise ValueError("unknown setting %r" % key)
        data[key] = value
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)
    os.replace(tmp, path)
    return data


def _summarise(op, args):
    if op == "python" and isinstance((args or {}).get("code"), str):
        text = args["code"]
    else:
        try:
            text = json.dumps(args, default=str)
        except (TypeError, ValueError):
            text = repr(args)
    text = text.replace("\n", " ")
    return text[:AUDIT_ARG_CHARS] + ("..." if len(text) > AUDIT_ARG_CHARS else "")


def audit(session, op, outcome, args=None, reason=None):
    """Append one line for anything that is not a plain read. Never raises."""
    if op in READ_OPS and outcome != "denied":
        return
    try:
        path = audit_path()
        os.makedirs(os.path.dirname(path), exist_ok=True)
        if os.path.exists(path) and os.path.getsize(path) > AUDIT_MAX_BYTES:
            os.replace(path, path + ".1")
        entry = {"time": time.strftime("%Y-%m-%dT%H:%M:%S"), "session": session, "op": op,
                 "outcome": outcome, "args": _summarise(op, args)}
        if reason:
            entry["reason"] = reason
        with open(path, "a", encoding="utf-8") as f:
            f.write(json.dumps(entry) + "\n")
    except Exception:
        pass
