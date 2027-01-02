"""人工v12構造の試験。実際の地図や整合性キーは配布しない。"""
import struct
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from PIL import Image
from at5_decoder import (read_index, open_chart, Unsupported, certify, TILE)
from at5_validator import validate, compare_pixels, coverage, main, check_resolution_levels
from at5_map_viewer import export_viewer


def var(n):
    if n < 128:
        return bytes([n*2+1])
    if n < 16384:
        return struct.pack("<H",n*4+2)
    return (n*8+4).to_bytes(3,"little")


def string(s):
    return bytes([len(s)])+s


def fixture(path, *, truncate=False):
    # 投影座標(0,0)に256m四方の赤タイルを配置する。
    # ヘッダーと索引は最小限に構成し、整合性検証は単体試験のみに限って模擬する。
    payload = struct.pack("<HHI",0xf800,0,0)*4096
    cell = var(1)+var(0)+var(0)+var(len(payload)+4)+struct.pack("<I",len(payload))+payload
    node = struct.pack("<iiiiHH",0,0,256,256,1,1)+var(1)+var(0)+var(6)
    block = bytes(22)+string(b"")+var(0)+var(0)+var(0)+var(0)+node+cell
    types = bytes(9)+string(b"CoastTexture1")
    idx = var(1)+var(0)+var(36)
    section = types+idx+block
    fields=[0,0,256,256,0,0,0,0,0,0,len(types)+1,0,len(section)]
    atlas = string(b"test.at5")+string(b"date")+string(b"M=test")+struct.pack("<13I",*fields)
    size=44+len(atlas)+len(section)
    header=struct.pack("<2sHHHIIII",b"\x55\xaa",5,12,0,0,size-44,~size&0xffffffff,len(atlas))+bytes(20)
    path.write_bytes((header+atlas+section)[:-1] if truncate else header+atlas+section)


class Tests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        self.p=self.root/"test.at5"
        fixture(self.p)

    @patch("at5_decoder.certify",return_value=1)
    def test_decoder_and_viewer(self,_):
        lvl,desc,tiles=read_index(self.p,None)
        self.assertEqual((lvl,desc),(1,"M=test"))
        self.assertEqual(tiles[(0,0)].image().getpixel((16,30)),(255,0,0,255))
        levels=open_chart([self.p],None)
        target=export_viewer(levels,self.root/"viewer")
        self.assertIn("AT5 Map Viewer",target.read_text())
        with Image.open(target.parent/"level-1.png") as img:
            self.assertEqual(img.getpixel((16,30)),(255,0,0,255))
        self.assertEqual(validate([self.p],None)["scope"],"structure_and_index")

    @patch("at5_decoder.certify",return_value=1)
    def test_duplicates_and_truncation(self,_):
        with self.assertRaisesRegex(ValueError,"Duplicate"):
            open_chart([self.p,self.p],None)
        fixture(self.p,truncate=True)
        with self.assertRaises(ValueError):
            read_index(self.p,None)

    @patch("at5_decoder.subprocess.run")
    def test_header_only_rejected(self,run):
        run.return_value.returncode=0
        run.return_value.stdout=" => VALID"
        run.return_value.stderr=""
        with self.assertRaises(Unsupported):
            certify(self.p,self.root/"sat2at5.exe")

    def test_resolution_policy(self):
        self.assertEqual(check_resolution_levels([1,2,4],1,4)["status"], "FULL")
        valid=check_resolution_levels([1,2],1,8,"imc-max-bound")
        self.assertEqual(valid["omitted_coarse"], [4,8])
        self.assertEqual(valid["requested"], [1,2,4,8])
        self.assertEqual(valid["actual"], [1,2])
        self.assertFalse(valid["full_requested_range"])
        self.assertEqual(check_resolution_levels([4,8],4,16,"imc-max-bound")["omitted_coarse"], [16])
        for levels in ([], [2,4], [1,4], [1,2,8], [1,2,4,8,16]):
            with self.subTest(levels=levels), self.assertRaisesRegex(ValueError,"Resolution levels"):
                check_resolution_levels(levels,1,8,"imc-max-bound")
        with self.assertRaisesRegex(ValueError,"Resolution levels"):
            check_resolution_levels([1,2],1,8)

    @patch("at5_decoder.certify",return_value=1)
    def test_imc_coarse_suffix_still_checks_pixels_and_coverage(self,_):
        z=18
        x,y=1<<(z-1),(1<<(z-1))-1
        plan={"complete":True,"zoom":z,"requested_bbox":[0.0001,0.0001,0.0012,0.0012],
              "tile_range":{"start":[x,y],"end":[x,y]},
              "chunks":[{"start":[x,y],"end":[x,y],"png":"red.png"}]}
        Image.new("RGB",(TILE,TILE),"red").save(self.root/"red.png")
        with self.assertRaisesRegex(ValueError,"Resolution levels"):
            validate([self.p],None,plan,self.root,1,8192)
        r=validate([self.p],None,plan,self.root,1,8192,resolution_policy="imc-max-bound")
        self.assertEqual(r["resolution_validation"]["status"], "COARSE_OMITTED")
        self.assertEqual(r["coverage_tiles"], {"1":1})
        self.assertEqual(r["image_comparison"]["mean_rgb_absolute_error"],0)
        bad=dict(plan, requested_bbox=[0.0001,0.0001,0.004,0.004])
        with self.assertRaisesRegex(ValueError,"missing grid"):
            validate([self.p],None,bad,self.root,1,8192,resolution_policy="imc-max-bound")
        Image.new("RGB",(TILE,TILE),"blue").save(self.root/"red.png")
        with self.assertRaisesRegex(ValueError,"differs"):
            validate([self.p],None,plan,self.root,1,8192,resolution_policy="imc-max-bound")
        fixture(self.p,truncate=True)
        with self.assertRaises(ValueError):
            validate([self.p],None,plan,self.root,1,8192,resolution_policy="imc-max-bound")

    @patch("at5_decoder.certify",return_value=1)
    def test_expected_pixels_and_coverage(self,_):
        # ZL18で原点の北東側にあるタイルは約153m四方。
        z=18
        x,y=1<<(z-1),(1<<(z-1))-1
        plan={"complete":True,"zoom":z,"requested_bbox":[0.0001,0.0001,0.0012,0.0012],
              "tile_range":{"start":[x,y],"end":[x,y]},
              "chunks":[{"start":[x,y],"end":[x,y],"png":"red.png"}]}
        Image.new("RGB",(TILE,TILE),"red").save(self.root/"red.png")
        report=validate([self.p],None,plan,self.root,1,1)
        self.assertEqual(report["image_comparison"]["mean_rgb_absolute_error"],0)
        # 要求領域内の画素が正しくても、元画像一覧の欠落・重複は拒否する。
        incomplete = dict(plan, tile_range={"start":[x,y], "end":[x+1,y]})
        with self.assertRaisesRegex(ValueError,"coverage"):
            validate([self.p],None,incomplete,self.root,1,1)
        duplicate = dict(plan, chunks=plan["chunks"]*2)
        with self.assertRaisesRegex(ValueError,"Overlapping"):
            validate([self.p],None,duplicate,self.root,1,1)
        # 半透明画像に対して、不透明画像としての合格を返さない。
        Image.new("RGBA",(TILE,TILE),(255,0,0,200)).save(self.root/"red.png")
        with self.assertRaises(Unsupported):
            validate([self.p],None,plan,self.root,1,1)
        Image.new("RGB",(TILE,TILE),"blue").save(self.root/"red.png")
        with self.assertRaisesRegex(ValueError,"differs"):
            validate([self.p],None,plan,self.root,1,1)
        with self.assertRaisesRegex(ValueError,"missing"):
            coverage({},1,plan["requested_bbox"],plan)

    def test_no_verifier_nonzero(self):
        with patch("at5_validator.verifier_path",side_effect=Unsupported("not available")):
            code=main(["--input",str(self.p),"--decoder-exe","missing.exe","--report",str(self.root/"report.json")])
        self.assertEqual(code,2)
        self.assertIn("UNSUPPORTED",(self.root/"report.json").read_text())


if __name__=="__main__":
    unittest.main()
