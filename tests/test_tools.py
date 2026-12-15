import json
import unittest

from tests import _support  # noqa: F401  (sets import paths)
from sd_mcp.tools import TOOLS


def all_ops():
    from sd_bridge import handlers, server
    return dict(handlers.OPS, **server.SERVER_OPS)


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
        for t in TOOLS:
            if t["op"] is not None:  # sd_sessions is answered by the server itself
                self.assertIn(t["op"], all_ops(), "%s -> %s" % (t["name"], t["op"]))

    def test_every_bridge_op_has_a_tool(self):
        from sd_mcp.tools import CLI_ONLY_OPS
        ops = {t["op"] for t in TOOLS if t["op"] is not None}
        self.assertEqual(ops | CLI_ONLY_OPS, set(all_ops()), "an op has no tool, or the reverse")

    def test_schema_properties_match_op_parameters(self):
        import inspect
        for t in TOOLS:
            if t["op"] is None:
                continue
            sig = inspect.signature(all_ops()[t["op"]])
            params = set(sig.parameters)
            for prop in t["inputSchema"]["properties"]:
                self.assertIn(prop, params, "%s: schema has %r but %s() does not" % (t["name"], prop, t["op"]))
            for name, p in sig.parameters.items():
                if p.default is inspect.Parameter.empty:
                    self.assertIn(name, t["inputSchema"]["required"], "%s: %s() requires %r" % (t["name"], t["op"], name))

    def test_tool_list_stays_small(self):
        # Every client pays for this on every session.
        from sd_mcp.mcp_server import _public
        size = len(json.dumps([_public(t) for t in TOOLS]))
        self.assertLess(size, 16000, "tools/list is %d bytes" % size)


if __name__ == "__main__":
    unittest.main()
