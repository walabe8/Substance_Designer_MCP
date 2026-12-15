import json
import os
import socket
import threading
import time
import unittest

from tests import _support
from sd_mcp import client


def start_bridge(session_id=None):
    from sd_bridge import server
    srv = server.BridgeServer(port=0, session_id=session_id)
    srv.start()
    return srv


class Bridge(unittest.TestCase):
    def setUp(self):
        self._state = _support.IsolatedState()
        self.dir = self._state.__enter__()
        self.srv = start_bridge()
        from sd_bridge import handlers
        self.handlers = handlers
        self._added = []

    def tearDown(self):
        for name in self._added:
            self.handlers.OPS.pop(name, None)
        self.srv.stop()
        self._state.__exit__(None, None, None)

    def add_op(self, name, fn):
        self.handlers.OPS[name] = fn
        self._added.append(name)

    def raw(self, payload, srv=None):
        srv = srv or self.srv
        with socket.create_connection(("127.0.0.1", srv.port), timeout=5) as s:
            s.sendall(payload)
            buf = b""
            while b"\n" not in buf:
                chunk = s.recv(65536)
                if not chunk:
                    break
                buf += chunk
        return json.loads(buf.decode())

    # registry
    def test_registered_and_unregistered(self):
        path = os.path.join(self.dir, "sessions", self.srv.id + ".json")
        self.assertTrue(os.path.isfile(path))
        self.assertEqual([s["id"] for s in client.list_sessions()], [self.srv.id])
        self.srv.stop()
        self.assertFalse(os.path.exists(path))

    def test_listens_on_loopback_only(self):
        self.assertEqual(self.srv._sock.getsockname()[0], "127.0.0.1")

    def test_picks_a_free_port_each_time(self):
        other = start_bridge("second")
        try:
            self.assertNotEqual(self.srv.port, other.port)
        finally:
            other.stop()

    def test_two_sessions_need_a_choice(self):
        other = start_bridge("second")
        try:
            with self.assertRaises(client.AmbiguousSession) as cm:
                client.call("ping")
            self.assertIn("second", str(cm.exception))
            self.assertEqual(client.call("ping", session="second")["session"], str(os.getpid()))
            self.assertEqual(len(client.describe_sessions()), 2)
        finally:
            other.stop()

    def test_unknown_session_names_the_running_ones(self):
        with self.assertRaises(client.BridgeUnavailable) as cm:
            client.call("ping", session="nope")
        self.assertIn(self.srv.id, str(cm.exception))

    def test_stale_session_is_pruned(self):
        stale = os.path.join(self.dir, "sessions", "dead.json")
        with open(stale, "w") as f:
            json.dump({"id": "dead", "pid": 1, "port": 1, "token": "x", "started": "2000-01-01T00:00:00"}, f)
        self.assertEqual([s["id"] for s in client.list_sessions()], [self.srv.id])
        self.assertFalse(os.path.exists(stale))

    def test_no_bridge(self):
        self.srv.stop()
        with self.assertRaises(client.BridgeUnavailable):
            client.call("ping")

    # ops
    def test_ping_outside_designer(self):
        r = client.call("ping")
        self.assertFalse(r["in_designer"])
        self.assertEqual(r["packages"], 0)

    def test_python_op_returns_result_and_stdout(self):
        self.assertEqual(client.call("python", {"code": "print('hi'); result = 6 * 7"}), {"result": 42, "stdout": "hi\n"})

    # errors
    def err(self, op, args=None, **kw):
        with self.assertRaises(client.BridgeError) as cm:
            client.call(op, args, **kw)
        return cm.exception

    def test_python_error_is_internal_with_traceback(self):
        e = self.err("python", {"code": "1/0"})
        self.assertEqual(e.code, "INTERNAL")
        self.assertIn("ZeroDivisionError", e.details["traceback"])

    def test_unknown_op(self):
        self.assertEqual(self.err("nope").code, "UNKNOWN_OP")

    def test_missing_argument_is_bad_args(self):
        self.assertEqual(self.err("python", {}).code, "BAD_ARGS")

    def test_unexpected_argument_is_bad_args(self):
        self.assertEqual(self.err("ping", {"surprise": 1}).code, "BAD_ARGS")

    def test_value_file_errors_get_their_own_codes(self):
        def bad(): raise ValueError("no such graph")
        def exists(): raise FileExistsError("already there")
        def missing(): raise FileNotFoundError("gone")
        self.add_op("t_bad", bad)
        self.add_op("t_exists", exists)
        self.add_op("t_missing", missing)
        self.assertEqual(self.err("t_bad").code, "INVALID")
        self.assertEqual(self.err("t_exists").code, "EXISTS")
        self.assertEqual(self.err("t_missing").code, "NOT_FOUND")
        self.assertEqual(self.err("t_bad").message, "no such graph")

    def test_bad_token_is_refused(self):
        r = self.raw(b'{"id": 1, "token": "wrong", "op": "ping"}\n')
        self.assertEqual(r["error"]["code"], "BAD_TOKEN")

    def test_missing_token_is_refused(self):
        r = self.raw(b'{"id": 1, "op": "python", "args": {"code": "result = 1"}}\n')
        self.assertEqual(r["error"]["code"], "BAD_TOKEN")

    def test_bad_json(self):
        self.assertEqual(self.raw(b"not json\n")["error"]["code"], "BAD_JSON")

    def test_non_object_request(self):
        self.assertEqual(self.raw(b"[1, 2]\n")["error"]["code"], "BAD_JSON")

    def test_bad_wait_value(self):
        token = client.pick_session()["token"]
        r = self.raw(json.dumps({"id": 1, "token": token, "op": "ping", "wait_s": "soon"}).encode() + b"\n")
        self.assertEqual(r["error"]["code"], "BAD_ARGS")

    # busy
    def slow(self, seconds):
        def op():
            time.sleep(seconds)
            return "done"
        self.add_op("t_slow", op)
        t = threading.Thread(target=lambda: client.call("t_slow"))
        t.start()
        time.sleep(0.2)  # let it take the slot
        return t

    def test_second_request_gets_busy_with_a_retry_hint(self):
        t = self.slow(1.0)
        try:
            e = self.err("python", {"code": "result = 1"}, wait_s=0)
            self.assertEqual(e.code, "BUSY")
            self.assertEqual(e.retry_after_s, 2)
        finally:
            t.join()

    def test_second_request_queues_when_it_may_wait(self):
        t = self.slow(0.6)
        try:
            self.assertEqual(client.call("python", {"code": "result = 1"}, wait_s=5)["result"], 1)
        finally:
            t.join()

    def test_busy_request_did_not_run(self):
        ran = []
        self.add_op("t_mark", lambda: ran.append(1))
        t = self.slow(0.6)
        try:
            self.assertEqual(self.err("t_mark", wait_s=0).code, "BUSY")
        finally:
            t.join()
        self.assertEqual(ran, [])


if __name__ == "__main__":
    unittest.main()


class LightOps(unittest.TestCase):
    def test_ping_is_not_blocked_by_a_running_request(self):
        with _support.IsolatedState():
            srv = start_bridge()
            from sd_bridge import handlers
            handlers.OPS["t_slow"] = lambda: time.sleep(0.8)
            t = threading.Thread(target=lambda: client.call("t_slow"))
            t.start()
            try:
                time.sleep(0.2)
                self.assertIn("in_designer", client.call("ping", wait_s=0))
            finally:
                t.join()
                handlers.OPS.pop("t_slow", None)
                srv.stop()


class ErrorCodes(unittest.TestCase):
    def test_lookup_errors_are_not_found(self):
        from sd_bridge import handlers, server
        self.assertEqual(server.error_code_for(handlers.NotFound("no node")), "NOT_FOUND")
        self.assertEqual(server.error_code_for(IndexError("x")), "NOT_FOUND")
        self.assertEqual(server.error_dict(handlers.NotFound("no node with id '9'"))["message"], "no node with id '9'")
        self.assertEqual(server.error_code_for(ValueError("bad")), "INVALID")
