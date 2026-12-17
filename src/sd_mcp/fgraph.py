"""Build a Pixel processor function graph from a small expression tree.

The bridge has no function-graph tool, but the `python` op can build one
(see docs/setups/sdf_graphs.md). This module keeps the expression in plain
Python, turns it into a plan (a list of function nodes and their links), and
sends the plan to Designer with one generic interpreter, so the node-making
code is written once and the plan can be tested without Designer.

A study helper: it is meant for small SDF/maths kernels, not whole materials.
"""

import json

PREFIX = "sbs::function::"


class Builder:
    """Collects function nodes. Every method returns an int node ref."""

    def __init__(self):
        self.nodes = []  # {"id", "def", "const": [kind, value] or None, "in": {input: ref}}

    def _add(self, definition, inputs=None, const=None):
        self.nodes.append({"id": len(self.nodes), "def": definition, "in": dict(inputs or {}), "const": const})
        return len(self.nodes) - 1

    # leaves
    def pos(self):
        return self._add("get_float2", const=["string", "$pos"])

    def f(self, x):
        return self._add("const_float1", const=["float", float(x)])

    def f2(self, x, y):
        return self._add("const_float2", const=["float2", [float(x), float(y)]])

    # arithmetic (component-wise on vectors)
    def _bin(self, name, a, b):
        return self._add(name, {"a": a, "b": b})

    def add(self, a, b): return self._bin("add", a, b)
    def sub(self, a, b): return self._bin("sub", a, b)
    def mul(self, a, b): return self._bin("mul", a, b)
    def div(self, a, b): return self._bin("div", a, b)
    def minimum(self, a, b): return self._bin("min", a, b)
    def maximum(self, a, b): return self._bin("max", a, b)
    def dot(self, a, b): return self._bin("dot", a, b)
    def neg(self, a): return self._add("neg", {"a": a})
    def abs(self, a): return self._add("abs", {"a": a})
    def sqrt(self, a): return self._add("sqrt", {"a": a})

    def mulscalar(self, a, s):
        # The library's `mulscalar` node returned 0 in live captures; plain `mul` works on floats.
        return self.mul(a, s)

    def lerp(self, a, b, x):
        return self._add("lerp", {"a": a, "b": b, "x": x})

    def comp(self, v, index):
        """One component of a vector (0 = x, 1 = y)."""
        return self._add("swizzle1", {"vector": v}, const=["int", int(index)])

    def vec2(self, x, y):
        return self._add("vector2", {"componentsin": x, "componentslast": y})

    def length(self, v):
        return self.sqrt(self.dot(v, v))

    def clamp01(self, a):
        return self.minimum(self.maximum(a, self.f(0.0)), self.f(1.0))

    # variables and loops (function graph "set", "get_float1", "sequence", "while")
    def set_var(self, name, value):
        return self._add("set", {"value": value}, const=["string", name])

    def get_var(self, name):
        return self._add("get_float1", const=["string", name])

    def seq(self, first, last):
        """Run `first`, then `last`; the value is `last`'s."""
        return self._add("sequence", {"seqin": first, "seqlast": last})

    def less(self, a, b): return self._bin("lr", a, b)
    def greater(self, a, b): return self._bin("gt", a, b)
    def both(self, a, b): return self._bin("and", a, b)

    def loop(self, init, cond, body, max_iter):
        return self._add("while", {"init": init, "cond": cond, "loop": body}, const=["int", int(max_iter)])

    def f3(self, x, y, z):
        return self._add("const_float3", const=["float3", [float(x), float(y), float(z)]])

    def vec3(self, v2, z):
        return self._add("vector3", {"componentsin": v2, "componentslast": z})

    def sample(self, pos):
        """Luminance (float) of the Pixel processor's input image at pos (float2).

        Its `__constant__` is a float2 (reads back as "x: 0, y: 0"), not an input index:
        setting an int there stalled Designer, so it is left at its default."""
        return self._add("samplelum", {"pos": pos})

    def cos(self, a): return self._add("cos", {"a": a})
    def sin(self, a): return self._add("sin", {"a": a})

    def gray_rgba(self, v):
        """Grey float4 with alpha 1 from a float (the Pixel processor needs a float4)."""
        v2 = self.vec2(v, v)
        v3 = self._add("vector3", {"componentsin": v2, "componentslast": v})
        return self._add("vector4", {"componentsin": v3, "componentslast": self.f(1.0)})

    def plan(self, out):
        return {"nodes": self.nodes, "out": out}


# 2D signed distance shapes: negative inside, zero on the edge, positive outside.

def circle(b, c, r):
    return b.sub(b.length(b.sub(b.pos(), b.f2(*c))), b.f(r))


def _box_q(b, c, half):
    return b.sub(b.abs(b.sub(b.pos(), b.f2(*c))), b.f2(*half))


def box(b, c, half, rounding=0.0):
    """Box with half sizes `half` around c; `rounding` shrinks the box and rounds the corners
    by that radius, so the outer size stays the same."""
    q = _box_q(b, c, (half[0] - rounding, half[1] - rounding)) if rounding else _box_q(b, c, half)
    outside = b.length(b.maximum(q, b.f2(0.0, 0.0)))
    inside = b.minimum(b.maximum(b.comp(q, 0), b.comp(q, 1)), b.f(0.0))
    d = b.add(outside, inside)
    return b.sub(d, b.f(rounding)) if rounding else d


def union(b, a, c):
    return b.minimum(a, c)


def intersect(b, a, c):
    return b.maximum(a, c)


def subtract(b, a, c):
    """a with c cut out."""
    return b.maximum(a, b.neg(c))


def smooth_union(b, a, c, k):
    """Polynomial smooth minimum with blend width k."""
    h = b.clamp01(b.add(b.f(0.5), b.mulscalar(b.div(b.sub(c, a), b.f(1.0)), b.f(0.5 / k))))
    mixed = b.lerp(c, a, h)
    return b.sub(mixed, b.mulscalar(b.mul(h, b.sub(b.f(1.0), h)), b.f(k)))


def height_from_distance(b, d, scale=4.0):
    """Grey 0..1 with 0.5 on the edge, rising inside: clamp(0.5 - d * scale)."""
    return b.gray_rgba(b.clamp01(b.sub(b.f(0.5), b.mulscalar(d, b.f(scale)))))


def iterated_warp(b, steps=8, strength=0.03, turns=2.0):
    """Feedback map: p -> p + strength * (cos a, sin a) with a = 2 pi * turns * sample(p).

    Returns the final position (float2). Each pass reads the input image at the moved point,
    so the image bends the positions that read it (a dynamical-system look)."""
    p = b.pos()
    for _ in range(steps):
        a = b.mul(b.sample(p), b.f(6.2831853 * turns))
        p = b.add(p, b.mul(b.vec2(b.cos(a), b.sin(a)), b.vec2(b.f(strength), b.f(strength))))
    return p


def julia_trap(b, c=(-0.8, 0.156), iters=20, view=3.0, gain=1.5):
    """Julia set orbit trap: iterate z -> z^2 + c from z0 = view * (pos - 0.5) and keep the
    smallest |z| seen. Returns a float in 0..1 (bright where an orbit passes near the origin).
    Unrolled (no `while`), about 17 function nodes per iteration."""
    z0 = b.mul(b.sub(b.pos(), b.f2(0.5, 0.5)), b.f2(view, view))
    x, y = b.comp(z0, 0), b.comp(z0, 1)
    cx, cy = b.f(c[0]), b.f(c[1])
    trap = b.add(b.mul(x, x), b.mul(y, y))
    for _ in range(iters):
        nx = b.add(b.sub(b.mul(x, x), b.mul(y, y)), cx)
        ny = b.add(b.mul(b.mul(x, y), b.f(2.0)), cy)
        x, y = nx, ny
        trap = b.minimum(trap, b.add(b.mul(x, x), b.mul(y, y)))
    return b.sub(b.f(1.0), b.clamp01(b.mul(b.sqrt(trap), b.f(gain))))


# 3D signed distance shapes, for a ray that starts at (u, v, 0) and travels along +z.
# `p` is a float3 node; build it with point3().

def point3(b, var="t"):
    return b.vec3(b.pos(), b.get_var(var))


def sphere3(b, p, c, r):
    return b.sub(b.length(b.sub(p, b.f3(*c))), b.f(r))


def box3(b, p, c, half, rounding=0.0):
    h = tuple(x - rounding for x in half)
    q = b.sub(b.abs(b.sub(p, b.f3(*c))), b.f3(*h))
    outside = b.length(b.maximum(q, b.f3(0.0, 0.0, 0.0)))
    m = b.maximum(b.maximum(b.comp(q, 0), b.comp(q, 1)), b.comp(q, 2))
    d = b.add(outside, b.minimum(m, b.f(0.0)))
    return b.sub(d, b.f(rounding)) if rounding else d


def march_depth(b, scene, steps=16, eps=0.004, far=1.0):
    """Sphere-trace `scene(b, p)` (returns a distance node) with `steps` unrolled steps.

    The function graph's `while` node did not run in live checks, so the loop is unrolled:
    each step sets t = t + distance(p(t)). Returns a float: 1 - t where the ray hit, else 0.
    """
    chain = b.set_var("t", b.f(0.0))
    for _ in range(steps):
        d = scene(b, point3(b))
        step = b.set_var("t", b.add(b.get_var("t"), d))
        chain = b.seq(chain, step)
    final = scene(b, point3(b))
    hit = b.less(b.abs(final), b.f(eps))
    depth = b.clamp01(b.sub(b.f(far), b.get_var("t")))
    return b.seq(chain, b._add("ifelse", {"condition": hit, "ifpath": depth, "elsepath": b.f(0.0)}))


# Interpreter that runs inside Designer through the `python` op.
_INTERPRETER = r'''
import json as _json
from sd.api.sdvaluefloat import SDValueFloat
from sd.api.sdvaluefloat2 import SDValueFloat2
from sd.api.sdvaluefloat3 import SDValueFloat3
from sd.api.sdvalueint import SDValueInt
from sd.api.sdvaluebool import SDValueBool
from sd.api.sdvaluestring import SDValueString
from sd.api.sdbasetypes import float2, float3
_plan = _json.loads(PLAN)
_C = sd.api.sdproperty.SDPropertyCategory
_mgr = app.getPackageMgr()
_pk = _mgr.getUserPackages().getItem(PACKAGE)
_g = _pk.findResourceFromUrl(GRAPH)
_n = None
for _i in range(_g.getNodes().getSize()):
    _x = _g.getNodes().getItem(_i)
    if _x.getIdentifier() == NODE:
        _n = _x
assert _n is not None, "node not found"
_prop = _n.getPropertyFromId("perpixel", _C.Input)
_fg = _n.getPropertyGraph(_prop) or _n.newPropertyGraph(_prop, "SDSBSFunctionGraph")
for _old in [_o for _o in _fg.getNodes()]:
    _fg.deleteNode(_old)
_made = {}
for _s in _plan["nodes"]:
    _nd = _fg.newNode("sbs::function::" + _s["def"])
    _made[_s["id"]] = _nd
    if _s["const"]:
        _kind, _val = _s["const"]
        _v = {"float": lambda v: SDValueFloat.sNew(v), "int": lambda v: SDValueInt.sNew(v),
              "string": lambda v: SDValueString.sNew(v), "bool": lambda v: SDValueBool.sNew(v),
              "float2": lambda v: SDValueFloat2.sNew(float2(v[0], v[1])),
              "float3": lambda v: SDValueFloat3.sNew(float3(v[0], v[1], v[2]))}[_kind](_val)
        _nd.setInputPropertyValueFromId("__constant__", _v)
for _s in _plan["nodes"]:
    for _inp, _src in _s["in"].items():
        _made[_src].newPropertyConnectionFromId("unique_filter_output", _made[_s["id"]], _inp)
_fg.setOutputNode(_made[_plan["out"]], True)
result = len(_plan["nodes"])
'''


def code(plan, package, graph, node):
    """Python source for the bridge `python` op that installs the plan on a Pixel processor node."""
    header = "PLAN = %r\nPACKAGE = %r\nGRAPH = %r\nNODE = %r\n" % (json.dumps(plan), int(package), graph, str(node))
    return header + _INTERPRETER


def install(call, plan, package, graph, node, timeout_s=60):
    """Run the plan in Designer. `call` is sd_mcp.client.call. Returns the node count."""
    r = call("python", {"code": code(plan, package, graph, node)}, timeout_s=timeout_s, wait_s=timeout_s)
    return r["result"]
