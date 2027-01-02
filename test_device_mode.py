"""実機テストモードの初期値と通常設定の分離を検証する。"""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import at5_map_builder_ui as ui
from build_map_raster import plan_data
from map_providers import BASE_MAPS, TILE_SOURCES, test_preset, ui_configuration


class DeviceTestModeTests(unittest.TestCase):
    def test_all_presets_are_small_and_valid(self):
        names = set()
        for source in BASE_MAPS:
            with self.subTest(source=source):
                preset = test_preset(source)
                bbox = ui.validate_bbox(preset["bbox"])
                ui.validate_area(source, bbox)
                ui.validate_ui_zoom(source, preset["zoom"])
                self.assertIn(preset["zoom"], (15, 16, 17))
                self.assertTrue(preset["at5Prefix"].startswith("Test"))
                self.assertEqual(ui.validate_at5_prefix(preset["at5Prefix"]), preset["at5Prefix"])
                self.assertNotIn(preset["at5Prefix"], names)
                names.add(preset["at5Prefix"])
                if preset["lakeContours"]:
                    self.assertIn(TILE_SOURCES[source]["overlay"], TILE_SOURCES)
                plan = plan_data(bbox, preset["zoom"], 8, source, preset["lakeContours"])
                self.assertLessEqual(plan["tile_count"], 150)
                preset["bbox"][0] = 0
                self.assertNotEqual(test_preset(source)["bbox"][0], 0)

    def test_canadian_contour_preset_has_room_for_device_check(self):
        preset = test_preset("cbmt")
        south, west, north, east = preset["bbox"]
        self.assertLess(south, 50.409)
        self.assertLess(west, -96.5138)
        self.assertGreater(north, 50.4102)
        self.assertGreater(east, -96.5125)
        plan = plan_data(preset["bbox"], preset["zoom"], 8, "cbmt", True)
        self.assertGreater(plan["tile_count"], 1)

    def test_canadian_test_maps_share_area_but_not_output_name(self):
        standard = test_preset("cbmt")
        satellite = test_preset("ca_satellite")
        for key in ("bbox", "zoom", "lakeContours"):
            self.assertEqual(standard[key], satellite[key])
        self.assertNotEqual(standard["at5Prefix"], satellite["at5Prefix"])
        self.assertEqual(satellite["at5Prefix"], "TestCAIMG16Lake")

    def test_test_presets_only_sent_in_test_mode(self):
        self.assertNotIn("test_preset", ui_configuration()["maps"]["standard"])
        self.assertNotIn('data-i18n="testModeNotice"', ui.render_html())
        self.assertIn('data-i18n="testModeNotice"', ui.render_html(True))
        for source in BASE_MAPS:
            self.assertEqual(ui_configuration(True)["maps"][source]["test_preset"], test_preset(source))

    def test_isolation_including_imc_configuration(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            state_file = root / "normal.json"
            exe = root / "InsightMapCreator.exe"
            sap = root / "sample.sap"
            exe.touch()
            sap.touch()
            with patch.object(ui, "STATE_DIR", root), patch.object(ui, "STATE_FILE", state_file):
                original = ui.AppState().save({
                    "bbox": [35.14, 139.13, 35.33, 139.59], "baseMap": "standard",
                    "at5Prefix": "Production", "zoom": 17, "lakeContours": False,
                    "copyTo": str(root), "imcExe": str(exe), "templateSap": str(sap),
                    "language": "ja", "coordinateFormat": "DMS",
                })
                original_bytes = state_file.read_bytes()
                app = ui.AppState(test_mode=True)
                initial = app.read_saved()
                for key, value in test_preset("standard").items():
                    self.assertEqual(initial[key], value)
                for key in ("copyTo", "imcExe", "templateSap", "language", "coordinateFormat"):
                    self.assertEqual(initial[key], original[key])
                self.assertTrue(initial["imcValid"])
                edit = {**initial, "bbox":[35.20,139.01,35.21,139.02], "at5Prefix":"TestEdited", "zoom":15, "lakeContours":False}
                app.save(edit)
                self.assertEqual(app.read_saved()["at5Prefix"], "TestEdited")
                self.assertEqual(app.read_saved()["bbox"], edit["bbox"])
                self.assertEqual(app.read_saved()["zoom"], 15)
                self.assertFalse(app.read_saved()["lakeContours"])
                new_exe = root / "other.exe"
                new_exe.touch()
                with patch.object(ui, "find_raster_template", return_value=sap):
                    app.set_imc({"imcExe":str(new_exe)})
                self.assertEqual(app.read_saved()["imcExe"], str(new_exe))
                self.assertEqual(state_file.read_bytes(), original_bytes)
                self.assertEqual(ui.AppState().read_saved()["at5Prefix"], "Production")
                self.assertEqual(ui.AppState(True).read_saved()["at5Prefix"], initial["at5Prefix"])
                self.assertNotEqual(ui.output_dir_for_bbox(edit["bbox"]), ui.output_dir_for_bbox(edit["bbox"],test_mode=True))

    def test_viewer_preference_survives_restart_and_test_mode_isolation(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            state_file = root / "settings.json"
            with patch.object(ui, "STATE_DIR", root), patch.object(ui, "STATE_FILE", state_file):
                app = ui.AppState()
                initial = app.read_saved()
                self.assertFalse(initial["viewAt5"])
                app.save({**initial, "viewAt5": True})
                # 新しいAppStateでも復元し、旧クライアントがフィールドを省略しても維持。
                restored = ui.AppState()
                self.assertTrue(restored.read_saved()["viewAt5"])
                restored.save({k: v for k, v in restored.read_saved().items() if k != "viewAt5"})
                self.assertTrue(ui.AppState().read_saved()["viewAt5"])
                test_app = ui.AppState(test_mode=True)
                self.assertTrue(test_app.read_saved()["viewAt5"])
                test_app.save({**test_app.read_saved(), "viewAt5": False})
                self.assertFalse(test_app.read_saved()["viewAt5"])
                self.assertTrue(ui.AppState().read_saved()["viewAt5"])
                restored.save({**restored.read_saved(), "viewAt5": False})
                self.assertFalse(ui.AppState().read_saved()["viewAt5"])
                restored.save({**restored.read_saved(), "viewAt5": "false"})
                self.assertFalse(ui.AppState().read_saved()["viewAt5"])

    def test_first_launch_does_not_create_normal_settings(self):
        with tempfile.TemporaryDirectory() as directory:
            state_file = Path(directory) / "missing.json"
            with patch.object(ui,"STATE_FILE",state_file):
                app = ui.AppState(True)
                app.save(app.read_saved())
                self.assertFalse(state_file.exists())

    def test_native_default_and_legacy_migration(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            state_file = root / "state.json"
            sea = root / "sat2at5.exe"
            sea.touch()
            with patch.object(ui, "STATE_DIR", root), patch.object(ui, "STATE_FILE", state_file):
                app = ui.AppState()
                self.assertEqual(app.read_saved()["backend"], "native")
                state_file.write_text(json.dumps({"backend": "imc", "seabathyExe": str(sea), "at5Prefix": "Keep"}))
                old = app.read_saved()
                self.assertEqual(old["backend"], "native")
                self.assertEqual(old["at5Prefix"], "Keep")
                self.assertTrue(old["seabathyValid"])
                app.save({**old, "backend": "imc"})
                self.assertEqual(ui.AppState().read_saved()["backend"], "imc")
                exe, sap = root / "InsightMapCreator.exe", root / "sample.sap"
                exe.touch()
                sap.touch()
                saved = {**old, "imcExe": str(exe), "templateSap": str(sap), "seabathyExe": "missing.exe"}
                _, args = app.resolve_converter({"backend": "imc"}, saved, "Test")
                self.assertIn("--imc-exe", args)
                self.assertNotIn("--decoder-exe", args)
                self.assertNotIn("--seabathy-exe", args)
                self.assertEqual(app.resolve_converter({"backend": "native"}, saved, "Test")[1], ["--backend", "native"])
                with self.assertRaises(ValueError):
                    app.set_seabathy({"seabathyExe": str(exe)})
                app.set_seabathy({"seabathyExe": str(sea)})
                self.assertTrue(app.read_saved()["seabathyValid"])
                self.assertEqual(app.read_saved()["backend"], "imc")
                self.assertIn("--seabathy-exe", app.resolve_converter({"backend": "seabathy"}, app.read_saved(), "Test")[1])
