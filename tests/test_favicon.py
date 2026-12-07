import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from PIL import Image

from scripts import cv


class FaviconTests(unittest.TestCase):
    def test_png_is_square_and_large_enough_for_search(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory)
            cv.make_favicon(output)
            with Image.open(output / "favicon.png") as image:
                self.assertEqual(image.format, "PNG")
                self.assertEqual(image.size, (96, 96))
                self.assertEqual(image.getpixel((0, 0))[3], 0)
                self.assertEqual(image.getpixel((48, 15)), (17, 85, 204, 255))
                self.assertIn((255, 255, 255, 255), [color for _, color in image.getcolors(96 * 96)])

    def test_ico_contains_browser_sizes(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory)
            cv.make_favicon(output)
            with Image.open(output / "favicon.ico") as image:
                self.assertEqual(image.format, "ICO")
                self.assertEqual(image.ico.sizes(), {(16, 16), (32, 32), (48, 48)})

    def test_render_publishes_files_and_links_in_head(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "site"
            with patch.object(cv, "SITE", output):
                cv.cmd_render()
            head = (output / "index.html").read_text(encoding="utf-8").split("</head>")[0]
            self.assertIn('<link rel="icon" href="/favicon.ico" type="image/x-icon" sizes="16x16 32x32 48x48">', head)
            self.assertIn('<link rel="icon" href="/favicon.png" type="image/png" sizes="96x96">', head)
            self.assertNotIn("data:image/svg+xml", head)
            for filename in ("favicon.png", "favicon.ico"):
                self.assertTrue((output / filename).is_file())
            self.assertIn("Allow: /", (output / "robots.txt").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
