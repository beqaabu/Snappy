"""Quick markup on a selection, matching Sources/Markup.swift: what each mark looks like, covers and can do."""
import math
from dataclasses import dataclass, replace

from PySide6.QtCore import QPointF, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QFont, QFontMetricsF, QPainter, QPainterPath, QPen, QPolygonF

# name: (key, label, what to do next)
TOOLS = {
    "arrow": ("A", "Arrow", "Drag inside the selection to draw an arrow"),
    "box": ("R", "Box", "Drag inside the selection to draw a box"),
    "pen": ("P", "Pen", "Draw freehand inside the selection"),
    "highlight": ("H", "Highlighter", "Drag over text to highlight it"),
    "text": ("T", "Text", "Click where the text should go, then type"),
    "step": ("N", "Steps", "Click to add numbered steps: 1, 2, 3…"),
    "blur": ("B", "Blur", "Drag over anything you want to hide"),
}
COLORS = [QColor(255, 59, 48), QColor(255, 204, 0), QColor(0, 122, 255), QColor(0, 0, 0), QColor(255, 255, 255)]
SIZES = [("small", 0.6), ("medium", 1.0), ("large", 1.6)]
BLOCK = 12  # side of a blur block, in points


def is_light(color):
    return 0.299 * color.redF() + 0.587 * color.greenF() + 0.114 * color.blueF() > 0.6


def text_font(size, pixels=22):
    font = QFont()
    font.setPixelSize(max(1, round(pixels * SIZES[size][1])))
    font.setWeight(QFont.Weight.Bold)
    return font


def pixelated(image, scale):
    """A blocky copy of the whole screenshot; blur marks show it through their rectangle."""
    block = BLOCK * scale
    small = QSize(max(1, round(image.width() / block)), max(1, round(image.height() / block)))
    ignore = Qt.AspectRatioMode.IgnoreAspectRatio
    return image.scaled(small, ignore, Qt.TransformationMode.SmoothTransformation) \
        .scaled(image.size(), ignore, Qt.TransformationMode.FastTransformation)


@dataclass(frozen=True)
class Mark:
    kind: str       # one of TOOLS
    points: tuple   # arrow: tail, tip. box, highlight, blur: opposite corners. pen: the line. text: top left. step: centre.
    color: QColor
    size: int       # index into SIZES
    text: str = ""
    number: int = 0

    @property
    def scale(self):
        return SIZES[self.size][1]

    @property
    def line_width(self):
        return 4 * self.scale

    def rect(self):
        return QRectF(self.points[0], self.points[-1]).normalized()

    def bounds(self):
        """The area the mark covers, used for the outline when it's selected."""
        if self.kind == "text":
            metrics = QFontMetricsF(text_font(self.size))
            return QRectF(self.points[0].x(), self.points[0].y(), metrics.horizontalAdvance(self.text), metrics.height())
        if self.kind == "step":
            r, c = 15 * self.scale, self.points[0]
            return QRectF(c.x() - r, c.y() - r, r * 2, r * 2)
        if self.kind == "pen":
            box, margin = QPolygonF(self.points).boundingRect(), self.line_width
        else:
            box, margin = self.rect(), self.line_width * (3 if self.kind == "arrow" else 0.5)
        return box.adjusted(-margin, -margin, margin, margin)

    def hit(self, p, outline_only):
        """Whether a click at p lands on this mark. With outline_only, filled areas (highlight, blur) only
        count near their edge, so you can still draw on top of them."""
        near = max(6, self.line_width)

        def near_segment(a, b):
            d = b - a
            length2 = d.x() ** 2 + d.y() ** 2
            t = max(0, min(1, QPointF.dotProduct(p - a, d) / length2)) if length2 else 0
            return math.hypot(p.x() - a.x() - t * d.x(), p.y() - a.y() - t * d.y()) <= near

        if self.kind in ("arrow", "pen"):
            return any(near_segment(a, b) for a, b in zip(self.points, self.points[1:]))
        if self.kind in ("text", "step"):
            return self.bounds().adjusted(-3, -3, 3, 3).contains(p)
        r = self.rect()
        if self.kind != "box" and not outline_only:
            return r.contains(p)
        inside = r.adjusted(near, near, -near, -near)
        return r.adjusted(-near, -near, near, near).contains(p) and not (inside.isValid() and inside.contains(p))

    def moved(self, by):
        return replace(self, points=tuple(q + by for q in self.points))

    def draw(self, p, blurred, view):
        """Draws in overlay coordinates. `blurred` is the pixelated screenshot, which fills `view`."""
        p.save()
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(Qt.BrushStyle.NoBrush)
        line = QPen(self.color, self.line_width, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
        if self.kind == "arrow":
            tail, tip = self.points
            d = tip - tail
            length = math.hypot(d.x(), d.y())
            if length > 1:
                head = min(22 * self.scale, length * 0.6)
                along = d / length
                across = QPointF(-along.y(), along.x()) * head * 0.55
                base = tip - along * head
                p.setPen(line)
                p.drawLine(tail, base)
                p.setPen(QPen(self.color, 2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
                p.setBrush(self.color)
                p.drawPolygon(QPolygonF([tip, base + across, base - across]))
        elif self.kind == "box":
            p.setPen(line)
            p.drawRoundedRect(self.rect(), 3, 3)
        elif self.kind == "pen":
            p.setPen(line)
            p.drawPolyline(QPolygonF(self.points))
        elif self.kind == "highlight":
            # Multiply keeps the text underneath readable, like a real highlighter.
            p.setCompositionMode(QPainter.CompositionMode.CompositionMode_Multiply)
            ink = QColor(self.color)
            ink.setAlphaF(0.45)
            p.setBrush(ink)
            p.drawRoundedRect(self.rect(), 2, 2)
        elif self.kind == "text":
            font = text_font(self.size)
            path = QPainterPath()
            path.setFillRule(Qt.FillRule.WindingFill)  # letters can be built from overlapping shapes
            path.addText(self.points[0] + QPointF(0, QFontMetricsF(font).ascent()), font, self.text)
            halo = QColor(0, 0, 0, 115) if is_light(self.color) else QColor(255, 255, 255, 115)
            p.strokePath(path, QPen(halo, 3, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
            p.fillPath(path, self.color)
        elif self.kind == "step":
            p.setPen(QPen(QColor(255, 255, 255, 230), max(1.5, 2 * self.scale)))
            p.setBrush(self.color)
            p.drawEllipse(self.bounds())
            p.setPen(QColor(0, 0, 0) if is_light(self.color) else QColor(255, 255, 255))
            p.setFont(text_font(self.size, 17))
            p.drawText(self.bounds(), Qt.AlignmentFlag.AlignCenter, str(self.number))
        elif self.kind == "blur":
            p.setClipRect(self.rect(), Qt.ClipOperation.IntersectClip)
            p.drawImage(view, blurred)
        p.restore()


def draw_icon(p, name, rect, color):
    """The markup bar's icons, drawn here so they don't depend on the desktop's icon theme."""
    p.save()
    p.translate(rect.center())
    p.setPen(QPen(color, 2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
    p.setBrush(Qt.BrushStyle.NoBrush)
    path = QPainterPath()
    if name == "arrow":
        path.moveTo(-6, 6); path.lineTo(6, -6)
        path.moveTo(-2, -6); path.lineTo(6, -6); path.lineTo(6, 2)
    elif name == "box":
        path.addRoundedRect(QRectF(-7, -5.5, 14, 11), 1.5, 1.5)
    elif name == "pen":
        path.moveTo(-7, 3); path.cubicTo(-4, -10, -1, -6, -2, 1); path.cubicTo(-3, 8, 3, 4, 7, -4)
    elif name == "highlight":
        p.fillRect(QRectF(-8, 4, 16, 4), QColor(255, 204, 0))
        path.moveTo(-3, 2); path.lineTo(-3, -2); path.lineTo(4, -8); path.lineTo(7, -5); path.lineTo(1, 2); path.closeSubpath()
    elif name == "text":
        path.moveTo(-6, -4); path.lineTo(-6, -7); path.lineTo(6, -7); path.lineTo(6, -4)
        path.moveTo(0, -7); path.lineTo(0, 7); path.moveTo(-2.5, 7); path.lineTo(2.5, 7)
    elif name == "step":
        path.addEllipse(QPointF(0, 0), 8, 8)
        path.moveTo(-2, -2); path.lineTo(0.5, -4); path.lineTo(0.5, 4)
    elif name == "blur":
        for row in range(3):
            for column in range(3):
                shade = QColor(color)
                shade.setAlphaF(color.alphaF() * (1 if (row + column) % 2 == 0 else 0.35))
                p.fillRect(QRectF(-7.5 + column * 5, -7.5 + row * 5, 5, 5), shade)
    elif name == "undo":
        path.moveTo(-2, -8); path.lineTo(-6, -4); path.lineTo(-2, 0)
        path.moveTo(-6, -4); path.lineTo(2, -4); path.cubicTo(8, -4, 8, 6, 2, 6); path.lineTo(-2, 6)
    p.drawPath(path)
    p.restore()
