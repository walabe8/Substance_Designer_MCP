"""Operations the bridge exposes. Each returns JSON-serialisable data.

The sd API calls below are written from memory of Designer's Python API and
are guarded: each lookup degrades to None instead of raising. Verify names
against the installed Designer's API docs and tighten as you go.
"""

import contextlib
import io
import json
import os
import platform
import sys

try:
    import sd
except ImportError:  # running outside Designer (tests)
    sd = None


def _call(obj, name, *a, default=None):
    fn = getattr(obj, name, None)
    if fn is None:
        return default
    try:
        return fn(*a)
    except Exception:
        return default


def _app():
    if sd is None:
        return None
    return sd.getContext().getSDApplication()


def ping():
    app = _app()
    return {
        "in_designer": app is not None,
        "designer_version": _call(app, "getVersion") if app else None,
        "python": sys.version.split()[0],
        "platform": platform.platform(),
        "session": str(os.getpid()),
        "packages": len(_user_packages()) if app else 0,
    }


def _plain(v):
    """Turn an sd value or base type into JSON-friendly data."""
    if v is None or isinstance(v, (bool, int, float, str)):
        return v
    getter = getattr(v, "get", None)
    if getter is not None:
        try:
            return _plain(getter())
        except Exception:
            pass
    if hasattr(v, "r") and hasattr(v, "g") and hasattr(v, "b"):
        return [getattr(v, k) for k in ("r", "g", "b", "a") if hasattr(v, k)]
    if hasattr(v, "x") and hasattr(v, "y"):
        return [getattr(v, k) for k in ("x", "y", "z", "w") if hasattr(v, k)]
    return repr(v)


def _usage_names(arr):
    names = []
    for i in range(_call(arr, "getSize", default=0) or 0):
        u = _plain_usage(arr.getItem(i))
        if u:
            names.append(u)
    return names


def _plain_usage(item):
    usage = _call(item, "get") or item
    for name in ("name", "getName"):
        attr = getattr(usage, name, None)
        if attr is not None:
            return attr() if callable(attr) else attr
    return repr(usage)


def _props(obj, category):
    props = _call(obj, "getProperties", category)
    n = _call(props, "getSize", default=0) if props is not None else 0
    return [props.getItem(i) for i in range(n)]


def _readable_type(type_name):
    """Whether a property of this sd type is safe to read as a plain value.
    Arrays and structs are skipped: reading an empty array and taking its first
    item hangs Designer, and gradients are set with sd_set_gradient anyway."""
    return not any(word in type_name for word in ("Array", "Struct", "Texture", "Resource", "Node"))


def _node_params(node):
    """{parameter id: value} for the readable input parameters of a node."""
    cat = sd.api.sdproperty.SDPropertyCategory
    values = {}
    for prop in _props(node, cat.Input):
        type_name = type(_call(prop, "getType")).__name__
        if not _readable_type(type_name):
            continue
        conns = _call(node, "getPropertyConnections", prop)
        if conns is not None and (_call(conns, "getSize", default=0) or 0) > 0:
            continue  # driven by a connection, so there is no own value to show
        try:
            values[prop.getId()] = _plain(_call(node, "getPropertyValue", prop))
        except Exception:
            continue
    return values


def _node_summary(node, params=False):
    cat = sd.api.sdproperty.SDPropertyCategory
    definition = _call(node, "getDefinition")
    out = {
        "id": _call(node, "getIdentifier"),
        "definition": _call(definition, "getId") if definition else None,
        "position": str(_call(node, "getPosition")),
    }
    inputs = []
    for prop in _props(node, cat.Input):
        conns = _call(node, "getPropertyConnections", prop)
        for j in range(_call(conns, "getSize", default=0) if conns is not None else 0):
            c = conns.getItem(j)
            src = _call(c, "getInputPropertyNode")
            src_prop = _call(c, "getInputProperty")
            inputs.append({
                "input": prop.getId(),
                "from_node": _call(src, "getIdentifier") if src else None,
                "from_output": _call(src_prop, "getId") if src_prop else None,
            })
    if inputs:
        out["inputs"] = inputs
    if params:
        out["params"] = _node_params(node)
    if out["definition"] == "sbs::compositing::output":
        ann = cat.Annotation
        info = {}
        for key in ("identifier", "label", "group"):
            p = _call(node, "getPropertyFromId", key, ann)
            if p is not None:
                info[key] = _plain(_call(node, "getPropertyValue", p))
        p = _call(node, "getPropertyFromId", "usages", ann)
        if p is not None:
            info["usages"] = _usage_names(_call(node, "getPropertyValue", p))
        out["output"] = info
    return out


def _graph_params(graph):
    cat = sd.api.sdproperty.SDPropertyCategory
    params = []
    for prop in _props(graph, cat.Input):
        params.append({
            "id": prop.getId(),
            "label": _call(prop, "getLabel"),
            "value": _plain(_call(graph, "getPropertyValue", prop)),
        })
    return params


MAX_NODE_PAGE = 1000


def _is_package(pkg, index, wanted):
    """Whether the package at this index is the one asked for (index or path).
    Designer hands out a new wrapper object on every call, so compare by
    index or path, not identity."""
    if isinstance(wanted, int):
        return index == wanted
    return _call(pkg, "getFilePath") == wanted


def _page(count, offset, limit):
    """Clamp a page request. Returns (start, stop, next_offset or None)."""
    offset = max(0, int(offset or 0))
    limit = max(1, min(int(limit if limit is not None else 200), MAX_NODE_PAGE))
    start = min(offset, count)
    stop = min(count, start + limit)
    return start, stop, (stop if stop < count else None)


def _graph_summary(graph, include_nodes, node_limit, node_offset=0, summary=False, params=False):
    out = {
        "id": _call(graph, "getIdentifier"),
        "class": type(graph).__name__,
        "parameters": _graph_params(graph),
    }
    nodes = _call(graph, "getNodes", default=None)
    count = _call(nodes, "getSize", default=None) if nodes is not None else None
    out["node_count"] = count
    if summary and count:
        counts = {}
        for i in range(count):
            d = _call(_call(nodes.getItem(i), "getDefinition"), "getId")
            counts[d] = counts.get(d, 0) + 1
        out["definitions"] = dict(sorted(counts.items(), key=lambda kv: (-kv[1], kv[0])))
    if include_nodes and count:
        start, stop, nxt = _page(count, node_offset, node_limit)
        out["nodes"] = [_node_summary(nodes.getItem(i), params) for i in range(start, stop)]
        out["node_offset"] = start
        out["truncated"] = nxt is not None
        if nxt is not None:
            out["next_offset"] = nxt
    return out


def inspect(include_nodes=False, node_limit=200, node_offset=0, summary=False, package=None, graph=None, params=False):
    """List user packages and their graphs. Ask for nodes only when needed.

    Large graphs come in pages: node_limit nodes (at most 1000) starting at
    node_offset; a truncated graph reports next_offset. summary adds a count
    of nodes per definition. package (index or path) and graph (identifier)
    narrow the answer to one graph, which is the way to page through it.
    params adds each node's own parameter values (not arrays or gradients)."""
    app = _app()
    if app is None:
        return {"packages": [], "note": "not running inside Designer"}
    mgr = _call(app, "getPackageMgr")
    pkgs = _call(mgr, "getUserPackages") if mgr else None
    result = []
    size = _call(pkgs, "getSize", default=0) if pkgs is not None else 0
    if package is not None:
        _find_package(package)  # raises NotFound for a package that is not open
    for i in range(size):
        pkg = pkgs.getItem(i)
        if package is not None and not _is_package(pkg, i, package):
            continue
        entry = {
            "file": _call(pkg, "getFilePath"),
            "graphs": [],
        }
        resources = _call(pkg, "getChildrenResources", True)
        n = _call(resources, "getSize", default=0) if resources is not None else 0
        for j in range(n):
            res = resources.getItem(j)
            if hasattr(res, "getNodes"):
                if graph is not None and _call(res, "getIdentifier") != graph:
                    continue
                entry["graphs"].append(_graph_summary(res, include_nodes, node_limit, node_offset, summary, params))
        result.append(entry)
    if graph is not None and not any(e["graphs"] for e in result):
        raise NotFound("no graph %r in the selected packages" % graph)
    return {"packages": result}


def run_python(code):
    """Run code in Designer with `sd` and `app` in scope.

    Assign to `result` to return a value. Printed output is captured.
    This runs arbitrary code with the user's privileges, so the server only
    accepts requests that carry the per-session token.
    """
    scope = {"sd": sd, "app": _app(), "result": None}
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        exec(compile(code, "<sd_python>", "exec"), scope)
    value = scope.get("result")
    try:
        json.dumps(value)
    except TypeError:
        value = repr(value)
    return {"result": value, "stdout": buf.getvalue()}


# ---- build ops -----------------------------------------------------------
# These change the open package. Each takes a package selector (index in the
# user package list, or a file path) and a graph identifier.

def _user_packages():
    mgr = _call(_app(), "getPackageMgr")
    pkgs = _call(mgr, "getUserPackages")
    return [pkgs.getItem(i) for i in range(pkgs.getSize())]


class NotFound(LookupError):
    """A package, graph or node that does not exist (reported as NOT_FOUND)."""

    def __str__(self):
        return str(self.args[0]) if self.args else "not found"


def _find_package(package):
    pkgs = _user_packages()
    if package is None:
        if len(pkgs) == 1:
            return pkgs[0]
        raise ValueError("%d packages open; pass package (index or path)" % len(pkgs))
    if isinstance(package, int):
        if not 0 <= package < len(pkgs):
            raise NotFound("no open package with index %d (%d open)" % (package, len(pkgs)))
        return pkgs[package]
    for p in pkgs:
        if _call(p, "getFilePath") == package:
            return p
    raise NotFound("no open package with path %r" % package)


def _graphs(pkg):
    rs = pkg.getChildrenResources(True)
    return [rs.getItem(i) for i in range(rs.getSize()) if hasattr(rs.getItem(i), "getNodes")]


def _find_graph(package, graph):
    pkg = _find_package(package)
    graphs = _graphs(pkg)
    if graph is None:
        if len(graphs) == 1:
            return pkg, graphs[0]
        raise ValueError("pass graph identifier; have %s" % [g.getIdentifier() for g in graphs])
    for g in graphs:
        if g.getIdentifier() == graph:
            return pkg, g
    raise NotFound("no graph %r; have %s" % (graph, [g.getIdentifier() for g in graphs]))


def _find_node(g, node):
    n = g.getNodeFromId(str(node))
    if n is None:
        raise NotFound("no node with id %r" % node)
    return n


def _vector_values(suffix, value):
    """Components for a vector or colour type, as the right Python type.
    Only Int vectors (Int2, Int3...) are whole numbers; Float vectors and
    colours (ColorRGBA, ColorRGB) are floats, so 0.898 stays 0.898."""
    conv = int if suffix.startswith("Int") else float
    return [conv(x) for x in value]


def _enum_ids(prop):
    """Names of an enum property's choices, in Designer's order."""
    try:
        return [str(e.getId()) for e in prop.getType().getEnumerators()]
    except Exception:
        return []


def _make_value(prop, value):
    """Build an SDValue of the right type for prop from plain JSON data."""
    type_name = type(prop.getType()).__name__          # e.g. SDTypeFloat2
    suffix = type_name[len("SDType"):]                  # Float2
    mod = getattr(sd.api, "sdvalue" + suffix.lower())
    cls = getattr(mod, "SDValue" + suffix)
    if suffix == "Enum":
        # SDValueEnum.sFromValue / sFromValueId can block Designer for minutes.
        # An int value is accepted for an enum property and takes no time.
        if isinstance(value, str) and not value.lstrip("-").isdigit():
            raise ValueError("enum property %r takes a number, not %r; choices in order: %s"
                             % (prop.getId(), value, ", ".join(_enum_ids(prop))))
        n_choices = len(_enum_ids(prop))
        if n_choices and not 0 <= int(value) <= n_choices:
            raise ValueError("enum property %r has %d choices; %s is out of range" % (prop.getId(), n_choices, value))
        return sd.api.sdvalueint.SDValueInt.sNew(int(value))
    if suffix in ("Float", "Int", "Bool", "String"):
        conv = {"Float": float, "Int": int, "Bool": bool, "String": str}[suffix]
        return cls.sNew(conv(value))
    base = getattr(sd.api.sdbasetypes, suffix.lower(), None) or getattr(sd.api.sdbasetypes, suffix, None)
    if base is None:
        raise ValueError("unsupported property type %s" % type_name)
    return cls.sNew(base(*_vector_values(suffix, value)))


def new_package(identifier=None):
    """Create an empty unsaved user package."""
    mgr = _call(_app(), "getPackageMgr")
    pkg = mgr.newUserPackage()
    return {"package": len(_user_packages()) - 1, "file": _call(pkg, "getFilePath")}


def new_graph(package=None, identifier="graph"):
    """Create an empty compositing graph in a package."""
    pkg = _find_package(package)
    g = sd.api.SDSBSCompGraph.sNew(pkg)
    g.setIdentifier(identifier)
    return {"graph": g.getIdentifier()}


def _check_definition(definition, known_ids):
    """Refuse an unknown atomic id before it reaches Designer.

    Designer's newNode does not fail on an unknown id: it stalls the main
    thread for tens of seconds, so the id is checked first."""
    if definition in known_ids:
        return
    import difflib
    near = difflib.get_close_matches(str(definition), list(known_ids), n=5, cutoff=0.5)
    hint = "; did you mean %s?" % ", ".join(near) if near else ""
    raise ValueError("unknown node definition %r%s (find ids with node_types; "
                     "library nodes use lib::package::graph)" % (definition, hint))


def new_node(definition, package=None, graph=None, x=0, y=0):
    """Add a node. definition is an atomic id such as 'sbs::compositing::blend'
    or a library id such as 'lib::noise_perlin_noise::perlin_noise'; find ids
    with node_types. 'graph::<identifier>' instances another graph of the same
    package."""
    _, g = _find_graph(package, graph)
    if definition.startswith("lib::"):
        n = _new_library_node(g, definition)
    elif definition.startswith("graph::"):
        if definition[7:] == g.getIdentifier():
            raise ValueError("a graph cannot instance itself")
        n = g.newInstanceNode(_find_graph(package, definition[7:])[1])
    else:
        defs = g.getNodeDefinitions()
        _check_definition(definition, [defs.getItem(i).getId() for i in range(defs.getSize())])
        n = g.newNode(definition)
    if n is None:
        raise ValueError("could not create node %r" % definition)
    n.setPosition(sd.api.sdbasetypes.float2(float(x), float(y)))
    return {"node": n.getIdentifier()}


def move_node(node, x, y, package=None, graph=None):
    _, g = _find_graph(package, graph)
    _find_node(g, node).setPosition(sd.api.sdbasetypes.float2(float(x), float(y)))
    return {"node": str(node)}


def delete_node(node, package=None, graph=None):
    _, g = _find_graph(package, graph)
    g.deleteNode(_find_node(g, node))
    return {"deleted": str(node)}


def connect(from_node, to_node, from_output=None, to_input=None, package=None, graph=None):
    """Connect an output of from_node to an input of to_node.

    Defaults to the first output and first connectable input."""
    cat = sd.api.sdproperty.SDPropertyCategory
    _, g = _find_graph(package, graph)
    src = _find_node(g, from_node)
    dst = _find_node(g, to_node)
    if from_output is None:
        outs = _props(src, cat.Output)
        if not outs:
            raise ValueError("node %s has no outputs" % from_node)
        from_output = outs[0].getId()
    if to_input is None:
        ins = [p for p in _props(dst, cat.Input) if p.isConnectable()]
        if not ins:
            raise ValueError("node %s has no connectable inputs" % to_node)
        to_input = ins[0].getId()
    src.newPropertyConnectionFromId(from_output, dst, to_input)
    return {"from": [str(from_node), from_output], "to": [str(to_node), to_input]}


INHERITANCE = {"input": "RelativeToInput", "parent": "RelativeToParent", "absolute": "Absolute"}


def _inheritance(relative_to):
    """The SDPropertyInheritanceMethod name for 'input', 'parent' or 'absolute'."""
    try:
        return INHERITANCE[str(relative_to).lower()]
    except KeyError:
        raise ValueError("relative_to must be one of: input, parent, absolute")


def set_param(id, value, node=None, category="input", package=None, graph=None, relative_to=None):
    """Set a property. node=None sets a graph parameter such as $randomseed.

    category is 'input' (default) or 'annotation' (label, identifier, usages...).
    relative_to ('input', 'parent' or 'absolute') also sets how a node's size or
    format value is inherited; use 'absolute' with $outputsize (log2 values,
    [4, 4] is 16x16) to stop a cheap node following the graph's big size."""
    method = _inheritance(relative_to) if relative_to is not None else None
    if method and node is None:
        raise ValueError("relative_to applies to a node's property; pass node")
    cat = sd.api.sdproperty.SDPropertyCategory
    _, g = _find_graph(package, graph)
    target = g if node is None else _find_node(g, node)
    c = {"input": cat.Input, "annotation": cat.Annotation}[category]
    prop = target.getPropertyFromId(id, c)
    if prop is None:
        raise ValueError("no %s property %r" % (category, id))
    if method:
        # method first: Designer rewrites the value when the method changes, so set the value after
        target.setPropertyInheritanceMethod(prop, getattr(sd.api.sdproperty.SDPropertyInheritanceMethod, method))
    target.setPropertyValue(prop, _make_value(prop, value))
    out = {"id": id, "value": _plain(target.getPropertyValue(prop))}
    if method:
        out["relative_to"] = str(relative_to).lower()
    return out


def _normalize_stops(stops):
    """Check gradient stops. Each stop is [position, colour] or
    [position, colour, midpoint]; colour is one number (grey) or 3 or 4
    numbers (r, g, b[, a]) from 0 to 1. Returns [(position, (r, g, b, a), midpoint)]
    sorted by position."""
    if not isinstance(stops, (list, tuple)) or len(stops) < 2:
        raise ValueError("stops must be a list of at least two [position, colour] pairs")
    out = []
    for k, stop in enumerate(stops):
        if not isinstance(stop, (list, tuple)) or len(stop) not in (2, 3):
            raise ValueError("stop %d must be [position, colour] or [position, colour, midpoint]" % k)
        try:
            pos = float(stop[0])
            mid = float(stop[2]) if len(stop) == 3 else 0.5
            col = stop[1]
            col = [float(c) for c in col] if isinstance(col, (list, tuple)) else [float(col)]
        except (TypeError, ValueError):
            raise ValueError("stop %d has a non-numeric value" % k)
        if not 0.0 <= pos <= 1.0:
            raise ValueError("stop %d: position %s is outside 0 to 1" % (k, pos))
        if not 0.0 <= mid <= 1.0:
            raise ValueError("stop %d: midpoint %s is outside 0 to 1" % (k, mid))
        if len(col) == 1:
            col = [col[0]] * 3 + [1.0]
        elif len(col) == 3:
            col = col + [1.0]
        elif len(col) != 4:
            raise ValueError("stop %d: colour must be 1, 3 or 4 numbers" % k)
        out.append((pos, tuple(col), mid))
    return sorted(out, key=lambda s: s[0])


def set_gradient(node, stops, id="gradientrgba", package=None, graph=None):
    """Set the colour stops of a Gradient map node (or any gradient property).

    stops is a list of [position, colour] pairs, position 0 to 1 and colour a
    grey number or [r, g, b] or [r, g, b, a] from 0 to 1, for example
    [[0, [0.1, 0.1, 0.1]], [1, [0.8, 0.75, 0.7]]]. An optional third value is
    the midpoint. Replaces the existing stops."""
    parsed = _normalize_stops(stops)
    _, g = _find_graph(package, graph)
    n = _find_node(g, node)
    cat = sd.api.sdproperty.SDPropertyCategory
    prop = n.getPropertyFromId(id, cat.Input)
    if prop is None:
        raise ValueError("no input property %r on node %s" % (id, node))
    item_type = prop.getType().getItemType()
    from sd.api.sdbasetypes import ColorRGBA
    from sd.api.sdvaluearray import SDValueArray
    from sd.api.sdvaluecolorrgba import SDValueColorRGBA
    from sd.api.sdvaluefloat import SDValueFloat
    from sd.api.sdvaluestruct import SDValueStruct
    arr = SDValueArray.sNew(item_type, 0)
    for pos, col, mid in parsed:
        st = SDValueStruct.sNew(item_type)
        st.setPropertyValueFromId("value", SDValueColorRGBA.sNew(ColorRGBA(*col)))
        st.setPropertyValueFromId("position", SDValueFloat.sNew(pos))
        st.setPropertyValueFromId("midpoint", SDValueFloat.sNew(mid))
        arr.pushBack(st)
    n.setPropertyValue(prop, arr)
    return {"node": str(node), "stops": n.getPropertyValue(prop).getSize()}


# usage name -> (components, colour space) as Designer's own materials declare them
USAGE_DEFAULTS = {
    "baseColor": ("RGBA", "sRGB"), "diffuse": ("RGBA", "sRGB"), "specular": ("RGBA", "sRGB"),
    "emissive": ("RGBA", "sRGB"), "normal": ("RGBA", "linear"), "roughness": ("RGBA", "linear"),
    "metallic": ("RGBA", "linear"), "height": ("RGBA", "linear"), "ambientOcclusion": ("RGBA", "linear"),
    "opacity": ("RGBA", "linear"), "glossiness": ("RGBA", "linear"),
}


def _normalize_usages(usages):
    """[(name, components, colour space)] from names or {name, components, colorSpace} dicts."""
    if isinstance(usages, (str, dict)):
        usages = [usages]
    out = []
    for u in usages or []:
        if isinstance(u, str):
            u = {"name": u}
        if not isinstance(u, dict) or not u.get("name"):
            raise ValueError("each usage needs a name, e.g. 'baseColor'; got %r" % (u,))
        comp, space = USAGE_DEFAULTS.get(u["name"], ("RGBA", "linear"))
        out.append((str(u["name"]), str(u.get("components", comp)), str(u.get("colorSpace", space))))
    return out


def set_output(node, identifier=None, label=None, usages=None, package=None, graph=None):
    """Name an output node and tag what it holds, so exports and sbsars use the right channel.

    identifier and label are optional. usages is a list of names such as
    ["baseColor"] (or dicts with name, components, colorSpace); an empty list
    clears them. Known names get the usual components and colour space."""
    if identifier is None and label is None and usages is None:
        raise ValueError("pass identifier, label or usages")
    parsed = _normalize_usages(usages) if usages is not None else None
    _, g = _find_graph(package, graph)
    n = _find_node(g, node)
    if _call(_call(n, "getDefinition"), "getId") != "sbs::compositing::output":
        raise ValueError("node %s is not an output node" % node)
    cat = sd.api.sdproperty.SDPropertyCategory
    from sd.api.sdvaluestring import SDValueString
    for key, val in (("identifier", identifier), ("label", label)):
        if val is not None:
            n.setPropertyValue(n.getPropertyFromId(key, cat.Annotation), SDValueString.sNew(str(val)))
    if parsed is not None:
        from sd.api.sdtypeusage import SDTypeUsage
        from sd.api.sdusage import SDUsage
        from sd.api.sdvaluearray import SDValueArray
        from sd.api.sdvalueusage import SDValueUsage
        arr = SDValueArray.sNew(SDTypeUsage.sNew(), 0)
        for name, comp, space in parsed:
            arr.pushBack(SDValueUsage.sNew(SDUsage.sNew(name, comp, space)))
        n.setPropertyValue(n.getPropertyFromId("usages", cat.Annotation), arr)
    return {"node": str(node), "identifier": identifier, "label": label,
            "usages": [u[0] for u in parsed] if parsed is not None else None}


def save_package(path, package=None):
    """Save a package to path (.sbs). Never overwrites: fails if path exists."""
    import os
    if os.path.exists(path):
        raise FileExistsError("refusing to overwrite %s; save an increment" % path)
    pkg = _find_package(package)
    mgr = _call(_app(), "getPackageMgr")
    mgr.savePackageAs(pkg, path)
    return {"saved": path}


# ---- capture ---------------------------------------------------------------
# Designer only exposes textures on output nodes, so capturing an inner node
# connects it to a temporary output node, computes, saves and deletes that
# node again. The graph is left as it was found.

def _capture_dir():
    import os
    from .server import state_dir
    d = os.path.join(state_dir(), "captures")
    os.makedirs(d, exist_ok=True)
    return d


def _new_capture_path(tag):
    import os
    import time
    stamp = time.strftime("%Y%m%d_%H%M%S")
    return os.path.join(_capture_dir(), "%s_%s_%03d.png" % (tag, stamp, int(time.time() * 1000) % 1000))


def _qt():
    try:
        from PySide6 import QtCore, QtGui
    except ImportError:
        from PySide2 import QtCore, QtGui
    return QtCore, QtGui


def _first_output(node):
    cat = sd.api.sdproperty.SDPropertyCategory
    outs = _props(node, cat.Output)
    if not outs:
        raise ValueError("node %s has no outputs" % _call(node, "getIdentifier"))
    return outs[0]


def _save_texture(g, node, output_id, path, compute=True):
    """Save one node's output as a PNG at path. Returns [width, height].

    compute=False skips the graph compute, for a node that is already an
    output node of a graph that was just computed (used by the sheet capture,
    which computes once for all outputs instead of once per output)."""
    out_def = _call(_call(node, "getDefinition"), "getId")
    temp = None
    try:
        if out_def == "sbs::compositing::output":
            holder = node
        else:
            temp = g.newNode("sbs::compositing::output")
            out_id = output_id or _first_output(node).getId()
            node.newPropertyConnectionFromId(out_id, temp, "inputNodeOutput")
            holder = temp
        if compute or temp is not None:
            g.compute()
        value = holder.getPropertyValue(_first_output(holder))
        tex = value.get() if value is not None else None
        if tex is None:
            raise RuntimeError("no texture for node %s (is it connected and does it cook?)" % node.getIdentifier())
        tex.save(path)
        size = tex.getSize()
        return [int(size.x), int(size.y)]
    finally:
        if temp is not None:
            g.deleteNode(temp)


def _compose(img, mode, size, tile, QtCore, QtGui):
    """The image for mode 'single' (fit inside size) or 'tiled' (tile x tile)."""
    if mode == "single":
        return img.scaled(size, size, QtCore.Qt.KeepAspectRatio, QtCore.Qt.SmoothTransformation)
    cell = max(1, size // tile)
    small = img.scaled(cell, cell, QtCore.Qt.IgnoreAspectRatio, QtCore.Qt.SmoothTransformation)
    canvas = QtGui.QImage(cell * tile, cell * tile, QtGui.QImage.Format_RGBA8888)
    canvas.fill(0)
    painter = QtGui.QPainter(canvas)
    for ix in range(tile):
        for iy in range(tile):
            painter.drawImage(ix * cell, iy * cell, small)
    painter.end()
    return canvas


def capture(mode="single", node=None, output=None, size=512, tile=3, package=None, graph=None):
    """Render images of the graph as PNG files and return their paths.

    mode 'single': one node's output (node required).
    mode 'tiled':  one node's output repeated tile x tile, to check seams.
    mode 'sheet':  every output node of the graph in a labelled contact sheet.
    size is the longest side of the result in pixels (a tiled result is
    tile times size // tile, so it can be a little smaller).
    """
    QtCore, QtGui = _qt()
    _, g = _find_graph(package, graph)
    size = max(64, min(int(size), 4096))
    tile = max(1, min(int(tile), 8))

    if mode in ("single", "tiled"):
        if node is None:
            raise ValueError("mode %r needs a node id" % mode)
        raw = _new_capture_path("raw")
        try:
            _save_texture(g, _find_node(g, node), output, raw)
            img = QtGui.QImage(raw)
            if img.isNull():
                raise RuntimeError("Designer saved a texture that cannot be read back: %s" % raw)
            img = _compose(img, mode, size, tile, QtCore, QtGui)
        finally:
            import os
            if os.path.exists(raw):
                os.remove(raw)
        path = _new_capture_path(mode)
        img.save(path)
        return {"path": path, "width": img.width(), "height": img.height(), "mode": mode, "node": str(node)}

    if mode == "sheet":
        outs = [n for n in (g.getNodes().getItem(i) for i in range(g.getNodes().getSize()))
                if _call(_call(n, "getDefinition"), "getId") == "sbs::compositing::output"]
        if not outs:
            raise ValueError("graph has no output nodes")
        cols = min(3, len(outs))
        rows = (len(outs) + cols - 1) // cols
        cell = max(64, min(size // cols, 512))
        label_h = 22
        canvas = QtGui.QImage(cols * cell, rows * (cell + label_h), QtGui.QImage.Format_RGBA8888)
        canvas.fill(QtGui.QColor(30, 30, 30))
        painter = QtGui.QPainter(canvas)
        painter.setPen(QtGui.QColor(230, 230, 230))
        labels = []
        import os
        g.compute()  # once for every output; each _save_texture below only reads
        for k, n in enumerate(outs):
            raw = _new_capture_path("raw")
            try:
                _save_texture(g, n, None, raw, compute=False)
                # drop alpha first: a texture whose alpha is not 1 would otherwise show as the dark
                # background (a roughness map looked black for that reason)
                opaque = QtGui.QImage(raw).convertToFormat(QtGui.QImage.Format_RGB32)
                small = opaque.scaled(cell, cell, QtCore.Qt.IgnoreAspectRatio, QtCore.Qt.SmoothTransformation)
                x, y = (k % cols) * cell, (k // cols) * (cell + label_h)
                painter.drawImage(x, y, small)
            except Exception as e:  # keep going so one bad output does not hide the rest
                x, y = (k % cols) * cell, (k // cols) * (cell + label_h)
                painter.drawText(x + 4, y + 20, "error: %s" % str(e)[:40])
            finally:
                if os.path.exists(raw):
                    os.remove(raw)
            name = _plain(_call(n, "getPropertyValue", _call(n, "getPropertyFromId", "identifier", sd.api.sdproperty.SDPropertyCategory.Annotation))) or n.getIdentifier()
            labels.append(name)
            painter.drawText(x + 4, y + cell + 16, str(name))
        painter.end()
        path = _new_capture_path("sheet")
        canvas.save(path)
        return {"path": path, "width": canvas.width(), "height": canvas.height(), "mode": "sheet", "outputs": labels}

    raise ValueError("mode must be single, tiled or sheet")


# ---- export ----------------------------------------------------------------

def stepped(gen_fn):
    """Mark a generator function as an op that can run in slices.

    Called directly it runs to the end and returns the generator's return
    value, so it behaves like any other op. The job engine instead calls
    `.steps(**args)` and advances it one step at a time, so Designer's main
    thread stays free between steps, progress can be reported, and a cancel
    closes the generator, which runs its `finally` blocks. Each `yield` should
    be a tuple (done, total, message)."""
    import functools

    @functools.wraps(gen_fn)  # keeps the real signature visible
    def run(*args, **kwargs):
        gen = gen_fn(*args, **kwargs)
        try:
            while True:
                next(gen)
        except StopIteration as stop:
            return stop.value

    run.steps = gen_fn
    return run


BIT_DEPTHS = {"8": 0, "16": 1, "16f": 2, "32f": 3}
FILE_FORMATS = ("png", "tif", "exr", "tga", "hdr", "jpg")


def _safe_name(text):
    import re
    return re.sub(r"[^A-Za-z0-9_.-]+", "_", str(text)).strip("_") or "output"


def _validate_export_args(resolution, bit_depth, file_format):
    """Check export settings. Returns (resolution, log2, bit_depth, file_format)."""
    import math
    try:
        resolution = int(resolution)
    except (TypeError, ValueError):
        raise ValueError("resolution must be a whole number, got %r" % (resolution,))
    if resolution < 1 or resolution & (resolution - 1) or not 4 <= int(math.log2(resolution)) <= 13:
        raise ValueError("resolution must be a power of two from 16 to 8192, got %d" % resolution)
    bit_depth = str(bit_depth).lower()
    if bit_depth not in BIT_DEPTHS:
        raise ValueError("bit_depth must be one of %s" % sorted(BIT_DEPTHS))
    file_format = str(file_format).lower().lstrip(".")
    if file_format not in FILE_FORMATS:
        raise ValueError("file_format must be one of %s" % (FILE_FORMATS,))
    return resolution, int(math.log2(resolution)), bit_depth, file_format


def _output_nodes(g):
    nodes = g.getNodes()
    return [n for n in (nodes.getItem(i) for i in range(nodes.getSize()))
            if _call(_call(n, "getDefinition"), "getId") == "sbs::compositing::output"]


def _grouped_steps(op):
    """Decorator for a generator op that edits the graph while it runs (as
    export_textures does with size and format): everything it does, including
    the restore, becomes one entry in Edit > Undo. Closing the generator (a
    cancel) closes the group."""
    import functools

    def deco(gen_fn):
        @functools.wraps(gen_fn)
        def run(*args, **kwargs):
            with _undo_group("MCP: " + op):
                return (yield from gen_fn(*args, **kwargs))
        return run
    return deco


@stepped
@_grouped_steps("export_textures")
def export_textures(path, name=None, resolution=1024, bit_depth="16", file_format="png",
                    tile_size_cm=None, height_range_mm=None, normal_convention=None,
                    notes=None, package=None, graph=None):
    """Write every output node of a graph as an image, plus meta.json.

    path must be a new or empty folder. resolution is a power of two from 16
    to 8192. The graph's $outputsize and $format are set for the export and put
    back afterwards. tile_size_cm, height_range_mm, normal_convention and notes
    are recorded in meta.json as given; they are not computed.
    """
    import json as _json
    import os
    import time

    resolution, log2, bit_depth, file_format = _validate_export_args(resolution, bit_depth, file_format)
    if os.path.isdir(path) and os.listdir(path):
        raise FileExistsError("refusing to write into non-empty folder %s" % path)
    pkg, g = _find_graph(package, graph)
    os.makedirs(path, exist_ok=True)
    name = _safe_name(name or g.getIdentifier())
    cat = sd.api.sdproperty.SDPropertyCategory
    meth = sd.api.sdproperty.SDPropertyInheritanceMethod
    p_size = g.getPropertyFromId("$outputsize", cat.Input)
    p_fmt = g.getPropertyFromId("$format", cat.Input)
    saved = [(p, g.getPropertyInheritanceMethod(p), g.getPropertyValue(p)) for p in (p_size, p_fmt)]
    files = []
    try:
        for p in (p_size, p_fmt):
            g.setPropertyInheritanceMethod(p, meth.Absolute)
        g.setPropertyValue(p_size, sd.api.sdvalueint2.SDValueInt2.sNew(sd.api.sdbasetypes.int2(log2, log2)))
        g.setPropertyValue(p_fmt, sd.api.sdvalueint.SDValueInt.sNew(BIT_DEPTHS[bit_depth]))
        yield (0, 1, "computing")
        g.compute()
        ann = cat.Annotation
        outs = _output_nodes(g)
        for i, n in enumerate(outs):
            ident = _plain(_call(n, "getPropertyValue", _call(n, "getPropertyFromId", "identifier", ann))) or n.getIdentifier()
            usages_prop = _call(n, "getPropertyFromId", "usages", ann)
            usages = _usage_names(_call(n, "getPropertyValue", usages_prop)) if usages_prop is not None else []
            tex = n.getPropertyValue(_first_output(n)).get()
            if tex is None:
                raise RuntimeError("output %s produced no texture" % ident)
            fname = "%s_%s.%s" % (name, _safe_name(ident), file_format)
            tex.save(os.path.join(path, fname))
            size = tex.getSize()
            files.append({"file": fname, "identifier": ident, "usages": usages,
                          "width": int(size.x), "height": int(size.y), "pixel_format": str(tex.getPixelFormat())})
            yield (i + 1, len(outs), "saved " + fname)
    finally:
        for p, m, v in saved:
            g.setPropertyValue(p, v)
            g.setPropertyInheritanceMethod(p, m)

    meta = {
        "name": name,
        "graph": g.getIdentifier(),
        "package": _call(pkg, "getFilePath") or None,
        "exported": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "designer_version": _call(_app(), "getVersion"),
        "resolution": resolution,
        "bit_depth": bit_depth,
        "file_format": file_format,
        "tile_size_cm": tile_size_cm,
        "height_range_mm": height_range_mm,
        "normal_convention": normal_convention,
        "notes": notes,
        "outputs": files,
    }
    meta_path = os.path.join(path, "meta.json")
    with open(meta_path, "w") as f:
        _json.dump(meta, f, indent=2)
    return {"dir": path, "meta": meta_path, "files": [x["file"] for x in files], "resolution": resolution,
            "bit_depth": bit_depth, "file_format": file_format}


@stepped
def export_sbsar(path, package=None):
    """Cook a saved package to an .sbsar with sbscooker. path is the output folder.

    The package must already be saved as a .sbs: Designer's cooker reads the
    file on disk, so unsaved changes are not included."""
    import os
    import subprocess
    import sys
    import tempfile
    import time

    pkg = _find_package(package)
    src = _call(pkg, "getFilePath")
    if not src or not os.path.isfile(src):
        raise ValueError("package has no file on disk; save it first")
    if _call(pkg, "isModified") if hasattr(pkg, "isModified") else False:
        raise ValueError("package has unsaved changes; save it first")
    install = os.path.dirname(os.path.abspath(sys.executable))
    cooker = os.path.join(install, "sbscooker.exe" if os.name == "nt" else "sbscooker")
    if not os.path.isfile(cooker):
        raise FileNotFoundError("sbscooker not found next to Designer at %s" % install)
    alias = os.path.join(install, "resources", "packages")
    os.makedirs(path, exist_ok=True)
    cmd = [cooker, "--inputs", src, "--output-path", path, "--alias", "sbs://" + alias]
    started = time.time()
    with tempfile.TemporaryFile(mode="w+") as log:
        proc = subprocess.Popen(cmd, stdout=log, stderr=subprocess.STDOUT, text=True)
        try:
            while proc.poll() is None:
                if time.time() - started > 300:
                    raise RuntimeError("sbscooker took longer than 300 s and was stopped")
                yield (0, 1, "cooking (%.0f s)" % (time.time() - started))
                time.sleep(0.02)
        finally:
            if proc.poll() is None:  # cancelled or timed out
                proc.kill()
                proc.wait()
        log.seek(0)
        output = log.read()
    produced = sorted(f for f in os.listdir(path) if f.endswith(".sbsar"))
    if proc.returncode != 0 or not produced:
        raise RuntimeError("sbscooker failed (%s): %s" % (proc.returncode, output[-600:]))
    return {"dir": path, "sbsar": [os.path.join(path, f) for f in produced]}


# ---- node types ------------------------------------------------------------
# Two kinds of node exist. "atomic" nodes (blend, blur, levels, ...) are built
# into Designer and come from the API. "library" nodes (noises, generators,
# filters) are .sbs packages in the install's resources/packages folder; their
# labels, tags and parameter ranges are read from the XML on disk, which needs
# no Designer, and their parameter types from the API when it is there.

_ATOMIC_CACHE = None
_LIBRARY_CACHE = {"stamp": None, "entries": []}
_GRAPH_RE = None


def _library_dir():
    import os
    import sys
    override = os.environ.get("SD_MCP_LIBRARY_DIR")
    if override:
        return override if os.path.isdir(override) else None
    d = os.path.join(os.path.dirname(os.path.abspath(sys.executable)), "resources", "packages")
    return d if os.path.isdir(d) else None


def _xml_attrs(text):
    import html
    import re
    out = {}
    for key, value in re.findall(r'<(\w+) v="([^"]*)"/>', text):
        out.setdefault(key, html.unescape(value))
    return out


def _library_graphs(path):
    """[(graph id, attrs dict, xml segment)] for one .sbs file."""
    import re
    global _GRAPH_RE
    if _GRAPH_RE is None:
        _GRAPH_RE = re.compile(r'<graph><identifier v="([^"]+)"/><uid v="\d+"/><attributes>(.*?)</attributes>', re.S)
    with open(path, encoding="utf-8", errors="replace") as f:
        text = f.read()
    found = list(_GRAPH_RE.finditer(text))
    out = []
    for i, m in enumerate(found):
        end = found[i + 1].start() if i + 1 < len(found) else len(text)
        out.append((m.group(1), _xml_attrs(m.group(2)), text[m.end():end]))
    return out


def _library_index():
    import os
    d = _library_dir()
    if not d:
        return []
    names = sorted(n for n in os.listdir(d) if n.endswith(".sbs"))
    stamp = (d, len(names), os.path.getmtime(d))
    if _LIBRARY_CACHE["stamp"] == stamp:
        return _LIBRARY_CACHE["entries"]
    entries = []
    for name in names:
        stem = name[:-4]
        try:
            graphs = _library_graphs(os.path.join(d, name))
        except OSError:
            continue
        for gid, attrs, _ in graphs:
            entries.append({
                "id": "lib::%s::%s" % (stem, gid), "kind": "library", "package": stem, "graph": gid,
                "label": attrs.get("label") or gid, "category": attrs.get("category"),
                "tags": attrs.get("tags"), "author": attrs.get("author"),
                "description": attrs.get("description"),
                "hidden_in_library": attrs.get("hideInLibrary") == "1",
            })
    _LIBRARY_CACHE["stamp"] = stamp
    _LIBRARY_CACHE["entries"] = entries
    return entries


def _type_name(prop):
    return type(prop.getType()).__name__[len("SDType"):]


def _enum_options(prop):
    try:
        return [{"id": e.getId(), "label": e.getLabel()} for e in prop.getType().getEnumerators()]
    except Exception:
        return None


def _prop_info(prop, value=None):
    info = {"id": prop.getId(), "label": _call(prop, "getLabel"), "type": _type_name(prop)}
    default = _call(prop, "getDefaultValue") if value is None else value
    if default is not None:
        info["default"] = _plain(default)
    options = _enum_options(prop) if info["type"] == "Enum" else None
    if options:
        info["options"] = options
    return info


def _atomic_types():
    """Atomic node definitions, read once from Designer and kept."""
    global _ATOMIC_CACHE
    if _ATOMIC_CACHE is not None:
        return _ATOMIC_CACHE
    app = _app()
    if app is None:
        return []
    cat = sd.api.sdproperty.SDPropertyCategory
    mgr = app.getPackageMgr()
    pkg = mgr.newUserPackage()
    out = []
    try:
        g = sd.api.SDSBSCompGraph.sNew(pkg)
        defs = g.getNodeDefinitions()
        for i in range(defs.getSize()):
            d = defs.getItem(i)
            entry = {"id": d.getId(), "kind": "atomic", "label": _call(d, "getLabel"),
                     "description": _call(d, "getDescription"), "inputs": [], "outputs": [], "parameters": []}
            for prop in _props(d, cat.Input):
                if prop.getId().startswith("$"):
                    continue
                (entry["inputs"] if prop.isConnectable() else entry["parameters"]).append(_prop_info(prop))
            for prop in _props(d, cat.Output):
                entry["outputs"].append({"id": prop.getId(), "label": _call(prop, "getLabel")})
            out.append(entry)
    finally:
        mgr.unloadUserPackage(pkg)
    _ATOMIC_CACHE = out
    return out


def _score(entry, tokens, phrase):
    label = (entry.get("label") or "").lower()
    ident = entry["id"].lower()
    tags = ((entry.get("tags") or "") + " " + (entry.get("category") or "")).lower()
    desc = (entry.get("description") or "").lower()
    score = 0
    for t in tokens:
        hit = 0
        if t in label:
            hit += 30
        if t in ident:
            hit += 20
        if t in tags:
            hit += 10
        if t in desc:
            hit += 3
        if hit == 0:
            return 0
        score += hit
    if label == phrase:
        score += 100
    elif label.startswith(phrase):
        score += 40
    return score


def node_types(query=None, kind="all", category=None, limit=25, include_hidden=True):
    """Search node types by words in their id, label, tags, category or description.

    kind is 'atomic' (built in), 'library' (Designer's node library) or 'all'.
    Use the returned id with new_node. Read the full parameter list of one with
    node_type."""
    if kind not in ("all", "atomic", "library"):
        raise ValueError("kind must be all, atomic or library")
    limit = max(1, min(int(limit), 200))
    pool = []
    if kind in ("all", "atomic"):
        pool += _atomic_types()
    if kind in ("all", "library"):
        pool += _library_index()
    if category:
        pool = [e for e in pool if (e.get("category") or "").lower() == str(category).lower()]
    if not include_hidden:
        pool = [e for e in pool if not e.get("hidden_in_library")]
    phrase = (query or "").strip().lower()
    tokens = phrase.split()
    if tokens:
        scored = [(_score(e, tokens, phrase), e) for e in pool]
        ranked = [e for sc, e in sorted(scored, key=lambda x: (-x[0], (x[1].get("label") or "").lower())) if sc > 0]
    else:
        ranked = sorted(pool, key=lambda e: (e["kind"], (e.get("label") or "").lower()))
    results = []
    for e in ranked[:limit]:
        item = {k: e.get(k) for k in ("id", "kind", "label", "category", "tags", "package", "hidden_in_library") if e.get(k) is not None}
        if e.get("description"):
            item["description"] = e["description"][:160]
        results.append(item)
    categories = sorted({e["category"] for e in pool if e.get("category")})
    return {"total": len(ranked), "shown": len(results), "results": results, "library_categories": categories}


def _library_params_from_xml(segment):
    import html
    import re
    params = []
    for m in re.finditer(r'<paraminput><identifier v="([^"]+)"/>(.*?)</paraminput>', segment, re.S):
        body = m.group(2)
        attrs = _xml_attrs(body.split("<type", 1)[0])
        options = dict(re.findall(r'<option><name v="(\w+)"/><value v="([^"]*)"/></option>', body))
        item = {"id": m.group(1), "label": attrs.get("label") or m.group(1)}
        for key in ("min", "max", "step", "default"):
            if key in options:
                item[key] = html.unescape(options[key])
        if attrs.get("group"):
            item["group"] = attrs["group"]
        params.append(item)
    return params


def node_type(id):
    """Describe one node type: its inputs, outputs and parameters with defaults and ranges."""
    for entry in _atomic_types():
        if entry["id"] == id:
            return entry
    entry = next((e for e in _library_index() if e["id"] == id), None)
    if entry is None:
        raise ValueError("no node type %r; search with node_types" % id)
    import os
    graphs = _library_graphs(os.path.join(_library_dir(), entry["package"] + ".sbs"))
    segment = next(seg for gid, _, seg in graphs if gid == entry["graph"])
    detail = dict(entry)
    detail["parameters"] = _library_params_from_xml(segment)
    app = _app()
    if app is not None:  # types, enum options and current defaults need the API
        try:
            with _library_graph(entry) as graph:
                cat = sd.api.sdproperty.SDPropertyCategory
                by_id = {p["id"]: p for p in detail["parameters"]}
                for prop in _props(graph, cat.Input):
                    if prop.getId().startswith("$"):
                        continue
                    info = by_id.setdefault(prop.getId(), {"id": prop.getId(), "label": _call(prop, "getLabel")})
                    info.update({k: v for k, v in _prop_info(prop, _call(graph, "getPropertyValue", prop)).items() if k not in ("id", "label")})
                detail["parameters"] = list(by_id.values())
                detail["inputs"] = [_plain(x) for x in _array_items(_call(graph, "getInputIdentifiers"))]
                detail["outputs"] = [_plain(x) for x in _array_items(_call(graph, "getOutputIdentifiers"))]
        except Exception as exc:  # keep the XML answer rather than fail
            detail["api_note"] = "types unavailable: %s" % exc
    detail["how_to_use"] = "new_node with definition=%r" % id
    return detail


def _array_items(arr):
    if arr is None:
        return []
    return [arr.getItem(i) for i in range(_call(arr, "getSize", default=0) or 0)]


class _library_graph:
    """Context manager: the graph resource of a library node, loading its
    package for the moment if it is not already open."""

    def __init__(self, entry):
        self.entry = entry
        self.loaded_here = None

    def __enter__(self):
        import os
        path = os.path.join(_library_dir(), self.entry["package"] + ".sbs")
        mgr = _app().getPackageMgr()
        pkg = None
        try:
            pkg = mgr.getUserPackageFromFilePath(path)
        except Exception:
            pkg = None
        if pkg is None:
            pkg = mgr.loadUserPackage(path)
            self.loaded_here = pkg
        self.mgr = mgr
        for res in _graphs(pkg):
            if res.getIdentifier() == self.entry["graph"]:
                return res
        raise ValueError("graph %r not found in %s" % (self.entry["graph"], path))

    def __exit__(self, *exc):
        if self.loaded_here is not None:
            self.mgr.unloadUserPackage(self.loaded_here)


def _new_library_node(g, definition):
    entry = next((e for e in _library_index() if e["id"] == definition), None)
    if entry is None:
        raise ValueError("no library node %r; search with node_types" % definition)
    with _library_graph(entry) as resource:
        node = g.newInstanceNode(resource)
    if node is None:
        raise ValueError("could not create node %r" % definition)
    return node


# ---- compare ---------------------------------------------------------------

_POSITIONS = [["top left", "top", "top right"], ["left", "centre", "right"], ["bottom left", "bottom", "bottom right"]]


def _rgba_bytes(img):
    QtCore, QtGui = _qt()
    img = img.convertToFormat(QtGui.QImage.Format_RGBA8888)
    bits = img.constBits()
    data = bytes(bits)[: img.bytesPerLine() * img.height()]
    return img.width(), img.height(), img.bytesPerLine(), data


def _load_scaled(path, w, h):
    QtCore, QtGui = _qt()
    img = QtGui.QImage(path)
    if img.isNull():
        raise ValueError("cannot read image %s" % path)
    return img, img.scaled(w, h, QtCore.Qt.IgnoreAspectRatio, QtCore.Qt.SmoothTransformation)


def _lum(r, g, b):
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def _analyze_rgba(dr, bpl_r, dc, bpl_c, aw, ah):
    """Pure maths of compare: two RGBA8 buffers of aw by ah pixels.

    Returns (metrics dict, heat map as RGBA bytes). The metrics carry the
    numbers and up to three largest differences in plain words.
    """
    n = aw * ah
    sum_r = [0.0] * 3
    sum_c = [0.0] * 3
    abs_d = [0.0] * 3
    sq_d = 0.0
    lum_r = lum_c = lum_r2 = lum_c2 = 0.0
    grad_r = grad_c = 0.0
    gx, gy = 4, 4
    cell_abs = [[0.0] * gx for _ in range(gy)]
    cell_sgn = [[0.0] * gx for _ in range(gy)]
    cell_n = [[0] * gx for _ in range(gy)]
    heat = bytearray(aw * ah * 4)
    for y in range(ah):
        row_r = y * bpl_r
        row_c = y * bpl_c
        prev_lr = prev_lc = None
        cy = min(gy - 1, y * gy // ah)
        for x in range(aw):
            i = row_r + x * 4
            j = row_c + x * 4
            r1, g1, b1 = dr[i], dr[i + 1], dr[i + 2]
            r2, g2, b2 = dc[j], dc[j + 1], dc[j + 2]
            sum_r[0] += r1; sum_r[1] += g1; sum_r[2] += b1
            sum_c[0] += r2; sum_c[1] += g2; sum_c[2] += b2
            d0, d1, d2 = abs(r2 - r1), abs(g2 - g1), abs(b2 - b1)
            abs_d[0] += d0; abs_d[1] += d1; abs_d[2] += d2
            sq_d += d0 * d0 + d1 * d1 + d2 * d2
            l1 = _lum(r1, g1, b1)
            l2 = _lum(r2, g2, b2)
            lum_r += l1; lum_c += l2; lum_r2 += l1 * l1; lum_c2 += l2 * l2
            if prev_lr is not None:
                grad_r += abs(l1 - prev_lr)
                grad_c += abs(l2 - prev_lc)
            prev_lr, prev_lc = l1, l2
            cx = min(gx - 1, x * gx // aw)
            cell_abs[cy][cx] += (d0 + d1 + d2) / 3.0
            cell_sgn[cy][cx] += l2 - l1
            cell_n[cy][cx] += 1
            m = (d0 + d1 + d2) / 3.0
            k = (y * aw + x) * 4
            heat[k] = min(255, int(m * 4))
            heat[k + 1] = min(255, int(max(0, m * 4 - 255)))
            heat[k + 2] = 0
            heat[k + 3] = 255
    mean_r = [v / n for v in sum_r]
    mean_c = [v / n for v in sum_c]
    mad = [v / n for v in abs_d]
    rmse = (sq_d / (3.0 * n)) ** 0.5
    ml_r, ml_c = lum_r / n, lum_c / n
    sd_r = max(0.0, lum_r2 / n - ml_r * ml_r) ** 0.5
    sd_c = max(0.0, lum_c2 / n - ml_c * ml_c) ** 0.5
    gr, gc = grad_r / n, grad_c / n

    findings = []  # (score, text)
    dl = (ml_c - ml_r) / 255.0 * 100.0
    if abs(dl) >= 2:
        findings.append((abs(dl) / 100.0, "Overall brightness: the candidate is %s by %.0f%% of the full range." % ("lighter" if dl > 0 else "darker", abs(dl))))
    if sd_r > 1 and abs(sd_c / sd_r - 1) >= 0.15:
        findings.append((abs(sd_c / sd_r - 1) * 0.5, "Contrast: the candidate has %s tonal spread (%.0f%% of the reference)." % ("more" if sd_c > sd_r else "less", 100.0 * sd_c / sd_r)))
    for k, name in enumerate(("red", "green", "blue")):
        dk = (mean_c[k] - mean_r[k]) - (ml_c - ml_r)
        if abs(dk) >= 6:
            findings.append((abs(dk) / 255.0 * 2, "Colour: the candidate has %s %s than the reference (%.0f levels, after brightness)." % ("more" if dk > 0 else "less", name, abs(dk))))
    if gr > 0.5 and abs(gc / gr - 1) >= 0.3:
        findings.append((abs(gc / gr - 1) * 0.3, "Fine detail: the candidate has %s pixel-to-pixel variation (%.0f%% of the reference)." % ("more" if gc > gr else "less", 100.0 * gc / gr)))
    cells = []
    for cy in range(gy):
        for cx in range(gx):
            cnt = max(1, cell_n[cy][cx])
            cells.append((cell_abs[cy][cx] / cnt, cell_sgn[cy][cx] / cnt, cy, cx))
    cells.sort(reverse=True)
    for mean_abs, sgn, cy, cx in cells[:3]:
        if mean_abs >= 8:
            pos = _POSITIONS[min(2, cy * 3 // gy)][min(2, cx * 3 // gx)]
            findings.append((mean_abs / 255.0, "Region: the %s of the image differs by %.0f levels on average, and the candidate is %s there." % (pos, mean_abs, "lighter" if sgn > 0 else "darker")))
    findings.sort(reverse=True)
    top = [t for _, t in findings[:3]]
    metrics = {
        "analysis_size": [aw, ah],
        "mean_rgb_reference": [round(v, 1) for v in mean_r],
        "mean_rgb_candidate": [round(v, 1) for v in mean_c],
        "mean_abs_diff_rgb": [round(v, 2) for v in mad],
        "mean_abs_diff": round(sum(mad) / 3.0, 2),
        "rmse": round(rmse, 2),
        "luminance_mean": [round(ml_r, 1), round(ml_c, 1)],
        "luminance_std": [round(sd_r, 1), round(sd_c, 1)],
        "detail_ratio_candidate_to_reference": round(gc / gr, 3) if gr > 0 else None,
        "largest_differences": top or ["No difference above the reporting thresholds."],
    }
    return metrics, bytes(heat)


def compare(reference, candidate=None, node=None, output=None, size=512, out_dir=None, package=None, graph=None):
    """Put a candidate image beside a reference and measure the differences.

    candidate is an image path, or give node (with package and graph) to
    render that node's output first. Writes a folder with reference.png,
    candidate.png, diff.png, sheet.png and metrics.json, and returns the
    numbers plus the three largest differences in plain words.
    Images are compared as 8-bit sRGB values after scaling to a common size,
    so this judges look, not physical accuracy.
    """
    import json as _json
    import os
    import time

    QtCore, QtGui = _qt()
    size = max(64, min(int(size), 2048))
    temp_candidate = None
    if candidate is None:
        if node is None:
            raise ValueError("give candidate (a path) or node")
        _, g = _find_graph(package, graph)
        candidate = _new_capture_path("cand")
        temp_candidate = candidate
        _save_texture(g, _find_node(g, node), output, candidate)

    ref_full = QtGui.QImage(reference)
    if ref_full.isNull():
        raise ValueError("cannot read reference %s" % reference)
    scale = min(1.0, float(size) / max(ref_full.width(), ref_full.height()))
    w = max(8, int(round(ref_full.width() * scale)))
    h = max(8, int(round(ref_full.height() * scale)))
    # Analysis runs on a smaller copy to keep the pure-Python loops quick.
    aw, ah = (w, h) if max(w, h) <= 256 else (max(8, w * 256 // max(w, h)), max(8, h * 256 // max(w, h)))
    ref_img, ref_a = _load_scaled(reference, aw, ah)
    cand_img, cand_a = _load_scaled(candidate, aw, ah)
    cand_full = QtGui.QImage(candidate)
    aspect_note = None
    if abs((cand_full.width() / float(cand_full.height())) - (ref_full.width() / float(ref_full.height()))) > 0.05:
        aspect_note = "candidate and reference have different aspect ratios; the candidate was stretched to match"

    _, _, bpl_r, dr = _rgba_bytes(ref_a)
    _, _, bpl_c, dc = _rgba_bytes(cand_a)
    metrics, heat = _analyze_rgba(dr, bpl_r, dc, bpl_c, aw, ah)
    if aspect_note:
        metrics["largest_differences"] = [t for t in metrics["largest_differences"] if not t.startswith("No difference")] + [aspect_note]

    out_dir = out_dir or os.path.join(_capture_dir(), "compare_" + time.strftime("%Y%m%d_%H%M%S"))
    os.makedirs(out_dir, exist_ok=True)
    ref_view = ref_full.scaled(w, h, QtCore.Qt.IgnoreAspectRatio, QtCore.Qt.SmoothTransformation)
    cand_view = QtGui.QImage(candidate).scaled(w, h, QtCore.Qt.IgnoreAspectRatio, QtCore.Qt.SmoothTransformation)
    diff_small = QtGui.QImage(heat, aw, ah, aw * 4, QtGui.QImage.Format_RGBA8888).copy()
    diff_view = diff_small.scaled(w, h, QtCore.Qt.IgnoreAspectRatio, QtCore.Qt.FastTransformation)
    ref_view.save(os.path.join(out_dir, "reference.png"))
    cand_view.save(os.path.join(out_dir, "candidate.png"))
    diff_view.save(os.path.join(out_dir, "diff.png"))
    label_h = 22
    sheet = QtGui.QImage(w * 3, h + label_h, QtGui.QImage.Format_RGBA8888)
    sheet.fill(QtGui.QColor(30, 30, 30))
    painter = QtGui.QPainter(sheet)
    painter.setPen(QtGui.QColor(230, 230, 230))
    for k, (view, label) in enumerate(((ref_view, "reference"), (cand_view, "candidate"), (diff_view, "difference (brighter = larger)"))):
        painter.drawImage(k * w, 0, view)
        painter.drawText(k * w + 4, h + 16, label)
    painter.end()
    sheet_path = os.path.join(out_dir, "sheet.png")
    sheet.save(sheet_path)
    if temp_candidate is not None:
        # The rendered candidate was only an intermediate; candidate.png in out_dir is its copy.
        if os.path.exists(temp_candidate):
            os.remove(temp_candidate)
        candidate = os.path.join(out_dir, "candidate.png")
    with open(os.path.join(out_dir, "metrics.json"), "w") as f:
        _json.dump(dict(metrics, reference=reference, candidate=candidate), f, indent=2)
    return dict(metrics, dir=out_dir, path=sheet_path)


# ---- undo ------------------------------------------------------------------
# Designer's SDHistoryUtils.UndoGroup turns everything inside it into one entry
# in Edit > Undo, so one tool call is one undo step with a readable name.

UNDOABLE = ("python", "new_package", "new_graph", "new_node", "move_node", "delete_node", "connect", "set_param",
             "set_gradient", "set_output")


def _undo_group(label):
    """A context manager that groups edits into one named undo step.
    Falls back to doing nothing outside Designer or if the API is missing."""
    try:
        from sd.api.sdhistoryutils import SDHistoryUtils
        return SDHistoryUtils.UndoGroup(label)
    except Exception:
        return contextlib.nullcontext()


def _undoable(op, fn):
    import functools

    @functools.wraps(fn)  # keeps the real signature visible to the tool checks
    def run(*args, **kwargs):
        with _undo_group("MCP: " + op):
            return fn(*args, **kwargs)
    return run


OPS = {
    "ping": ping,
    "inspect": inspect,
    "python": run_python,
    "new_package": new_package,
    "new_graph": new_graph,
    "new_node": new_node,
    "move_node": move_node,
    "delete_node": delete_node,
    "connect": connect,
    "set_param": set_param,
    "set_gradient": set_gradient,
    "set_output": set_output,
    "save_package": save_package,
    "capture": capture,
    "export_textures": export_textures,
    "export_sbsar": export_sbsar,
    "compare": compare,
    "node_types": node_types,
    "node_type": node_type,
}

for _op in UNDOABLE:
    OPS[_op] = _undoable(_op, OPS[_op])
