"""Acceptance run against a live Designer with the bridge installed.

Creates a scratch package (left unsaved in Designer), builds, captures, exports,
saves and runs a job. Run: python scripts/acceptance.py
"""
import sys, json, os, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
from sd_mcp.client import call, BridgeError
results = []
def step(name, op, args=None, expect_err=None, **kw):
    t = time.time()
    try:
        r = call(op, args or {}, timeout_s=40, **kw)
        ok = expect_err is None
        results.append((name, ok))
        print("OK  " if ok else "FAIL", name, "%.1fs" % (time.time()-t), json.dumps(r, default=str)[:260], flush=True)
        return r
    except BridgeError as e:
        code = getattr(e, "code", None)
        ok = expect_err is not None and code == expect_err
        results.append((name, ok))
        print("OK  " if ok else "FAIL", name, "%.1fs" % (time.time()-t), code, str(e)[:250], flush=True)
    except Exception as e:
        results.append((name, False)); print("FAIL", name, "%.1fs" % (time.time()-t), repr(e)[:250], flush=True)

import tempfile
OUT = tempfile.mkdtemp(prefix="sd_acc_")
GR = "acc_graph"
PK = step("new_package", "new_package")["package"]
step("new_graph", "new_graph", {"package": PK, "identifier": GR})
step("ping","ping")
step("bad definition","new_node",{"definition":"sbs::compositing::perlin_noise","package":PK,"graph":GR},expect_err="INVALID")
step("unknown op","nope",expect_err="UNKNOWN_OP")
u = step("new uniform","new_node",{"definition":"sbs::compositing::uniform","package":PK,"graph":GR,"x":0,"y":0})
l = step("new levels","new_node",{"definition":"sbs::compositing::levels","package":PK,"graph":GR,"x":200,"y":0})
o = step("new output","new_node",{"definition":"sbs::compositing::output","package":PK,"graph":GR,"x":400,"y":0})
step("connect","connect",{"from_node":u["node"],"to_node":l["node"],"package":PK,"graph":GR})
step("connect out","connect",{"from_node":l["node"],"to_node":o["node"],"package":PK,"graph":GR})
step("move","move_node",{"node":u["node"],"x":-50,"y":40,"package":PK,"graph":GR})
step("set_param bad node","set_param",{"id":"x","value":1,"node":"999","package":PK,"graph":GR},expect_err="NOT_FOUND")  # needs a bridge restarted after the NOT_FOUND change
step("node_types search","node_types",{"query":"perlin","limit":3})
step("node_type atomic","node_type",{"id":"sbs::compositing::levels"})
step("inspect nodes","inspect",{"include_nodes":True})
step("capture single","capture",{"mode":"single","node":l["node"],"size":256,"package":PK,"graph":GR})
step("capture tiled","capture",{"mode":"tiled","node":l["node"],"size":128,"package":PK,"graph":GR})
step("export_textures","export_textures",{"path":OUT,"name":"acc","resolution":256,"bit_depth":"8","file_format":"png","package":PK,"graph":GR})
step("save","save_package",{"path":OUT+"/acc.sbs","package":PK})
step("export_sbsar","export_sbsar",{"path":OUT+"/acc.sbsar","package":PK})
j = step("job start","jobs",{"action":"start","target":"export_textures","args":{"path":OUT+"/job","resolution":256,"bit_depth":"8","file_format":"png","package":PK,"graph":GR}})
if j: step("job wait","jobs",{"action":"wait","job":j.get("job"),"for_s":30})
# instancing one graph inside another (same package)
step("new inner graph","new_graph",{"package":PK,"identifier":"acc_inner"})
iu = step("inner uniform","new_node",{"definition":"sbs::compositing::uniform","package":PK,"graph":"acc_inner"})
io = step("inner output","new_node",{"definition":"sbs::compositing::output","package":PK,"graph":"acc_inner"})
if iu and io: step("inner connect","connect",{"from_node":iu["node"],"to_node":io["node"],"package":PK,"graph":"acc_inner"})
inst = step("instance graph","new_node",{"definition":"graph::acc_inner","package":PK,"graph":GR,"x":0,"y":200})
step("instance self refused","new_node",{"definition":"graph::"+GR,"package":PK,"graph":GR},expect_err="INVALID")
if inst: step("capture instance","capture",{"mode":"single","node":inst["node"],"size":64,"package":PK,"graph":GR})
step("delete node","delete_node",{"node":u["node"],"package":PK,"graph":GR})
print("OUT", OUT)
print("DONE", sum(ok for _,ok in results), "/", len(results), flush=True)
for n,ok in results:
    if not ok: print("FAILED:", n)
