import threading
import time
import unittest

from tests import _support
from sd_mcp import client


def stepper(n=3, pause=0.0, fail_at=None, log=None):
    """A stepped op: n steps, optional pause, optional failure, cleanup log."""
    log = log if log is not None else []
    try:
        for i in range(n):
            if fail_at == i:
                raise ValueError("step %d failed" % i)
            if pause:
                time.sleep(pause)
            yield (i, n, "step %d" % i)
        return {"steps": n}
    finally:
        log.append("cleaned")


class Jobs(unittest.TestCase):
    def setUp(self):
        self._state = _support.IsolatedState()
        self._state.__enter__()
        from sd_bridge import handlers, server
        self.handlers = handlers
        self.srv = server.BridgeServer(port=0)
        self.srv.start()
        self.log = []
        self._added = []

        def op(n=3, pause=0.0, fail_at=None):
            return handlers.stepped(stepper)(n=n, pause=pause, fail_at=fail_at, log=self.log)

        op.steps = lambda n=3, pause=0.0, fail_at=None: stepper(n, pause, fail_at, self.log)
        self.add_op("t_steps", op)

    def tearDown(self):
        for name in self._added:
            self.handlers.OPS.pop(name, None)
        self.srv.stop()
        self._state.__exit__(None, None, None)

    def add_op(self, name, fn):
        self.handlers.OPS[name] = fn
        self._added.append(name)

    def jobs(self, action, **kw):
        return client.call("jobs", dict(action=action, **kw))

    def start(self, target, args=None, **kw):
        return self.jobs("start", target=target, args=args or {}, **kw)["job"]

    def wait_done(self, job, limit=5):
        return self.jobs("wait", job=job, for_s=limit)

    # lifecycle
    def test_runs_to_done_with_result_and_progress(self):
        job = self.start("t_steps", {"n": 4})
        r = self.wait_done(job)
        self.assertEqual(r["state"], "done")
        self.assertEqual(r["result"], {"steps": 4})
        self.assertEqual(r["progress"]["done"], 3)
        self.assertEqual(r["progress"]["total"], 4)
        self.assertEqual(self.log, ["cleaned"])

    def test_plain_op_runs_as_a_single_step_job(self):
        job = self.start("python", {"code": "result = 6 * 7"})
        r = self.wait_done(job)
        self.assertEqual(r["state"], "done")
        self.assertEqual(r["result"], {"result": 42, "stdout": ""})

    def test_failure_is_reported_with_a_code_and_cleanup_ran(self):
        job = self.start("t_steps", {"n": 3, "fail_at": 1})
        r = self.wait_done(job)
        self.assertEqual(r["state"], "failed")
        self.assertEqual(r["error"]["code"], "INVALID")
        self.assertIn("step 1 failed", r["error"]["message"])
        self.assertEqual(self.log, ["cleaned"])

    def test_cancel_runs_cleanup_and_frees_the_slot(self):
        job = self.start("t_steps", {"n": 1000, "pause": 0.01})
        time.sleep(0.1)
        r = self.jobs("cancel", job=job)
        self.assertEqual(r["state"], "cancelled")
        self.assertEqual(self.log, ["cleaned"])
        self.assertIn("in_designer", client.call("python", {"code": "result = {'in_designer': 1}"})["result"])

    def test_status_while_running_and_default_job(self):
        job = self.start("t_steps", {"n": 1000, "pause": 0.01})
        try:
            r = self.jobs("status")  # no id: the most recent job
            self.assertEqual((r["job"], r["state"]), (job, "running"))
        finally:
            self.jobs("cancel", job=job)

    def test_wait_returns_early_when_done_and_times_out_when_not(self):
        quick = self.start("t_steps", {"n": 2})
        t = time.time()
        self.assertEqual(self.wait_done(quick, 5)["state"], "done")
        self.assertLess(time.time() - t, 2)
        slow = self.start("t_steps", {"n": 1000, "pause": 0.01})
        try:
            self.assertEqual(self.jobs("wait", job=slow, for_s=0.3)["state"], "running")
        finally:
            self.jobs("cancel", job=slow)

    def test_list_shows_recent_jobs_without_results(self):
        self.wait_done(self.start("t_steps"))
        jobs = self.jobs("list")["jobs"]
        self.assertEqual(len(jobs), 1)
        self.assertNotIn("result", jobs[0])

    # exclusivity
    def test_other_ops_get_busy_while_a_job_runs_but_ping_and_jobs_do_not(self):
        job = self.start("t_steps", {"n": 1000, "pause": 0.01})
        try:
            with self.assertRaises(client.BridgeError) as cm:
                client.call("python", {"code": "result = 1"}, wait_s=0)
            self.assertEqual(cm.exception.code, "BUSY")
            self.assertIn("job %s" % job, cm.exception.message)
            self.assertIn("in_designer", client.call("ping", wait_s=0))
            self.assertEqual(self.jobs("status", job=job)["state"], "running")
        finally:
            self.jobs("cancel", job=job)

    def test_second_job_gets_busy(self):
        job = self.start("t_steps", {"n": 1000, "pause": 0.01})
        try:
            with self.assertRaises(client.BridgeError) as cm:
                self.jobs("start", target="t_steps", args={}, wait_s=0) if False else client.call(
                    "jobs", {"action": "start", "target": "t_steps", "args": {}}, wait_s=0)
            self.assertEqual(cm.exception.code, "BUSY")
        finally:
            self.jobs("cancel", job=job)

    def test_slot_is_free_after_a_job_finishes(self):
        self.wait_done(self.start("t_steps"))
        self.assertEqual(client.call("python", {"code": "result = 5"})["result"], 5)

    # validation
    def err(self, action, **kw):
        with self.assertRaises(client.BridgeError) as cm:
            self.jobs(action, **kw)
        return cm.exception

    def test_unknown_target(self):
        self.assertEqual(self.err("start", target="nope").code, "UNKNOWN_OP")

    def test_ping_and_jobs_cannot_be_jobs(self):
        self.assertEqual(self.err("start", target="ping").code, "UNKNOWN_OP")
        self.assertEqual(self.err("start", target="jobs").code, "UNKNOWN_OP")

    def test_bad_arguments_are_refused_before_starting(self):
        self.assertEqual(self.err("start", target="python", args={}).code, "BAD_ARGS")
        self.assertEqual(self.jobs("list")["jobs"], [])
        self.assertEqual(client.call("python", {"code": "result = 1"})["result"], 1)  # slot not held

    def test_unknown_job_and_action(self):
        self.assertEqual(self.err("status", job="99").code, "NOT_FOUND")
        self.assertEqual(self.err("explode").code, "INVALID")

    def test_missing_action(self):
        with self.assertRaises(client.BridgeError) as cm:
            client.call("jobs", {})
        self.assertEqual(cm.exception.code, "BAD_ARGS")

    def test_finished_jobs_are_trimmed(self):
        from sd_bridge import server
        old = server.MAX_FINISHED_JOBS
        server.MAX_FINISHED_JOBS = 3
        try:
            for _ in range(6):
                self.wait_done(self.start("t_steps", {"n": 1}))
            self.assertLessEqual(len(self.jobs("list")["jobs"]), 3)
        finally:
            server.MAX_FINISHED_JOBS = old


class Stepped(unittest.TestCase):
    def test_stepped_runs_to_the_end_when_called_directly(self):
        from sd_bridge import handlers
        run = handlers.stepped(stepper)
        self.assertEqual(run(n=2), {"steps": 2})
        self.assertIs(run.steps, stepper)

    def test_export_ops_are_stepped_and_keep_their_signature(self):
        import inspect
        from sd_bridge import handlers
        for name in ("export_textures", "export_sbsar"):
            fn = handlers.OPS[name]
            self.assertTrue(hasattr(fn, "steps"), name)
            self.assertIn("path", inspect.signature(fn).parameters)


if __name__ == "__main__":
    unittest.main()
