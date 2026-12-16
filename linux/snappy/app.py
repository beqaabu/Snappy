"""Runs one capture, from freezing the screen to filling the clipboard, then exits."""
import os
import sys
import threading
from datetime import datetime
from pathlib import Path
from urllib.parse import urlparse

from PySide6.QtCore import QBuffer, QLockFile, QObject, QRectF, QSettings, QStandardPaths, QTimer, Signal
from PySide6.QtGui import QImage
from PySide6.QtWidgets import QApplication

from . import capture, clipboard, core, dbus, recognition
from .overlay import Overlay
from .permission import PermissionWindow


def to_array(image: QImage):
    import numpy as np
    image = image.convertToFormat(QImage.Format.Format_BGR888)
    data = np.frombuffer(image.constBits(), np.uint8).reshape(image.height(), image.bytesPerLine())
    return data[:, :image.width() * 3].reshape(image.height(), image.width(), 3).copy()


def screenshots_folder() -> Path:
    return Path(QStandardPaths.writableLocation(QStandardPaths.StandardLocation.PicturesLocation)) / "Screenshots"


class Session(QObject):
    recognized = Signal(str, list, str)  # text, codes, error

    def __init__(self, lock):
        super().__init__()
        self.lock = lock
        self.settings = QSettings("Snappy", "Snappy")
        self.overlays = []
        self.recognized.connect(self.text_ready)

    def start(self):
        try:
            shots = capture.grab_screens()
        except dbus.Cancelled:
            return QApplication.exit(0)
        except dbus.Refused:
            return self.ask_permission()
        except Exception as error:
            dbus.notify("Snappy couldn't capture the screen", str(error))
            self.lock.unlock()
            return self.exit_after_notification(1)
        last_screen = self.settings.value("lastScreen")
        last = self.settings.value("lastSelection")
        for screen, image in shots:
            selection = last if screen.name() == last_screen and isinstance(last, QRectF) else None
            overlay = Overlay(screen, image, selection)
            overlay.cancel.connect(self.cancel)
            overlay.selecting.connect(self.clear_others)
            overlay.capture.connect(self.capture)
            overlay.copy_text.connect(self.copy_text)
            overlay.capture_screen.connect(self.capture_screen)
            overlay.showFullScreen()
            self.overlays.append(overlay)
        QTimer.singleShot(200, lambda: threading.Thread(target=self.warm_up, daemon=True).start())

    def ask_permission(self):
        self.permission = PermissionWindow()
        self.permission.declined.connect(self.cancel)
        # Give the window time to leave the screen before freezing it.
        self.permission.granted.connect(lambda: QTimer.singleShot(400, self.start))
        self.permission.show()

    @staticmethod
    def warm_up():
        try:
            recognition.engine()
        except Exception:
            pass  # reported if text is actually asked for

    def clear_others(self, active):
        for overlay in self.overlays:
            if overlay is not active:
                overlay.selection = QRectF()
                overlay.update()

    def close(self):
        for overlay in self.overlays:
            overlay.hide()
        self.lock.unlock()  # a new capture can start while this one finishes

    def cancel(self):
        self.close()
        QApplication.exit(0)

    def selected(self, source):
        """The selection may be on another screen than the one that got the key press."""
        overlay = next((o for o in [source, *self.overlays] if o.has_selection()), None)
        if overlay is None:
            return None
        self.settings.setValue("lastScreen", overlay.screen().name())
        self.settings.setValue("lastSelection", overlay.selection)
        return overlay.selected_image()

    def capture(self, source):
        image = self.selected(source)
        if image is not None:
            self.save(image)

    def capture_screen(self, source):
        self.save(source.image)

    def save(self, image):
        self.close()
        buffer = QBuffer()
        buffer.open(QBuffer.OpenModeFlag.WriteOnly)
        image.save(buffer, "PNG")
        png = bytes(buffer.data())
        held = clipboard.copy(png, "image/png")
        path = screenshots_folder() / core.file_name(datetime.now())
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(png)
            dbus.notify("Screenshot saved and copied", path.name, str(path))
        except OSError as error:
            dbus.notify("Screenshot copied, but not saved", str(error))
        self.finish(held)

    def copy_text(self, source):
        image = self.selected(source)
        if image is None:
            return
        self.close()
        pixels = to_array(image)

        def work():
            try:
                text, codes = recognition.recognize(pixels)
                self.recognized.emit(text, codes, "")
            except Exception as error:
                self.recognized.emit("", [], str(error) or type(error).__name__)

        threading.Thread(target=work, daemon=True).start()

    def text_ready(self, text, codes, error):
        if error:
            dbus.notify("Text recognition failed", error)
            return self.finish(True)
        if codes:
            text = "\n".join(codes)
            is_link = len(codes) == 1 and urlparse(text).scheme in ("http", "https")
            title = "Copied link from QR code" if is_link else "Copied QR code"
        else:
            lines = len(text.splitlines())
            title = f"Copied {lines} line{'' if lines == 1 else 's'} of text"
        if not text:
            dbus.notify("No text found", "Try a larger or sharper selection.")
            return self.finish(True)
        held = clipboard.copy(text.encode(), "text/plain;charset=utf-8")
        dbus.notify(title, text[:300])
        self.finish(held)

    @staticmethod
    def exit_after_notification(code):
        QTimer.singleShot(dbus.NOTIFICATION_MS, lambda: QApplication.exit(code))

    def finish(self, clipboard_held):
        if clipboard_held:
            return self.exit_after_notification(0)
        # Linux clipboards live in the app that filled them, so stay until something else is copied.
        board = QApplication.clipboard()
        board.dataChanged.connect(lambda: None if board.ownsClipboard() else QApplication.exit(0))


def main() -> int:
    if os.environ.get("XDG_SESSION_TYPE") == "wayland":
        os.environ.setdefault("QT_QPA_PLATFORM", "wayland;xcb")
    app = QApplication(sys.argv)
    app.setApplicationName("Snappy")
    app.setDesktopFileName(dbus.APP_ID)
    app.setQuitOnLastWindowClosed(False)
    runtime = os.environ.get("XDG_RUNTIME_DIR") or QStandardPaths.writableLocation(QStandardPaths.StandardLocation.CacheLocation)
    lock = QLockFile(os.path.join(runtime, "snappy.lock"))
    lock.setStaleLockTime(0)
    if not lock.tryLock(0):
        return 0  # the overlay is already open
    session = Session(lock)
    QTimer.singleShot(0, session.start)
    code = app.exec()
    sys.stdout.flush()
    # A half-loaded OCR engine can crash normal interpreter shutdown, and nothing is left to clean up.
    os._exit(code)
