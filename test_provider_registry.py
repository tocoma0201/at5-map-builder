"""提供元追加時に共通処理を変更しないための登録・制限テスト。"""
import json
import unittest
from build_map_raster import plan_data
from map_providers import BASE_MAPS, REGIONS, TILE_SOURCES, ui_configuration, validate_ui_zoom

class ProviderRegistryTests(unittest.TestCase):
    def test_registry_contract(self):
        config = ui_configuration()
        json.dumps(config)
        self.assertEqual(set(config["maps"]), set(BASE_MAPS))
        for key, source in TILE_SOURCES.items():
            with self.subTest(source=key):
                self.assertTrue(source["attribution"])
                self.assertTrue(source["information_url"])
                self.assertIn(source["region"], REGIONS)
                if key in BASE_MAPS:
                    self.assertEqual(set(source["ui_label"]), {"ja", "en"})
                    self.assertTrue(source["preview"])
                    self.assertTrue(source["cli_name"])
                    if source.get("overlay"):
                        self.assertIn(source["overlay"], config["overlays"])
                    if source.get("rights_confirmation"):
                        for field in ("rights_error", "ui_confirm", "ui_restricted", "restricted_bounds"):
                            self.assertIn(field, source)
        for code, region in REGIONS.items():
            self.assertIn(region["default_source"], BASE_MAPS)
            self.assertEqual(set(region["ui_label"]), {"ja", "en"})
            for name in region["ui_label"].values():
                self.assertTrue(name.strip())
                self.assertNotEqual(name, code)
            self.assertTrue(any(info["region"] == code for info in config["maps"].values()))

    def test_country_selection_does_not_change_startup_default(self):
        from unittest.mock import patch
        import at5_map_builder_ui as ui
        # 国メニューでの選択はUI順の先頭だが、従来の初回起動時の地図は維持する。
        expected = {"JP": "standard", "CA": "cbmt", "US": "usgs_imagery",
                    "AU": "au_topo", "AR": "ar_standard", "UY": "uy_standard"}
        for country, source in expected.items():
            with self.subTest(country=country), patch.object(ui, "windows_country_code", return_value=country):
                self.assertEqual(ui.initial_region_defaults(), (REGIONS[country]["default_bbox"], source))
        with patch.object(ui, "windows_country_code", return_value="XX"):
            self.assertEqual(ui.initial_region_defaults(), (REGIONS["US"]["default_bbox"], "usgs_imagery"))

    def test_desktop_language_and_region_defaults_preserved(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from unittest.mock import patch
        import at5_map_builder_ui as ui
        with TemporaryDirectory() as directory, patch.object(ui, "STATE_DIR", Path(directory)), patch.object(ui, "STATE_FILE", Path(directory)/"settings.json"), patch.object(ui, "windows_country_code", return_value="JP"), patch.object(ui, "DEFAULT_LANGUAGE", "ja"):
            state=ui.AppState()
            default=state.read_saved()
            self.assertEqual(default["language"],"ja")
            self.assertEqual(default["baseMap"],"standard")
            # 従来のWindows版では保存されている設定を手動選択フラグの有無にかかわらず保持。
            ui.STATE_FILE.write_text(json.dumps({"language":"en","baseMap":"usgs_topo","bbox":[29,-93,30,-92]}),encoding="utf-8")
            restored=state.read_saved()
            self.assertEqual(restored["language"],"en")
            self.assertEqual(restored["baseMap"],"usgs_topo")
            self.assertEqual(restored["bbox"],[29,-93,30,-92])
            self.assertFalse(restored["languageExplicit"])

    def test_regional_restrictions(self):
        alaska = [61.18, -149.95, 61.23, -149.85]
        with self.assertRaisesRegex(ValueError, "contiguous-US"):
            plan_data(alaska, 16, 8, "usgs_imagery")
        self.assertGreater(plan_data(alaska, 16, 8, "usgs_topo")["tile_count"], 0)
        florida = [24.88, -80.73, 24.97, -80.60]
        with self.assertRaises(ValueError):
            plan_data(florida, 17, 8, "usgs_imagery")
        with self.assertRaises(ValueError):
            validate_ui_zoom("usgs_imagery", 17)
        for key in BASE_MAPS:
            validate_ui_zoom(key, 16)
        self.assertEqual(plan_data(florida, 16, 8, "usgs_topo", True)["overlay_source"], "lake_contours")

    def test_australia_restrictions_and_native_resolution(self):
        from map_providers import native_tile, test_preset
        from map_raster_source import tile_url
        from unittest.mock import patch
        import at5_map_builder_ui as ui
        for source, native in (("au_topo", 16), ("au_satellite", 14)):
            preset = test_preset(source)
            bbox = preset["bbox"]
            self.assertGreater(plan_data(bbox, 16, 8, source)["tile_count"], 0)
            with self.assertRaisesRegex(ValueError, "等深線"):
                plan_data(bbox, 16, 8, source, True)
            with self.assertRaises(ValueError):
                plan_data([35.14, 139.13, 35.142, 139.132], 16, 8, source)
            self.assertEqual(native_tile(source, 17, 124000, 78000),
                             (native, 124000 >> (17-native), 78000 >> (17-native)))
        from urllib.parse import urlparse, parse_qs
        from math import pi
        z, x, y = 16, 60301, 39320
        parsed = urlparse(tile_url("au_topo", z, x, y))
        self.assertTrue(parsed.path.endswith("/NationalBaseMap/MapServer/export"))
        query = parse_qs(parsed.query)
        self.assertEqual(query["bboxSR"], ["3857"])
        self.assertEqual(query["imageSR"], ["3857"])
        self.assertEqual(query["size"], ["256,256"])
        west, south, east, north = map(float, query["bbox"][0].split(","))
        half = pi * 6378137
        self.assertAlmostEqual(west, (2*x/2**z - 1)*half)
        self.assertAlmostEqual(north, (1 - 2*y/2**z)*half)
        self.assertAlmostEqual(east-west, north-south)
        self.assertIn("s2cloudless_3857", tile_url("au_satellite", 14, 15075, 9830))
        with patch.object(ui, "windows_country_code", return_value="AU"):
            self.assertEqual(ui.initial_region_defaults(),
                             (REGIONS["AU"]["default_bbox"], "au_topo"))

    def test_south_america_sources(self):
        import contextlib
        import io
        from unittest.mock import patch
        import at5_map_builder_ui as ui
        from build_map_raster import main
        from map_providers import native_tile, test_preset
        from map_raster_source import tile_url
        for source, native in (("ar_standard", 16), ("ar_satellite", 14),
                               ("uy_standard", 16), ("uy_imagery", 17)):
            with self.subTest(source=source):
                bbox = test_preset(source)["bbox"]
                self.assertGreater(plan_data(bbox, 17, 8, source)["tile_count"], 0)
                # 通常起動直後の範囲も最大出力ZLで取得上限内に収める。
                default_bbox = REGIONS[source[:2].upper()]["default_bbox"]
                self.assertGreater(plan_data(default_bbox, 17, 8, source)["tile_count"], 0)
                with self.assertRaisesRegex(ValueError, "等深線"):
                    plan_data(bbox, 16, 8, source, True)
                with self.assertRaises(ValueError):
                    plan_data([35.14, 139.13, 35.142, 139.132], 16, 8, source)
                self.assertEqual(native_tile(source, 17, 45080, 79118),
                                 (native, 45080 >> (17-native), 79118 >> (17-native)))
        self.assertTrue(tile_url("ar_standard", 16, 22142, 39488).endswith("/16/22142/26047.png"))
        self.assertIn("/EPSG:3857:16/39559/22540?format=image/png",
                      tile_url("uy_standard", 16, 22540, 39559))
        self.assertIn("/EPSG:3857:17/79118/45080?format=image/jpeg",
                      tile_url("uy_imagery", 17, 45080, 79118))
        with contextlib.redirect_stderr(io.StringIO()) as err, self.assertRaises(SystemExit):
            main(["--base-map", "ar_standard", "--dry-run"])
        self.assertIn("--confirm-imagery-rights", err.getvalue())
        for country in ("AR", "UY"):
            with patch.object(ui, "windows_country_code", return_value=country):
                self.assertEqual(ui.initial_region_defaults(),
                                 (REGIONS[country]["default_bbox"], REGIONS[country]["default_source"]))
