"""Newline-delimited JSON over TCP on 127.0.0.1, one server per Designer.

Request:  {"id": 1, "token": "...", "op": "ping", "args": {...},
           "wait_s": 10, "timeout_s": 120}
Success:  {"id": 1, "ok": true, "result": ..., "main_thread": true}
Failure:  {"id": 1, "ok": false,
           "error": {"code": "BUSY", "message": "...", "retry_after_s": 2}}

Each running bridge registers itself as <state dir>/sessions/<id>.json so a
client can find every Designer that is up and pick one. The id is the
process id.

Designer's API must be called from its main thread. When Qt is importable,
requests are queued and run by a QTimer on the main thread. If not (for
example when testing outside Designer), they run on the connection thread and
the response says so with "main_thread": false.

One request runs at a time. A request that arrives while another is running
waits up to wait_s seconds for its turn, then fails with BUSY and a
retry_after_s hint, without having run.

Jobs: the "jobs" op starts any other op in the background and returns at
once with a job id. A job holds the one-request slot until it finishes, so
everything else gets BUSY meanwhile, except the LIGHT_OPS (such as ping) and
the jobs op itself, which stay available to watch or cancel it. Ops written as
generators (see handlers.stepped) run one step per timer tick, which keeps
Designer's interface responsive and lets a cancel run the op's cleanup.
"""

import inspect
import json
import os
import queue
import secrets
import socket
import threading
import time
import traceback

from . import handlers, notice, policy

HOST = "127.0.0.1"
MAX_LINE = 4 * 1024 * 1024
DEFAULT_WAIT_S = 10.0
DEFAULT_TIMEOUT_S = 120.0
BUSY_RETRY_S = 2
MAX_FINISHED_JOBS = 50
MAX_JOB_WAIT_S = 120.0
STEP_BUDGET_S = 0.015  # how long one timer tick may spend stepping a job
CLIENT_QUIET_S = 600  # a client quiet this long is announced again

# Cheap, read-only ops that may run while a job holds the slot.
LIGHT_OPS = frozenset({"ping"})

try:
    from PySide6 import QtCore
except ImportError:
    try:
        from PySide2 import QtCore
    except ImportError:
        QtCore = None


def _jobs_signature(action, job=None, target=None, args=None, for_s=0):
    """The jobs op: start, status, wait, cancel or list background jobs.

    This function only documents the signature; the server handles the op."""


def _rotate_token_signature():
    """Give the bridge a new token. Only the registry file holds it, so a
    client that reads that file on each call keeps working.

    This function only documents the signature; the server handles the op."""


SERVER_OPS = {"jobs": _jobs_signature, "rotate_token": _rotate_token_signature}


def state_dir():
    """Where the bridge keeps its session files and captures.

    SD_MCP_STATE_DIR overrides the default so tests never touch a live
    Designer's files."""
    return os.environ.get("SD_MCP_STATE_DIR") or os.path.join(os.path.expanduser("~"), ".sd_bridge")


def sessions_dir():
    return os.path.join(state_dir(), "sessions")


def error_code_for(exc):
    if isinstance(exc, TypeError) and "argument" in str(exc):
        return "BAD_ARGS"
    if isinstance(exc, FileExistsError):
        return "EXISTS"
    if isinstance(exc, (FileNotFoundError, LookupError)):
        return "NOT_FOUND"
    if isinstance(exc, ValueError):
        return "INVALID"
    return "INTERNAL"


def error_dict(exc):
    code = error_code_for(exc)
    err = {"code": code, "message": str(exc) or type(exc).__name__, "type": type(exc).__name__}
    if code == "INTERNAL":
        err["traceback"] = traceback.format_exc()[-2000:]
    return err


class BridgeServer:
    def __init__(self, port=None, session_id=None):
        self.port = int(port if port is not None else os.environ.get("SD_BRIDGE_PORT", 0))
        self.token = None
        self.id = str(session_id or os.getpid())
        self._sock = None
        self._thread = None
        self._stop = threading.Event()
        self._queue = queue.Queue()
        self._slot = threading.Lock()  # one request or job at a time
        self._timer = None
        self._registry_file = None
        self._jobs = {}  # id -> job dict, oldest first
        self._jobs_lock = threading.Lock()
        self._next_job = 1
        self._current = None  # the job being stepped on the main thread
        self._notices = []  # [kind, first_try_time] shown on the main thread
        self._notice_try = 0.0
        self._last_client = 0.0

    # lifecycle
    def start(self):
        os.makedirs(sessions_dir(), exist_ok=True)
        if os.name == "posix":  # the token is in these files
            os.chmod(sessions_dir(), 0o700)
        self.token = secrets.token_hex(16)
        self._sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        # No SO_REUSEADDR: on Windows it would let a second Designer share
        # the first one's port. A second bridge must get its own.
        self._sock.bind((HOST, self.port))
        self.port = self._sock.getsockname()[1]
        self._sock.listen(5)
        self._sock.settimeout(0.5)
        self._write_registry()
        self._notices.append(["ready", time.time()])
        self._thread = threading.Thread(target=self._accept_loop, daemon=True)
        self._thread.start()
        if QtCore is not None and QtCore.QCoreApplication.instance() is not None:
            self._timer = QtCore.QTimer()
            self._timer.timeout.connect(self._tick)
            self._timer.start(30)

    def stop(self):
        self._stop.set()
        with self._jobs_lock:
            for job in self._jobs.values():
                if job["state"] == "running":
                    job["cancel"] = True
        if self._timer is not None:
            # Let a running job clean up (restore graph settings) before the
            # timer goes away.
            if self._current is not None:
                try:
                    self._step(self._current)
                except Exception:
                    pass
            self._timer.stop()
            self._timer = None
        if self._sock is not None:
            try:
                self._sock.close()
            except OSError:
                pass
        if self._registry_file:
            try:
                os.remove(self._registry_file)
            except OSError:
                pass

    def _write_registry(self):
        info = {
            "id": self.id,
            "pid": os.getpid(),
            "port": self.port,
            "token": self.token,
            "started": time.strftime("%Y-%m-%dT%H:%M:%S"),
        }
        path = os.path.join(sessions_dir(), self.id + ".json")
        tmp = path + ".tmp"
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w") as f:
            json.dump(info, f)
        os.replace(tmp, path)
        self._registry_file = path

    # networking
    def _accept_loop(self):
        while not self._stop.is_set():
            try:
                conn, _ = self._sock.accept()
            except socket.timeout:
                continue
            except OSError:
                break
            threading.Thread(target=self._serve, args=(conn,), daemon=True).start()

    def _serve(self, conn):
        buf = b""
        conn.settimeout(1.0)
        with conn:
            while not self._stop.is_set():
                try:
                    chunk = conn.recv(65536)
                except socket.timeout:
                    continue
                except OSError:
                    return
                if not chunk:
                    return
                buf += chunk
                if len(buf) > MAX_LINE:
                    conn.sendall((json.dumps(self._err(None, "TOO_LARGE", "request exceeds %d bytes" % MAX_LINE)) + "\n").encode("utf-8"))
                    return
                while b"\n" in buf:
                    line, buf = buf.split(b"\n", 1)
                    if line.strip():
                        resp = self._handle_line(line)
                        conn.sendall((json.dumps(resp) + "\n").encode("utf-8"))

    # dispatch
    @staticmethod
    def _err(rid, code, message, **extra):
        return {"id": rid, "ok": False, "error": dict({"code": code, "message": message}, **extra)}

    def _handle_line(self, line):
        try:
            req = json.loads(line.decode("utf-8"))
            if not isinstance(req, dict):
                raise ValueError("request must be an object")
        except ValueError:
            return self._err(None, "BAD_JSON", "request is not valid JSON")
        rid = req.get("id")
        if not secrets.compare_digest(str(req.get("token", "")), self.token):
            return self._err(rid, "BAD_TOKEN", "bad token")
        self._note_client()
        op = req.get("op")
        fn = handlers.OPS.get(op)
        if fn is None and op not in SERVER_OPS:
            return self._err(rid, "UNKNOWN_OP", "unknown op: %s" % op)
        args = req.get("args") or {}
        if not isinstance(args, dict):
            return self._err(rid, "BAD_ARGS", "args must be an object")
        try:
            wait_s = float(req.get("wait_s", DEFAULT_WAIT_S))
            timeout_s = float(req.get("timeout_s", DEFAULT_TIMEOUT_S))
        except (TypeError, ValueError):
            return self._err(rid, "BAD_ARGS", "wait_s and timeout_s must be numbers")

        if op == "rotate_token":
            policy.audit(self.id, op, "run")
            self.token = secrets.token_hex(16)
            self._write_registry()
            return {"id": rid, "ok": True, "result": {"rotated": True}, "main_thread": False}

        reason = policy.check(op, args)
        if reason:
            policy.audit(self.id, op, "denied", args, reason)
            return self._err(rid, "DENIED", reason)
        if op == "jobs":
            return self._handle_jobs(rid, args, wait_s)
        policy.audit(self.id, op, "run", args)

        if op in LIGHT_OPS:
            return self._respond(rid, self._execute(fn, args, timeout_s))
        if not self._slot.acquire(timeout=max(0.0, wait_s)):
            return self._err(rid, "BUSY", self._busy_message(), retry_after_s=BUSY_RETRY_S)
        try:
            return self._respond(rid, self._execute(fn, args, timeout_s))
        finally:
            self._slot.release()

    def _note_client(self):
        """Announce a client that is new, or back after ten quiet minutes."""
        now = time.time()
        if now - self._last_client > CLIENT_QUIET_S:
            self._notices.append(["client", now])
        self._last_client = now

    def _show_notices(self):
        """Main thread. Designer's window may not exist yet at plugin start,
        so a notice is retried about once a second for two minutes."""
        now = time.time()
        if not self._notices or now - self._notice_try < 1.0:
            return
        self._notice_try = now
        kind, first = self._notices[0]
        try:
            if kind == "ready":
                shown = notice.ready(self.port)
            else:
                shown = notice.client_connected()
        except Exception:
            shown = False
        if shown or now - first > 120:
            self._notices.pop(0)

    def _busy_message(self):
        with self._jobs_lock:
            running = [j for j in self._jobs.values() if j["state"] == "running"]
        if running:
            return "Designer is busy with job %s (%s)" % (running[0]["id"], running[0]["op"])
        return "Designer is busy with another request"

    @staticmethod
    def _respond(rid, box):
        if "response" in box:  # a timeout or cancellation, already shaped
            return dict(box["response"], id=rid)
        if "error" in box:
            return {"id": rid, "ok": False, "error": box["error"]}
        return {"id": rid, "ok": True, "result": box.get("result"), "main_thread": box.get("main_thread", False)}

    def _execute(self, fn, args, timeout_s):
        """Run fn(**args) on Designer's main thread when there is one."""
        box = {}
        if self._timer is None:
            self._run(fn, args, box)
            box["main_thread"] = False
            return box
        done = threading.Event()
        self._queue.put((fn, args, box, done))
        if not done.wait(timeout=timeout_s):
            box["cancelled"] = True
            if box.get("started"):
                msg = "still running after %.0f s; it may finish later" % timeout_s
            else:
                msg = "Designer's main thread did not pick the request up within %.0f s; it was cancelled" % timeout_s
            return {"response": self._err(None, "TIMEOUT", msg)}
        box["main_thread"] = True
        return box

    @staticmethod
    def _run(fn, args, box):
        try:
            box["result"] = fn(**args)
        except Exception as exc:
            box["error"] = error_dict(exc)

    # main-thread work, one timer tick at a time
    def _tick(self):
        self._show_notices()
        for _ in range(8):
            try:
                fn, args, box, done = self._queue.get_nowait()
            except queue.Empty:
                break
            if box.get("cancelled"):
                done.set()
                continue
            box["started"] = True
            self._run(fn, args, box)
            done.set()
        job = self._current
        if job is not None:
            deadline = time.time() + STEP_BUDGET_S
            while time.time() < deadline:
                if self._step(job):
                    self._current = None
                    break

    # jobs
    def _handle_jobs(self, rid, args, wait_s):
        try:
            bound = inspect.signature(_jobs_signature).bind(**args)
        except TypeError as exc:
            return self._err(rid, "BAD_ARGS", str(exc))
        bound.apply_defaults()
        action = bound.arguments["action"]
        if action == "list":
            with self._jobs_lock:
                jobs = [self._snapshot(j, with_result=False) for j in self._jobs.values()]
            return {"id": rid, "ok": True, "result": {"jobs": jobs}, "main_thread": False}
        if action == "start":
            return self._start_job(rid, bound.arguments, wait_s)
        if action not in ("status", "wait", "cancel"):
            return self._err(rid, "INVALID", "action must be start, status, wait, cancel or list")
        job = self._find_job(bound.arguments["job"])
        if job is None:
            return self._err(rid, "NOT_FOUND", "no job %r" % (bound.arguments["job"],))
        if action == "cancel":
            if job["state"] == "running":
                job["cancel"] = True
                job["event"].wait(timeout=5)
        elif action == "wait":
            try:
                limit = min(max(float(bound.arguments["for_s"] or 0), 0.0), MAX_JOB_WAIT_S)
            except (TypeError, ValueError):
                return self._err(rid, "BAD_ARGS", "for_s must be a number")
            job["event"].wait(timeout=limit)
        return {"id": rid, "ok": True, "result": self._snapshot(job), "main_thread": False}

    def _find_job(self, ident):
        with self._jobs_lock:
            if ident is None and self._jobs:
                return list(self._jobs.values())[-1]
            return self._jobs.get(str(ident))

    def _start_job(self, rid, a, wait_s):
        target = a["target"]
        fn = handlers.OPS.get(target)
        if fn is None or target in LIGHT_OPS:
            return self._err(rid, "UNKNOWN_OP", "cannot run %r as a job" % (target,))
        job_args = a["args"] or {}
        if not isinstance(job_args, dict):
            return self._err(rid, "BAD_ARGS", "args must be an object")
        try:
            inspect.signature(fn).bind(**job_args)
        except TypeError as exc:
            return self._err(rid, "BAD_ARGS", str(exc))
        if not self._slot.acquire(timeout=max(0.0, wait_s)):
            return self._err(rid, "BUSY", self._busy_message(), retry_after_s=BUSY_RETRY_S)
        policy.audit(self.id, target, "run (job)", job_args)
        steps = getattr(fn, "steps", None)
        gen = steps(**job_args) if steps else self._single_step(fn, job_args)
        with self._jobs_lock:
            jid = str(self._next_job)
            self._next_job += 1
            job = {
                "id": jid, "op": target, "state": "running", "gen": gen, "cancel": False,
                "progress": {"done": 0, "total": 1, "message": "queued"},
                "started": time.time(), "finished": None, "event": threading.Event(),
                "result": None, "error": None,
            }
            self._jobs[jid] = job
        if self._timer is not None:
            self._current = job
        else:
            threading.Thread(target=self._thread_job, args=(job,), daemon=True).start()
        return {"id": rid, "ok": True, "result": self._snapshot(job), "main_thread": self._timer is not None}

    @staticmethod
    def _single_step(fn, args):
        yield (0, 1, "running")
        return fn(**args)

    def _thread_job(self, job):
        while not self._step(job):
            pass

    def _step(self, job):
        """Advance a job by one step. True when it has finished."""
        if job["state"] != "running":
            return True
        if job["cancel"]:
            try:
                job["gen"].close()  # runs the op's finally blocks
            except Exception:
                pass
            self._finish(job, "cancelled")
            return True
        try:
            value = next(job["gen"])
            if isinstance(value, tuple) and len(value) == 3:
                job["progress"] = {"done": value[0], "total": value[1], "message": value[2]}
            return False
        except StopIteration as stop:
            job["result"] = stop.value
            self._finish(job, "done")
        except Exception as exc:
            job["error"] = error_dict(exc)
            self._finish(job, "failed")
        return True

    def _finish(self, job, state):
        job["state"] = state
        job["finished"] = time.time()
        job["event"].set()
        try:
            self._slot.release()
        except RuntimeError:
            pass
        with self._jobs_lock:
            finished = [k for k, j in self._jobs.items() if j["state"] != "running"]
            for k in finished[:-MAX_FINISHED_JOBS]:
                del self._jobs[k]

    @staticmethod
    def _snapshot(job, with_result=True):
        end = job["finished"] or time.time()
        out = {
            "job": job["id"], "op": job["op"], "state": job["state"],
            "progress": dict(job["progress"]), "elapsed_s": round(end - job["started"], 2),
        }
        if with_result and job["state"] == "done":
            out["result"] = job["result"]
        if with_result and job["state"] == "failed":
            out["error"] = job["error"]
        return out
