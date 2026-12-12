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
        for region in REGIONS.values():
            self.assertIn(region["default_source"], BASE_MAPS)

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
