import unittest

from tests import _support  # noqa: F401


class NormalizeStops(unittest.TestCase):
    def setUp(self):
        from sd_bridge import handlers
        self.f = handlers._normalize_stops

    def test_rgb_gets_alpha_and_default_midpoint(self):
        self.assertEqual(self.f([[0, [0.1, 0.2, 0.3]], [1, [1, 1, 1]]]),
                         [(0.0, (0.1, 0.2, 0.3, 1.0), 0.5), (1.0, (1.0, 1.0, 1.0, 1.0), 0.5)])

    def test_grey_number_and_rgba_and_midpoint(self):
        out = self.f([[0, 0.25], [0.5, [0, 0, 0, 0.5], 0.3], [1, [1, 1, 1]]])
        self.assertEqual(out[0], (0.0, (0.25, 0.25, 0.25, 1.0), 0.5))
        self.assertEqual(out[1], (0.5, (0.0, 0.0, 0.0, 0.5), 0.3))

    def test_sorted_by_position(self):
        out = self.f([[1, 1], [0.2, 0], [0.6, 0.5]])
        self.assertEqual([s[0] for s in out], [0.2, 0.6, 1.0])

    def test_needs_two_stops(self):
        for bad in ([], [[0, 0]], "x", None):
            with self.assertRaises(ValueError):
                self.f(bad)

    def test_bad_stops(self):
        for bad in ([[0], [1, 1]], [[0, 0], [1.5, 1]], [[0, 0], [-0.1, 1]],
                    [[0, [1, 1]], [1, 1]], [["a", 0], [1, 1]], [[0, 0, 2], [1, 1]],
                    [[0, [1, 2, 3, 4, 5]], [1, 1]], [[0, 0], [1, [0, 0, None]]]):
            with self.assertRaises(ValueError, msg=bad):
                self.f(bad)

    def test_tool_and_op_exist(self):
        from sd_bridge import handlers
        from sd_mcp import tools
        self.assertIn("set_gradient", handlers.OPS)
        t = next(t for t in tools.TOOLS if t["name"] == "sd_set_gradient")
        self.assertEqual(t["op"], "set_gradient")
        self.assertEqual(t["inputSchema"]["required"], ["node", "stops"])


if __name__ == "__main__":
    unittest.main()


class VectorValues(unittest.TestCase):
    def test_colours_and_float_vectors_keep_their_decimals(self):
        from sd_bridge import handlers
        f = handlers._vector_values
        self.assertEqual(f("ColorRGBA", [0.898, 0.5, 0.1, 1]), [0.898, 0.5, 0.1, 1.0])
        self.assertEqual(f("ColorRGB", [0.25, 0.5, 0.75]), [0.25, 0.5, 0.75])
        self.assertEqual(f("Float2", [0.5, 1.5]), [0.5, 1.5])
        self.assertEqual(f("Float4", [0.1, 0.2, 0.3, 0.4]), [0.1, 0.2, 0.3, 0.4])

    def test_int_vectors_are_whole_numbers(self):
        from sd_bridge import handlers
        self.assertEqual(handlers._vector_values("Int2", [10, 11.0]), [10, 11])
        self.assertTrue(all(type(v) is int for v in handlers._vector_values("Int3", [1, 2, 3])))
