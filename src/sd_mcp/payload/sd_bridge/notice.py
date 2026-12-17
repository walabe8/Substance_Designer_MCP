"""Tell the person in Designer what the bridge is doing.

Two moments matter: the bridge is listening, and an MCP client has made its
first request. Each shows a short message in the status bar and a small toast
in the corner of the main window. Everything here must run on the main thread,
and nothing here may raise: a notice is never worth breaking a request.

Set SD_MCP_NOTIFY=0 to turn the messages off.
"""

import os

try:
    from PySide6 import QtCore, QtWidgets
except ImportError:  # Designer before 14
    try:
        from PySide2 import QtCore, QtWidgets
    except ImportError:
        QtCore = QtWidgets = None

TOAST_MS = 4500
_toast = None  # keep a reference so the label is not collected early


def enabled():
    return os.environ.get("SD_MCP_NOTIFY", "1").strip().lower() not in ("0", "false", "no", "off")


def _main_window():
    import sd
    return sd.getContext().getSDApplication().getQtForPythonUIMgr().getMainWindow()


def show(text):
    """Show text in Designer. Returns True if something was shown."""
    global _toast
    print("[sd-mcp] " + text)  # Designer's log always gets it
    if not enabled() or QtWidgets is None:
        return False
    try:
        win = _main_window()
    except Exception:
        return False
    if win is None:
        return False
    shown = False
    try:
        win.statusBar().showMessage(text, TOAST_MS * 2)
        shown = True
    except Exception:
        pass
    try:
        if _toast is not None:
            _toast.close()
        label = QtWidgets.QLabel(text, win)
        label.setWindowFlags(QtCore.Qt.ToolTip | QtCore.Qt.FramelessWindowHint)
        label.setStyleSheet(
            "background:#2b2b2b; color:#e6e6e6; border:1px solid #5a9e6f;"
            " border-radius:4px; padding:8px 14px; font-size:12px;"
        )
        label.adjustSize()
        geo = win.geometry()
        label.move(geo.right() - label.width() - 24, geo.bottom() - label.height() - 48)
        label.show()
        QtCore.QTimer.singleShot(TOAST_MS, label.close)
        _toast = label
        shown = True
    except Exception:
        pass
    return shown


def ready(port):
    return show("Designer MCP bridge ready (port %s)" % port)


def client_connected():
    return show("MCP client connected to Designer")
