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
