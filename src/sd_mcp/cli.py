"""sd-mcp: with no arguments, serve MCP over stdio.

    sd-mcp bridge install [--plugins-dir DIR] [--dry-run]
    sd-mcp bridge status  [--plugins-dir DIR]
    sd-mcp bridge rotate-token
    sd-mcp security show
    sd-mcp security set [--no-python | --allow-python] [--read-only | --writable]
                        [--allowed-ops a,b | all]
"""

import argparse
import os
import shutil
import sys
from pathlib import Path

from . import client

PLUGIN = "sd_bridge"
PAYLOAD = Path(__file__).parent / "payload" / PLUGIN
REL = Path("Adobe") / "Adobe Substance 3D Designer" / "python" / "sduserplugins"


def candidate_dirs():
    home = Path.home()
    found = []
    if sys.platform == "win32":
        docs = [home / "Documents"] + sorted(home.glob("OneDrive*/Documents"))
        found = [d / REL for d in docs]
    elif sys.platform == "darwin":
        found = [home / "Library" / "Application Support" / "Adobe" / "Adobe Substance 3D Designer" / "python" / "sduserplugins"]
    else:
        found = [home / ".config" / "Adobe" / "Adobe Substance 3D Designer" / "python" / "sduserplugins"]
    return found


def pick_dir(explicit):
    if explicit:
        return Path(explicit)
    existing = [d for d in candidate_dirs() if d.is_dir()]
    if len(existing) == 1:
        return existing[0]
    if len(existing) > 1:
        sys.exit("Several plugin folders exist; choose with --plugins-dir:\n  " + "\n  ".join(map(str, existing)))
    sys.exit("No Designer plugin folder found. Start Designer once, or pass --plugins-dir.\nLooked in:\n  "
             + "\n  ".join(map(str, candidate_dirs())))


def bridge_install(args):
    dest = pick_dir(args.plugins_dir) / PLUGIN
    print("plugin source:", PAYLOAD)
    print("install into: ", dest)
    if args.dry_run:
        return
    # Overwrite in place: a running Designer holds files in __pycache__ open.
    shutil.copytree(PAYLOAD, dest, ignore=shutil.ignore_patterns("__pycache__"), dirs_exist_ok=True)
    print("Installed. Restart Designer; the bridge starts with it.")


def bridge_status(args):
    for d in ([Path(args.plugins_dir)] if args.plugins_dir else candidate_dirs()):
        print(("installed " if (d / PLUGIN / "__init__.py").is_file() else "absent    "), d / PLUGIN)
    sessions = client.describe_sessions()
    if not sessions:
        print("bridge: no running Designer found")
    for s in sessions:
        print("bridge: session %s, Designer %s, %s package(s) open" % (s["id"], s.get("designer_version"), s.get("packages")))


def security_show(args):
    from .payload.sd_bridge import policy
    rules, problems = policy.load()
    print("config file:", policy.config_path())
    for key in ("allow_python", "read_only", "allowed_ops"):
        print("  %s: %s" % (key, rules[key]))
    for p in problems:
        print("  PROBLEM:", p)
    print("audit log:  ", policy.audit_path())


def security_set(args):
    from .payload.sd_bridge import policy
    changes = {}
    if args.allow_python is not None:
        changes["allow_python"] = args.allow_python
    if args.read_only is not None:
        changes["read_only"] = args.read_only
    if args.allowed_ops is not None:
        changes["allowed_ops"] = None if args.allowed_ops == "all" else [o for o in args.allowed_ops.split(",") if o]
    if not changes:
        sys.exit("nothing to change; see `sd-mcp security set --help`")
    policy.write_config(**changes)
    security_show(args)


def bridge_rotate_token(args):
    client.call("rotate_token", session=args.session)
    print("Token rotated. Clients re-read it from the session file on each call.")


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if not argv:
        from . import mcp_server
        mcp_server.serve()
        return
    p = argparse.ArgumentParser(prog="sd-mcp")
    sub = p.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("bridge").add_subparsers(dest="sub", required=True)
    i = b.add_parser("install")
    i.add_argument("--plugins-dir")
    i.add_argument("--dry-run", action="store_true")
    i.set_defaults(fn=bridge_install)
    s = b.add_parser("status")
    s.add_argument("--plugins-dir")
    s.set_defaults(fn=bridge_status)
    r = b.add_parser("rotate-token", help="give a running bridge a new token")
    r.add_argument("--session")
    r.set_defaults(fn=bridge_rotate_token)
    sec = sub.add_parser("security").add_subparsers(dest="sub", required=True)
    sec.add_parser("show").set_defaults(fn=security_show)
    st = sec.add_parser("set", help="change what the bridge allows; applies at once")
    py = st.add_mutually_exclusive_group()
    py.add_argument("--allow-python", dest="allow_python", action="store_true", default=None)
    py.add_argument("--no-python", dest="allow_python", action="store_false")
    ro = st.add_mutually_exclusive_group()
    ro.add_argument("--read-only", dest="read_only", action="store_true", default=None)
    ro.add_argument("--writable", dest="read_only", action="store_false")
    st.add_argument("--allowed-ops", help="comma-separated op names, or 'all'")
    st.set_defaults(fn=security_set)
    args = p.parse_args(argv)
    args.fn(args)


if __name__ == "__main__":
    main()
