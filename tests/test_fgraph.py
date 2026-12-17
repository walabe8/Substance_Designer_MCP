import json
import unittest

from sd_mcp import fgraph


class PlanTests(unittest.TestCase):
    def test_circle_plan_is_wired(self):
        b = fgraph.Builder()
        out = fgraph.height_from_distance(b, fgraph.circle(b, (0.5, 0.5), 0.3))
        plan = b.plan(out)
        ids = {n["id"] for n in plan["nodes"]}
        for n in plan["nodes"]:
            for src in n["in"].values():
                self.assertIn(src, ids)
                self.assertLess(src, n["id"])  # built in order, no forward links
        self.assertEqual(plan["nodes"][out]["def"], "vector4")

    def test_all_shapes_build(self):
        b = fgraph.Builder()
        a = fgraph.circle(b, (0.4, 0.5), 0.2)
        c = fgraph.box(b, (0.6, 0.5), (0.15, 0.1), rounding=0.05)
        d = fgraph.smooth_union(b, a, c, 0.1)
        d = fgraph.subtract(b, d, fgraph.box(b, (0.5, 0.5), (0.05, 0.05)))
        d = fgraph.intersect(b, d, fgraph.circle(b, (0.5, 0.5), 0.45))
        plan = b.plan(fgraph.height_from_distance(b, fgraph.union(b, d, a)))
        json.dumps(plan)

    def test_march_depth_plan(self):
        b = fgraph.Builder()

        def scene(b, p):
            return b.minimum(fgraph.sphere3(b, p, (0.4, 0.5, 0.5), 0.2),
                             fgraph.box3(b, p, (0.6, 0.5, 0.5), (0.1, 0.1, 0.1), rounding=0.02))

        out = fgraph.march_depth(b, scene, steps=3)
        plan = b.plan(b.gray_rgba(out))
        defs = [n["def"] for n in plan["nodes"]]
        self.assertEqual(defs.count("set"), 4)  # t = 0 and three steps
        self.assertNotIn("while", defs)  # the while node did not run live
        ids = {n["id"] for n in plan["nodes"]}
        for n in plan["nodes"]:
            for src in n["in"].values():
                self.assertIn(src, ids)
        compile(fgraph.code(plan, 0, "g", "1"), "<fgraph>", "exec")

    def test_iterated_warp_samples_without_constant(self):
        b = fgraph.Builder()
        out = b.sample(fgraph.iterated_warp(b, steps=4))
        plan = b.plan(b.gray_rgba(out))
        samples = [n for n in plan["nodes"] if n["def"] == "samplelum"]
        self.assertEqual(len(samples), 5)
        # a samplelum constant is a float2; an int there stalled Designer
        self.assertTrue(all(n["const"] is None for n in samples))

    def test_julia_trap_plan(self):
        b = fgraph.Builder()
        plan = b.plan(b.gray_rgba(fgraph.julia_trap(b, iters=5)))
        self.assertEqual(len([n for n in plan["nodes"] if n["def"] == "min"]), 5 + 1)  # one per iteration + clamp01
        compile(fgraph.code(plan, 0, "g", "1"), "<fgraph>", "exec")

    def test_code_compiles_and_embeds_plan(self):
        b = fgraph.Builder()
        plan = b.plan(fgraph.height_from_distance(b, fgraph.circle(b, (0.5, 0.5), 0.3)))
        src = fgraph.code(plan, 1, "pp", "123")
        compile(src, "<fgraph>", "exec")
        self.assertIn("PACKAGE = 1", src)

    def test_install_sends_python_op(self):
        sent = []

        def fake(op, args, **kw):
            sent.append((op, args))
            return {"result": 5}

        b = fgraph.Builder()
        plan = b.plan(b.gray_rgba(b.f(0.5)))
        self.assertEqual(fgraph.install(fake, plan, 0, "g", "9"), 5)
        self.assertEqual(sent[0][0], "python")


if __name__ == "__main__":
    unittest.main()
