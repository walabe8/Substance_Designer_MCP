import os
import tempfile
import time
import unittest

from tests import _support  # noqa: F401


def sbs(*graphs):
    """A minimal .sbs: graphs is [(identifier, attrs xml, params xml)]."""
    body = "".join(
        '<graph><identifier v="%s"/><uid v="1"/><attributes>%s</attributes>'
        '<paraminputs>%s</paraminputs></graph>' % g for g in graphs)
    return '<?xml version="1.0"?><package><content>%s</content></package>' % body


PARAM = ('<paraminput><identifier v="scale"/><uid v="2"/><attributes><label v="Scale"/></attributes>'
         '<type v="16"/><defaultValue><constantValueInt1 v="32"/></defaultValue>'
         '<defaultWidget><name v="slider"/><options><option><name v="default"/><value v="32"/></option>'
         '<option><name v="max"/><value v="64"/></option><option><name v="min"/><value v="1"/></option>'
         '<option><name v="step"/><value v="1"/></option></options></defaultWidget></paraminput>')

FILES = {
    "noise_x.sbs": sbs(("perlin_noise", '<category v="Generator"/><label v="Perlin noise"/><tags v="Noise"/>'
                        '<description v="Smooth gradient noise."/>', PARAM)),
    "edge_wear.sbs": sbs(
        ("edge_wear", '<category v="Filter"/><label v="Edge Wear"/><tags v="Wear Edge"/>', ""),
        ("edge_helper", '<category v="Filter"/><label v="Edge helper"/><hideInLibrary v="1"/>', "")),
    "paths.sbs": sbs(("spline_a", '<category v="Splines &amp; Paths"/><label v="Spline A"/>', "")),
    "functions.sbs": "<package><content></content></package>",
}


class NodeTypes(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.dir = self._tmp.name
        for name, text in FILES.items():
            with open(os.path.join(self.dir, name), "w", encoding="utf-8") as f:
                f.write(text)
        self._old = os.environ.get("SD_MCP_LIBRARY_DIR")
        os.environ["SD_MCP_LIBRARY_DIR"] = self.dir
        from sd_bridge import handlers
        self.h = handlers
        handlers._LIBRARY_CACHE.update(stamp=None, entries=[])

    def tearDown(self):
        if self._old is None:
            os.environ.pop("SD_MCP_LIBRARY_DIR", None)
        else:
            os.environ["SD_MCP_LIBRARY_DIR"] = self._old
        self.h._LIBRARY_CACHE.update(stamp=None, entries=[])
        self._tmp.cleanup()

    def ids(self, **kw):
        return [r["id"] for r in self.h.node_types(**kw)["results"]]

    # index
    def test_every_graph_is_indexed_and_files_without_graphs_are_skipped(self):
        self.assertEqual(sorted(self.ids()), [
            "lib::edge_wear::edge_helper", "lib::edge_wear::edge_wear",
            "lib::noise_x::perlin_noise", "lib::paths::spline_a"])

    def test_xml_entities_are_decoded(self):
        self.assertEqual(self.h.node_types(category="Splines & Paths")["shown"], 1)

    def test_hidden_flag_and_filter(self):
        by_id = {r["id"]: r for r in self.h.node_types()["results"]}
        self.assertTrue(by_id["lib::edge_wear::edge_helper"]["hidden_in_library"])
        self.assertNotIn("lib::edge_wear::edge_helper", self.ids(include_hidden=False))

    def test_new_files_are_noticed(self):
        self.assertEqual(self.h.node_types()["total"], 4)
        time.sleep(0.05)
        with open(os.path.join(self.dir, "late.sbs"), "w") as f:
            f.write(sbs(("late_one", '<label v="Late"/>', "")))
        self.assertEqual(self.h.node_types()["total"], 5)

    # search
    def test_search_by_label_word(self):
        self.assertEqual(self.ids(query="perlin")[0], "lib::noise_x::perlin_noise")

    def test_exact_label_ranks_first(self):
        self.assertEqual(self.ids(query="edge wear")[0], "lib::edge_wear::edge_wear")

    def test_all_words_must_match(self):
        self.assertEqual(self.ids(query="perlin wear"), [])

    def test_searches_tags_category_and_description(self):
        self.assertEqual(self.ids(query="noise generator"), ["lib::noise_x::perlin_noise"])
        self.assertEqual(self.ids(query="gradient"), ["lib::noise_x::perlin_noise"])

    def test_case_is_ignored_and_no_query_browses(self):
        self.assertEqual(self.ids(query="PERLIN"), ["lib::noise_x::perlin_noise"])
        self.assertEqual(self.h.node_types()["total"], 4)

    def test_category_filter_limit_and_kind(self):
        self.assertEqual(len(self.ids(category="filter")), 2)
        self.assertEqual(len(self.ids(limit=1)), 1)
        self.assertEqual(self.h.node_types(kind="atomic")["total"], 0)  # no Designer here
        with self.assertRaises(ValueError):
            self.h.node_types(kind="nope")

    def test_result_lists_library_categories(self):
        self.assertEqual(self.h.node_types()["library_categories"], ["Filter", "Generator", "Splines & Paths"])

    def test_description_is_trimmed(self):
        text = "x" * 400
        with open(os.path.join(self.dir, "long.sbs"), "w") as f:
            f.write(sbs(("long_one", '<label v="Long"/><description v="%s"/>' % text, "")))
        (hit,) = [r for r in self.h.node_types(query="long")["results"] if r["label"] == "Long"]
        self.assertEqual(len(hit["description"]), 160)

    # detail
    def test_node_type_reads_parameters_with_ranges(self):
        d = self.h.node_type("lib::noise_x::perlin_noise")
        self.assertEqual(d["label"], "Perlin noise")
        self.assertEqual(d["parameters"], [{"id": "scale", "label": "Scale", "min": "1", "max": "64", "step": "1", "default": "32"}])
        self.assertIn("lib::noise_x::perlin_noise", d["how_to_use"])

    def test_each_graph_in_a_file_gets_its_own_parameters(self):
        self.assertEqual(self.h.node_type("lib::edge_wear::edge_wear")["parameters"], [])
        self.assertEqual(len(self.h.node_type("lib::noise_x::perlin_noise")["parameters"]), 1)

    def test_unknown_node_type_is_a_clear_error(self):
        with self.assertRaises(ValueError) as cm:
            self.h.node_type("lib::nope::nothing")
        self.assertIn("node_types", str(cm.exception))

    def test_library_ids_are_checked_before_anything_is_loaded(self):
        with self.assertRaises(ValueError):
            self.h._new_library_node(None, "lib::../../evil::x")

    def test_graph_instance_uses_the_other_graph_and_refuses_itself(self):
        class G:
            def __init__(self, name):
                self.name, self.made = name, None

            def getIdentifier(self):
                return self.name

            def newInstanceNode(self, other):
                self.made = other
                return type("N", (), {"setPosition": lambda s, p: None,
                                      "getIdentifier": lambda s: "7"})()

        outer, inner = G("outer"), G("inner")
        h = self.h
        old_find, old_sd = h._find_graph, h.sd
        h._find_graph = lambda pkg, name: (None, {"outer": outer, "inner": inner}[name or "outer"])
        h.sd = type("S", (), {"api": type("A", (), {"sdbasetypes": type(
            "B", (), {"float2": staticmethod(lambda x, y: (x, y))})})})
        try:
            self.assertEqual(h.new_node("graph::inner", graph="outer"), {"node": "7"})
            self.assertIs(outer.made, inner)
            with self.assertRaises(ValueError):
                h.new_node("graph::outer", graph="outer")
        finally:
            h._find_graph, h.sd = old_find, old_sd

    def test_no_library_means_empty_not_an_error(self):
        os.environ["SD_MCP_LIBRARY_DIR"] = os.path.join(self.dir, "missing")
        self.h._LIBRARY_CACHE.update(stamp=None, entries=[])
        self.assertEqual(self.h.node_types()["total"], 0)


class OverTheBridge(unittest.TestCase):
    def test_search_and_errors_arrive_with_codes(self):
        from sd_mcp import client
        from sd_bridge import server
        with _support.IsolatedState(), tempfile.TemporaryDirectory() as lib:
            with open(os.path.join(lib, "noise_x.sbs"), "w") as f:
                f.write(FILES["noise_x.sbs"])
            os.environ["SD_MCP_LIBRARY_DIR"] = lib
            srv = server.BridgeServer(port=0)
            srv.start()
            try:
                r = client.call("node_types", {"query": "perlin"})
                self.assertEqual(r["results"][0]["id"], "lib::noise_x::perlin_noise")
                with self.assertRaises(client.BridgeError) as cm:
                    client.call("node_type", {"id": "lib::nope::x"})
                self.assertEqual(cm.exception.code, "INVALID")
            finally:
                srv.stop()
                os.environ.pop("SD_MCP_LIBRARY_DIR", None)

    def test_node_type_ops_work_in_read_only_mode(self):
        from sd_mcp import client
        from sd_bridge import policy, server
        with _support.IsolatedState():
            policy.write_config(read_only=True)
            srv = server.BridgeServer(port=0)
            srv.start()
            try:
                client.call("node_types", {})
                with self.assertRaises(client.BridgeError) as cm:
                    client.call("node_type", {"id": "x"})
                self.assertNotEqual(cm.exception.code, "DENIED")
            finally:
                srv.stop()


if __name__ == "__main__":
    unittest.main()
