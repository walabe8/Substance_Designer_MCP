"""The maths behind sd_compare and file-name helpers, on synthetic data (no Designer, no Qt)."""

import unittest

from tests import _support  # noqa: F401


def solid(w, h, rgb):
    return bytes(list(rgb) + [255]) * (w * h)


def region(w, h, base, patch, x0, y0, x1, y1):
    """base colour with a rectangle of patch colour."""
    out = bytearray()
    for y in range(h):
        for x in range(w):
            c = patch if (x0 <= x < x1 and y0 <= y < y1) else base
            out += bytes(list(c) + [255])
    return bytes(out)


class AnalyzeRgba(unittest.TestCase):
    def setUp(self):
        from sd_bridge import handlers
        self.run_ = lambda a, b, w=16, h=16: handlers._analyze_rgba(a, w * 4, b, w * 4, w, h)

    def test_identical_images_have_no_difference(self):
        img = solid(16, 16, (120, 80, 40))
        m, heat = self.run_(img, img)
        self.assertEqual(m["mean_abs_diff"], 0)
        self.assertEqual(m["rmse"], 0)
        self.assertEqual(m["largest_differences"], ["No difference above the reporting thresholds."])
        self.assertEqual(len(heat), 16 * 16 * 4)
        self.assertTrue(all(heat[i] == 0 for i in range(0, len(heat), 4)))

    def test_uniform_brightening_is_reported(self):
        m, _ = self.run_(solid(16, 16, (100, 100, 100)), solid(16, 16, (150, 150, 150)))
        self.assertEqual(m["mean_abs_diff"], 50)
        self.assertEqual(m["rmse"], 50)
        self.assertEqual(m["mean_rgb_reference"], [100, 100, 100])
        self.assertEqual(m["mean_rgb_candidate"], [150, 150, 150])
        self.assertTrue(any("lighter" in t and "brightness" in t for t in m["largest_differences"]))

    def test_darker_candidate(self):
        m, _ = self.run_(solid(16, 16, (200, 200, 200)), solid(16, 16, (100, 100, 100)))
        self.assertTrue(any("darker" in t for t in m["largest_differences"]))

    def test_colour_cast_is_named_after_brightness(self):
        m, _ = self.run_(solid(16, 16, (100, 100, 100)), solid(16, 16, (140, 100, 100)))
        text = " ".join(m["largest_differences"])
        self.assertIn("red", text)

    def test_rmse_at_least_mean_abs_diff(self):
        a = region(16, 16, (100, 100, 100), (200, 200, 200), 0, 0, 8, 8)
        m, _ = self.run_(solid(16, 16, (100, 100, 100)), a)
        self.assertGreaterEqual(m["rmse"], m["mean_abs_diff"])
        self.assertGreater(m["mean_abs_diff"], 0)

    def test_region_finding_locates_the_patch(self):
        cand = region(16, 16, (100, 100, 100), (255, 255, 255), 0, 0, 4, 4)
        m, _ = self.run_(solid(16, 16, (100, 100, 100)), cand)
        regions = [t for t in m["largest_differences"] if t.startswith("Region")]
        self.assertTrue(regions, m["largest_differences"])
        self.assertIn("top left", regions[0])
        self.assertIn("lighter", regions[0])

    def test_heat_map_is_brighter_where_difference_is_larger(self):
        cand = region(16, 16, (100, 100, 100), (160, 160, 160), 8, 8, 16, 16)
        _, heat = self.run_(solid(16, 16, (100, 100, 100)), cand)
        same = heat[(0 * 16 + 0) * 4]
        diff = heat[(12 * 16 + 12) * 4]
        self.assertEqual(same, 0)
        self.assertGreater(diff, 200)
        self.assertEqual(heat[3], 255)  # opaque

    def test_contrast_loss_is_reported(self):
        # reference: low-amplitude checker; candidate: flat mid grey. The
        # amplitude is small so region findings do not outrank contrast.
        checker = bytearray()
        for y in range(16):
            for x in range(16):
                v = 156 if (x + y) % 2 else 100
                checker += bytes([v, v, v, 255])
        m, _ = self.run_(bytes(checker), solid(16, 16, (128, 128, 128)))
        text = " ".join(m["largest_differences"])
        self.assertIn("less", text)
        self.assertEqual(m["detail_ratio_candidate_to_reference"], 0.0)

    def test_flat_reference_has_no_detail_ratio(self):
        img = solid(16, 16, (50, 50, 50))
        m, _ = self.run_(img, img)
        self.assertIsNone(m["detail_ratio_candidate_to_reference"])

    def test_at_most_three_findings(self):
        cand = region(16, 16, (10, 200, 10), (255, 0, 255), 0, 0, 8, 8)
        m, _ = self.run_(solid(16, 16, (200, 10, 10)), cand)
        self.assertLessEqual(len(m["largest_differences"]), 3)

    def test_row_padding_is_respected(self):
        # 3 pixels wide, rows padded to 16 bytes: padding must not be read as pixels.
        w, h, bpl = 3, 2, 16
        row = bytes([10, 20, 30, 255] * w) + bytes([255] * (bpl - w * 4))
        a = row * h
        m, _ = __import__("sd_bridge.handlers", fromlist=["x"])._analyze_rgba(a, bpl, a, bpl, w, h)
        self.assertEqual(m["mean_rgb_reference"], [10, 20, 30])
        self.assertEqual(m["mean_abs_diff"], 0)


class Luminance(unittest.TestCase):
    def test_weights_sum_to_one(self):
        from sd_bridge import handlers
        self.assertAlmostEqual(handlers._lum(255, 255, 255), 255.0, places=3)
        self.assertEqual(handlers._lum(0, 0, 0), 0)
        self.assertGreater(handlers._lum(0, 255, 0), handlers._lum(255, 0, 0))
        self.assertGreater(handlers._lum(255, 0, 0), handlers._lum(0, 0, 255))


if __name__ == "__main__":
    unittest.main()


class SafeName(unittest.TestCase):
    def test_file_names_are_sanitised(self):
        from sd_bridge import handlers
        f = handlers._safe_name
        self.assertEqual(f("base color"), "base_color")
        self.assertEqual(f("a/b\\c:d"), "a_b_c_d")
        self.assertNotIn("/", f("../../etc/passwd"))
        self.assertNotIn("\\", f("..\\..\\x"))
        self.assertEqual(f(""), "output")
        self.assertEqual(f("***"), "output")
        self.assertEqual(f(None), "None")


class CheckDefinition(unittest.TestCase):
    IDS = ["sbs::compositing::blend", "sbs::compositing::levels", "sbs::compositing::uniform"]

    def test_known_id_passes(self):
        from sd_bridge import handlers
        handlers._check_definition(self.IDS[0], self.IDS)

    def test_unknown_id_raises_with_suggestions(self):
        from sd_bridge import handlers
        with self.assertRaises(ValueError) as cm:
            handlers._check_definition("sbs::compositing::level", self.IDS)
        self.assertIn("sbs::compositing::levels", str(cm.exception))

    def test_unknown_id_without_near_match(self):
        from sd_bridge import handlers
        with self.assertRaises(ValueError) as cm:
            handlers._check_definition("zzz", self.IDS)
        self.assertIn("unknown node definition", str(cm.exception))


class Paging(unittest.TestCase):
    def setUp(self):
        from sd_bridge import handlers
        self.page = handlers._page

    def test_first_page(self):
        self.assertEqual(self.page(1000, 0, 200), (0, 200, 200))

    def test_last_page_has_no_next(self):
        self.assertEqual(self.page(1000, 800, 200), (800, 1000, None))
        self.assertEqual(self.page(10, 0, 200), (0, 10, None))

    def test_offset_past_end_is_empty(self):
        self.assertEqual(self.page(10, 50, 5), (10, 10, None))

    def test_limit_is_clamped(self):
        self.assertEqual(self.page(5000, 0, 99999), (0, 1000, 1000))
        self.assertEqual(self.page(5000, 0, 0), (0, 1, 1))

    def test_negative_and_none_offsets(self):
        self.assertEqual(self.page(10, -5, 3), (0, 3, 3))
        self.assertEqual(self.page(10, None, 3), (0, 3, 3))

    def test_walking_all_pages_covers_everything_once(self):
        seen, off = [], 0
        while off is not None:
            start, stop, off = self.page(2345, off, 300)
            seen.extend(range(start, stop))
        self.assertEqual(seen, list(range(2345)))

    def test_tool_schema_offers_paging(self):
        from sd_mcp import tools
        t = next(t for t in tools.TOOLS if t["name"] == "sd_inspect")
        for k in ("node_offset", "node_limit", "summary", "package", "graph"):
            self.assertIn(k, t["inputSchema"]["properties"])
