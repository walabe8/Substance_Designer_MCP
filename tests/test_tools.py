import json
import unittest

from tests import _support  # noqa: F401  (sets import paths)
from sd_mcp.tools import TOOLS


class ToolDefinitions(unittest.TestCase):
    def test_names_are_unique_and_prefixed(self):
        names = [t["name"] for t in TOOLS]
        self.assertEqual(len(names), len(set(names)))
        for n in names:
            self.assertTrue(n.startswith("sd_"), n)

    def test_schemas_are_well_formed(self):
        for t in TOOLS:
            schema = t["inputSchema"]
            self.assertEqual(schema["type"], "object", t["name"])
            props = schema["properties"]
            for req in schema["required"]:
                self.assertIn(req, props, "%s requires unknown %s" % (t["name"], req))
            self.assertTrue(t["description"].strip(), t["name"])

    def test_every_tool_maps_to_a_bridge_op(self):
        from sd_bridge import handlers
        for t in TOOLS:
            self.assertIn(t["op"], handlers.OPS, "%s -> %s" % (t["name"], t["op"]))

    def test_every_bridge_op_has_a_tool(self):
        from sd_bridge import handlers
        ops = {t["op"] for t in TOOLS}
        self.assertEqual(ops, set(handlers.OPS), "an op has no tool, or the reverse")

    def test_schema_properties_match_op_parameters(self):
        import inspect
        from sd_bridge import handlers
        for t in TOOLS:
            sig = inspect.signature(handlers.OPS[t["op"]])
            params = set(sig.parameters)
            for prop in t["inputSchema"]["properties"]:
                self.assertIn(prop, params, "%s: schema has %r but %s() does not" % (t["name"], prop, t["op"]))
            for name, p in sig.parameters.items():
                if p.default is inspect.Parameter.empty:
                    self.assertIn(name, t["inputSchema"]["required"], "%s: %s() requires %r" % (t["name"], t["op"], name))

    def test_tool_list_stays_small(self):
        # Every client pays for this on every session.
        size = len(json.dumps([{k: t[k] for k in ("name", "description", "inputSchema")} for t in TOOLS]))
        self.assertLess(size, 14000, "tools/list is %d bytes" % size)


if __name__ == "__main__":
    unittest.main()
