import importlib.util
import os
import tempfile
import unittest

from tests import _support


def load():
    path = os.path.join(_support.ROOT, "scripts", "sbs_summary.py")
    spec = importlib.util.spec_from_file_location("sbs_summary", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def node(uid, filter_=None, params="", inputs=(), instance=None, output=False):
    conns = "".join('<connection><identifier v="i"/><connRef v="%s"/></connection>' % i for i in inputs)
    if filter_:
        impl = '<compFilter><filter v="%s"/><parameters>%s</parameters></compFilter>' % (filter_, params)
    elif instance:
        impl = '<compInstance><path v="%s"/></compInstance>' % instance
    elif output:
        impl = '<compOutputBridge><output v="1"/></compOutputBridge>'
    else:
        impl = ""
    return '<compNode><uid v="%s"/><connections>%s</connections><compImplementation>%s</compImplementation></compNode>' % (uid, conns, impl)


def param(name, value, kind="constantValueFloat1"):
    return '<parameter><name v="%s"/><relativeTo v="0"/><paramValue><%s v="%s"/></paramValue></parameter>' % (name, kind, value)


SBS = """<?xml version="1.0"?><package><identifier v="demo"/><formatVersion v="1.1"/>
<dependencies><dependency><filename v="sbs://highpass.sbs"/><uid v="77"/></dependency></dependencies>
<content><graph><identifier v="g1"/><attributes><label v="Demo"/></attributes>
<paraminputs><paraminput><identifier v="Rust"/><attributes><label v="Rust amount"/></attributes></paraminput></paraminputs>
<graphOutputs><graphoutput><identifier v="basecolor"/><usages><usage><name v="baseColor"/></usage></usages></graphoutput></graphOutputs>
<compNodes>%s</compNodes></graph></content></package>""" % "".join([
    node(1, "uniform"),
    node(2, "blend", param("blendingmode", 3, "constantValueInt32") + param("opacitymult", 0.5), inputs=[1]),
    node(3, "blend", param("blendingmode", 1, "constantValueInt32"), inputs=[2, 1]),
    node(4, instance="pkg:///highpass_grayscale?dependency=77", inputs=[3]),
    node(5, output=True, inputs=[4]),
    node(6, "blend", '<parameter><name v="blendingmode"/><paramValue><dynamicValue/></paramValue></parameter>'
                     '<parameter><name v="opacitymult"/><paramValue><dynamicValue/></paramValue></parameter>', inputs=[5]),
])


class SbsSummary(unittest.TestCase):
    def setUp(self):
        self.mod = load()
        self._tmp = tempfile.TemporaryDirectory()
        self.path = os.path.join(self._tmp.name, "demo.sbs")
        with open(self.path, "w", encoding="utf-8") as f:
            f.write(SBS)
        self.summary = self.mod.summarize_package(self.path)
        self.graph = self.summary["graphs"][0]

    def tearDown(self):
        self._tmp.cleanup()

    def test_counts_and_names(self):
        self.assertEqual(self.summary["package"], "demo")
        self.assertEqual(self.graph["identifier"], "g1")
        self.assertEqual(self.graph["label"], "Demo")
        self.assertEqual(self.graph["nodes"], 6)
        self.assertEqual(self.graph["node_counts"]["atomic:blend"], 3)
        self.assertEqual(self.graph["node_counts"]["library:highpass_grayscale (highpass.sbs)"], 1)

    def test_blend_recipe_resolves_modes_and_opacity(self):
        self.assertIn(("multiply", 0.5), self.graph["blends"])
        self.assertIn(("add", 1.0), self.graph["blends"])
        self.assertEqual(self.graph["blend_modes"]["multiply"], 1)

    def test_dynamic_values_do_not_crash(self):
        self.assertIn(("dynamic", "dynamic"), self.graph["blends"])

    def test_connections_and_chain_depth(self):
        self.assertEqual(self.graph["connections"], 6)
        self.assertEqual(self.graph["longest_chain"], 6)

    def test_outputs_and_exposed(self):
        self.assertEqual(self.graph["outputs"], [{"identifier": "basecolor", "usages": ["baseColor"]}])
        self.assertEqual(self.graph["exposed_parameters"][0]["identifier"], "Rust")

    def test_loops_do_not_hang(self):
        a = node(1, "blur", inputs=[2])
        b = node(2, "blur", inputs=[1])
        xml = '<package><identifier v="x"/><content><graph><identifier v="g"/><compNodes>%s</compNodes></graph></content></package>' % (a + b)
        path = os.path.join(self._tmp.name, "loop.sbs")
        with open(path, "w") as f:
            f.write(xml)
        self.assertEqual(self.mod.summarize_package(path)["graphs"][0]["nodes"], 2)

    def test_text_report_mentions_the_essentials(self):
        text = self.mod.to_text(self.summary)
        for word in ("demo", "6 nodes", "basecolor", "multiply"):
            self.assertIn(word, text)


if __name__ == "__main__":
    unittest.main()
