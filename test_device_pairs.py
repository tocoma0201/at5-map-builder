"""3エンジン比較のオフライン経路を検証する。"""
from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
import tempfile
import unittest

from build_device_pairs import main


class DeviceComparisonTests(unittest.TestCase):
    def test_synthetic_native(self):
        with tempfile.TemporaryDirectory() as tmp, redirect_stdout(StringIO()):
            out = Path(tmp) / "results"
            rc = main(["--synthetic", "--engines", "Native", "--sources", "ar_standard", "--out", str(out)])
            self.assertEqual(rc, 0)
            root = out / "Native"
            report = json.loads((root / "report.json").read_text(encoding="utf-8"))
            self.assertEqual(report["mode"], "synthetic")
            self.assertEqual(report["device_compatibility"], "NOT_TESTED")
            self.assertEqual(report["cases"][0]["Native"]["status"], "PASS")
            levels=report["cases"][0]["Native"]["resolution_validation"]
            self.assertEqual(levels["policy"], "strict")
            self.assertTrue(levels["full_requested_range"])
            self.assertEqual(levels["omitted_coarse"], [])
            self.assertEqual(report["cases"][0]["common_generated_levels"], [2**i for i in range(14)])
            self.assertEqual(len(report["cases"][0]["Native"]["files"]), 14)
            self.assertTrue((root / "ar_standard" / "SYNTHETIC-NOT-A-MAP.txt").is_file())
            validation = json.loads((root / "validation" / "ar_standard.json").read_text(encoding="utf-8"))
            self.assertEqual(len(validation["image_comparison_by_level"]), 14)
            self.assertEqual(validation["status"], "PASS")


if __name__ == "__main__":
    unittest.main()
