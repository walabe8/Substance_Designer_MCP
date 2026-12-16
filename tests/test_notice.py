import os
import unittest

from tests import _support  # noqa: F401
from tests._support import IsolatedState
from sd_bridge import notice, server


class NoticeTests(unittest.TestCase):
    def setUp(self):
        self.shown = []
        self._ready, self._client = notice.ready, notice.client_connected
        notice.ready = lambda port: self.shown.append(("ready", port)) or True
        notice.client_connected = lambda: self.shown.append(("client",)) or True

    def tearDown(self):
        notice.ready, notice.client_connected = self._ready, self._client

    def test_ready_queued_at_start_and_shown_on_tick(self):
        with IsolatedState():
            s = server.BridgeServer()
            s.start()
            try:
                self.assertEqual(s._notices[0][0], "ready")
                s._show_notices()
                self.assertEqual(self.shown, [("ready", s.port)])
                self.assertEqual(s._notices, [])
            finally:
                s.stop()

    def test_client_announced_once_until_quiet(self):
        with IsolatedState():
            s = server.BridgeServer()
            s._note_client()
            s._note_client()
            self.assertEqual([n[0] for n in s._notices], ["client"])
            s._last_client -= server.CLIENT_QUIET_S + 1
            s._note_client()
            self.assertEqual([n[0] for n in s._notices], ["client", "client"])

    def test_failed_notice_is_retried_then_dropped(self):
        notice.ready = lambda port: False
        s = server.BridgeServer()
        s._notices.append(["ready", 0.0])  # first tried long ago
        s._show_notices()
        self.assertEqual(s._notices, [])
        s._notices.append(["ready", __import__("time").time()])
        s._notice_try = 0.0
        s._show_notices()
        self.assertEqual(len(s._notices), 1)

    def test_show_never_raises_without_designer(self):
        self.assertFalse(notice.show("x"))

    def test_can_be_turned_off(self):
        os.environ["SD_MCP_NOTIFY"] = "0"
        try:
            self.assertFalse(notice.enabled())
        finally:
            del os.environ["SD_MCP_NOTIFY"]


if __name__ == "__main__":
    unittest.main()
