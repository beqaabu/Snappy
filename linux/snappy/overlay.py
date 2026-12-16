"""The frozen screen you select on. One of these covers each screen."""
from PySide6.QtCore import QPointF, QRect, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QFont, QFontMetricsF, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QWidget

from . import core

BLUE = QColor(10, 132, 255)
PANEL = QColor(31, 31, 31, 235)
HANDLE = 10


class Overlay(QWidget):
    capture = Signal(object)      # the overlay whose selection to save
    copy_text = Signal(object)    # the overlay whose selection to read
    capture_screen = Signal(object)
    cancel = Signal()
    selecting = Signal(object)    # a new selection began here

    def __init__(self, screen, image, selection=None):
        super().__init__(None, Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint)
        self.setWindowTitle("Snappy")
        self.setScreen(screen)
        self.setGeometry(screen.geometry())
        self.setMouseTracking(True)
        self.setCursor(Qt.CursorShape.CrossCursor)
        self.image = image
        self.selection = QRectF()
        if selection is not None and QRectF(self.rect()).contains(selection):
            self.selection = selection
        self.drag = None   # ("create", start) | ("move", offset) | ("resize", left, top, right, bottom)
        self.hover = None

    # Geometry

    def has_selection(self):
        return self.selection.width() >= 2 and self.selection.height() >= 2

    def selected_image(self):
        s = self.selection
        rect = (s.x(), s.y(), s.width(), s.height())
        return self.image.copy(QRect(*core.pixel_rect(rect, self.width(), self.image.width(), self.image.height())))

    def toolbar(self):
        """The bar at the bottom of the screen: (bar, [(name, rect, label, hint)])."""
        bar = QRectF(self.width() / 2 - 80, self.height() - 76, 160, 44)
        return bar, [("screen", QRectF(bar.x() + 6, bar.y() + 6, 104, 32), "Screen", "Capture the whole screen (C)"),
                     ("cancel", QRectF(bar.right() - 42, bar.y() + 6, 36, 32), "✕", "Cancel (Esc)")]

    def selection_bar(self):
        """The bar attached to the selection: below it, or above, or inside if there's no room."""
        w, h, gap = 206, 44, 12
        s = self.selection
        x = min(max(s.center().x() - w / 2, 8), self.width() - w - 8)
        bar = QRectF(x, s.bottom() + gap, w, h)
        if bar.bottom() > self.height() - 8 or bar.intersects(self.toolbar()[0]):
            bar.moveTop(s.top() - gap - h)
        if bar.top() < 8:
            bar.moveTop(s.top() + gap)
        return bar, [("copy", QRectF(bar.x() + 6, bar.y() + 6, 98, 32), "Copy text", "Copy text or a QR code (Ctrl+C)"),
                     ("capture", QRectF(bar.x() + 110, bar.y() + 6, 90, 32), "Capture", "Save and copy the picture (Return)")]

    def buttons(self):
        items = self.toolbar()[1]
        return items + self.selection_bar()[1] if self.has_selection() and not self.drag else items

    def handles(self):
        """(centre, left, top, right, bottom): which edges each handle moves."""
        s, c = self.selection, self.selection.center()
        return [(s.topLeft(), 1, 1, 0, 0), (s.topRight(), 0, 1, 1, 0), (s.bottomLeft(), 1, 0, 0, 1), (s.bottomRight(), 0, 0, 1, 1),
                (QPointF(c.x(), s.top()), 0, 1, 0, 0), (QPointF(c.x(), s.bottom()), 0, 0, 0, 1),
                (QPointF(s.left(), c.y()), 1, 0, 0, 0), (QPointF(s.right(), c.y()), 0, 0, 1, 0)]

    def handle_at(self, p):
        reach = HANDLE / 2 + 4
        for centre, *edges in self.handles():
            if abs(p.x() - centre.x()) <= reach and abs(p.y() - centre.y()) <= reach:
                return edges
        return None

    # Drawing

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform)
        full = QRectF(self.rect())
        p.drawImage(full, self.image)
        shade = QPainterPath()
        shade.setFillRule(Qt.FillRule.OddEvenFill)
        shade.addRect(full)
        if self.has_selection():
            shade.addRect(self.selection)
        p.fillPath(shade, QColor(0, 0, 0, 115))

        if self.has_selection():
            p.setPen(QPen(Qt.GlobalColor.white, 1))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRect(self.selection.adjusted(-0.5, -0.5, 0.5, 0.5))
            p.setPen(QPen(BLUE, 1.5))
            p.setBrush(Qt.GlobalColor.white)
            for centre, *_ in self.handles():
                p.drawEllipse(centre, HANDLE / 2, HANDLE / 2)
            scale = self.image.width() / self.width()
            s = self.selection
            top = s.top() - 28 if s.top() >= 32 else s.top() + 8
            self.pill(p, f"{int(s.width() * scale)} × {int(s.height() * scale)}", QPointF(s.left(), top), centred=False)
            if not self.drag:
                self.draw_bar(p, *self.selection_bar())
        else:
            self.pill(p, "Drag to select an area  ·  Esc to cancel", QPointF(full.center().x(), full.center().y()), size=15)
        self.draw_bar(p, *self.toolbar())
        if self.hover:
            _, rect, _, hint = self.hover
            self.pill(p, hint, QPointF(rect.center().x(), rect.top() - 38))

    def draw_bar(self, p, bar, items):
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(PANEL)
        p.drawRoundedRect(bar, 12, 12)
        p.setFont(self.ui_font(13))
        for item in items:
            name, rect, label, _ = item
            hovered = bool(self.hover) and self.hover[0] == name
            fill = BLUE if name == "capture" else QColor(255, 255, 255, 46 if hovered else 20)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(fill.lighter(115) if hovered and name == "capture" else fill)
            p.drawRoundedRect(rect, 8, 8)
            p.setPen(Qt.GlobalColor.white)
            p.drawText(rect, Qt.AlignmentFlag.AlignCenter, label)

    def ui_font(self, size):
        font = QFont(self.font())
        font.setPixelSize(size)
        font.setWeight(QFont.Weight.Medium)
        return font

    def pill(self, p, text, at, size=12, centred=True):
        font = self.ui_font(size)
        metrics = QFontMetricsF(font)
        w, h = metrics.horizontalAdvance(text) + 18, metrics.height() + 8
        x = min(max(at.x() - w / 2 if centred else at.x(), 4), self.width() - w - 4)
        rect = QRectF(x, max(at.y(), 4), w, h)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(0, 0, 0, 190))
        p.drawRoundedRect(rect, 6, 6)
        p.setPen(Qt.GlobalColor.white)
        p.setFont(font)
        p.drawText(rect, Qt.AlignmentFlag.AlignCenter, text)

    # Mouse

    def enterEvent(self, _):
        self.activateWindow()  # keys go to the screen the pointer is on

    def press(self, name):
        if name == "cancel":
            self.cancel.emit()
        else:
            {"screen": self.capture_screen, "copy": self.copy_text, "capture": self.capture}[name].emit(self)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.RightButton:
            return self.cancel.emit()
        if event.button() != Qt.MouseButton.LeftButton:
            return
        p = event.position()
        for name, rect, *_ in self.buttons():
            if rect.contains(p):
                return self.press(name)
        if self.toolbar()[0].contains(p) or (self.has_selection() and self.selection_bar()[0].contains(p)):
            return
        if self.has_selection():
            edges = self.handle_at(p)
            if edges:
                self.drag = ("resize", *edges)
                return
            if self.selection.contains(p):
                self.drag = ("move", p - self.selection.topLeft())
                return
        self.drag = ("create", p)
        self.hover = None
        self.selection = QRectF(p, p)
        self.selecting.emit(self)
        self.update()

    def mouseDoubleClickEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton and self.has_selection() and self.selection.contains(event.position()) \
                and not any(rect.contains(event.position()) for _, rect, *_ in self.buttons()):
            self.capture.emit(self)

    def mouseMoveEvent(self, event):
        p = event.position()
        if not self.drag:
            hover = next((b for b in self.buttons() if b[1].contains(p)), None)
            if hover != self.hover:
                self.hover = hover
                self.update()
            self.update_cursor(p)
            return
        p = QPointF(min(max(p.x(), 0), self.width()), min(max(p.y(), 0), self.height()))
        s = self.selection
        kind = self.drag[0]
        if kind == "create":
            self.selection = QRectF(self.drag[1], p).normalized()
        elif kind == "move":
            at = p - self.drag[1]
            s.moveTo(min(max(at.x(), 0), self.width() - s.width()), min(max(at.y(), 0), self.height() - s.height()))
        else:
            left, top, right, bottom = self.drag[1:]
            if left: s.setLeft(p.x())
            if right: s.setRight(p.x())
            if top: s.setTop(p.y())
            if bottom: s.setBottom(p.y())
            # Dragged past the opposite edge: carry on with that edge instead.
            if s.width() < 0: left, right = right, left
            if s.height() < 0: top, bottom = bottom, top
            self.drag = ("resize", left, top, right, bottom)
            self.selection = s.normalized()
        self.update()

    def mouseReleaseEvent(self, event):
        if event.button() != Qt.MouseButton.LeftButton:
            return
        self.drag = None
        if not self.has_selection():
            self.selection = QRectF()
        self.update_cursor(event.position())
        self.update()

    def update_cursor(self, p):
        shape = Qt.CursorShape.CrossCursor
        if any(rect.contains(p) for _, rect, *_ in self.buttons()):
            shape = Qt.CursorShape.PointingHandCursor
        elif self.has_selection() and self.handle_at(p):
            shape = Qt.CursorShape.PointingHandCursor
        elif self.has_selection() and self.selection.contains(p):
            shape = Qt.CursorShape.OpenHandCursor
        self.setCursor(shape)

    # Keyboard

    def keyPressEvent(self, event):
        key = event.key()
        if event.modifiers() & Qt.KeyboardModifier.ControlModifier:
            if key == Qt.Key.Key_C:
                self.copy_text.emit(self)
        elif key == Qt.Key.Key_Escape:
            self.cancel.emit()
        elif key == Qt.Key.Key_C:
            self.capture_screen.emit(self)
        elif key in (Qt.Key.Key_Return, Qt.Key.Key_Enter, Qt.Key.Key_Space):
            self.capture.emit(self)

    def closeEvent(self, event):
        # Closed by the window manager (e.g. Alt+F4) rather than by Snappy.
        if event.spontaneous():
            self.cancel.emit()
        super().closeEvent(event)
