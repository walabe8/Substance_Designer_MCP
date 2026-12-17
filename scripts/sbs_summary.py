"""Summarise the setup of a Substance Designer .sbs file, without Designer.

Reads the package XML and reports, per graph: its outputs and their usages,
exposed parameters, how many nodes of each kind it uses, which library graphs
it instances, the blend recipe (mode and opacity of every blend) and how deep
the longest chain is. Use it to study how a material is put together.

    python scripts/sbs_summary.py path/to/material.sbs [--json]

It only parses text. It never loads the file into Designer.
"""

import argparse
import collections
import json
import re
import sys
import xml.etree.ElementTree as ET

BLEND_MODES = ["copy", "add", "subtract", "multiply", "add_sub", "max", "min", "switch",
               "divide", "overlay", "screen", "soft_light"]


def _v(el, tag, default=None):
    child = el.find(tag)
    return child.get("v") if child is not None else default


def _param_values(parent):
    """{name: value string} for the parameters under parent."""
    out = {}
    if parent is None:
        return out
    for p in parent.findall("parameters/parameter"):
        name = _v(p, "name")
        val = p.find("paramValue")
        if name is None or val is None or len(val) == 0:
            continue
        out[name] = val[0].get("v") if val[0].get("v") is not None else "dynamic"
    return out


def _number(text):
    """A parameter value as a rounded float, or the text (e.g. 'dynamic') when it is not a number."""
    try:
        return round(float(text), 3)
    except (TypeError, ValueError):
        return text


def _library_name(path):
    """'pkg:///highpass_grayscale?dependency=123' -> 'highpass_grayscale'."""
    m = re.match(r"pkg:///([^?]+)", path or "")
    return m.group(1) if m else (path or "?")


def summarize_graph(graph, dependencies=None):
    dependencies = dependencies or {}
    nodes = {}
    for cn in graph.iter("compNode"):
        uid = _v(cn, "uid")
        impl = cn.find("compImplementation")
        kind, name, params = "unknown", None, {}
        if impl is not None and len(impl):
            child = impl[0]
            if child.tag == "compFilter":
                kind, name, params = "atomic", _v(child, "filter"), _param_values(child)
            elif child.tag == "compInstance":
                dep = re.search(r"dependency=(\d+)", _v(child, "path", ""))
                kind = "library"
                name = _library_name(_v(child, "path"))
                params = _param_values(child)
                if dep and dep.group(1) in dependencies:
                    name = "%s (%s)" % (name, dependencies[dep.group(1)])
            elif child.tag == "compOutputBridge":
                kind, name = "output", "output"
            elif child.tag == "compInputBridge":
                kind, name = "input", "input"
            else:
                kind, name = child.tag, child.tag
        ins = [_v(c, "connRef") for c in cn.findall("connections/connection") if _v(c, "connRef")]
        nodes[uid] = {"kind": kind, "name": name, "params": params, "inputs": ins}

    # longest chain, memoised, tolerant of loops
    depth, visiting = {}, set()

    def d(uid):
        if uid in depth:
            return depth[uid]
        if uid in visiting or uid not in nodes:
            return 0
        visiting.add(uid)
        best = max([d(i) for i in nodes[uid]["inputs"]] or [0])
        visiting.discard(uid)
        depth[uid] = best + 1
        return depth[uid]

    longest = max([d(u) for u in nodes] or [0])

    counts = collections.Counter("%s:%s" % (n["kind"], n["name"]) for n in nodes.values())
    blends = []
    for n in nodes.values():
        if n["kind"] == "atomic" and n["name"] == "blend":
            raw = n["params"].get("blendingmode", 0)
            try:
                mode = BLEND_MODES[int(raw)]
            except (ValueError, IndexError):
                mode = str(raw)
            blends.append((mode, _number(n["params"].get("opacitymult", 1.0))))
    blend_hist = collections.Counter(m for m, _ in blends)

    outputs = []
    for o in graph.findall("graphOutputs/graphoutput"):
        usages = [_v(u, "name") for u in o.findall("usages/usage")]
        outputs.append({"identifier": _v(o, "identifier"), "usages": usages})
    exposed = []
    for p in graph.findall("paraminputs/paraminput"):
        exposed.append({"identifier": _v(p, "identifier"), "label": _v(p, "attributes/label") or
                        (p.find("attributes/label").get("v") if p.find("attributes/label") is not None else None)})

    return {
        "identifier": _v(graph, "identifier"),
        "label": graph.find("attributes/label").get("v") if graph.find("attributes/label") is not None else None,
        "nodes": len(nodes),
        "longest_chain": longest,
        "connections": sum(len(n["inputs"]) for n in nodes.values()),
        "outputs": outputs,
        "exposed_parameters": exposed,
        "node_counts": dict(counts.most_common()),
        "blend_modes": dict(blend_hist.most_common()),
        "blends": blends,
    }


def summarize_package(path):
    root = ET.parse(path).getroot()
    deps = {}
    for d in root.findall("dependencies/dependency"):
        deps[_v(d, "uid")] = (_v(d, "filename") or "").replace("sbs://", "")
    graphs = [summarize_graph(g, deps) for g in root.findall("content/graph")]
    return {"package": _v(root, "identifier"), "format": _v(root, "formatVersion"),
            "dependencies": sorted(set(deps.values())), "graphs": graphs}


def to_text(summary, top=12):
    lines = ["package %s (format %s), %d graph(s)" % (summary["package"], summary["format"], len(summary["graphs"]))]
    for g in summary["graphs"]:
        lines.append("")
        lines.append("graph %s%s: %d nodes, %d connections, longest chain %d" % (
            g["identifier"], " (%s)" % g["label"] if g["label"] else "", g["nodes"], g["connections"], g["longest_chain"]))
        if g["outputs"]:
            lines.append("  outputs: " + ", ".join("%s[%s]" % (o["identifier"], "/".join(o["usages"]) or "-") for o in g["outputs"]))
        if g["exposed_parameters"]:
            lines.append("  exposed: " + ", ".join(p["identifier"] or "?" for p in g["exposed_parameters"][:30]))
        lines.append("  most used nodes: " + ", ".join("%s x%d" % kv for kv in list(g["node_counts"].items())[:top]))
        if g["blend_modes"]:
            lines.append("  blend modes: " + ", ".join("%s x%d" % kv for kv in g["blend_modes"].items()))
    return "\n".join(lines)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("path")
    ap.add_argument("--json", action="store_true", help="print the full summary as JSON")
    args = ap.parse_args(argv)
    summary = summarize_package(args.path)
    print(json.dumps(summary, indent=1) if args.json else to_text(summary))
    return 0


if __name__ == "__main__":
    sys.exit(main())
