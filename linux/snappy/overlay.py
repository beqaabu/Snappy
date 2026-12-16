"""The frozen screen you select on. One of these covers each screen."""
import math
from dataclasses import replace

from PySide6.QtCore import QEvent, QPointF, QRect, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QFont, QFontMetricsF, QImage, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QLineEdit, QWidget

from . import core, markup
from .markup import Mark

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
        self.image.setDevicePixelRatio(1)  # everything here works in the image's own pixels
        self.selection = QRectF()
        if selection is not None and QRectF(self.rect()).contains(selection):
            self.selection = selection
        # ("create", start) | ("move", offset) | ("resize", left, top, right, bottom) | ("draw", start) | ("mark", last, moved)
        self.drag = None
        self.hover = None

        self.tool = None
        self.color = 0
        self.size = 1
        self.marks = []
        self.history = []          # earlier versions of marks, for undo
        self.selected = None       # index of the selected mark
        self.draft = None          # the mark being drawn
        self.editor = None         # the open text field
        self.editing_mark = False  # whether it holds an existing mark's text
        self._blurred = None

    # Geometry

    def has_selection(self):
        return self.selection.width() >= 2 and self.selection.height() >= 2

    def selected_image(self):
        """The selection with its marks, at full resolution. Blurred areas are blurred here too, for saving and for reading text."""
        self.end_text()
        s = self.selection
        rect = core.pixel_rect((s.x(), s.y(), s.width(), s.height()), self.width(), self.image.width(), self.image.height())
        shot = self.image.copy(QRect(*rect))
        if self.marks:
            shot = shot.convertToFormat(QImage.Format.Format_RGB32)
            p = QPainter(shot)
            p.setRenderHints(QPainter.RenderHint.Antialiasing)
            p.translate(-rect[0], -rect[1])
            p.scale(self.image.width() / self.width(), self.image.height() / self.height())
            for mark in self.marks:
                mark.draw(p, self.blurred(), QRectF(self.rect()))
            p.end()
        return shot

    def blurred(self):
        if self._blurred is None:
            self._blurred = markup.pixelated(self.image, self.image.width() / self.width())
        return self._blurred

    def toolbar(self):
        """The bar at the bottom of the screen: (bar, [(name, rect, label, hint)])."""
        bar = QRectF(self.width() / 2 - 80, self.height() - 76, 160, 44)
        return bar, [("screen", QRectF(bar.x() + 6, bar.y() + 6, 104, 32), "Screen", "Capture the whole screen (C)"),
                     ("cancel", QRectF(bar.right() - 42, bar.y() + 6, 36, 32), "✕", "Cancel (Esc)")]

    def selection_bar(self):
        """The bar attached to the selection: below it, or above, or inside if there's no room."""
        marks = [(f"tool:{name}", 32, 2, "", f"{label} ({key})") for name, (key, label, _) in markup.TOOLS.items()]
        marks.append(("size", 32, 6, "", f"Size: {markup.SIZES[self.size][0]}"))
        marks += [(f"color:{i}", 24, 2, "", "Colour") for i in range(len(markup.COLORS))]
        marks.append(("undo", 32, 2, "", "Undo (Ctrl+Z)"))
        actions = [("copy", 98, 6, "Copy text", "Copy text or a QR code (Ctrl+C)"),
                   ("capture", 90, 0, "Capture", "Save and copy the picture (Return)")]
        rows = [marks + actions]
        length = lambda row: sum(width + space for _, width, space, *_ in row)
        if length(rows[0]) + 28 > self.width():
            rows = [marks, actions]  # a narrow screen
        w, h, gap = max(length(row) for row in rows) + 12, 44 * len(rows), 12

        s = self.selection
        bar = QRectF(min(max(s.center().x() - w / 2, 8), self.width() - w - 8), s.bottom() + gap, w, h)
        toolbar = self.toolbar()[0]
        if bar.bottom() > self.height() - 8 or bar.intersects(toolbar):
            bar.moveTop(s.top() - gap - h)
        if bar.top() < 8:
            bar.moveTop(min(s.bottom(), toolbar.top()) - gap - h)
        items = []
        for i, row in enumerate(rows):
            x = bar.x() + 6
            for name, width, space, label, hint in row:
                height = min(width, 32)
                items.append((name, QRectF(x, bar.y() + 44 * i + (44 - height) / 2, width, height), label, hint))
                x += width + space
        return bar, items

    def buttons(self):
        items = self.toolbar()[1]
        return self.selection_bar()[1] + items if self.shows_bar() else items

    def shows_bar(self):
        """Hidden while the selection itself is changing."""
        return self.has_selection() and (not self.drag or self.drag[0] in ("draw", "mark"))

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
            self.draw_marks(p)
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
            if self.shows_bar():
                bar, items = self.selection_bar()
                self.draw_bar(p, bar, items)
                self.draw_tool_hint(p, bar)
        else:
            self.pill(p, "Drag to select an area  ·  Esc to cancel", QPointF(full.center().x(), full.center().y()), size=15)
        self.draw_bar(p, *self.toolbar())
        if self.hover:
            _, rect, _, hint = self.hover
            above = rect.top() - 38
            self.pill(p, hint, QPointF(rect.center().x(), above if above >= 4 else rect.bottom() + 14))

    def draw_marks(self, p):
        p.save()
        p.setClipRect(self.selection)
        for mark in [*self.marks, *([self.draft] if self.draft else [])]:
            mark.draw(p, self.blurred() if mark.kind == "blur" else None, QRectF(self.rect()))
        if self.selected is not None:
            # White under black dashes reads on any background.
            outline = self.marks[self.selected].bounds().adjusted(-4, -4, 4, 4)
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QPen(Qt.GlobalColor.white, 1.5))
            p.drawRoundedRect(outline, 3, 3)
            p.setPen(QPen(Qt.GlobalColor.black, 1.5, Qt.PenStyle.DashLine))
            p.drawRoundedRect(outline, 3, 3)
        p.restore()

    def draw_tool_hint(self, p, bar):
        """Says what the active tool does, on the far side of the bar from the selection."""
        if not self.tool or self.hover:
            return
        below = bar.top() >= self.selection.bottom()
        top = bar.bottom() + 8 if below else bar.top() - 34
        if top >= 4 and not (below and top + 28 > self.toolbar()[0].top()):
            self.pill(p, markup.TOOLS[self.tool][2], QPointF(bar.center().x(), top))

    def draw_bar(self, p, bar, items):
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(PANEL)
        p.drawRoundedRect(bar, 12, 12)
        p.setFont(self.ui_font(13))
        for item in items:
            name, rect, label, _ = item
            hovered = bool(self.hover) and self.hover[0] == name
            if not label:
                self.draw_markup_button(p, name, rect, hovered)
                continue
            fill = BLUE if name == "capture" else QColor(255, 255, 255, 46 if hovered else 20)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(fill.lighter(115) if hovered and name == "capture" else fill)
            p.drawRoundedRect(rect, 8, 8)
            p.setPen(Qt.GlobalColor.white)
            p.drawText(rect, Qt.AlignmentFlag.AlignCenter, label)

    def draw_markup_button(self, p, name, rect, hovered):
        kind, _, value = name.partition(":")
        white = QColor(255, 255, 255)
        p.setPen(Qt.PenStyle.NoPen)
        if kind == "color":
            chosen = int(value) == self.color
            p.setBrush(markup.COLORS[int(value)])
            p.drawEllipse(rect.adjusted(4, 4, -4, -4))
            inset = 1.5 if chosen else 4
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QPen(white if chosen or hovered else QColor(255, 255, 255, 90), 2 if chosen else 1))
            p.drawEllipse(rect.adjusted(inset, inset, -inset, -inset))
            return
        if value == self.tool or hovered:
            p.setBrush(QColor(255, 255, 255, 72 if value == self.tool else 30))
            p.drawRoundedRect(rect, 7, 7)
        if kind == "size":
            p.setBrush(white)
            radius = (3, 5, 7.5)[self.size]
            p.drawEllipse(rect.center(), radius, radius)
        elif kind == "undo":
            markup.draw_icon(p, "undo", rect, white if self.history or self.editor else QColor(255, 255, 255, 77))
        else:
            markup.draw_icon(p, value, rect, white)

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
        kind, _, value = name.partition(":")
        if name == "cancel":
            self.cancel.emit()
        elif name == "undo":
            self.undo()
        elif kind == "tool":
            self.tool = None if self.tool == value else value
            self.selected = None
        elif kind == "size":
            self.size = (self.size + 1) % len(markup.SIZES)
            self.change_selected(size=self.size)
        elif kind == "color":
            self.color = int(value)
            if self.selected is not None and self.marks[self.selected].kind != "blur":
                self.change_selected(color=markup.COLORS[self.color])
        else:
            {"screen": self.capture_screen, "copy": self.copy_text, "capture": self.capture}[name].emit(self)
            return
        self.hover = next((b for b in self.buttons() if b[0] == name), None) if self.hover else None  # its hint may have changed
        self.update()

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.RightButton:
            return self.cancel.emit()
        if event.button() != Qt.MouseButton.LeftButton:
            return
        p = event.position()
        name = next((b[0] for b in self.buttons() if b[1].contains(p)), None)
        if name == "size" and self.editor:
            # Resizes the text being typed instead of finishing it.
            self.size = (self.size + 1) % len(markup.SIZES)
            return self.style_editor()
        if name and name.startswith("color:") and self.editor:
            self.color = int(name[6:])
            return self.style_editor()
        if name == "undo" and self.editor:
            return self.end_text(keep=False)
        self.end_text()
        if name:
            return self.press(name)
        if self.toolbar()[0].contains(p) or (self.has_selection() and self.selection_bar()[0].contains(p)):
            return
        if self.has_selection():
            edges = self.handle_at(p)
            if edges:
                self.drag = ("resize", *edges)
                return
            if self.selection.contains(p):
                return self.press_inside(p)
        self.selected = None
        self.drag = ("create", p)
        self.hover = None
        self.selection = QRectF(p, p)
        self.selecting.emit(self)
        self.update()

    def press_inside(self, p):
        self.selected = self.mark_at(p)
        if self.selected is not None:
            self.drag = ("mark", p, False)
        elif self.tool == "text":
            self.begin_text(p - QPointF(0, QFontMetricsF(markup.text_font(self.size)).height() / 2))
        elif self.tool == "step":
            number = max((m.number for m in self.marks), default=0) + 1
            self.remember()
            self.marks.append(Mark("step", (p,), markup.COLORS[self.color], self.size, number=number))
        elif self.tool:
            self.drag = ("draw", p)
        else:
            self.drag = ("move", p - self.selection.topLeft())
        self.update()

    def mouseDoubleClickEvent(self, event):
        p = event.position()
        free = event.button() == Qt.MouseButton.LeftButton and self.has_selection() and self.selection.contains(p) \
            and not self.handle_at(p) and not any(rect.contains(p) for _, rect, *_ in self.buttons()) \
            and not self.selection_bar()[0].contains(p)
        index = self.mark_at(p) if free else None
        if index is not None and self.marks[index].kind == "text":
            self.edit_text(index)
        elif free and index is None and not self.tool:
            self.capture.emit(self)
        else:
            self.mousePressEvent(event)  # Qt sends this instead of the second press, e.g. for two quick steps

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
        elif kind == "draw":
            start = self.drag[1]
            points = (*(self.draft.points if self.draft else (start,)), p) if self.tool == "pen" else (start, p)
            self.draft = Mark(self.tool, points, markup.COLORS[self.color], self.size)
        elif kind == "mark":
            if not self.drag[2]:
                self.remember()  # one undo step per drag
            self.marks[self.selected] = self.marks[self.selected].moved(p - self.drag[1])
            self.drag = ("mark", p, True)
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
        if self.draft:
            a, b = self.draft.points[0], self.draft.points[-1]
            if len(self.draft.points) > 3 or math.hypot(b.x() - a.x(), b.y() - a.y()) > 4:  # not just a shaky click
                self.remember()
                self.marks.append(self.draft)
            self.draft = None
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
        elif self.has_selection() and self.selection_bar()[0].contains(p):
            shape = Qt.CursorShape.ArrowCursor
        elif self.has_selection() and self.selection.contains(p):
            if self.mark_at(p) is not None:
                shape = Qt.CursorShape.SizeAllCursor
            elif self.tool == "text":
                shape = Qt.CursorShape.IBeamCursor
            elif not self.tool:
                shape = Qt.CursorShape.OpenHandCursor
        self.setCursor(shape)

    # Marks

    def mark_at(self, p):
        """The topmost mark under p."""
        return next((i for i in reversed(range(len(self.marks))) if self.marks[i].hit(p, outline_only=bool(self.tool))), None)

    def remember(self):
        self.history.append(list(self.marks))

    def undo(self):
        if self.history:
            self.marks = self.history.pop()
            self.selected = None
            self.update()

    def change_selected(self, **changes):
        if self.selected is not None:
            self.remember()
            self.marks[self.selected] = replace(self.marks[self.selected], **changes)

    def begin_text(self, origin, text=""):
        self.editor = QLineEdit(text, self)
        self.editor.move(round(origin.x()) - 3, round(origin.y()) - 1)  # 1 for the border, 2 for QLineEdit's own margin
        self.editor.textChanged.connect(self.style_editor)
        self.editor.installEventFilter(self)
        self.style_editor()
        self.editor.show()
        self.editor.setFocus()

    def edit_text(self, index):
        mark = self.marks[index]
        self.remember()
        del self.marks[index]
        self.selected = self.drag = None
        self.size, self.color = mark.size, markup.COLORS.index(mark.color)
        self.editing_mark = True
        self.begin_text(mark.points[0], mark.text)
        self.update()

    def style_editor(self, *_):
        font = markup.text_font(self.size)
        metrics = QFontMetricsF(font)
        self.editor.setFont(font)
        self.editor.setStyleSheet(f"background: transparent; color: {markup.COLORS[self.color].name()}; padding: 0;"
                                  "border: 1px solid rgba(255, 255, 255, 180); border-radius: 3px;")
        self.editor.setFixedSize(max(60, math.ceil(metrics.horizontalAdvance(self.editor.text())) + 12), math.ceil(metrics.height()) + 2)
        self.update()

    def end_text(self, keep=True):
        """Turns the open text field, if any, into a mark. Otherwise puts things back as they were."""
        if not self.editor:
            return
        editor, self.editor = self.editor, None
        text = editor.text()
        if not keep:
            if self.editing_mark:
                self.marks = self.history.pop()
        elif text.strip():
            if not self.editing_mark:
                self.remember()
            at = QPointF(editor.x() + 3, editor.y() + 1)
            self.marks.append(Mark("text", (at,), markup.COLORS[self.color], self.size, text=text))
        self.editing_mark = False
        editor.removeEventFilter(self)
        editor.hide()
        editor.deleteLater()
        self.setFocus()
        self.update()

    def eventFilter(self, watched, event):
        if watched is self.editor and event.type() == QEvent.Type.KeyPress:
            if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter, Qt.Key.Key_Escape):
                self.end_text(keep=event.key() != Qt.Key.Key_Escape)
                return True
        return super().eventFilter(watched, event)

    # Keyboard

    def keyPressEvent(self, event):
        key = event.key()
        if event.modifiers() & Qt.KeyboardModifier.ControlModifier:
            if key == Qt.Key.Key_C:
                self.copy_text.emit(self)
            elif key == Qt.Key.Key_Z:
                self.undo()
        elif key == Qt.Key.Key_Escape:
            if self.selected is None:
                return self.cancel.emit()
            self.selected = None
            self.update()
        elif key in (Qt.Key.Key_Delete, Qt.Key.Key_Backspace):
            if self.selected is not None:
                self.remember()
                del self.marks[self.selected]
                self.selected = None
                self.update()
        elif self.has_selection() and (tool := next((t for t, (k, *_) in markup.TOOLS.items() if key == ord(k)), None)):
            self.press(f"tool:{tool}")
        elif key == Qt.Key.Key_C:
            self.capture_screen.emit(self)
        elif key in (Qt.Key.Key_Return, Qt.Key.Key_Enter, Qt.Key.Key_Space):
            self.capture.emit(self)

    def closeEvent(self, event):
        # Closed by the window manager (e.g. Alt+F4) rather than by Snappy.
        if event.spontaneous():
            self.cancel.emit()
        super().closeEvent(event)
