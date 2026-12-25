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
        # Four adjacent source tiles, around the equator, with distinct colours.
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

    def test_corruption(self):
        convert(self.plan,self.root,self.output,1,2)
        with sqlite3.connect(self.output) as db:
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
        with sqlite3.connect(self.output) as db:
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
