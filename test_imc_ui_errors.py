"""IMC設定エラーのHTTP応答と日本語診断の互換性を検証する。"""
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import zipfile

import at5_map_builder_ui as ui


class ImcUiErrorTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.exe = self.root / "Application_x64" / "IMC_Application_x64" / "InsightMapCreator.exe"
        self.exe.parent.mkdir(parents=True)
        self.exe.touch()
        self.app = ui.AppState(test_mode=True)

    def request(self, path):
        data = json.dumps({"imcExe": str(path)}).encode("utf-8")
        handler = object.__new__(ui.Handler)
        handler.path = "/imc-settings"
        handler.headers = {"Content-Length": str(len(data))}
        handler.rfile = io.BytesIO(data)
        with patch.object(ui, "state", self.app, create=True), \
                patch.object(handler, "send_json") as response, \
                patch("sys.stderr", new_callable=io.StringIO) as stderr:
            handler.do_POST()
            status, payload = response.call_args.args
            return status, payload, stderr.getvalue()

    def test_executable_missing(self):
        status, payload, log = self.request(self.root / "missing.exe")
        self.assertEqual(status, 400)
        self.assertEqual(payload["errorKey"], "imcExecutableMissing")
        self.assertEqual(payload["paths"], [str(self.root / "missing.exe")])
        self.assertIn("InsightMapCreator.exeがありません", log)

    def test_sample_missing_reports_three_searched_directories(self):
        status, payload, log = self.request(self.exe)
        self.assertEqual(status, 400)
        self.assertEqual(payload["errorKey"], "imcSampleMissing")
        self.assertEqual(payload["paths"], [str(p) for p in list(self.exe.parents)[:3]])
        self.assertIn("Sample ZIPもIMC_Sampleフォルダーも見つかりませんでした", payload["error"])
        self.assertIn(payload["error"], log)

    def test_sample_invalid_reports_archive(self):
        archive = self.root / "IMC_Sample.zip"
        with zipfile.ZipFile(archive, "w") as bundle:
            bundle.writestr("readme.txt", "no SAP")
        status, payload, log = self.request(self.exe)
        self.assertEqual(status, 400)
        self.assertEqual(payload["errorKey"], "imcSampleInvalid")
        self.assertIn(str(archive), payload["paths"])
        self.assertIn("利用できるRaster Mode設定", log)

    def test_empty_extracted_sample_is_not_missing(self):
        folder = self.root / "IMC_Sample"
        folder.mkdir()
        status, payload, _ = self.request(self.exe)
        self.assertEqual(status, 400)
        self.assertEqual(payload["errorKey"], "imcSampleInvalid")
        self.assertIn(str(folder), payload["paths"])


if __name__ == "__main__":
    unittest.main()
