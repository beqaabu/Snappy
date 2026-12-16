import unittest
from datetime import datetime

from snappy import core


class CoreTests(unittest.TestCase):
    def test_file_name(self):
        self.assertEqual(core.file_name(datetime(2026, 10, 13, 9, 5, 7)), "Screenshot 2026-10-13 at 09.05.07.png")

    def test_rows(self):
        piece = lambda x, y, text: (x, y, 20, 5, text)
        self.assertEqual(core.rows([piece(10, 50, "Body"), piece(10, 20, "Title")]), ["Title", "Body"])
        self.assertEqual(core.rows([piece(50, 40, "1.2.0"), piece(10, 41, "Version")]), ["Version  1.2.0"])
        self.assertEqual(core.rows([]), [])

    def test_pixel_rect(self):
        self.assertEqual(core.pixel_rect((100, 50, 200, 100), 1000, 2000, 1200), (200, 100, 400, 200))
        self.assertEqual(core.pixel_rect((0, 0, 1000, 600), 1000, 1500, 900), (0, 0, 1500, 900))
        self.assertEqual(core.pixel_rect((10.4, 0, 10, 10), 100, 100, 100), (10, 0, 11, 10))


if __name__ == "__main__":
    unittest.main()
