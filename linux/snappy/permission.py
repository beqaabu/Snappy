"""Asks for screenshot permission on Wayland.

GNOME only shows its permission prompt for the app whose window is focused, and Snappy normally asks
before it has a window. So when it's refused, it opens this one and asks again from there.
"""
import os
import threading

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from . import dbus


class PermissionWindow(QWidget):
    granted = Signal()
    declined = Signal()
    answered = Signal(str)  # an error to show, or nothing if allowed

    def __init__(self):
        super().__init__()
        self.setWindowTitle("Snappy")
        self.label = QLabel("Snappy needs permission to take screenshots.\n\nClick below, then allow it in the prompt that appears.")
        self.label.setWordWrap(True)
        self.allow = QPushButton("Allow screenshots…")
        self.allow.clicked.connect(self.ask)
        cancel = QPushButton("Cancel")
        cancel.clicked.connect(self.close)
        buttons = QHBoxLayout()
        buttons.addStretch()
        buttons.addWidget(cancel)
        buttons.addWidget(self.allow)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 24, 24, 20)
        layout.setSpacing(20)
        layout.addWidget(self.label)
        layout.addLayout(buttons)
        self.allow.setFocus()
        self.answered.connect(self.finish, Qt.ConnectionType.QueuedConnection)

    def fit(self):
        self.setFixedSize(420, self.layout().heightForWidth(420))

    def showEvent(self, event):
        super().showEvent(event)
        self.fit()

    def ask(self):
        self.allow.setEnabled(False)
        threading.Thread(target=self.request, daemon=True).start()  # the window has to stay responsive

    def request(self):
        dbus.forget_refusal()
        try:
            os.unlink(dbus.portal_screenshot())  # only the permission matters; this picture shows Snappy's own window
            self.answered.emit("")
        except (dbus.Refused, dbus.Cancelled):
            self.answered.emit("Snappy still isn't allowed to take screenshots. You can try again.")
        except Exception as error:
            self.answered.emit(f"The desktop couldn't take a screenshot: {error}")

    def finish(self, problem):
        if problem:
            self.label.setText(problem)
            self.fit()
            self.allow.setEnabled(True)
            self.allow.setFocus()
        else:
            self.hide()
            self.granted.emit()

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Escape:
            self.close()
        elif event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter) and self.allow.isEnabled():
            self.ask()

    def closeEvent(self, event):
        super().closeEvent(event)
        self.declined.emit()
