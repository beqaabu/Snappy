"""Logic with no GUI dependencies, matching Sources/Naming.swift and TextRecognition.rows."""
import math
from datetime import datetime


def file_name(date: datetime, extension: str = "png") -> str:
    return f"Screenshot {date:%Y-%m-%d at %H.%M.%S}.{extension}"


def rows(pieces):
    """Groups (x, y, width, height, text) pieces, y pointing down, into lines of text.

    OCR returns separate pieces for text on the same row (e.g. table cells).
    """
    grouped = []
    for piece in sorted(pieces, key=lambda p: p[1] + p[3] / 2):
        if grouped:
            first = grouped[-1][0]
            distance = abs((first[1] + first[3] / 2) - (piece[1] + piece[3] / 2))
            if distance < min(first[3], piece[3]) / 2:
                grouped[-1].append(piece)
                continue
        grouped.append([piece])
    return ["  ".join(p[4] for p in sorted(row, key=lambda p: p[0])) for row in grouped]


def pixel_rect(rect, view_width, image_width, image_height):
    """Converts an (x, y, w, h) rect in view points to whole image pixels, rounded outwards and kept in the image."""
    scale = image_width / view_width
    x, y, w, h = rect
    left, top = max(0, math.floor(x * scale)), max(0, math.floor(y * scale))
    right = min(image_width, math.ceil((x + w) * scale))
    bottom = min(image_height, math.ceil((y + h) * scale))
    return left, top, right - left, bottom - top
