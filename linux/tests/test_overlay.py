import os
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
try:
    from PySide6.QtCore import QPoint, QRectF, Qt
    from PySide6.QtGui import QColor, QImage
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication
except ImportError:
    raise unittest.SkipTest("needs PySide6")

from snappy.overlay import Overlay

app = QApplication.instance() or QApplication([])
LEFT = Qt.MouseButton.LeftButton


class MarkupTests(unittest.TestCase):
    """Drives the overlay with mouse and keys on a white 2x screen."""

    def setUp(self):
        screen = app.primaryScreen()
        size = screen.geometry().size()
        image = QImage(size * 2, QImage.Format.Format_RGB32)
        image.fill(QColor("white"))
        for x in range(0, image.width(), 4):  # fine stripes, which blur must destroy
            for y in range(400, 440):
                image.setPixelColor(x, y, QColor("black"))
        self.o = Overlay(screen, image, QRectF(50, 50, 500, 300))
        self.captures = []
        self.o.capture.connect(self.captures.append)
        self.o.show()

    def tearDown(self):
        self.o.deleteLater()

    def key(self, key, modifier=Qt.KeyboardModifier.NoModifier):
        QTest.keyClick(self.o, key, modifier)

    def drag(self, a, b):
        QTest.mousePress(self.o, LEFT, pos=QPoint(*a))
        QTest.mouseMove(self.o, QPoint((a[0] + b[0]) // 2, (a[1] + b[1]) // 2))
        QTest.mouseMove(self.o, QPoint(*b))
        QTest.mouseRelease(self.o, LEFT, pos=QPoint(*b))

    def click(self, *at):
        QTest.mouseClick(self.o, LEFT, pos=QPoint(*at))

    def button(self, name):
        self.click(*next(b[1] for b in self.o.buttons() if b[0] == name).center().toPoint().toTuple())

    def saved(self, x, y):
        return self.o.selected_image().pixelColor((x - 50) * 2, (y - 50) * 2)

    def test_each_drawing_tool_marks_the_saved_picture(self):
        for key in (Qt.Key.Key_A, Qt.Key.Key_R, Qt.Key.Key_P, Qt.Key.Key_H):
            with self.subTest(key=key):
                self.o.marks, self.o.tool = [], None
                self.key(key)
                self.drag((100, 100), (200, 100) if key != Qt.Key.Key_H else (200, 120))
                self.assertEqual(len(self.o.marks), 1)
                self.assertNotEqual(self.saved(140, 100 if key != Qt.Key.Key_H else 110), QColor("white"))

    def test_blur_hides_detail_in_the_saved_picture(self):
        stripes = {self.saved(x, 210).value() for x in range(100, 140)}
        self.key(Qt.Key.Key_B)
        self.drag((90, 190), (300, 230))
        blurred = {self.saved(x, 210).value() for x in range(100, 140)}
        self.assertIn(0, stripes)
        self.assertTrue(all(120 < v < 250 for v in blurred), blurred)

    def test_steps_count_up_even_when_clicked_fast(self):
        self.key(Qt.Key.Key_N)
        self.click(100, 100)
        QTest.mouseDClick(self.o, LEFT, pos=QPoint(200, 100))
        self.assertEqual([m.number for m in self.o.marks], [1, 2, 3][:len(self.o.marks)])
        self.assertGreaterEqual(len(self.o.marks), 2)
        self.assertEqual(self.captures, [])

    def test_text_is_typed_edited_and_restored(self):
        self.key(Qt.Key.Key_T)
        self.click(100, 100)
        QTest.keyClicks(self.o.editor, "abc")  # letters that are also shortcuts
        QTest.keyClick(self.o.editor, Qt.Key.Key_Return)
        self.assertEqual([m.text for m in self.o.marks], ["abc"])
        self.assertEqual(self.captures, [])
        QTest.mouseDClick(self.o, LEFT, pos=QPoint(110, 100))
        QTest.keyClicks(self.o.editor, "d")
        QTest.keyClick(self.o.editor, Qt.Key.Key_Escape)
        self.assertEqual([m.text for m in self.o.marks], ["abc"])
        QTest.mouseDClick(self.o, LEFT, pos=QPoint(110, 100))
        QTest.keyClicks(self.o.editor, "d")
        self.o.selected_image()  # capturing finishes the text
        self.assertEqual([m.text for m in self.o.marks], ["abcd"])

    def test_move_recolour_delete_and_undo(self):
        self.key(Qt.Key.Key_R)
        self.drag((100, 100), (200, 150))
        self.key(Qt.Key.Key_R)
        self.drag((100, 120), (130, 140))
        self.assertEqual(self.o.marks[0].rect(), QRectF(130, 120, 100, 50))
        self.button("color:2")
        self.assertEqual(self.o.marks[0].color, QColor(0, 122, 255))
        self.key(Qt.Key.Key_Delete)
        self.assertEqual(self.o.marks, [])
        for _ in range(3):
            self.key(Qt.Key.Key_Z, Qt.KeyboardModifier.ControlModifier)
        self.assertEqual(self.o.marks[0].rect(), QRectF(100, 100, 100, 50))
        self.button("undo")
        self.assertEqual(self.o.marks, [])

    def test_double_click_still_captures(self):
        QTest.mouseDClick(self.o, LEFT, pos=QPoint(300, 300))
        self.assertEqual(self.captures, [self.o])


if __name__ == "__main__":
    unittest.main()
