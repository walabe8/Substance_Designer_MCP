import unittest

from tests import _support  # noqa: F401
from sd_mcp import tools


class NormalizeUsages(unittest.TestCase):
    def setUp(self):
        from sd_bridge import handlers
        self.f = handlers._normalize_usages

    def test_names_get_default_components_and_space(self):
        self.assertEqual(self.f(["baseColor", "normal"]),
                         [("baseColor", "RGBA", "sRGB"), ("normal", "RGBA", "linear")])

    def test_single_string_and_dict_override(self):
        self.assertEqual(self.f("roughness"), [("roughness", "RGBA", "linear")])
        self.assertEqual(self.f({"name": "mask", "components": "R", "colorSpace": "sRGB"}), [("mask", "R", "sRGB")])

    def test_empty_clears(self):
        self.assertEqual(self.f([]), [])

    def test_bad_entry_is_rejected(self):
        with self.assertRaises(ValueError):
            self.f([{"components": "R"}])


class SetOutputWiring(unittest.TestCase):
    def test_tool_and_op_exist_and_are_undoable(self):
        from sd_bridge import handlers
        self.assertIn("sd_set_output", [t["name"] for t in tools.TOOLS])
        self.assertIn("set_output", handlers.OPS)
        self.assertIn("set_output", handlers.UNDOABLE)

    def test_needs_something_to_set(self):
        from sd_bridge import handlers
        with self.assertRaises(ValueError):
            handlers.set_output("1")


if __name__ == "__main__":
    unittest.main()


class RelativeTo(unittest.TestCase):
    def test_names_map_to_methods(self):
        from sd_bridge import handlers
        self.assertEqual(handlers._inheritance("Absolute"), "Absolute")
        self.assertEqual(handlers._inheritance("parent"), "RelativeToParent")
        self.assertEqual(handlers._inheritance("input"), "RelativeToInput")

    def test_bad_name_and_graph_level_are_rejected(self):
        from sd_bridge import handlers
        with self.assertRaises(ValueError):
            handlers._inheritance("sideways")
        with self.assertRaises(ValueError):
            handlers.set_param("$outputsize", [4, 4], relative_to="absolute")


if __name__ == "__main__":
    unittest.main()
