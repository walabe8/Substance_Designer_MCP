"""sd_bridge: a localhost JSON bridge into Substance 3D Designer.

Designer loads this package from sduserplugins and calls the two functions
below. The bridge lets an external MCP server read the open packages and run
Python inside Designer. It listens on 127.0.0.1 only and needs a token.
"""

import os

from . import server

_server = None


def initializeSDPlugin():
    global _server
    if os.environ.get("SD_MCP_AUTOSTART", "1").strip().lower() in ("0", "false", "no", "off"):
        return
    if _server is None:
        _server = server.BridgeServer()
        _server.start()


def uninitializeSDPlugin():
    global _server
    if _server is not None:
        _server.stop()
        _server = None
