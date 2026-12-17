"""Small, reusable node groups ("recipes") that can be added to a graph.

A recipe is a JSON file in sd_mcp/recipes/. It lists nodes, the links between
them, which nodes take an outside input, which node holds each result, and a
few settings worth tuning. Recipes are plain data: `plan()` turns one into the
bridge calls it needs without touching Designer, so it can be tested offline.
`apply()` runs that plan through a callable such as `client.call`.
"""
import json
from pathlib import Path

DIR = Path(__file__).with_name("recipes")
KEYS = {"name", "summary", "inputs", "nodes", "links", "outputs", "settings", "notes", "verified"}


def names():
    return sorted(p.stem for p in DIR.glob("*.json"))


def load(name):
    path = DIR / (name + ".json")
    if not path.is_file():
        raise KeyError("no recipe %r; available: %s" % (name, ", ".join(names())))
    return json.loads(path.read_text(encoding="utf-8"))


def validate(r):
    """Return a list of problems (empty when the recipe is sound)."""
    bad = []
    for k in ("name", "summary", "nodes", "outputs"):
        if k not in r:
            bad.append("missing %r" % k)
    for k in r:
        if k not in KEYS:
            bad.append("unknown key %r" % k)
    nodes = r.get("nodes", {})
    for key, n in nodes.items():
        if not str(n.get("def", "")).startswith(("lib::", "sbs::")):
            bad.append("node %s: def must start with lib:: or sbs::" % key)
        if not isinstance(n.get("params", {}), dict):
            bad.append("node %s: params must be an object" % key)
    for link in r.get("links", []):
        if len(link) not in (2, 3) or link[0] not in nodes or link[1] not in nodes:
            bad.append("bad link %r" % (link,))
    for name, key in r.get("outputs", {}).items():
        if key not in nodes:
            bad.append("output %s points at unknown node %s" % (name, key))
    for name, spec in r.get("inputs", {}).items():
        if spec.get("node") not in nodes:
            bad.append("input %s points at unknown node %s" % (name, spec.get("node")))
    for name, spec in r.get("settings", {}).items():
        if spec.get("node") not in nodes or "param" not in spec or "default" not in spec:
            bad.append("setting %s needs node, param and default" % name)
    # a link that points back would make a loop
    seen, order = {}, {k: [] for k in nodes}
    for link in r.get("links", []):
        if link[0] in order and link[1] in nodes:
            order[link[0]].append(link[1])

    def walk(k, path):
        if seen.get(k) == 2:
            return
        if seen.get(k) == 1:
            bad.append("loop through %s" % k)
            return
        seen[k] = 1
        for nxt in order[k]:
            walk(nxt, path)
        seen[k] = 2
    for k in nodes:
        walk(k, [])
    return bad


def plan(r, inputs=None, settings=None, x0=0, y0=0):
    """The bridge calls for one recipe: a list of (op, args). Node ids that do
    not exist yet are written as "$key" and filled in by apply()."""
    problems = validate(r)
    if problems:
        raise ValueError("recipe %s is not valid: %s" % (r.get("name"), "; ".join(problems)))
    inputs, settings = dict(inputs or {}), dict(settings or {})
    for name in settings:
        if name not in r.get("settings", {}):
            raise ValueError("unknown setting %r; this recipe has: %s" % (name, ", ".join(r.get("settings", {})) or "none"))
    for name in r.get("inputs", {}):
        if name not in inputs:
            raise ValueError("recipe needs an input %r (a node id to take it from)" % name)
    for name in inputs:
        if name not in r.get("inputs", {}):
            raise ValueError("unknown input %r; this recipe takes: %s" % (name, ", ".join(r.get("inputs", {})) or "none"))
    ops = []
    tuned = {}
    for name, spec in r.get("settings", {}).items():
        tuned.setdefault(spec["node"], {})[spec["param"]] = settings.get(name, spec["default"])
    for key, n in r["nodes"].items():
        ops.append(("new_node", {"definition": n["def"], "x": x0 + n.get("x", 0), "y": y0 + n.get("y", 0), "_as": key}))
        params = dict(n.get("params", {}))
        params.update(tuned.get(key, {}))
        for pid, value in params.items():
            ops.append(("set_param", {"node": "$" + key, "id": pid, "value": value}))
    for link in r.get("links", []):
        a = {"from_node": "$" + link[0], "to_node": "$" + link[1]}
        if len(link) == 3:
            a["to_input"] = link[2]
        ops.append(("connect", a))
    for name, spec in r.get("inputs", {}).items():
        a = {"from_node": str(inputs[name]), "to_node": "$" + spec["node"]}
        if spec.get("to_input"):
            a["to_input"] = spec["to_input"]
        ops.append(("connect", a))
    return ops


def apply(r, call, inputs=None, settings=None, x0=0, y0=0, **where):
    """Run a recipe. `call(op, args)` talks to Designer; `where` is the package
    and graph. Returns {"nodes": {key: id}, "outputs": {name: id}}."""
    ids = {}
    for op, args in plan(r, inputs, settings, x0, y0):
        args = dict(args)
        key = args.pop("_as", None)
        for field in ("node", "from_node", "to_node"):
            v = args.get(field)
            if isinstance(v, str) and v.startswith("$"):
                args[field] = ids[v[1:]]
        res = call(op, dict(args, **where))
        if key:
            ids[key] = res["node"]
    return {"nodes": ids, "outputs": {name: ids[key] for name, key in r["outputs"].items()}}
