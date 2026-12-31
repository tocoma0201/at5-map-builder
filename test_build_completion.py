"""ビルド成功後のViewer起動と、出力先の同名地図の保護を全エンジンで検証。"""
import json
from contextlib import ExitStack
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from build_at5_map import main


class BuildCompletionTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.dest = self.root / "destination"
        self.dest.mkdir()
        self.raster = self.root / "raster"
        self.raster.mkdir()
        source = self.raster / "imc-input"
        source.mkdir()
        (source / "sample.png").touch()
        (self.raster / "source-metadata.json").write_text(json.dumps({
            "complete": True, "chunks": [{"png": "sample.png"}],
            "requested_bbox": [35.14,139.13,35.155,139.15], "zoom": 17,
        }), encoding="utf-8")
        self.exe = self.root / "converter.exe"
        self.exe.touch()
        self.sap = self.root / "template.sap"
        self.sap.touch()
        self.chart = self.dest / "TestMap_3DTexture_1.at5"
        self.notice = self.dest / "TestMap_SOURCE_NOTICES.txt"

    def args(self, backend, *, copy=True, view=True, overwrite=False):
        result = ["--backend", backend, "--at5-prefix", "TestMap",
                  "--output-dir", str(self.raster),
                  "--min-resolution", "1", "--max-resolution", "1"]
        if copy:
            result += ["--copy-to", str(self.dest)]
        if overwrite:
            result += ["--overwrite"]
        if view:
            result += ["--view-at5"]
        if backend == "seabathy":
            result += ["--seabathy-exe", str(self.exe)]
        elif backend == "imc":
            result += ["--imc-exe", str(self.exe), "--template-sap", str(self.sap)]
        return result

    def test_existing_chart_rejected_before_conversion(self):
        for backend in ("native", "seabathy", "imc"):
            for name in ("testmap_3dtexture_1.AT5", "_3DTexture_TestMap_2.at5"):
                with self.subTest(backend=backend, name=name):
                    existing = self.dest / name
                    existing.write_bytes(b"original")
                    with patch("build_at5_map.run") as run, patch("sys.stdin.isatty", return_value=False):
                        with self.assertRaisesRegex(RuntimeError, "chart name already exists"):
                            main(self.args(backend))
                        run.assert_not_called()
                    self.assertEqual(existing.read_bytes(), b"original")
                    self.assertEqual(list(self.dest.iterdir()), [existing])
                    existing.unlink()

    def run_case(self, backend, *, fail=None, copy=True, view=True, overwrite=False):
        calls = []
        previous = {p.name:p.read_bytes() for p in self.dest.iterdir()}
        def create_files(out):
            out.mkdir(parents=True)
            p = out / "TestMap_3DTexture_1.at5"
            p.write_bytes(b"new")
            return [p]

        def configure(template, sap, work, *args, **kwargs):
            out = work / "BoundAT5s"
            out.mkdir(parents=True)
            (out / "_3DTexture_1.at5").write_bytes(b"new")

        def run(command, **kwargs):
            script = Path(command[1]).name
            calls.append(script)
            if script == "at5_validator.py":
                self.assertEqual({p.name:p.read_bytes() for p in self.dest.iterdir()}, previous)
                if fail == "validation":
                    raise RuntimeError("validator failed")
                # 本物と同じレポートを最低限用意。IMCだけ省略レベル欄を読む。
                report = Path(command[command.index("--report")+1])
                report.write_text(json.dumps({"resolution_validation": {"omitted_coarse": []}}))
                if fail == "late_conflict":
                    self.chart.write_bytes(b"original")
            if script == "at5_map_viewer.py":
                self.assertIsNone(fail, "Viewer opened for a failed build")
                if copy:
                    self.assertEqual(self.chart.read_bytes(), b"new")
                    self.assertTrue(self.notice.is_file())
                else:
                    src = Path(command[command.index("--input")+1])
                    self.assertTrue(list(src.rglob("TestMap_SOURCE_NOTICES.txt")))

        with ExitStack() as stack:
            # 外部プログラムと人工AT5の検証だけを代替。
            # 実際のmain・出力先チェック・ファイルコピー・出典作成・Viewer呼出順を通す。
            stack.enter_context(patch("build_at5_map.run", side_effect=run))
            stack.enter_context(patch("at5_native.convert", return_value={}))
            stack.enter_context(patch("at5_writer.export_at5", side_effect=lambda stage,out,name: create_files(out)))
            stack.enter_context(patch("seabathy_backend.make_mbtiles", return_value=self.root/"mock.mbtiles"))
            stack.enter_context(patch("seabathy_backend.convert", side_effect=lambda exe,mbtiles,out,*a: create_files(out)))
            stack.enter_context(patch("build_at5_map.make_keyhole_pgws"))
            stack.enter_context(patch("build_at5_map.configure_sap", side_effect=configure))
            stack.enter_context(patch("build_at5_map.run_imc"))
            if fail == "notice":
                stack.enter_context(patch("build_at5_map.write_source_notice", side_effect=OSError("notice failed")))
            if fail == "copy":
                stack.enter_context(patch("shutil.copy2",
                                          side_effect=OSError("copy failed")))
            if fail == "publish":
                rename = Path.rename
                def fail_notice(source, target):
                    if source.parent.name == "new" and source.name.endswith("_SOURCE_NOTICES.txt"):
                        raise OSError("publication failed")
                    return rename(source, target)
                stack.enter_context(patch.object(Path, "rename", fail_notice))
            if fail:
                with self.assertRaises((RuntimeError,OSError)):
                    main(self.args(backend, copy=copy, view=view, overwrite=overwrite))
            else:
                main(self.args(backend, copy=copy, view=view, overwrite=overwrite))
        return calls

    def clean_dest(self):
        for p in self.dest.iterdir():
            p.unlink()

    def test_viewer_after_success_for_each_engine(self):
        for backend in ("native", "seabathy", "imc"):
            with self.subTest(backend=backend):
                actual = self.run_case(backend)
                self.assertEqual(actual[-1], "at5_map_viewer.py")
                self.assertIn("at5_validator.py", actual)
                self.clean_dest()

    def test_no_viewer_when_any_required_step_fails(self):
        for backend in ("native", "seabathy", "imc"):
            for fail in ("validation", "copy", "notice", "publish"):
                with self.subTest(backend=backend, fail=fail):
                    calls = self.run_case(backend, fail=fail)
                    self.assertNotIn("at5_map_viewer.py", calls)
                    self.assertFalse(list(self.dest.iterdir()))
                    self.clean_dest()

    def test_conflict_during_conversion_does_not_overwrite_or_open_viewer(self):
        for backend in ("native", "seabathy", "imc"):
            with self.subTest(backend=backend):
                calls = self.run_case(backend, fail="late_conflict")
                self.assertNotIn("at5_map_viewer.py", calls)
                self.assertEqual(self.chart.read_bytes(), b"original")
                self.assertFalse(self.notice.exists())
                self.clean_dest()

    def test_confirmed_replacement_removes_old_levels_and_keeps_other_charts(self):
        for backend in ("native", "seabathy", "imc"):
            with self.subTest(backend=backend):
                old_files = ["testmap_3dtexture_1.AT5", "_3DTexture_TestMap_2.at5",
                             "TestMap_3DTexture_8192_0.at5", "testmap_source_notices.TXT"]
                other_files = ["TestMap2_3DTexture_1.at5", "Other_SOURCE_NOTICES.txt",
                               "TestMap_notes.txt", "_3DTexture_1_0.at5"]
                for filename in old_files + other_files:
                    (self.dest / filename).write_bytes(b"original")
                calls = self.run_case(backend, overwrite=True)
                self.assertEqual(calls[-1], "at5_map_viewer.py")
                self.assertEqual(set(p.name for p in self.dest.iterdir()),
                                 set(other_files + [self.chart.name, self.notice.name]))
                for filename in other_files:
                    self.assertEqual((self.dest / filename).read_bytes(), b"original")
                self.clean_dest()

    def test_failed_replacement_preserves_existing_files_and_notice(self):
        for backend in ("native", "seabathy", "imc"):
            for fail in ("validation", "copy", "notice", "publish"):
                with self.subTest(backend=backend, fail=fail):
                    for filename in (self.chart.name, self.notice.name, "TestMap_3DTexture_8192.at5"):
                        (self.dest / filename).write_bytes(b"old data")
                    previous = {p.name:p.read_bytes() for p in self.dest.iterdir()}
                    self.assertNotIn("at5_map_viewer.py", self.run_case(backend, fail=fail, overwrite=True))
                    self.assertEqual({p.name:p.read_bytes() for p in self.dest.iterdir()}, previous)
                    self.clean_dest()

    def test_snapshot_changed_after_confirmation_rejected_before_build(self):
        from at5_output import chart_signature, chart_snapshot
        for backend in ("native", "seabathy", "imc"):
            self.chart.write_bytes(b"old")
            signature = chart_signature(self.dest, "TestMap", self.notice.name,
                                        chart_snapshot(self.dest, "TestMap"))
            self.chart.write_bytes(b"changed")
            with patch("build_at5_map.run") as run:
                with self.assertRaisesRegex(RuntimeError, "Output chart changed"):
                    main(self.args(backend, overwrite=True) + ["--expected-chart", signature])
                run.assert_not_called()
            self.assertEqual(self.chart.read_bytes(), b"changed")

    def test_unnamed_imc_and_numeric_chart_are_distinct(self):
        from at5_output import chart_snapshot
        for name in ("_3DTexture_1_0.at5", "1_3DTexture_1.at5", "_3DTexture_TestMap_1.at5"):
            (self.dest / name).touch()
        self.assertEqual(list(chart_snapshot(self.dest, "")), ["_3DTexture_1_0.at5"])
        self.assertEqual(list(chart_snapshot(self.dest, "1")), ["1_3DTexture_1.at5"])
        self.assertEqual(list(chart_snapshot(self.dest, "TestMap")), ["_3DTexture_TestMap_1.at5"])

    def test_viewer_without_copy_destination_and_unchecked(self):
        for backend in ("native", "seabathy", "imc"):
            with self.subTest(backend=backend):
                self.assertEqual(self.run_case(backend, copy=False)[-1], "at5_map_viewer.py")
                self.assertNotIn("at5_map_viewer.py", self.run_case(backend, view=False))
                self.clean_dest()


if __name__ == "__main__":
    unittest.main()
