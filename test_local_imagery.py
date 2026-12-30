"""人工GeoTIFFのみで座標、色、欠落、AT5変換を確認する。"""
import json
import io
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from PIL import Image
from local_imagery import Imagery, projected, xyz_bounds
from build_map_raster import plan_data, generate_images

try:
    import numpy as np
    import rasterio as rio
    from rasterio.enums import ColorInterp
    from rasterio.transform import from_origin, from_bounds
except ImportError:
    rio = None


@unittest.skipIf(rio is None, "Optional Rasterio dependency is not installed")
class LocalImageryTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.folder = self.root / "航空 写真"
        self.folder.mkdir()

    def image(self, name="image.tif", color=(210, 80, 20), *, x=505710, alpha=None,
              undefined=None, crs="EPSG:26915", mask=False, nodata=None):
        p = self.folder / name
        p.parent.mkdir(parents=True, exist_ok=True)
        count = 4 if alpha is not None or undefined is not None else 3
        opts = {"ALPHA":"UNSPECIFIED" if undefined is not None else "YES"} if count==4 else {}
        with rio.open(p, "w", driver="GTiff", width=80, height=64, count=count,
                      dtype="uint8", crs=crs, transform=from_origin(x,3319110,1,1),
                      nodata=nodata, PHOTOMETRIC="RGB", **opts) as ds:
            arr = np.zeros((count,64,80),dtype=np.uint8)
            for i,c in enumerate(color):
                arr[i] = c
            if count==4:
                arr[3] = alpha if alpha is not None else undefined
            ds.write(arr)
            if count==4:
                ds.colorinterp = (ColorInterp.red,ColorInterp.green,ColorInterp.blue,
                                  ColorInterp.alpha if alpha is not None else ColorInterp.undefined)
            if mask:
                m = np.full((64,80),255,np.uint8)
                m[:, :40] = 0
                ds.write_mask(m)
        return p

    def test_utm_internal_priority_and_undefined_band(self):
        p = self.image("sub/one.tif", undefined=1)
        p.with_suffix(".tfw").write_text("3.28\n0\n0\n-3.28\n100\n100\n")
        cat = Imagery(self.folder)
        self.assertEqual(cat.describe()["crs"], ["EPSG:26915"])
        b = cat.describe()["bounds"]
        self.assertTrue(29.9 < b[0] < 30.1 and -93 < b[1] < -92.8)
        self.assertEqual(cat.render(cat.bounds,(80,64)).getpixel((40,32)),(210,80,20,255))

    def test_alpha_overlap_and_real_black(self):
        self.image("a.tif", color=(0,0,0))
        self.image("b.tif", color=(200,100,40), alpha=0)
        cat = Imagery(self.folder)
        self.assertEqual(cat.render(cat.bounds,(80,64)).getpixel((40,32)),(0,0,0,255))
        self.image("c.tif", color=(40,100,200), alpha=255)
        cat = Imagery(self.folder)
        self.assertEqual(cat.render(cat.bounds,(80,64)).getpixel((40,32)),(40,100,200,255))

    def test_mask_and_nodata(self):
        self.image(mask=True)
        cat = Imagery(self.folder)
        img = cat.render(cat.bounds,(80,64))
        self.assertEqual(img.getpixel((10,32))[3],0)
        self.assertEqual(img.getpixel((65,32))[3],255)
        self.image(color=(0,0,0), nodata=0)
        cat = Imagery(self.folder)
        self.assertEqual(cat.render(cat.bounds,(80,64)).getpixel((40,32))[3],0)

    def test_explicit_alpha_and_independent_mask(self):
        self.image(alpha=128, mask=True)
        cat = Imagery(self.folder)
        img = cat.render(cat.bounds, (80,64))
        self.assertEqual(img.getpixel((10,32)), (0,0,0,0))
        self.assertEqual(img.getpixel((65,32)), (210,80,20,128))

    def test_combined_alpha_and_nodata_rejected(self):
        self.image(alpha=128, color=(0,0,0), nodata=0)
        with self.assertRaisesRegex(ValueError, "Combined alpha and RGB NoData"):
            Imagery(self.folder)

    def test_changed_external_mask_is_detected(self):
        # GDALの外部マスクは元のTIFFファイルとは独立した更新時刻を持つ。
        with rio.Env(GDAL_TIFF_INTERNAL_MASK=False):
            path = self.image(mask=True)
        cat = Imagery(self.folder)
        sidecar = Path(str(path)+".msk")
        self.assertTrue(sidecar.exists())
        sidecar.unlink()
        with self.assertRaisesRegex(ValueError, "changed during import"):
            cat.render(cat.bounds,(80,64))
        self.assertNotEqual(Imagery(self.folder).signature,cat.signature)

    def test_no_valid_pixels_in_gap(self):
        self.image("a.tif", x=505710)
        self.image("b.tif", x=506110)
        cat=Imagery(self.folder)
        # 全画像の外接矩形内でも、写真の間の空白だけならビルドを拒否する。
        from local_imagery import geographic
        first, second=cat.rasters
        gap=(first.bounds[2]+(second.bounds[0]-first.bounds[2])*.25,
             max(first.bounds[1],second.bounds[1])+5,
             second.bounds[0]-(second.bounds[0]-first.bounds[2])*.25,
             min(first.bounds[3],second.bounds[3])-5)
        bbox=geographic(gap)
        plan=plan_data(bbox,17,1,local=cat)
        out=self.root/"gap"
        with self.assertRaisesRegex(ValueError,"No valid imagery pixels"):
            generate_images(out,plan,local=cat)
        self.assertFalse(json.loads((out/"source-metadata.json").read_text())["complete"])

    def test_gap_and_empty_or_missing_crs(self):
        self.image("a.tif")
        self.image("b.tif",x=506110)
        cat=Imagery(self.folder)
        self.assertEqual(cat.render(cat.bounds,(400,64)).getpixel((200,32))[3],0)
        with self.assertRaisesRegex(ValueError,"No imagery"):
            plan_data([0,0,1,1],16,1,local=cat)
        (self.folder/"bad.sid").touch()
        with self.assertRaisesRegex(ValueError,"MrSID"):
            Imagery(self.folder)
        (self.folder/"bad.sid").unlink()
        self.image("bad.tif", crs=None)
        with self.assertRaisesRegex(ValueError,"georeferencing"):
            Imagery(self.folder)

    def test_build_and_validator(self):
        self.image(undefined=7)
        cat = Imagery(self.folder)
        b = cat.describe()["bounds"]
        bbox = [b[0]+.00003,b[1]+.00003,b[2]-.00003,b[3]-.00003]
        output=self.root/"out"
        dest=self.root/"at5"
        dest.mkdir()
        cmd=[sys.executable,"build_at5_map.py","--local-imagery",str(self.folder),
             "--bbox",*map(str,bbox),"--zoom","17","--backend","native",
             "--at5-prefix","LocalTest","--output-dir",str(output),"--copy-to",str(dest),
             "--imagery-credit","Synthetic imagery","--confirm-imagery-rights"]
        proc=subprocess.run(cmd,capture_output=True,text=True,timeout=60)
        self.assertEqual(proc.returncode,0,proc.stdout+proc.stderr)
        self.assertEqual(len(list(dest.glob("LocalTest_3DTexture_*.at5"))),14)
        report=json.loads((output/"source-metadata.json").read_text())
        self.assertTrue(report["complete"])
        self.assertGreater(report["local_valid_pixels"],0)
        self.assertEqual(report["base_map"],"local_imagery")
        self.assertIn("Synthetic imagery",(dest/"LocalTest_SOURCE_NOTICES.txt").read_text())
        with Image.open(output/"imc-input"/report["chunks"][0]["png"]) as im:
            self.assertEqual(im.mode,"RGB")
        result=list(output.glob("native-stage-*/at5-validation.json"))
        self.assertEqual(len(result),1)
        self.assertEqual(json.loads(result[0].read_text())["status"],"PASS")
        # 出典確認なしではビルドしない。
        no_rights=subprocess.run(cmd[:-1],capture_output=True,text=True)
        self.assertNotEqual(no_rights.returncode,0)
        self.assertIn("--confirm-imagery-rights",no_rights.stderr)

    @unittest.skipUnless(os.environ.get("SEABATHY_EXE"), "Windows SeaBathy binary not configured")
    def test_seabathy_shared_local_raster(self):
        # 既存のSeaBathy smoke test環境で同じGeoTIFF由来PNGを検証する。
        from seabathy_backend import make_mbtiles, convert
        from at5_native import convert as stage_convert
        from at5_writer import export_at5
        from at5_validator import validate
        self.image(undefined=7)
        cat=Imagery(self.folder)
        bbox=cat.describe()["bounds"]
        bbox=[bbox[0]+.00003,bbox[1]+.00003,bbox[2]-.00003,bbox[3]-.00003]
        plan=plan_data(bbox,17,1,local=cat)
        out=self.root/"shared"
        generate_images(out,plan,local=cat)
        metadata=json.loads((out/"source-metadata.json").read_text())
        source=out/"imc-input"
        mbtiles=make_mbtiles(self.root/"local.mbtiles",source,metadata,"LocalSB")
        files=convert(Path(os.environ["SEABATHY_EXE"]),mbtiles,self.root/"sb","LocalSB",17)
        report=validate(files,"native",metadata,source,1,8192)
        stage=self.root/"local.at5stage"
        stage_convert(metadata,source,stage,1,8192)
        native_files=export_at5(stage,self.root/"native","LocalNative")
        native_report=validate(native_files,"native",metadata,source,1,8192)
        self.assertGreater(report["image_comparison"]["local_imagery_samples"],0)
        self.assertGreater(native_report["image_comparison"]["local_imagery_samples"],0)
        self.assertEqual(set(report["levels"]),set(native_report["levels"]))

    def test_preview_uses_original_pixels_when_zoomed_in(self):
        # 横長の原画像：全体プレビューでは1画素の模様が失われる。
        z, x, y = 17, 31680, 54064
        width, height = 4096, 256
        bounds = xyz_bounds((x,y), (x+15,y), z)
        arr = np.zeros((3,height,width), dtype=np.uint8)
        arr[0,:,::2] = 255
        arr[1,:,1::2] = 255
        with rio.open(self.folder/"stripes.tif", "w", driver="GTiff",
                      width=width, height=height, count=3, dtype="uint8",
                      crs="EPSG:3857", transform=from_bounds(*bounds,width,height),
                      PHOTOMETRIC="RGB") as ds:
            ds.write(arr)
        cat = Imagery(self.folder)
        overview = cat.preview()
        self.assertEqual(overview.width, 1536)
        detail = cat.preview_tile(overview,z,x+8,y)
        self.assertEqual(detail.getpixel((30,100)), (255,0,0,255))
        self.assertEqual(detail.getpixel((31,100)), (0,255,0,255))
        next_tile = cat.preview_tile(overview,z,x+9,y)
        self.assertEqual(next_tile.getpixel((0,100)), (255,0,0,255))
        self.assertEqual(cat.preview_tile(overview,z,x+8,y-1).getbbox(),None)
        # 低倍率は縮小画像を使用し、原画像を再読込しない。座標・透明領域も検証。
        from unittest.mock import patch
        with patch.object(cat,"render",side_effect=AssertionError("must use overview")):
            coarse = cat.preview_tile(overview,z-3,x//8,y//8)
        self.assertEqual(coarse.getpixel((128,16))[3],255)
        self.assertEqual(coarse.getpixel((128,64))[3],0)
        with self.assertRaises(ValueError):
            cat.preview_tile(overview,20,0,0)

    def test_preview_http_endpoint(self):
        from http.server import ThreadingHTTPServer
        from urllib.request import urlopen
        from urllib.error import HTTPError
        from threading import Thread
        from unittest.mock import patch
        import at5_map_builder_ui as ui
        self.image()
        app = ui.AppState()
        result = app.scan_local({"folder":str(self.folder)})
        path = result["tile_url"].format(z=17,x=31698,y=54075)
        with patch.object(ui,"state",app), ThreadingHTTPServer(("127.0.0.1",0),ui.Handler) as http:
            worker = Thread(target=http.serve_forever, daemon=True)
            worker.start()
            try:
                base = "http://127.0.0.1:"+str(http.server_port)
                with urlopen(base+path,timeout=5) as response:
                    self.assertEqual(response.headers.get("Content-Type"),"image/png")
                    self.assertEqual(response.headers.get("Cache-Control"),"no-store")
                    with Image.open(io.BytesIO(response.read())) as png:
                        self.assertEqual(png.size,(256,256))
                for bad in (path.replace("/17/","/20/"),path.replace(app.local_preview["token"],"0"*32)):
                    with self.assertRaises(HTTPError) as err:
                        urlopen(base+bad,timeout=5)
                    self.assertEqual(err.exception.code,404)
            finally:
                http.shutdown()
                worker.join(timeout=5)

    def test_local_preview_state(self):
        from at5_map_builder_ui import AppState
        self.image(undefined=7)
        app=AppState()
        result=app.scan_local({"folder":str(self.folder)})
        self.assertEqual(result["files"],1)
        self.assertTrue(result["url"].startswith("/local-preview/"))
        self.assertNotIn("path",result)
        self.assertNotIn("imagery",result)
        token = app.local_preview["token"]
        self.assertEqual(result["tile_url"],"/local-preview/"+token+"/{z}/{x}/{y}.png")
        # 同じタイルはキャッシュから返し、再読込後の旧トークンは無効。
        body = app.local_preview_tile(token,0,0,0)
        with Image.open(io.BytesIO(body)) as im:
            self.assertEqual(im.size,(256,256))
        from unittest.mock import patch
        with patch.object(app.local_preview["imagery"],"preview_tile",side_effect=AssertionError("cache miss")):
            self.assertEqual(app.local_preview_tile(token,0,0,0),body)
        with self.assertRaises(ValueError):
            app.local_preview_tile(token,19,2**19,0)
        app.scan_local({"folder":str(self.folder)})
        with self.assertRaises(KeyError):
            app.local_preview_tile(token,0,0,0)
        data={"localFolder":str(self.folder), "confirmImageryRights":True}
        self.assertIn("--local-imagery",app.local_args(data,result["initial_bbox"]))
        with self.assertRaises(ValueError):
            app.local_args({**data,"confirmImageryRights":False},result["initial_bbox"])
        with self.assertRaises(ValueError):
            AppState(test_mode=True).scan_local({"folder":str(self.folder)})
