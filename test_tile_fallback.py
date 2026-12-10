"""ネットワークを使わない地図タイル欠落処理の回帰テスト。"""
import io
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError

from PIL import Image
from at5_map_builder_ui import plausible_gsi_area
from map_raster_source import fetch_tile


def png_data():
    image = Image.new("RGB", (256, 256), (25, 75, 125))
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    return buffer.getvalue()


class TileFallbackTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.cache = Path(self.temp.name)
        self.data = png_data()

    def tearDown(self):
        self.temp.cleanup()

    def test_gsi_accepts_japan_and_rejects_us_range(self):
        self.assertTrue(plausible_gsi_area([35.14, 139.13, 35.33, 139.59]))
        self.assertFalse(plausible_gsi_area([33.283045, -117.474704, 33.29531, -117.45374]))

    def fake_open(self, request, timeout=25):
        url = request.full_url
        if "USGSTopo" in url or "USGSImageryOnly" in url:
            if "/tile/17/" in url:
                raise HTTPError(url, 404, "Not found", {}, None)
        if "/xyz/std/17/" in url:
            raise HTTPError(url, 404, "Not found", {}, None)
        if "/xyz/seamlessphoto/" in url or "/xyz/lake1/" in url:
            raise HTTPError(url, 404, "Not found", {}, None)
        return io.BytesIO(self.data)

    @patch("map_raster_source.time.sleep")
    def test_usgs_parent_fallback(self, _sleep):
        with patch("map_raster_source.urllib.request.urlopen", side_effect=self.fake_open):
            trace = {}
            image = fetch_tile(17, 22764, 52667, self.cache, source="usgs_topo", trace=trace)
        self.assertEqual(image.size, (256, 256))
        self.assertEqual(trace["kind"], "parent")
        self.assertEqual(trace["effective_zoom"], 16)
        self.assertFalse((self.cache / "usgs_topo/17/22764/52667.tile").exists())

    @patch("map_raster_source.time.sleep")
    def test_japan_standard_parent_fallback(self, _sleep):
        with patch("map_raster_source.urllib.request.urlopen", side_effect=self.fake_open):
            trace = {}
            image = fetch_tile(17, 114000, 51000, self.cache, source="standard", trace=trace)
        self.assertEqual(image.size, (256, 256))
        self.assertEqual(trace["kind"], "parent")
        self.assertEqual(trace["effective_zoom"], 16)

    @patch("map_raster_source.time.sleep")
    def test_japan_aerial_uses_standard(self, _sleep):
        with patch("map_raster_source.urllib.request.urlopen", side_effect=self.fake_open):
            trace = {}
            image = fetch_tile(16, 57000, 25000, self.cache, source="aerial", trace=trace)
        self.assertEqual(image.size, (256, 256))
        self.assertEqual(trace["kind"], "alternate_source")
        self.assertFalse((self.cache / "aerial/16/57000/25000.jpg").exists())

    @patch("map_raster_source.time.sleep")
    def test_optional_lake_missing_is_transparent(self, _sleep):
        with patch("map_raster_source.urllib.request.urlopen", side_effect=self.fake_open):
            trace = {}
            image = fetch_tile(16, 57000, 25000, self.cache, source="lake_contours",
                               optional=True, trace=trace)
        self.assertEqual(image.getpixel((0, 0))[3], 0)
        self.assertEqual(trace["kind"], "optional_missing")


if __name__ == "__main__":
    unittest.main()
