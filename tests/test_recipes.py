import unittest

from sd_mcp import recipes


class RecipeTests(unittest.TestCase):
    def test_every_recipe_is_valid(self):
        self.assertGreaterEqual(len(recipes.names()), 5)
        for n in recipes.names():
            r = recipes.load(n)
            self.assertEqual(r["name"], n)
            self.assertEqual(recipes.validate(r), [], n)

    def test_every_shipped_recipe_says_how_it_was_verified(self):
        for n in recipes.names():
            self.assertIn("verified", recipes.load(n), n)

    def test_no_recipe_sets_an_enum_by_name_or_align(self):
        for n in recipes.names():
            for node in recipes.load(n)["nodes"].values():
                for v in node.get("params", {}).values():
                    self.assertNotIsInstance(v, str, n)
                self.assertNotIn("Align", node.get("params", {}))

    def test_plan_orders_nodes_params_then_links(self):
        ops = recipes.plan(recipes.load("quantize_layers"), {"height": "42"}, {"layers": 10})
        kinds = [o for o, _ in ops]
        self.assertEqual(kinds[0], "new_node")
        self.assertLess(max(i for i, k in enumerate(kinds) if k == "set_param"),
                        min(i for i, k in enumerate(kinds) if k == "connect"))
        q = [a for o, a in ops if o == "set_param" and a["id"] == "Quantize"]
        self.assertEqual(q[0]["value"], 10)
        self.assertEqual(ops[-1], ("connect", {"from_node": "42", "to_node": "$q"}))

    def test_missing_and_unknown_inputs_and_settings(self):
        r = recipes.load("bevel_ao")
        with self.assertRaises(ValueError):
            recipes.plan(r, {})
        with self.assertRaises(ValueError):
            recipes.plan(r, {"height": "1", "colour": "2"})
        with self.assertRaises(ValueError):
            recipes.plan(r, {"height": "1"}, {"nope": 1})

    def test_apply_fills_in_real_ids(self):
        calls = []

        def fake(op, args):
            calls.append((op, args))
            return {"node": "n%d" % len(calls)} if op == "new_node" else {}
        out = recipes.apply(recipes.load("radial_spokes"), fake, graph="g", package=0)
        self.assertEqual(set(out["nodes"]), {"stripes", "turn", "polar", "sharp"})
        self.assertEqual(out["outputs"], {"spokes": out["nodes"]["sharp"]})
        for op, args in calls:
            self.assertEqual((args["graph"], args["package"]), ("g", 0))
            for f in ("node", "from_node", "to_node"):
                self.assertFalse(str(args.get(f, "")).startswith("$"))
        self.assertIn(("connect", {"from_node": out["nodes"]["stripes"], "to_node": out["nodes"]["turn"], "graph": "g", "package": 0}), calls)

    def test_validate_catches_problems(self):
        base = {"name": "x", "summary": "s", "outputs": {"o": "a"},
                "nodes": {"a": {"def": "sbs::compositing::blur"}, "b": {"def": "sbs::compositing::blur"}}}
        self.assertEqual(recipes.validate(base), [])
        self.assertTrue(recipes.validate(dict(base, links=[["a", "b"], ["b", "a"]])))
        self.assertTrue(recipes.validate(dict(base, links=[["a", "zz"]])))
        self.assertTrue(recipes.validate(dict(base, outputs={"o": "zz"})))
        self.assertTrue(recipes.validate(dict(base, nodes={"a": {"def": "blur"}})))


if __name__ == "__main__":
    unittest.main()
