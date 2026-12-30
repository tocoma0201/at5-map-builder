from contextlib import closing
import json
import sqlite3
import tempfile
import unittest
from pathlib import Path
from PIL import Image, ImageDraw

from at5_native import convert, verify_stage, open_stage, encode_bc1, decode_bc1
from at5_map_viewer import export_viewer

class NativeTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        # 赤道付近の隣接4タイルを異なる色で作成する。
        z=17
        x=1<<(z-1)
        y=x-2
        self.plan={"complete":True,"zoom":z,"requested_bbox":[.0003,.0003,.004,.004],
                   "tile_range":{"start":[x,y],"end":[x+1,y+1]},
                   "tile_count":4,"chunks":[]}
        for i in range(2):
            for j in range(2):
                name=f"{i}-{j}.png"
                Image.new("RGB",(256,256),(40+i*160,50+j*160,100)).save(self.root/name)
                self.plan["chunks"].append({"start":[x+i,y+j],"end":[x+i,y+j],"png":name})
        self.output=self.root/"test.at5stage"

    def test_orientation(self):
        img=Image.new("RGB",(256,256),"red")
        ImageDraw.Draw(img).rectangle((0,128,255,255),fill="blue")
        result=decode_bc1(encode_bc1(img))
        self.assertEqual(result.getpixel((100,10)),(255,0,0,255))
        self.assertEqual(result.getpixel((100,200)),(0,0,255,255))

    def test_convert_verify_view(self):
        report=convert(self.plan,self.root,self.output,1,8)
        self.assertEqual(report["status"],"STAGE_PASS")
        self.assertFalse(report["device_compatible"])
        self.assertEqual(set(report["levels"]),{"1","2","4","8"})
        self.assertLess(report["image_comparison"]["mean_rgb_absolute_error"],10)
        levels,_,_=open_stage(self.output)
        target=export_viewer(levels,self.root/"viewer",title="Native stage (NOT AT5)")
        self.assertIn("NOT AT5",target.read_text())
        self.assertEqual(verify_stage(self.output,self.root,self.plan)["status"],"STAGE_PASS")

    def test_actual_at5(self):
        from at5_writer import export_at5
        from at5_decoder import open_chart, read_index
        from at5_validator import validate
        convert(self.plan,self.root,self.output,1,8192)
        files=export_at5(self.output,self.root/"at5","NativeTest")
        self.assertTrue(all(p.name.startswith("NativeTest_3DTexture_") for p in files))
        report=validate(files,"native",self.plan,self.root,1,8192)
        self.assertEqual(len(report["levels"]),14)
        by_level=report["image_comparison_by_level"]
        self.assertEqual(set(by_level),set(report["levels"]))
        self.assertEqual(by_level["2"]["status"],"PASS")
        self.assertGreater(by_level["2"]["samples"],0)
        self.assertEqual(by_level["8192"]["status"],"NOT_SAMPLED")
        self.assertEqual(by_level["8192"]["reason"],"NO_FULL_SOURCE_PIXEL")
        self.assertLess(report["image_comparison"]["mean_rgb_absolute_error"],10)
        self.assertTrue(export_viewer(open_chart(files,"native"),self.root/"at5-viewer",512).is_file())
        with self.assertRaises(FileExistsError):
            export_at5(self.output,self.root/"at5","NativeTest")
        path=next(p for p in files if p.name.endswith("_1.at5"))
        data=path.read_bytes()
        broken=bytearray(data)
        broken[24]^=1
        path.write_bytes(broken)
        with self.assertRaisesRegex(ValueError,"checksum"):
            read_index(path,"native")
        path.write_bytes(data[:-1])
        with self.assertRaisesRegex(ValueError,"length"):
            read_index(path,"native")

    def test_coarse_pixels_corrupted_but_fine_correct(self):
        # 索引・CRC・中間ハッシュが正しくても粗い画像だけ誤っていれば拒否する。
        import hashlib
        from at5_writer import export_at5
        from at5_validator import validate
        convert(self.plan,self.root,self.output,1,8)
        wrong=encode_bc1(Image.new("RGB",(256,256),"magenta"))
        with closing(sqlite3.connect(self.output)) as db, db:
            db.execute("UPDATE tiles SET payload=?,sha256=? WHERE level=4",
                       (wrong,hashlib.sha256(wrong).hexdigest()))
        files=export_at5(self.output,self.root/"bad-coarse","CoarseTest")
        self.assertEqual(validate(files,"native")["scope"],"structure_and_index")
        with self.assertRaisesRegex(ValueError,"4 m/px: .*coarse"):
            validate(files,"native",self.plan,self.root,1,8)

    def test_imc_names_in_native_decoder(self):
        from at5_decoder import open_chart, read_index, raster_description, Unsupported
        from at5_validator import validate
        from at5_writer import atlas_bytes, export_at5, string
        from unittest.mock import patch
        convert(self.plan, self.root, self.output, 1, 2)
        # IMCの内部名と空の説明を、独自に生成した人工データで再現する。
        # 実ファイル本体の整合性検査は模擬しない。
        def imc_atlas(name, chart, level, *args):
            raw = f"_3DTexture_{level}.at5"
            atlas, end = atlas_bytes(raw, chart, level, *args)
            date_prefix = string(raw) + string(args[-1])
            desc = "" if level == 1 else "M=" + chart
            return date_prefix + string(desc) + atlas[len(date_prefix)+len(string("M="+chart)):], end
        with patch("at5_writer.atlas_bytes", side_effect=imc_atlas):
            files = export_at5(self.output, self.root/"imc", "ImcTest")
        report = validate(files, "native", self.plan, self.root, 1, 2)
        self.assertEqual(len(report["levels"]), 2)
        self.assertTrue(export_viewer(open_chart(files, "native"), self.root/"imc-viewer").is_file())
        for path in files:
            level, desc, _ = read_index(path, "native")
            self.assertEqual(desc, "M=ImcTest")
            raw = path.with_name(f"_3DTexture_{level}.at5")
            raw.write_bytes(path.read_bytes())
            self.assertEqual(read_index(raw, "native")[0], level)
        self.assertEqual(raster_description("_3DTexture_work_8_0.at5", "M=ImcTest",
                                            "ImcTest_3DTexture_8_0.at5", 8), "M=ImcTest")
        self.assertEqual(raster_description("_3DTexture_8.at5", "", "_3DTexture_8.at5", 8), "")
        for name, desc, filename, level in [
            ("_3DTexture_8.at5", "M=Other", "ImcTest_3DTexture_8.at5", 8),
            ("_3DTexture_8.at5", "", "ImcTest_3DTexture_16.at5", 8),
            ("_3DTexture_8_0.at5", "", "ImcTest_3DTexture_8_1.at5", 8),
        ]:
            with self.assertRaisesRegex(ValueError, "filename/description"):
                raster_description(name, desc, filename, level)
        # 対応した命名でもヘッダー不正や整合性未確認を拒否する。
        path = files[0]
        damaged = bytearray(path.read_bytes())
        damaged[28] ^= 1
        from at5_integrity import header_checksum
        import struct
        struct.pack_into("<H", damaged, 24, header_checksum(damaged[:44]))
        path.write_bytes(damaged)
        with self.assertRaises(Unsupported):
            read_index(path, "native")

    def test_existing_viewer_and_validator_default(self):
        import at5_map_builder_ui as ui
        from at5_writer import export_at5
        from at5_validator import main
        from unittest.mock import patch
        convert(self.plan, self.root, self.output, 1, 2)
        files = export_at5(self.output, self.root / "at5", "ViewTest")
        other = self.root / "at5" / "Other_3DTexture_1.at5"
        other.touch()
        self.assertEqual(set(ui.chart_selection([files[0]])), set(files))
        with patch("at5_validator.verifier_path", side_effect=AssertionError("External verifier used")):
            self.assertEqual(main(["--input", str(files[0])]), 0)
        with patch.object(ui, "select_at5_files", return_value=(str(files[0]),)), \
             patch.object(ui.tempfile, "mkdtemp", return_value=str(self.root / "preview")), \
             patch.object(ui.webbrowser, "open", return_value=True) as browser:
            self.assertEqual(ui.open_existing_at5({}), {"opened": True})
            browser.assert_called_once()
            self.assertTrue((self.root / "preview/viewer/level-1.png").is_file())
            self.assertTrue((self.root / "preview/viewer/level-2.png").is_file())
        with patch.object(ui, "select_at5_files", return_value=()):
            self.assertEqual(ui.open_existing_at5({}), {"cancelled": True})

    def test_coarse_levels_with_large_uniform_area(self):
        # 8192m/pxでも4×4ブロックが収まる広域の人工地図を使う。
        from map_raster_source import inverse_world_pixel
        from at5_writer import export_at5
        from at5_validator import validate
        z, x, y = 7, 64, 64
        west, north = inverse_world_pixel(x*256,y*256,z)
        east, south = inverse_world_pixel((x+1)*256,(y+1)*256,z)
        Image.new("RGB",(256,256),(40,150,190)).save(self.root/"wide.png")
        plan = {"complete":True,"zoom":z,
                "requested_bbox":[south+1e-8,west+1e-8,north-1e-8,east-1e-8],
                "tile_range":{"start":[x,y],"end":[x,y]},"tile_count":1,
                "chunks":[{"start":[x,y],"end":[x,y],"png":"wide.png"}]}
        convert(plan,self.root,self.output,256,8192)
        files = export_at5(self.output,self.root/"wide-at5","Wide")
        report = validate(files,"native",plan,self.root,256,8192)
        self.assertEqual(set(report["image_comparison_by_level"]), {"256","512","1024","2048","4096","8192"})
        for result in report["image_comparison_by_level"].values():
            self.assertEqual(result["status"],"PASS")
            self.assertGreater(result["samples"],0)

    def test_block_coordinates(self):
        from at5_writer import block_plan, GRID
        with self.assertRaisesRegex(ValueError,"Invalid block"):
            block_plan(1, 0, 0, [(GRID, 0)], False)
        with self.assertRaisesRegex(ValueError,"Invalid block"):
            block_plan(1, 0, 0, [(0, 0), (0, 0)], False)

    def test_corruption(self):
        convert(self.plan,self.root,self.output,1,2)
        with closing(sqlite3.connect(self.output)) as db, db:
            db.execute("UPDATE tiles SET payload=zeroblob(32768)")
        with self.assertRaisesRegex(ValueError,"damaged"):
            verify_stage(self.output)

    def test_reject_invalid_input(self):
        with self.assertRaisesRegex(ValueError,"not a device chart"):
            convert(self.plan,self.root,self.root/"bad.at5")
        self.plan["chunks"].pop()
        with self.assertRaisesRegex(ValueError,"coverage"):
            convert(self.plan,self.root,self.output)
        self.assertFalse(self.output.exists())

    def test_missing_tile_and_wrong_source(self):
        convert(self.plan,self.root,self.output,1,2)
        with closing(sqlite3.connect(self.output)) as db, db:
            db.execute("DELETE FROM tiles WHERE level=1 AND x=(SELECT min(x) FROM tiles WHERE level=1)")
        with self.assertRaisesRegex(ValueError,"coverage"):
            verify_stage(self.output)

    def test_pixel_mismatch(self):
        convert(self.plan,self.root,self.output,1,2)
        for chunk in self.plan["chunks"]:
            Image.new("RGB",(256,256),"magenta").save(self.root/chunk["png"])
        with self.assertRaisesRegex(ValueError,"differs"):
            verify_stage(self.output,self.root,self.plan)

if __name__=="__main__":
    unittest.main()

