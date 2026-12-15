"""Shared test setup: import paths and an isolated state directory.

Tests must never touch ~/.sd_bridge, which a running Designer may be
using, so every test that starts a bridge points SD_MCP_STATE_DIR at a
temporary folder.
"""

import os
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "src")
PAYLOAD = os.path.join(SRC, "sd_mcp", "payload")

for p in (SRC, PAYLOAD):
    if p not in sys.path:
        sys.path.insert(0, p)


class IsolatedState:
    """Context manager: a throwaway SD_MCP_STATE_DIR."""

    def __enter__(self):
        self._tmp = tempfile.TemporaryDirectory()
        self._old = os.environ.get("SD_MCP_STATE_DIR")
        os.environ["SD_MCP_STATE_DIR"] = self._tmp.name
        return self._tmp.name

    def __exit__(self, *exc):
        if self._old is None:
            os.environ.pop("SD_MCP_STATE_DIR", None)
        else:
            os.environ["SD_MCP_STATE_DIR"] = self._old
        self._tmp.cleanup()
