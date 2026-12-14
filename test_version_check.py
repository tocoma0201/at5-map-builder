"""バージョン確認の比較・障害隔離・起動時非同期処理の回帰テスト。"""
import io
import json
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.error import URLError
from urllib.request import urlopen

import version_check as vc
from at5_map_builder_ui import Handler, ThreadingHTTPServer


class VersionCheckTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.cache = Path(self.temp.name) / "version.json"

    def run_check(self, current="0.3.1"):
        check = vc.VersionCheck(current, self.cache)
        check.start()
        self.assertTrue(check.done.wait(2))
        return check.newer

    @patch("version_check.fetch_latest_version", return_value="0.3.10")
    def test_numeric_comparison_and_cache(self, fetch):
        self.assertEqual(self.run_check(), "0.3.10")
        self.assertIsNone(self.run_check("0.3.10"))
        self.assertIsNone(self.run_check("0.4.0"))
        self.assertEqual(fetch.call_count, 1)

    @patch("version_check.fetch_latest_version", side_effect=URLError("offline"))
    def test_network_failure_is_silent_and_cached(self, fetch):
        self.assertIsNone(self.run_check())
        self.assertIsNone(self.run_check())
        self.assertEqual(fetch.call_count, 1)

    @patch("version_check.fetch_latest_version", return_value="0.4.0")
    def test_expired_cache_and_invalid_cache(self, fetch):
        vc.save_cache(self.cache, 1, "0.3.2")
        self.assertEqual(self.run_check(), "0.4.0")
        self.cache.write_text("not-json")
        self.assertEqual(self.run_check(), "0.4.0")
        self.assertEqual(fetch.call_count, 2)

    @patch("version_check.fetch_latest_version", return_value="0.4.0")
    def test_cache_write_failure(self, fetch):
        self.cache = Path(self.temp.name) / "missing" / "version.json"
        with patch("version_check.tempfile.NamedTemporaryFile",side_effect=PermissionError):
            self.assertEqual(self.run_check(), "0.4.0")

    def test_version_payload_validation(self):
        self.assertEqual(vc.parse_version("0.10.2\n"), (0, 10, 2))
        for content in (b"0.4.0", b"0.4.0-beta", b"<html>error</html>", b"1"*100, b"0.4.0\xff"):
            with patch("version_check.urllib.request.urlopen", return_value=io.BytesIO(content)) as fetch:
                if content.endswith(b"\xff"):
                    with self.assertRaises(UnicodeDecodeError):
                        vc.fetch_latest_version()
                else:
                    self.assertEqual(vc.fetch_latest_version(), "0.4.0" if content == b"0.4.0" else None)
                self.assertEqual(fetch.call_args.kwargs["timeout"], vc.NETWORK_TIMEOUT)
                self.assertEqual(fetch.call_args.args[0].full_url, vc.VERSION_URL)

    def test_startup_unblocked_and_http_status(self):
        began = threading.Event()
        release = threading.Event()
        def slow_fetch():
            began.set()
            release.wait(5)
            return "0.4.0"
        checker = vc.VersionCheck("0.3.1",self.cache)
        with patch("version_check.fetch_latest_version",side_effect=slow_fetch) as fetch:
            checker.start()
            self.assertTrue(began.wait(2))
            self.assertFalse(checker.done.is_set())
            checker.start()
            server = ThreadingHTTPServer(("127.0.0.1",0),Handler)
            server.version_check = checker
            bg = threading.Thread(target=server.serve_forever, daemon=True)
            bg.start()
            try:
                base = f"http://127.0.0.1:{server.server_port}"
                with urlopen(base+"/",timeout=2) as r:
                    self.assertIn(b'id="versionNotice"',r.read())
                self.assertFalse(checker.done.is_set())
                release.set()
                with urlopen(base+"/version-check",timeout=2) as r:
                    self.assertEqual(json.load(r),{"newer":"0.4.0"})
                self.assertEqual(fetch.call_count,1)
            finally:
                release.set()
                server.shutdown()
                server.server_close()
                bg.join()

if __name__ == "__main__":
    unittest.main()
