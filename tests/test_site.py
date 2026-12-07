import json
import re
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from bs4 import BeautifulSoup
from PIL import Image

from scripts import cv


class SiteAssetsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        directory = tempfile.TemporaryDirectory()
        cls.addClassCleanup(directory.cleanup)
        cls.output = Path(directory.name) / "site"
        with patch.object(cv, "SITE", cls.output):
            cv.cmd_render()
        cls.page = (cls.output / "index.html").read_text(encoding="utf-8")
        cls.soup = BeautifulSoup(cls.page, "html.parser")

    def test_fonts_are_self_hosted_with_licenses(self):
        self.assertNotIn("fonts.googleapis.com", self.page)
        self.assertNotIn("fonts.gstatic.com", self.page)
        fonts = re.findall(r'fonts/([^"]+[.]woff2)', cv.CSS)
        self.assertEqual(len(fonts), 5)
        for filename in fonts:
            with self.subTest(font=filename):
                self.assertEqual((self.output / "fonts" / filename).read_bytes()[:4], b"wOF2")
        for license_name in ("OFL-Lato.txt", "OFL-Raleway.txt"):
            self.assertIn("SIL OPEN FONT LICENSE", (self.output / "fonts" / license_name).read_text())
        self.assertFalse(list((self.output / "fonts").glob("*.ttf")))

    def test_critical_fonts_are_preloaded_without_late_swaps(self):
        preloads = self.soup.select('link[rel="preload"][as="font"]')
        self.assertEqual(
            {link["href"] for link in preloads},
            {"fonts/Lato-regular.woff2", "fonts/Lato-bold.woff2", "fonts/Raleway-latin.woff2"},
        )
        for link in preloads:
            self.assertTrue(link.has_attr("crossorigin"))
            self.assertEqual(link["type"], "font/woff2")
        self.assertEqual(cv.CSS.count("font-display:optional"), 5)

    def test_photo_candidates_match_declared_dimensions(self):
        photo = self.soup.select_one("img.photo")
        with Image.open(cv.PHOTO) as original:
            self.assertEqual((int(photo["width"]), int(photo["height"])), original.size)
        self.assertEqual(photo["src"], "photo.webp")
        self.assertIn("(max-width: 420px) 200px", photo["sizes"])
        self.assertEqual(photo["fetchpriority"], "high")
        for candidate in photo["srcset"].split(", "):
            filename, width = candidate.split()
            with self.subTest(candidate=filename), Image.open(self.output / filename) as image:
                self.assertEqual(image.format, "WEBP")
                self.assertEqual(image.width, int(width[:-1]))
                self.assertAlmostEqual(image.height, image.width * int(photo["height"]) / int(photo["width"]), delta=1)
        structured_data = json.loads(self.soup.select_one('script[type="application/ld+json"]').string)
        self.assertTrue(structured_data["mainEntity"]["image"].endswith("/photo.webp"))

    def test_small_photos_are_not_upscaled(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "source.jpg"
            Image.new("RGB", (100, 80), "white").save(source)
            output = root / "output"
            output.mkdir()
            with patch.object(cv, "PHOTO", source):
                width, height, srcset = cv.make_photo(output)
            self.assertEqual((width, height, srcset), (100, 80, "photo.webp 100w"))
            self.assertEqual([path.name for path in output.iterdir()], ["photo.webp"])

    def test_render_without_photo_omits_image_metadata(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "site"
            with patch.object(cv, "SITE", output), patch.object(cv, "PHOTO", Path(directory) / "missing.jpg"):
                cv.cmd_render()
            soup = BeautifulSoup((output / "index.html").read_text(encoding="utf-8"), "html.parser")
            self.assertIsNone(soup.select_one("img.photo"))
            structured_data = json.loads(soup.select_one('script[type="application/ld+json"]').string)
            self.assertNotIn("image", structured_data["mainEntity"])


if __name__ == "__main__":
    unittest.main()
