import io
import json
from contextlib import closing
import os
import sqlite3
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from PIL import Image
from build_map_raster import plan_data, generate_images
from build_at5_map import main
from seabathy_backend import make_mbtiles, convert, copy_outputs, validate_project_name

BBOX = [35.140, 139.130, 35.155, 139.150]
ZOOM = 16

def synthetic_tile(z, x, y, *args, **kwargs):
    return Image.new("RGB", (256,256), (x % 256, y % 256, 123))

class SeaBathyTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.raster = self.root / "raster"
        self.plan = plan_data(BBOX, ZOOM, 2)
        generate_images(self.raster, self.plan, tile_loader=synthetic_tile)
        self.plan["complete"] = True
        self.mbtiles = make_mbtiles(self.root / "map.mbtiles", self.raster / "imc-input", self.plan, "TestSB")

    def test_mbtiles_tms_and_exact_pixels(self):
        with closing(sqlite3.connect(self.mbtiles)) as db:
            tiles = db.execute("SELECT zoom_level,tile_column,tile_row,tile_data FROM tiles").fetchall()
            metadata = dict(db.execute("SELECT name,value FROM metadata"))
        self.assertEqual(len(tiles), self.plan["tile_count"])
        self.assertEqual(metadata["format"], "png")
        self.assertEqual(metadata["maxzoom"], str(ZOOM))
        self.assertTrue(metadata["attribution"])
        for z,x,tms,png in tiles:
            y = (1 << z)-1-tms
            with Image.open(io.BytesIO(png)) as tile:
                self.assertEqual(tile.size, (256,256))
                self.assertEqual(tile.getpixel((128,128)), (x%256,y%256,123))

    def test_incomplete_coverage(self):
        self.plan["chunks"] = self.plan["chunks"][:-1]
        with self.assertRaises(ValueError):
            make_mbtiles(self.root / "bad.mbtiles", self.raster / "imc-input", self.plan, "TestSB")
        self.assertFalse((self.root / "bad.mbtiles").exists())

    def test_command_and_copy(self):
        exe = self.root / "sat2at5.exe"
        out = self.root / "at5"
        calls = []
        def runner(command, **kwargs):
            calls.append(command)
            self.assertTrue(kwargs["check"])
            if command[1] != "verify":
                (out / "_3DTexture_TestSB_1.at5").write_bytes(b"mock")
        files = convert(exe, self.mbtiles, out, "TestSB", ZOOM, runner=runner)
        self.assertIn("--project", calls[0])
        self.assertIn("--zoom", calls[0])
        self.assertEqual(calls[1], [str(exe),"verify",str(out / "_3DTexture_TestSB_1.at5")])
        self.assertEqual(files[0].name, "TestSB_3DTexture_1.at5")
        dest = self.root / "dest"
        dest.mkdir()
        copy_outputs(files, dest, "TestSB")
        self.assertEqual((dest / files[0].name).read_bytes(), b"mock")
        with self.assertRaises(RuntimeError):
            copy_outputs(files, dest, "TestSB")

    def test_prefixed_copy_multiple_maps(self):
        dest = self.root / "flat"
        dest.mkdir()
        for name in ("TestA", "TestB"):
            src = self.root / f"_3DTexture_{name}_1_0.at5"
            src.write_bytes(name.encode())
            copy_outputs([src], dest, name)
            self.assertEqual((dest / f"{name}_3DTexture_1_0.at5").read_bytes(), name.encode())
        with self.assertRaises(RuntimeError):
            copy_outputs([src], dest, "TestB")
        old = dest / "_3DTexture_TestC_1.at5"
        old.write_bytes(b"old")
        src = self.root / "TestC_3DTexture_1.at5"
        src.write_bytes(b"new")
        with self.assertRaises(RuntimeError):
            copy_outputs([src], dest, "TestC")
        self.assertEqual(old.read_bytes(), b"old")

    def test_failed_verify(self):
        out = self.root / "at5"
        def runner(command, **kwargs):
            if command[1] == "verify":
                raise subprocess.CalledProcessError(1, command)
            (out / "_3DTexture_TestSB_1.at5").write_bytes(b"mock")
        with self.assertRaises(subprocess.CalledProcessError):
            convert(self.root / "sat2at5.exe", self.mbtiles, out, "TestSB", ZOOM, runner=runner)

    def test_build_without_imc(self):
        exe = self.root / "sat2at5.exe"
        exe.touch()
        with patch("build_at5_map.run") as run, patch("build_at5_map.find_raster_template") as imc, patch("build_at5_map.make_keyhole_pgws") as pgw, patch("seabathy_backend.convert") as cv:
            def conversion(exe, mbtiles, out, *args):
                out.mkdir()
                p = out / "TestSB_3DTexture_1.at5"
                p.write_bytes(b"mock")
                return [p]
            cv.side_effect = conversion
            main(["--backend","seabathy","--seabathy-exe",str(exe),"--at5-prefix","TestSB","--bbox",*map(str,BBOX),"--zoom",str(ZOOM),"--output-dir",str(self.raster)])
            imc.assert_not_called()
            pgw.assert_not_called()
            cv.assert_called_once()
            validation = next(c.args[0] for c in run.call_args_list if Path(c.args[0][1]).name == "at5_validator.py")
            self.assertIn("--native", validation)
            self.assertNotIn("--decoder-exe", validation)
            self.assertEqual(validation[validation.index("--resolution-policy")+1], "strict")
        self.assertTrue(list(self.raster.glob("seabathy-*/at5/TestSB_SOURCE_NOTICES.txt")))

    def test_native_build_without_external_converter(self):
        # ネット取得だけを省略し、変換・検証・Viewer・コピーを実行する。
        from build_at5_map import run as real_run
        dest = self.root / "native-copy"
        dest.mkdir()
        def offline_run(command, **kwargs):
            if Path(command[1]).name != "build_map_raster.py":
                real_run(command, **kwargs)
        args = ["--at5-prefix","TestNative",
                "--bbox",*map(str,BBOX),"--zoom",str(ZOOM),
                "--output-dir",str(self.raster),"--copy-to",str(dest),
                "--min-resolution","1","--max-resolution","8","--view-at5"]
        with patch("build_at5_map.run",side_effect=offline_run), \
             patch("seabathy_backend.convert",side_effect=AssertionError("External converter used")), \
             patch("build_at5_map.find_raster_template",side_effect=AssertionError("IMC used")):
            main(args)
        self.assertEqual(len(list(dest.glob("*.at5"))), 4)
        reports=list(self.raster.glob("native-stage-*/at5-validation.json"))
        self.assertEqual(len(reports),1)
        policy=json.loads(reports[0].read_text(encoding="utf-8"))["resolution_validation"]
        self.assertEqual(policy["policy"], "strict")
        self.assertTrue(policy["full_requested_range"])
        self.assertTrue(list(self.raster.glob("native-stage-*/at5-viewer/index.html")))
        self.assertTrue((dest/"TestNative_SOURCE_NOTICES.txt").is_file())
        # 同名で再生成し、実際のAT5と出典の置換、不要になった解像度の除去を確認。
        other = dest / "Other_3DTexture_1.at5"
        other.write_bytes(b"unrelated")
        args[args.index("--max-resolution")+1] = "4"
        with patch("build_at5_map.run",side_effect=offline_run):
            main(args + ["--overwrite"])
        self.assertEqual(len(list(dest.glob("TestNative_3DTexture_*.at5"))), 3)
        self.assertFalse((dest / "TestNative_3DTexture_8.at5").exists())
        self.assertEqual(other.read_bytes(), b"unrelated")
        self.assertIn("Native Python Atlas v12", (dest/"TestNative_SOURCE_NOTICES.txt").read_text(encoding="utf-8"))
        self.assertFalse(list(dest.glob(".at5-publish*")))
        # 検証失敗時にはコピー先に一切の地図を公開しない。
        failed_dest = self.root / "failed-copy"
        failed_dest.mkdir()
        args[args.index("--copy-to")+1] = str(failed_dest)
        with patch("build_at5_map.run",side_effect=offline_run), \
             patch("build_at5_map.validate_at5_output",side_effect=ValueError("invalid chart")):
            with self.assertRaisesRegex(ValueError,"invalid chart"):
                main(args)
        self.assertEqual(list(failed_dest.iterdir()), [])

    def test_name(self):
        self.assertEqual(validate_project_name("Test-123"),"Test-123")
        for invalid in ("", "123", "a"*25, "日本"):
            with self.assertRaises(ValueError):
                validate_project_name(invalid)

    @unittest.skipUnless(os.environ.get("SEABATHY_EXE"), "Windows SeaBathy binary not configured")
    def test_real_converter(self):
        exe = Path(os.environ["SEABATHY_EXE"]).resolve()
        files = convert(exe, self.mbtiles, self.root/"real-at5", "TestSB", ZOOM)
        self.assertTrue(files)
        from at5_decoder import open_chart
        from at5_validator import validate
        from at5_map_viewer import export_viewer
        report = validate(files, exe, self.plan, self.raster/"imc-input", 1, 8192)
        self.assertGreater(report["image_comparison"]["samples"], 0)
        # 公式コンバーターの出力を内製解析器でも検証できることを確認する。
        native_report = validate(files, "native", self.plan, self.raster/"imc-input", 1, 8192)
        self.assertEqual(report["levels"],native_report["levels"])
        target = export_viewer(open_chart(files, exe), self.root/"viewer", 512)
        self.assertTrue(target.is_file())
        dest = self.root/"real-copy"
        dest.mkdir()
        copy_outputs(files, dest, "TestSB")
        self.assertEqual(sorted(p.name for p in dest.iterdir()), sorted(p.name for p in files))
        # 相互運用解析用の人工AT5を必要な場合だけ保存する。
        # 利用者の実地図や外部コンバーターは保存・配布しない。
        if os.environ.get("AT5_REFERENCE_DIR"):
            import shutil
            reference = Path(os.environ["AT5_REFERENCE_DIR"])
            reference.mkdir(parents=True,exist_ok=True)
            for p in files:
                if p.name in ("TestSB_3DTexture_1.at5","TestSB_3DTexture_8192.at5"):
                    shutil.copy2(p,reference/p.name)
            (reference/"source-metadata.json").write_text(
                __import__("json").dumps(self.plan,indent=2),encoding="utf-8")

    @unittest.skipUnless(os.environ.get("SEABATHY_EXE"), "Windows SeaBathy binary not configured")
    def test_real_native_writer(self):
        from at5_native import convert as stage_convert
        from at5_writer import export_at5
        from at5_validator import validate
        exe = Path(os.environ["SEABATHY_EXE"]).resolve()
        stage=self.root/"native.at5stage"
        stage_convert(self.plan,self.raster/"imc-input",stage,1,8192)
        files=export_at5(stage,self.root/"native-at5","TestNative")
        native=validate(files,"native",self.plan,self.raster/"imc-input",1,8192)
        external=validate(files,exe,self.plan,self.raster/"imc-input",1,8192)
        self.assertEqual(native["levels"],external["levels"])
        self.assertGreater(external["image_comparison"]["samples"],0)
        if os.environ.get("AT5_REFERENCE_DIR"):
            import shutil
            dest=Path(os.environ["AT5_REFERENCE_DIR"])/"native"
            dest.mkdir(parents=True,exist_ok=True)
            for p in files:
                shutil.copy2(p,dest/p.name)

if __name__ == "__main__":
    unittest.main()
