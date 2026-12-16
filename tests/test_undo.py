import inspect
import sys
import types
import unittest

from tests import _support  # noqa: F401


class Undo(unittest.TestCase):
    def setUp(self):
        from sd_bridge import handlers
        self.h = handlers

    def test_every_write_op_is_wrapped_and_keeps_its_signature(self):
        for op in self.h.UNDOABLE:
            fn = self.h.OPS[op]
            self.assertTrue(hasattr(fn, "__wrapped__"), op)
            self.assertEqual(list(inspect.signature(fn).parameters),
                             list(inspect.signature(fn.__wrapped__).parameters), op)

    def test_reads_are_not_wrapped(self):
        for op in ("ping", "inspect", "capture", "compare", "node_types", "node_type"):
            self.assertFalse(hasattr(self.h.OPS[op], "__wrapped__"), op)

    def test_undoable_ops_are_not_read_ops(self):
        from sd_bridge import policy
        self.assertFalse(set(self.h.UNDOABLE) & set(policy.READ_OPS))

    def test_runs_and_returns_outside_designer(self):
        wrapped = self.h._undoable("x", lambda a, b=2: a + b)
        self.assertEqual(wrapped(1), 3)
        self.assertEqual(wrapped(1, b=5), 6)

    def test_errors_pass_through(self):
        def boom():
            raise ValueError("nope")
        with self.assertRaises(ValueError):
            self.h._undoable("x", boom)()

    def test_uses_designer_group_with_a_readable_name_when_available(self):
        events = []

        class Group:
            def __init__(self, name):
                events.append(("open", name))

            def __enter__(self):
                return self

            def __exit__(self, *exc):
                events.append(("close", exc[0]))

        mod = types.ModuleType("sd.api.sdhistoryutils")
        mod.SDHistoryUtils = types.SimpleNamespace(UndoGroup=Group)
        saved = {k: sys.modules.get(k) for k in ("sd", "sd.api", "sd.api.sdhistoryutils")}
        sys.modules["sd"] = types.ModuleType("sd")
        sys.modules["sd.api"] = types.ModuleType("sd.api")
        sys.modules["sd.api.sdhistoryutils"] = mod
        try:
            self.assertEqual(self.h._undoable("new_node", lambda: 7)(), 7)
            with self.assertRaises(KeyError):
                self.h._undoable("connect", lambda: (_ for _ in ()).throw(KeyError("k")))()
        finally:
            for k, v in saved.items():
                if v is None:
                    sys.modules.pop(k, None)
                else:
                    sys.modules[k] = v
        self.assertEqual(events[0], ("open", "MCP: new_node"))
        self.assertEqual(events[1], ("close", None))
        self.assertEqual(events[2], ("open", "MCP: connect"))
        self.assertIs(events[3][1], KeyError)

    def test_python_and_export_textures_are_grouped(self):
        self.assertIn("python", self.h.UNDOABLE)
        self.assertTrue(hasattr(self.h.OPS["python"], "__wrapped__"))
        self.assertTrue(hasattr(self.h.export_textures, "steps"))

    def test_grouped_steps_hold_one_group_across_yields_and_close_on_cancel(self):
        events = []

        class Group:
            def __init__(self, name):
                events.append(("open", name))

            def __enter__(self):
                return self

            def __exit__(self, *exc):
                events.append(("close", exc[0]))

        mod = types.ModuleType("sd.api.sdhistoryutils")
        mod.SDHistoryUtils = types.SimpleNamespace(UndoGroup=Group)
        saved = {k: sys.modules.get(k) for k in ("sd", "sd.api", "sd.api.sdhistoryutils")}
        sys.modules["sd"] = types.ModuleType("sd")
        sys.modules["sd.api"] = types.ModuleType("sd.api")
        sys.modules["sd.api.sdhistoryutils"] = mod

        def gen(n):
            yield (0, 1, "a")
            yield (1, 1, "b")
            return n

        wrapped = self.h._grouped_steps("job")(gen)
        try:
            g = wrapped(5)
            next(g)
            next(g)
            self.assertEqual(events, [("open", "MCP: job")])
            with self.assertRaises(StopIteration) as cm:
                next(g)
            self.assertEqual(cm.exception.value, 5)
            g2 = wrapped(1)
            next(g2)
            g2.close()
        finally:
            for k, v in saved.items():
                if v is None:
                    sys.modules.pop(k, None)
                else:
                    sys.modules[k] = v
        self.assertEqual([e[0] for e in events], ["open", "close", "open", "close"])


if __name__ == "__main__":
    unittest.main()
