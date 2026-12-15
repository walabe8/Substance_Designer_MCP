import io
import json
import unittest
from unittest import mock

from tests import _support
from sd_mcp import mcp_server, client


def run(messages):
    """Feed messages to the server, return the replies in order."""
    stdin = io.StringIO("".join(json.dumps(m) + "\n" if not isinstance(m, str) else m for m in messages))
    stdout = io.StringIO()
    with mock.patch("sys.stdin", stdin), mock.patch("sys.stdout", stdout):
        mcp_server.serve()
    return [json.loads(line) for line in stdout.getvalue().splitlines()]


class Protocol(unittest.TestCase):
    def test_initialize_echoes_supported_version(self):
        (r,) = run([{"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2024-11-05"}}])
        self.assertEqual(r["result"]["protocolVersion"], "2024-11-05")
        self.assertIn("tools", r["result"]["capabilities"])

    def test_initialize_unknown_version_falls_back(self):
        (r,) = run([{"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "1999-01-01"}}])
        self.assertIn(r["result"]["protocolVersion"], mcp_server.SUPPORTED)

    def test_tools_list(self):
        (r,) = run([{"jsonrpc": "2.0", "id": 2, "method": "tools/list"}])
        names = [t["name"] for t in r["result"]["tools"]]
        self.assertIn("sd_ping", names)
        for t in r["result"]["tools"]:
            self.assertNotIn("op", t)  # internal mapping must not leak

    def test_every_bridge_tool_takes_session_and_wait(self):
        (r,) = run([{"jsonrpc": "2.0", "id": 2, "method": "tools/list"}])
        for t in r["result"]["tools"]:
            props = t["inputSchema"]["properties"]
            if t["name"] == "sd_sessions":
                self.assertNotIn("session", props)
            else:
                self.assertIn("session", props, t["name"])
                self.assertIn("wait_s", props, t["name"])

    def test_session_and_wait_are_not_sent_to_the_op(self):
        with mock.patch.object(client, "call", return_value={}) as m:
            run([{"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": "sd_inspect", "arguments": {"include_nodes": True, "session": "42", "wait_s": 3}}}])
        m.assert_called_once_with("inspect", {"include_nodes": True}, session="42", wait_s=3, timeout_s=None)

    def test_busy_error_carries_retry_hint(self):
        err = client.BridgeError("BUSY", "Designer is busy", retry_after_s=2)
        with mock.patch.object(client, "call", side_effect=err):
            (r,) = run([{"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": "sd_ping", "arguments": {}}}])
        text = r["result"]["content"][0]["text"]
        self.assertTrue(r["result"]["isError"])
        self.assertIn("BUSY", text)
        self.assertIn("retry after 2", text)

    def test_sd_sessions_lists_without_a_session(self):
        with mock.patch.object(client, "describe_sessions", return_value=[{"id": "7"}]):
            (r,) = run([{"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": "sd_sessions", "arguments": {}}}])
        self.assertEqual(json.loads(r["result"]["content"][0]["text"]), [{"id": "7"}])

    def test_notification_gets_no_reply(self):
        self.assertEqual(run([{"jsonrpc": "2.0", "method": "notifications/initialized"}]), [])

    def test_unknown_method_is_an_error(self):
        (r,) = run([{"jsonrpc": "2.0", "id": 3, "method": "nope"}])
        self.assertEqual(r["error"]["code"], -32601)

    def test_unknown_tool_is_an_error(self):
        (r,) = run([{"jsonrpc": "2.0", "id": 4, "method": "tools/call", "params": {"name": "sd_nope"}}])
        self.assertEqual(r["error"]["code"], -32602)

    def test_garbage_line_gets_parse_error_and_server_keeps_going(self):
        replies = run(["this is not json\n", {"jsonrpc": "2.0", "id": 5, "method": "ping"}])
        self.assertEqual(replies[0]["error"]["code"], -32700)
        self.assertEqual(replies[1]["result"], {})

    def test_bridge_down_is_a_tool_error_not_a_crash(self):
        with _support.IsolatedState():  # no token file here, so no bridge
            (r,) = run([{"jsonrpc": "2.0", "id": 6, "method": "tools/call", "params": {"name": "sd_ping", "arguments": {}}}])
        self.assertTrue(r["result"]["isError"])
        self.assertIn("Designer", r["result"]["content"][0]["text"])

    def test_tool_result_is_text_json(self):
        with mock.patch.object(client, "call", return_value={"ok": 1}):
            (r,) = run([{"jsonrpc": "2.0", "id": 7, "method": "tools/call", "params": {"name": "sd_ping", "arguments": {}}}])
        self.assertEqual(json.loads(r["result"]["content"][0]["text"]), {"ok": 1})

    def test_png_result_is_attached_as_image(self):
        import os
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            png = os.path.join(d, "x.png")
            with open(png, "wb") as f:
                f.write(b"\x89PNG fake")
            with mock.patch.object(client, "call", return_value={"path": png}):
                (r,) = run([{"jsonrpc": "2.0", "id": 8, "method": "tools/call", "params": {"name": "sd_capture", "arguments": {"mode": "sheet"}}}])
        kinds = [c["type"] for c in r["result"]["content"]]
        self.assertEqual(kinds, ["text", "image"])
        self.assertEqual(r["result"]["content"][1]["mimeType"], "image/png")


if __name__ == "__main__":
    unittest.main()
