"""Build an SDF function graph on a 3D viewer node, through the `python` op.

Designer ships SDF function nodes (3d_sdf_cube, 3d_sdf_op_union_smooth ...) in
its 3d_functions package. A spec lists the nodes, their constant inputs and the
links between them; `build_code()` turns it into Python for Designer's `python`
op, and `build()` runs it. The spec check is offline so it can be tested.

spec = {
  "package": 0, "graph": "my_graph",          # where the 3D viewer node lives
  "viewer": "123",                            # its node id
  "property": "sdf_scene",                    # default
  "nodes": {"box": {"def": "3d_sdf_cube", "set": {"size": [1, 1, 1]}}, ...},
  "links": [["box", "cut", "sdf_1"]],         # from node, to node, input id
  "output": "cut",
}
"""
import json

# Constants become const nodes wired to the input. Float3 inputs take 3 numbers, Int3 inputs 3 integers, Float inputs one number.
KNOWN = frozenset("""3d_sdf_ground_plane 3d_sdf_cube 3d_sdf_sphere 3d_sdf_capsule 3d_sdf_cylinder
3d_sdf_cylinder_2_points 3d_sdf_ellipsoid 3d_sdf_elongated_cylinder 3d_sdf_hexagonal_prism 3d_sdf_torus
3d_sdf_infinite_plane 3d_sdf_plane 3d_sdf_pyramid 3d_sdf_pyramid_square 3d_sdf_cone 3d_sdf_capped_cone
3d_sdf_capped_cone_2_points 3d_sdf_helix 3d_sdf_capped_torus 3d_sdf_rock 3d_sdf_op_shell 3d_sdf_op_rounding
3d_sdf_op_morph 3d_sdf_op_mobius_transform 3d_sdf_op_subtraction_smooth 3d_sdf_op_subtraction
3d_sdf_op_intersection_surface 3d_sdf_op_intersection 3d_sdf_op_intersection_smooth 3d_sdf_op_union_stairs
3d_sdf_op_union_chamfer 3d_sdf_op_union 3d_sdf_op_union_smooth 3d_sdf_op_symmetry 3d_sdf_op_repeat_mirror
3d_sdf_transform_elongate 3d_sdf_transform_rotate 3d_sdf_transform_repeat 3d_sdf_transform_bend
3d_sdf_transform_twist 3d_sdf_transform_scale 3d_sdf_transform_offset 3d_sdf_transform_flip
3d_sdf_transform_rotate_p 3d_sdf_transform_offset_p set_color set_roughness set_metalness set_material""".split())


def check(spec):
    """Problems with a spec (empty list when fine)."""
    bad = []
    nodes = spec.get("nodes") or {}
    for k in ("viewer", "output"):
        if k not in spec:
            bad.append("missing %r" % k)
    for key, n in nodes.items():
        if n.get("def") not in KNOWN:
            bad.append("node %s: unknown function %r" % (key, n.get("def")))
        for pid, v in (n.get("set") or {}).items():
            if not isinstance(v, (int, float, list)) or isinstance(v, bool):
                bad.append("node %s: %s must be a number or a list of numbers" % (key, pid))
    for link in spec.get("links", []):
        if len(link) != 3 or link[0] not in nodes or link[1] not in nodes:
            bad.append("bad link %r" % (link,))
    if spec.get("output") not in nodes:
        bad.append("output %r is not a node" % spec.get("output"))
    return bad


_TEMPLATE = '''
import os
spec = json.loads(%(spec)r)
mgr = app.getPackageMgr()
lib = os.path.join(os.path.dirname(os.path.abspath(__import__("sys").executable)), "resources", "packages", "3d_functions.sbs")
libpkg = mgr.getUserPackageFromFilePath(lib)
if libpkg is None:
    libpkg = mgr.loadUserPackage(lib)
res = {r.getIdentifier(): r for r in libpkg.getChildrenResources(True)}
users = [p for p in mgr.getUserPackages() if os.path.normcase(p.getFilePath()) != os.path.normcase(lib)]
pkg = users[spec["package"]]
graph = [r for r in pkg.getChildrenResources(False) if r.getIdentifier() == spec["graph"]][0]
viewer = graph.getNodeFromId(spec["viewer"])
cat = sd.api.sdproperty.SDPropertyCategory
prop = viewer.getPropertyFromId(spec.get("property", "sdf_scene"), cat.Input)
fg = viewer.getPropertyGraph(prop)
if fg is not None and spec.get("reset", True):
    viewer.deletePropertyGraph(prop)
    fg = None
if fg is None:
    fg = viewer.newPropertyGraph(prop, "SDSBSFunctionGraph")
CONST = {"Float": "const_float1", "Float2": "const_float2", "Float3": "const_float3", "Float4": "const_float4",
         "Int": "const_int1", "Int2": "const_int2", "Int3": "const_int3", "Int4": "const_int4"}
def value(t, v):
    # A function node's inputs are connectors, so a constant is a const node
    # wired in. Setting the input's value directly hangs Designer.
    mod = getattr(sd.api, "sdvalue" + t.lower())
    cls = getattr(mod, "SDValue" + t)
    if t in ("Float", "Int"):
        return cls.sNew((float if t == "Float" else int)(v))
    base = getattr(sd.api.sdbasetypes, t.lower())
    conv = float if t.startswith("Float") else int
    return cls.sNew(base(*[conv(x) for x in v]))
ids = {}
for key, n in spec["nodes"].items():
    nd = fg.newInstanceNode(res[n["def"]])
    nd.setPosition(sd.api.sdbasetypes.float2(*n.get("pos", [len(ids) * 200, 0])))
    for pid, v in (n.get("set") or {}).items():
        p = nd.getPropertyFromId(pid, cat.Input)
        if p is None:
            raise ValueError("%%s has no input %%r" %% (n["def"], pid))
        t = type(p.getType()).__name__[6:]
        c = fg.newNode("sbs::function::" + CONST[t])
        c.setPosition(sd.api.sdbasetypes.float2(len(ids) * 200.0 - 100.0, 150.0))
        c.setInputPropertyValueFromId("__constant__", value(t, v))
        c.newPropertyConnectionFromId("unique_filter_output", nd, pid)
    ids[key] = nd
for a, b, pid in spec.get("links", []):
    ids[a].newPropertyConnectionFromId("unique_filter_output", ids[b], pid)
fg.setOutputNode(ids[spec["output"]], True)
result = {k: v.getIdentifier() for k, v in ids.items()}
'''


def build_code(spec):
    problems = check(spec)
    if problems:
        raise ValueError("SDF spec is not valid: " + "; ".join(problems))
    return "import json\n" + _TEMPLATE % {"spec": json.dumps(spec)}


def build(spec, call):
    """Run a spec through call(op, args) (for example client.call)."""
    return call("python", {"code": build_code(spec)})["result"]
