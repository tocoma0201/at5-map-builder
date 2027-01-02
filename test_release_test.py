import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from map_providers import BASE_MAPS
from release_test import cases, dms, main, selected_sources

class ReleaseTest(unittest.TestCase):
    def test_cases_cover_all_providers_and_overlays(self):
        items = list(cases(BASE_MAPS))
        self.assertEqual(set(BASE_MAPS), {case for case, _ in items if not case.endswith("-other-overlay")})
        self.assertEqual(len(items), len({p["at5Prefix"] for _, p in items}))
        self.assertEqual(dms(-34.5985, True), 'S 34°35\'54.6"')
        self.assertEqual(dms(12.9999999, False), 'E 13°00\'00.0"')

    def test_approval(self):
        self.assertEqual(selected_sources("online", "usgs_topo"), ["usgs_topo"])
        for bad in ("", "unknown", "usgs_topo,usgs_topo"):
            with self.assertRaises(ValueError):
                selected_sources("online", bad)

    def test_synthetic_all_cases(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            exe = root / "sat2at5.exe"
            exe.touch()
            def convert(exe, mbtiles, out, name, zoom):
                self.assertTrue(mbtiles.exists())
                out.mkdir()
                file = out / f"_3DTexture_{name}_1.at5"
                file.write_bytes(b"mock")
                return [file]
            with patch("release_test.convert", side_effect=convert), patch("release_test.validate_at5_output") as validation:
                result = main(["--exe", str(exe), "--out", str(root / "report")])
            self.assertEqual(validation.call_count, len(list(cases(BASE_MAPS))))
            report = json.loads((root / "report" / "report.json").read_text(encoding="utf-8"))
            self.assertEqual(result, 0, report)
            self.assertEqual(len(report["cases"]), len(list(cases(BASE_MAPS))))
            self.assertTrue(all(case["status"] == "PASS" for case in report["cases"]))
            self.assertFalse((root / "report" / "device-charts").exists())

if __name__ == "__main__":
    unittest.main()
