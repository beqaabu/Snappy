"""Text and QR codes in an image, recognized on this machine."""
import threading

from . import core

_engine = None
_lock = threading.Lock()


def engine():
    """Loads the OCR engine once. Called early, while the selection is being made, because it takes a moment."""
    global _engine
    with _lock:
        if _engine is None:
            import logging
            from rapidocr import RapidOCR
            _engine = RapidOCR(params={"Global.log_level": "error"})
            logging.getLogger("RapidOCR").setLevel(logging.ERROR)
        return _engine


def recognize(pixels):
    """Takes a height x width x 3 BGR array. Returns (text, codes)."""
    import zxingcpp
    codes = list(dict.fromkeys(c.text for c in zxingcpp.read_barcodes(pixels) if c.text))
    if codes:
        return "", codes
    result = engine()(pixels)
    if result.boxes is None or result.txts is None:
        return "", []
    pieces = []
    for box, text in zip(result.boxes, result.txts):
        xs, ys = [float(p[0]) for p in box], [float(p[1]) for p in box]
        pieces.append((min(xs), min(ys), max(xs) - min(xs), max(ys) - min(ys), text))
    return "\n".join(core.rows(pieces)), []
