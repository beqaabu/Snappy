"""Puts data on the clipboard so that it outlives Snappy's window."""
import os
import shutil
import subprocess

from PySide6.QtCore import QMimeData
from PySide6.QtGui import QGuiApplication


def copy(data: bytes, mime: str) -> bool:
    """Returns True if a helper now holds the data, or False if this process has to stay running to hold it."""
    wayland = os.environ.get("XDG_SESSION_TYPE") == "wayland" or "WAYLAND_DISPLAY" in os.environ
    if wayland and shutil.which("wl-copy"):
        command = ["wl-copy", "--type", mime]
    elif not wayland and shutil.which("xclip"):
        target = "UTF8_STRING" if mime.startswith("text/") else mime
        command = ["xclip", "-selection", "clipboard", "-t", target]
    else:
        command = None
    if command:
        try:
            subprocess.run(command, input=data, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True, timeout=5)
            return True
        except (subprocess.SubprocessError, OSError):
            pass
    content = QMimeData()
    if mime.startswith("text/"):
        content.setText(data.decode())
    else:
        content.setData(mime, data)
    QGuiApplication.clipboard().setMimeData(content)
    return False
