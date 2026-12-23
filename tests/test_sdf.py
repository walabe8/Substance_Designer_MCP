import unittest

from tests import _support  # noqa: F401
from sd_mcp import sdf

SPEC = {"package": 0, "graph": "g", "viewer": "1",
        "nodes": {"a": {"def": "3d_sdf_cube", "set": {"size": [1, 1, 1]}},
                  "b": {"def": "3d_sdf_cylinder", "set": {"radius": 0.2}},
                  "c": {"def": "3d_sdf_op_subtraction"}},
        "links": [["a", "c", "sdf_1"], ["b", "c", "sdf_2"]], "output": "c"}


class SdfTests(unittest.TestCase):
    def test_good_spec_compiles(self):
        self.assertEqual(sdf.check(SPEC), [])
        compile(sdf.build_code(SPEC), "<sdf>", "exec")

    def test_bad_specs(self):
        for bad in (dict(SPEC, output="zz"), dict(SPEC, links=[["a", "q", "x"]]),
                    dict(SPEC, nodes=dict(SPEC["nodes"], a={"def": "nope"})),
                    dict(SPEC, nodes=dict(SPEC["nodes"], a={"def": "3d_sdf_cube", "set": {"size": "big"}}))):
            self.assertTrue(sdf.check(bad))
            with self.assertRaises(ValueError):
                sdf.build_code(bad)

    def test_build_passes_code_to_python_op(self):
        seen = []
        out = sdf.build(SPEC, lambda op, a: seen.append((op, a)) or {"result": {"a": "1"}})
        self.assertEqual(out, {"a": "1"})
        self.assertEqual(seen[0][0], "python")
        self.assertIn("3d_sdf_cube", seen[0][1]["code"])


if __name__ == "__main__":
    unittest.main()
