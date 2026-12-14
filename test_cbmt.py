"""CBMTの座標変換・生成計画・出典の回帰テスト。"""
import tempfile
import unittest
from pathlib import Path
from urllib.parse import urlparse, parse_qs
from at5_map_builder_ui import plausible_ca_area
from map_raster_source import tile_url
from build_map_raster import plan_data
from build_at5_map import write_source_notice

BBOX = [50.214233, -96.158783, 50.423633, -95.727683]

class CbmtTests(unittest.TestCase):
    def test_wms_xyz_conversion(self):
        q = parse_qs(urlparse(tile_url("cbmt", 1, 0, 0)).query)
        self.assertEqual(q["SRS"], ["EPSG:3857"])
        self.assertEqual(q["LAYERS"], ["CBMT"])
        self.assertEqual(q["WIDTH"], ["256"])
        for actual, expected in zip(map(float, q["BBOX"][0].split(",")),
                                    [-20037508.342789, 0, 0, 20037508.342789]):
            self.assertAlmostEqual(actual, expected, places=5)

    def test_plan_and_bounds(self):
        self.assertTrue(plausible_ca_area(BBOX))
        self.assertFalse(plausible_ca_area([35, 139, 36, 140]))
        plan = plan_data(BBOX, 15, 8, "cbmt")
        self.assertEqual(plan["tile_count"], 1240)
        self.assertIn("Natural Resources Canada", plan["attribution"])
        self.assertEqual(plan_data(BBOX, 15, 8, "cbmt", True)["overlay_source"], "manitoba_contours")
        with self.assertRaises(ValueError):
            plan_data([35, 139, 36, 140], 15, 8, "cbmt")

    def test_source_notice(self):
        plan = plan_data(BBOX, 15, 8, "cbmt")
        with tempfile.TemporaryDirectory() as temp:
            write_source_notice(Path(temp), "TestCA", plan)
            notice = next(Path(temp).glob("*SOURCE_NOTICES.txt")).read_text(encoding="utf-8-sig")
            self.assertIn("Open Government Licence", notice)
            self.assertIn("Natural Resources Canada", notice)

if __name__ == "__main__":
    unittest.main()

