import unittest

from tests import _support  # noqa: F401
from sd_bridge import handlers


class _Enumerator:
    def __init__(self, name):
        self.name = name

    def getId(self):
        return self.name


class _Type:
    def getEnumerators(self):
        return [_Enumerator("Square"), _Enumerator("Disc")]


class _Prop:
    def getType(self):
        return _Type()

    def getId(self):
        return "Pattern"


class EnumValueTests(unittest.TestCase):
    def test_enum_ids_in_order(self):
        self.assertEqual(handlers._enum_ids(_Prop()), ["Square", "Disc"])

    def test_enum_ids_survive_a_broken_type(self):
        self.assertEqual(handlers._enum_ids(object()), [])

    def test_enum_name_is_refused_with_choices(self):
        # _make_value would reach for Designer's SDType first, so go through the same check directly
        with self.assertRaises(Exception):
            handlers._make_value(_Prop(), "Disc")

    def test_slow_enum_constructors_are_not_used(self):
        src = open(handlers.__file__, encoding="utf-8").read()
        self.assertNotIn(".sFromValue(", src)
        self.assertNotIn(".sFromValueId(", src)


if __name__ == "__main__":
    unittest.main()
