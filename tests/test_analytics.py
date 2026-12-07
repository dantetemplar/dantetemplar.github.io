import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts import cv


class YandexMetrikaTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        output = Path(directory.name) / "site"
        with patch.object(cv, "SITE", output):
            cv.cmd_render()
        self.page = (output / "index.html").read_text(encoding="utf-8")

    def test_counter_in_head_preserves_supplied_settings(self):
        head = self.page.split("</head>")[0]
        self.assertEqual(head.count("https://mc.yandex.ru/metrika/tag.js?id=114939642"), 1)
        self.assertEqual(head.count("ym(114939642, 'init',"), 1)
        self.assertIn("k.async=1", head)
        self.assertIn("document.scripts[j].src === r", head)
        self.assertIn(
            '{ssr:true, webvisor:true, clickmap:true, ecommerce:"dataLayer", '
            'referrer: document.referrer, url: location.href, accurateTrackBounce:true, trackLinks:true}',
            head,
        )

    def test_noscript_pixel_is_in_body_only(self):
        head, body = self.page.split("<body>", 1)
        pixel = (
            '<noscript><div><img src="https://mc.yandex.ru/watch/114939642" '
            'style="position:absolute; left:-9999px;" alt="" /></div></noscript>'
        )
        self.assertNotIn("<noscript>", head)
        self.assertEqual(body.count(pixel), 1)


if __name__ == "__main__":
    unittest.main()
