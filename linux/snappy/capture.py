"""Freezes the screens: the desktop portal (or grim) on Wayland, a direct grab on X11."""
import os
import shutil
import subprocess
import tempfile

from PySide6.QtCore import QRect
from PySide6.QtGui import QGuiApplication, QImage

from . import core, dbus


def _load_and_delete(path: str) -> QImage:
    image = QImage(path)
    os.unlink(path)  # a temporary copy made for this capture; the shot itself is saved separately
    if image.isNull():
        raise RuntimeError("The desktop returned an unreadable screenshot.")
    return image


def _wayland_desktop() -> QImage:
    if "GNOME" in os.environ.get("XDG_CURRENT_DESKTOP", "") and not dbus.has_permission():
        raise dbus.Refused()  # GNOME can't ask yet, and may hang instead of saying so: see permission.py
    try:
        return _load_and_delete(dbus.portal_screenshot())
    except (dbus.Cancelled, dbus.Refused):
        raise  # grim is for desktops without a portal, not a way around a refusal
    except Exception:
        if not shutil.which("grim"):
            raise
    handle, path = tempfile.mkstemp(suffix=".png", prefix="snappy-")
    os.close(handle)
    subprocess.run(["grim", path], check=True)
    return _load_and_delete(path)


def grab_screens():
    """Returns [(QScreen, QImage)], one image per screen."""
    screens = QGuiApplication.screens()
    if not QGuiApplication.platformName().startswith("wayland"):
        if os.environ.get("XDG_SESSION_TYPE") != "wayland":
            return [(s, s.grabWindow(0).toImage()) for s in screens]
    desktop = _wayland_desktop()
    whole = QGuiApplication.primaryScreen().virtualGeometry()
    shots = []
    for screen in screens:
        g = screen.geometry()
        rect = (g.x() - whole.x(), g.y() - whole.y(), g.width(), g.height())
        shots.append((screen, desktop.copy(QRect(*core.pixel_rect(rect, whole.width(), desktop.width(), desktop.height())))))
    return shots
