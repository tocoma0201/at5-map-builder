"""スマホ用バックグラウンドビルド（外部EXE・ネット不要）の回帰試験。"""
from pathlib import Path
import io
import tempfile
import time
import unittest
from unittest.mock import patch
from at5_map_builder_ui import AppState


class MobileBuildTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.state = AppState()
        self.data = {
            "bbox": [24.92, -80.64, 24.94, -80.62],
            "baseMap": "usgs_imagery",
            "copyTo": self.tmp.name,
            "at5Prefix": "MobileTest",
            "zoom": 16,
            "backend": "native",
            "confirmImageryRights": True,
            "viewAt5": True,
            "language": "en",
        }

    def wait_for_result(self):
        deadline = time.monotonic() + 5
        while self.state.running and time.monotonic() < deadline:
            time.sleep(.01)
        self.assertFalse(self.state.running)

    def test_background_uses_validated_arguments_and_retains_log(self):
        with patch.object(self.state, "read_saved", return_value={"backend": "imc"}), \
             patch.object(self.state, "save") as save, patch("at5_map_builder_ui.subprocess.Popen") as proc:
            proc.return_value.stdout = io.StringIO("".join(f"line {i}\n" for i in range(550)) + "error detail\n")
            proc.return_value.wait.return_value = 3
            self.state.start_build(self.data)
            self.wait_for_result()
            cmd = proc.call_args.args[0]
            self.assertIn("--confirm-imagery-rights", cmd)
            self.assertIn("--view-at5", cmd)
            self.assertIn("-u", cmd)
            self.assertEqual(cmd[cmd.index("--backend") + 1], "native")
            self.assertNotIn("backend", save.call_args.args[0])
            self.assertNotIn("powershell.exe", cmd)
            self.assertEqual(self.state.log_mode, "background")
            self.assertEqual(self.state.result, "buildFailed")
            self.assertIn("error detail", self.state.log)
            self.assertNotIn("line 0\n", self.state.log)
            self.assertLessEqual(len(self.state.log.splitlines()), 500)
            self.assertTrue(proc.call_args.kwargs["text"])

    def test_overwrite_requires_current_approval(self):
        from at5_map_builder_ui import output_chart_check
        old = Path(self.tmp.name) / "MobileTest_3DTexture_1.at5"
        old.write_bytes(b"old")
        check = output_chart_check(self.data)
        with patch.object(self.state, "read_saved", return_value={"backend": "native"}), \
             patch.object(self.state, "save") as save, patch("at5_map_builder_ui.subprocess.Popen") as proc:
            for extra in ({}, {"overwrite": True}, {"overwrite": True, "expectedChart": "bad"}):
                with self.assertRaises(RuntimeError):
                    self.state.start_build({**self.data, **extra})
            proc.assert_not_called()
            proc.return_value.stdout = io.StringIO("done")
            proc.return_value.wait.return_value = 0
            self.state.start_build({**self.data, "overwrite": True, "expectedChart": check["signature"]})
            self.wait_for_result()
            cmd = proc.call_args.args[0]
            self.assertIn("--overwrite", cmd)
            self.assertEqual(cmd[cmd.index("--expected-chart")+1], check["signature"])
            self.assertNotIn("overwrite", save.call_args.args[0])
            self.assertNotIn("expectedChart", save.call_args.args[0])
            self.assertEqual(old.read_bytes(), b"old")

    def test_background_requires_imagery_rights_before_starting(self):
        data = {**self.data, "confirmImageryRights": False}
        with patch("at5_map_builder_ui.subprocess.Popen") as proc:
            with self.assertRaisesRegex(ValueError, "rights"):
                self.state.start_build(data)
            proc.assert_not_called()
            self.assertFalse(self.state.running)

    def test_phone_rejects_external_engines(self):
        for backend in ("imc", "seabathy"):
            with self.subTest(backend=backend), patch("at5_map_builder_ui.subprocess.Popen") as proc:
                with self.assertRaisesRegex(ValueError, "native Python"):
                    self.state.start_build({**self.data, "backend": backend})
                proc.assert_not_called()
                self.assertFalse(self.state.running)

    def test_saved_desktop_engine_and_paths_survive_phone_build(self):
        folder = Path(self.tmp.name)
        with patch("at5_map_builder_ui.STATE_DIR", folder), \
             patch("at5_map_builder_ui.STATE_FILE", folder / "state.json"), \
             patch("at5_map_builder_ui.subprocess.Popen") as proc:
            for backend in ("imc", "seabathy"):
                with self.subTest(backend=backend):
                    self.state.save({**self.data, "backend": backend,
                                     "imcExe": "example-imc.exe", "templateSap": "example.sap",
                                     "seabathyExe": "example-sat2at5.exe"})
                    proc.return_value.stdout = io.StringIO("done\n")
                    proc.return_value.wait.return_value = 0
                    self.state.start_build(self.data)
                    self.wait_for_result()
                    saved = self.state.read_saved()
                    self.assertEqual(saved["backend"], backend)
                    self.assertEqual(saved["imcExe"], "example-imc.exe")
                    self.assertEqual(saved["templateSap"], "example.sap")
                    self.assertEqual(saved["seabathyExe"], "example-sat2at5.exe")

    def test_real_subprocess_captures_stdout_and_stderr(self):
        script = Path(self.tmp.name) / "fake_builder.py"
        script.write_text(
            "import sys\nprint('progress from stdout', flush=True)\n"
            "print('failure from stderr', file=sys.stderr, flush=True)\n"
            "sys.exit(7)\n", encoding="utf-8",
        )
        with patch.object(self.state, "read_saved", return_value={"backend": "native"}), \
             patch.object(self.state, "save"), patch("at5_map_builder_ui.BUILDER", script):
            self.state.start_build({**self.data, "viewAt5": False})
            self.wait_for_result()
        self.assertEqual(self.state.result, "buildFailed")
        self.assertIn("progress from stdout", self.state.log)
        self.assertIn("failure from stderr", self.state.log)

    def test_background_success_and_start_error(self):
        for failure in (False, True):
            with self.subTest(failure=failure):
                with patch.object(self.state, "read_saved", return_value={"backend": "native"}), \
                     patch.object(self.state, "save"), patch("at5_map_builder_ui.subprocess.Popen") as proc:
                    if failure:
                        proc.side_effect = OSError("cannot start")
                    else:
                        proc.return_value.stdout = io.StringIO("done\n")
                        proc.return_value.wait.return_value = 0
                    self.state.start_build({**self.data, "viewAt5": False})
                    self.wait_for_result()
                    self.assertEqual(self.state.result, "buildFailed" if failure else "buildDone")
                    self.assertIn("cannot start" if failure else "done", self.state.log)
                    self.assertNotIn("--view-at5", proc.call_args.args[0])


if __name__ == "__main__":
    unittest.main()
