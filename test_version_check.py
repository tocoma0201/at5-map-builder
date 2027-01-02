"""バージョン確認の比較・障害隔離・起動時非同期処理の回帰テスト。"""
import io
import hashlib
import shutil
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

class ReleaseUpdateTests(unittest.TestCase):
    CONTENT = b"test package"

    def release(self, platform="windows", version="0.7.1"):
        name = vc.package_name(platform, version)
        return {"draft": False, "prerelease": False, "tag_name": "v"+version,
                "assets": [{"name": name, "state": "uploaded", "size": len(self.CONTENT),
                            "digest": "sha256:"+hashlib.sha256(self.CONTENT).hexdigest(),
                            "browser_download_url": f"{vc.RELEASE_ROOT}/download/v{version}/{name}"}]}

    def test_release_asset_requires_correct_platform_and_metadata(self):
        for platform in ("windows", "android"):
            release = self.release(platform)
            asset = vc.release_asset(release, platform)
            self.assertEqual(asset["version"], "0.7.1")
            self.assertIsNone(vc.release_asset(release, "android" if platform == "windows" else "windows"))
            for key, value in (("draft", True), ("prerelease", True), ("tag_name", "v0.7.1-test")):
                self.assertIsNone(vc.release_asset({**release, key: value}, platform))
            for key, value in (("digest", None), ("size", 0), ("state", "new"),
                               ("browser_download_url", "https://example.org/bad.exe")):
                self.assertIsNone(vc.release_asset({**release,"assets":[{**release["assets"][0],key:value}]},platform))
            self.assertIsNone(vc.release_asset({**release, "assets":release["assets"]*2},platform))

    def test_only_newer_published_version_and_reconfirm(self):
        asset = vc.release_asset(self.release(), "windows")
        with patch("version_check.fetch_release",return_value=asset):
            for current, expected in (("0.7.0","0.7.1"),("0.7.1",None),("0.8.0",None)):
                check=vc.ReleaseCheck(current,"windows")
                check.start()
                self.assertEqual(check.wait(2),expected)
                if expected:
                    self.assertEqual(check.confirm(expected),asset)
                    with self.assertRaises(ValueError):
                        check.confirm("0.7.2")
        with patch("version_check.fetch_release",return_value=None):
            check=vc.ReleaseCheck("0.7.0","windows")
            check.asset=asset
            with self.assertRaises(ValueError):
                check.confirm("0.7.1")
        with patch("version_check.fetch_release",side_effect=URLError("offline")):
            check=vc.ReleaseCheck("0.7.0","windows")
            check.start()
            self.assertIsNone(check.wait(2))

    def test_download_verifies_digest_size_and_cancellation(self):
        asset=vc.release_asset(self.release(),"windows")
        with tempfile.TemporaryDirectory() as tmp, patch("version_check.urllib.request.build_opener") as opener:
            open_package=opener.return_value.open
            open_package.side_effect=lambda *a,**k: io.BytesIO(self.CONTENT)
            saved=vc.download_package(asset,tmp)
            self.assertEqual(saved.read_bytes(),self.CONTENT)
            shutil.rmtree(saved.parent)
            for bad in ({**asset,"digest":"0"*64}, {**asset,"size":len(self.CONTENT)-1},
                        {**asset,"size":len(self.CONTENT)+1}):
                with self.assertRaises(ValueError):
                    vc.download_package(bad,tmp)
                self.assertEqual(list(Path(tmp).iterdir()),[])
            with self.assertRaises(InterruptedError):
                vc.download_package(asset,tmp,lambda:True)
            self.assertEqual(list(Path(tmp).iterdir()),[])

if __name__ == "__main__":
    unittest.main()
