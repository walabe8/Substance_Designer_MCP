import json
import os
import socket
import unittest

from tests import _support
from sd_mcp import client


class Bridge(unittest.TestCase):
    def setUp(self):
        self._state = _support.IsolatedState()
        self.dir = self._state.__enter__()
        os.environ["SD_BRIDGE_PORT"] = "0"
        from sd_bridge import server
        self.srv = server.BridgeServer()
        self.srv.start()

    def tearDown(self):
        self.srv.stop()
        os.environ.pop("SD_BRIDGE_PORT", None)
        self._state.__exit__(None, None, None)

    def raw(self, payload):
        with socket.create_connection(("127.0.0.1", self.srv.port), timeout=5) as s:
            s.sendall(payload)
            buf = b""
            while b"\n" not in buf:
                chunk = s.recv(65536)
                if not chunk:
                    break
                buf += chunk
        return json.loads(buf.decode())

    def test_state_files_written_and_removed(self):
        self.assertTrue(os.path.isfile(os.path.join(self.dir, "token")))
        self.assertTrue(os.path.isfile(os.path.join(self.dir, "port")))
        self.srv.stop()
        self.assertFalse(os.path.exists(os.path.join(self.dir, "token")))

    def test_ping_outside_designer(self):
        r = client.call("ping")
        self.assertFalse(r["in_designer"])

    def test_python_op_returns_result_and_stdout(self):
        r = client.call("python", {"code": "print('hi'); result = 6 * 7"})
        self.assertEqual(r, {"result": 42, "stdout": "hi\n"})

    def test_python_op_error_is_reported(self):
        with self.assertRaises(RuntimeError) as cm:
            client.call("python", {"code": "1/0"})
        self.assertIn("ZeroDivisionError", str(cm.exception))

    def test_unknown_op(self):
        with self.assertRaises(RuntimeError) as cm:
            client.call("nope")
        self.assertIn("unknown op", str(cm.exception))

    def test_bad_token_is_refused(self):
        r = self.raw(b'{"id": 1, "token": "wrong", "op": "ping"}\n')
        self.assertFalse(r["ok"])
        self.assertEqual(r["error"], "bad token")

    def test_missing_token_is_refused(self):
        r = self.raw(b'{"id": 1, "op": "python", "args": {"code": "result = 1"}}\n')
        self.assertEqual(r["error"], "bad token")

    def test_bad_json(self):
        r = self.raw(b"not json\n")
        self.assertEqual(r["error"], "bad json")

    def test_listens_on_loopback_only(self):
        self.assertEqual(self.srv._sock.getsockname()[0], "127.0.0.1")

    def test_build_ops_fail_cleanly_outside_designer(self):
        for op, args in (("new_package", {}), ("connect", {"from_node": "1", "to_node": "2"})):
            with self.assertRaises(RuntimeError):
                client.call(op, args)

    def test_client_reports_missing_bridge(self):
        self.srv.stop()
        with self.assertRaises(client.BridgeUnavailable):
            client.call("ping")


if __name__ == "__main__":
    unittest.main()
