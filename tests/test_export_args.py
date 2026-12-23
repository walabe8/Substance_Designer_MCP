import unittest

from tests import _support  # noqa: F401


class ValidateExportArgs(unittest.TestCase):
    def setUp(self):
        from sd_bridge import handlers
        self.v = handlers._validate_export_args

    def test_defaults_work(self):
        self.assertEqual(self.v(1024, "16", "png"), (1024, 10, "16", "png"))

    def test_every_power_of_two_in_range(self):
        for log2 in range(4, 14):
            self.assertEqual(self.v(2 ** log2, "8", "png")[1], log2)

    def test_out_of_range_powers_are_refused(self):
        for bad in (8, 4, 16384, 1 << 20):
            with self.assertRaises(ValueError, msg=bad):
                self.v(bad, "8", "png")

    def test_non_powers_are_refused(self):
        for bad in (100, 1000, 1023, 3000):
            with self.assertRaises(ValueError, msg=bad):
                self.v(bad, "8", "png")

    def test_zero_and_negative_give_a_clear_error_not_a_math_error(self):
        for bad in (0, -512):
            with self.assertRaises(ValueError) as cm:
                self.v(bad, "8", "png")
            self.assertIn("power of two", str(cm.exception))
            self.assertNotIn("math domain", str(cm.exception))

    def test_non_numbers_are_refused(self):
        for bad in ("big", None, [512]):
            with self.assertRaises(ValueError):
                self.v(bad, "8", "png")

    def test_numeric_strings_are_accepted(self):
        self.assertEqual(self.v("512", "8", "png")[0], 512)

    def test_bit_depth_is_case_insensitive_and_checked(self):
        self.assertEqual(self.v(256, "16F", "png")[2], "16f")
        with self.assertRaises(ValueError):
            self.v(256, "24", "png")

    def test_format_accepts_a_leading_dot_and_case(self):
        self.assertEqual(self.v(256, "8", ".PNG")[3], "png")
        with self.assertRaises(ValueError):
            self.v(256, "8", "bmp")


if __name__ == "__main__":
    unittest.main()
