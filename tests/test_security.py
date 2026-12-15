import io
import json
import os
import stat
import unittest
from unittest import mock

from tests import _support
from sd_mcp import client, mcp_server


def read_text(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


def read_json(path):
    return json.loads(read_text(path))


def start_bridge():
    from sd_bridge import server
    srv = server.BridgeServer(port=0)
    srv.start()
    return srv


class Policy(unittest.TestCase):
    def setUp(self):
        self._state = _support.IsolatedState()
        self.dir = self._state.__enter__()
        for var in ("SD_MCP_ALLOW_PYTHON", "SD_MCP_READ_ONLY", "SD_MCP_ALLOWED_OPS"):
            os.environ.pop(var, None)
        from sd_bridge import policy
        self.policy = policy
        self.srv = start_bridge()

    def tearDown(self):
        for var in ("SD_MCP_ALLOW_PYTHON", "SD_MCP_READ_ONLY", "SD_MCP_ALLOWED_OPS"):
            os.environ.pop(var, None)
        self.srv.stop()
        self._state.__exit__(None, None, None)

    def config(self, **values):
        with open(os.path.join(self.dir, "config.json"), "w") as f:
            json.dump(values, f)

    def code(self, op, args=None):
        """The error code an op gets, or None if it was not refused."""
        try:
            client.call(op, args)
        except client.BridgeError as e:
            return e.code
        return None

    def audit_lines(self):
        try:
            with open(os.path.join(self.dir, "audit.log")) as f:
                return [json.loads(line) for line in f if line.strip()]
        except OSError:
            return []

    # defaults
    def test_defaults_allow_everything(self):
        self.assertEqual(client.call("python", {"code": "result = 1"})["result"], 1)

    # python switch
    def test_config_can_turn_python_off(self):
        self.config(allow_python=False)
        self.assertEqual(self.code("python", {"code": "result = 1"}), "DENIED")
        self.assertIsNone(self.code("inspect"))

    def test_denial_names_the_way_back(self):
        self.config(allow_python=False)
        with self.assertRaises(client.BridgeError) as cm:
            client.call("python", {"code": "result = 1"})
        self.assertIn("sd-mcp security set --allow-python", cm.exception.message)

    def test_env_can_turn_python_off(self):
        os.environ["SD_MCP_ALLOW_PYTHON"] = "0"
        self.assertEqual(self.code("python", {"code": "result = 1"}), "DENIED")

    def test_env_overrides_config(self):
        self.config(allow_python=False)
        os.environ["SD_MCP_ALLOW_PYTHON"] = "1"
        self.assertIsNone(self.code("python", {"code": "result = 1"}))

    def test_change_applies_without_restart(self):
        self.assertIsNone(self.code("python", {"code": "result = 1"}))
        self.config(allow_python=False)
        self.assertEqual(self.code("python", {"code": "result = 1"}), "DENIED")
        self.config(allow_python=True)
        self.assertIsNone(self.code("python", {"code": "result = 1"}))

    # read only
    def test_read_only_blocks_every_op_that_changes_things(self):
        self.config(read_only=True)
        for op in ("new_package", "new_graph", "new_node", "move_node", "delete_node", "connect",
                   "set_param", "save_package", "export_textures", "export_sbsar", "python"):
            self.assertEqual(self.code(op, {}), "DENIED", op)

    def test_read_only_still_allows_reads(self):
        self.config(read_only=True)
        for op in ("ping", "inspect", "capture", "compare"):
            self.assertNotEqual(self.code(op, {}), "DENIED", op)

    def test_unknown_ops_count_as_writes(self):
        from sd_bridge import handlers
        handlers.OPS["t_new"] = lambda: 1
        try:
            self.config(read_only=True)
            self.assertEqual(self.code("t_new"), "DENIED")
        finally:
            handlers.OPS.pop("t_new", None)

    # allow list
    def test_allowed_ops_limits_everything_else(self):
        self.config(allowed_ops=["inspect"])
        self.assertIsNone(self.code("inspect"))
        self.assertEqual(self.code("python", {"code": "result = 1"}), "DENIED")
        self.assertEqual(self.code("new_node", {"definition": "x"}), "DENIED")

    def test_ping_and_jobs_are_never_blocked(self):
        self.config(allowed_ops=[], read_only=True)
        self.assertIsNone(self.code("ping"))
        self.assertIsNone(self.code("jobs", {"action": "list"}))

    def test_env_allowed_ops(self):
        os.environ["SD_MCP_ALLOWED_OPS"] = "inspect, capture"
        self.assertIsNone(self.code("inspect"))
        self.assertEqual(self.code("new_package"), "DENIED")

    # jobs cannot be a way round
    def test_jobs_respect_the_policy_for_their_target(self):
        self.config(allow_python=False)
        self.assertEqual(self.code("jobs", {"action": "start", "target": "python", "args": {"code": "result = 1"}}), "DENIED")
        self.config(read_only=True)
        self.assertEqual(self.code("jobs", {"action": "start", "target": "export_textures", "args": {"path": "x"}}), "DENIED")

    # fail closed
    def test_broken_config_fails_closed(self):
        with open(os.path.join(self.dir, "config.json"), "w") as f:
            f.write("{not json")
        with self.assertRaises(client.BridgeError) as cm:
            client.call("python", {"code": "result = 1"})
        self.assertEqual(cm.exception.code, "DENIED")
        self.assertIn("config.json is not usable", cm.exception.message)
        self.assertEqual(self.code("new_package"), "DENIED")
        self.assertNotEqual(self.code("inspect"), "DENIED")

    def test_wrong_types_fail_closed(self):
        self.config(allow_python="yes")
        self.assertEqual(self.code("python", {"code": "result = 1"}), "DENIED")
        self.config(allowed_ops="inspect")
        self.assertEqual(self.code("new_package"), "DENIED")

    # audit
    def test_audit_records_code_and_writes_but_not_reads(self):
        client.call("python", {"code": "result = 1"})
        client.call("inspect")
        client.call("ping")
        lines = self.audit_lines()
        self.assertEqual([l["op"] for l in lines], ["python"])
        self.assertEqual(lines[0]["outcome"], "run")
        self.assertEqual(lines[0]["args"], "result = 1")

    def test_audit_records_denials_even_for_reads(self):
        self.config(allowed_ops=["python"])
        self.code("inspect")
        (line,) = self.audit_lines()
        self.assertEqual((line["op"], line["outcome"]), ("inspect", "denied"))
        self.assertIn("allowed_ops", line["reason"])

    def test_audit_records_job_targets(self):
        client.call("jobs", {"action": "start", "target": "python", "args": {"code": "result = 1"}})
        client.call("jobs", {"action": "wait", "for_s": 2})
        outcomes = [(l["op"], l["outcome"]) for l in self.audit_lines()]
        self.assertIn(("python", "run (job)"), outcomes)

    def test_audit_never_holds_the_token_and_truncates_long_code(self):
        token = client.pick_session()["token"]
        client.call("python", {"code": "x = 1\n" * 500 + "result = 1"})
        text = read_text(os.path.join(self.dir, "audit.log"))
        self.assertNotIn(token, text)
        self.assertLess(len(text), 600)
        self.assertNotIn("\\n", json.loads(text.splitlines()[0])["args"])

    def test_audit_log_rotates(self):
        path = os.path.join(self.dir, "audit.log")
        with open(path, "w") as f:
            f.write("x" * (self.policy.AUDIT_MAX_BYTES + 1))
        client.call("python", {"code": "result = 1"})
        self.assertTrue(os.path.exists(path + ".1"))
        self.assertEqual(len(self.audit_lines()), 1)

    # token rotation
    def test_rotating_the_token_locks_out_the_old_one(self):
        old = client.pick_session()["token"]
        client.call("rotate_token")
        new = client.pick_session()["token"]
        self.assertNotEqual(old, new)
        self.assertIn("in_designer", client.call("ping"))  # the client re-reads the file
        import socket
        with socket.create_connection(("127.0.0.1", self.srv.port), timeout=5) as s:
            s.sendall(json.dumps({"id": 1, "token": old, "op": "ping"}).encode() + b"\n")
            reply = json.loads(s.recv(65536).decode())
        self.assertEqual(reply["error"]["code"], "BAD_TOKEN")

    @unittest.skipUnless(os.name == "posix", "file modes are a POSIX idea")
    def test_session_file_is_private(self):
        path = os.path.join(self.dir, "sessions", self.srv.id + ".json")
        self.assertEqual(stat.S_IMODE(os.stat(path).st_mode), 0o600)
        self.assertEqual(stat.S_IMODE(os.stat(os.path.dirname(path)).st_mode), 0o700)

    # the MCP side
    def listed(self):
        stdin = io.StringIO(json.dumps({"jsonrpc": "2.0", "id": 1, "method": "tools/list"}) + "\n")
        stdout = io.StringIO()
        with mock.patch("sys.stdin", stdin), mock.patch("sys.stdout", stdout):
            mcp_server.serve()
        return {t["name"] for t in json.loads(stdout.getvalue())["result"]["tools"]}

    def test_tools_that_would_be_refused_are_hidden(self):
        self.assertIn("sd_python", self.listed())
        self.config(allow_python=False)
        names = self.listed()
        self.assertNotIn("sd_python", names)
        self.assertIn("sd_inspect", names)

    def test_read_only_hides_writers_and_keeps_readers(self):
        self.config(read_only=True)
        names = self.listed()
        for gone in ("sd_new_node", "sd_connect", "sd_export_textures", "sd_save_package", "sd_python"):
            self.assertNotIn(gone, names)
        for kept in ("sd_ping", "sd_inspect", "sd_capture", "sd_compare", "sd_jobs", "sd_sessions"):
            self.assertIn(kept, names)

    # config writing
    def test_write_config_merges_and_rejects_unknown_keys(self):
        self.policy.write_config(allow_python=False)
        self.policy.write_config(read_only=True)
        data = read_json(os.path.join(self.dir, "config.json"))
        self.assertEqual(data, {"allow_python": False, "read_only": True})
        with self.assertRaises(ValueError):
            self.policy.write_config(surprise=1)


class SecurityCli(unittest.TestCase):
    def test_set_and_show(self):
        from sd_mcp import cli
        with _support.IsolatedState() as d:
            out = io.StringIO()
            with mock.patch("sys.stdout", out):
                cli.main(["security", "set", "--no-python", "--read-only", "--allowed-ops", "inspect,capture"])
            data = read_json(os.path.join(d, "config.json"))
            self.assertEqual(data, {"allow_python": False, "read_only": True, "allowed_ops": ["inspect", "capture"]})
            self.assertIn("allow_python: False", out.getvalue())
            with mock.patch("sys.stdout", io.StringIO()):
                cli.main(["security", "set", "--allow-python", "--writable", "--allowed-ops", "all"])
            data = read_json(os.path.join(d, "config.json"))
            self.assertEqual(data, {"allow_python": True, "read_only": False, "allowed_ops": None})

    def test_set_with_nothing_to_change_is_a_clear_exit(self):
        from sd_mcp import cli
        with _support.IsolatedState():
            with self.assertRaises(SystemExit):
                cli.main(["security", "set"])


if __name__ == "__main__":
    unittest.main()
