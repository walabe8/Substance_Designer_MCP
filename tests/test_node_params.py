import unittest

from tests import _support  # noqa: F401  (puts src on the path)
from sd_mcp import tools


class NodeParams(unittest.TestCase):
    def handlers(self):
        from sd_bridge import handlers
        return handlers

    def test_arrays_and_structs_are_never_read(self):
        h = self.handlers()
        for name in ("SDTypeArray", "SDTypeStruct", "SDTypeTexture", "SDTypeNode"):
            self.assertFalse(h._readable_type(name), name)

    def test_plain_types_are_read(self):
        h = self.handlers()
        for name in ("SDTypeFloat", "SDTypeInt2", "SDTypeColorRGBA", "SDTypeEnum", "SDTypeBool", "SDTypeString"):
            self.assertTrue(h._readable_type(name), name)

    def test_inspect_tool_offers_params(self):
        tool = [t for t in tools.TOOLS if t["name"] == "sd_inspect"][0]
        self.assertIn("params", tool["inputSchema"]["properties"])


if __name__ == "__main__":
    unittest.main()
