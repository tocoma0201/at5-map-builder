"""Androidアダプターの実変換、ログ、出典、ZIPとアクセス制限のオフラインテスト。"""
import http.cookiejar
import json
import os
from pathlib import Path
import sys
import tempfile
import time
import unittest
from unittest.mock import patch
import urllib.request
import urllib.error
import zipfile
from PIL import Image, ImageDraw

try:
    import numpy
except ImportError:
    numpy = None

@unittest.skipIf(numpy is None, "Android BC1 requires NumPy")
class AndroidPackageTests(unittest.TestCase):
    def setUp(self):
        sys.path.insert(0,str(Path(__file__).parent/"packaging/android"))
        import android_runtime as rt
        self.rt = rt
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.folder = Path(self.tmp.name)
        from at5_map_builder_ui import AppState
        self.old_state = rt.ui.state
        self.original = rt.at5_native.encode_bc1
        self.saved = (rt.ui.STATE_DIR,rt.ui.STATE_FILE,rt.ui.DEFAULT_COPY_TO)
        self.env = patch.dict(os.environ)
        self.env.start()
        self.addCleanup(self.env.stop)
        self.addCleanup(self.reset)
        self.url = rt.start(self.tmp.name)
        self.state = rt.app

    def reset(self):
        rt=self.rt
        if rt.server:
            rt.server.shutdown();rt.server.server_close()
        rt.server=rt.app=rt.base=None
        rt.at5_native.encode_bc1=self.original
        rt.ui.state=self.old_state
        rt.ui.STATE_DIR,rt.ui.STATE_FILE,rt.ui.DEFAULT_COPY_TO=self.saved

    def test_mobile_bc1_color_and_orientation(self):
        from at5_raster import decode_bc1
        im=Image.new("RGB",(256,256),"red")
        ImageDraw.Draw(im).rectangle((0,128,255,255),fill="blue")
        payload=self.rt.encode_bc1(im)
        self.assertEqual(len(payload),32768)
        decoded=decode_bc1(payload)
        self.assertEqual(decoded.getpixel((100,10)),(255,0,0,255))
        self.assertEqual(decoded.getpixel((100,200)),(0,0,255,255))
        self.assertEqual(decoded.getchannel("A").getextrema(),(255,255))

    def test_http_access_and_real_build(self):
        rt=self.rt
        with self.assertRaises(urllib.error.HTTPError) as cm:
            urllib.request.urlopen(rt.base+"/state")
        self.assertEqual(cm.exception.code,403)
        browser=urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
        page=browser.open(self.url).read().decode()
        self.assertIn("/assets/leaflet.js",page)
        self.assertIn("at5app://export",page)
        self.assertNotIn('<option value="LOCAL">',page)
        self.assertNotIn('<option value="local_imagery">',page)
        def post(path,data):
            request=urllib.request.Request(rt.base+path,json.dumps(data).encode(),{"Content-Type":"application/json","Origin":rt.base})
            return json.loads(browser.open(request).read())
        payload={"bbox":[35.1400,139.1300,35.1410,139.1310],"baseMap":"standard","zoom":17,
                 "copyTo":str(self.state.charts),"at5Prefix":"MobileTest","backend":"native",
                 "viewAt5":True,"language":"en"}
        for change in ({"backend":"imc"},{"backend":"seabathy"},{"baseMap":"local_imagery"},{"copyTo":str(self.folder)}):
            with self.assertRaises(urllib.error.HTTPError):
                post("/build",{**payload,**change})
        import build_map_raster as raster
        generate = raster.generate_images
        def tiles(z,x,y,*a,**kw):
            img=Image.new("RGBA",(256,256),(30,110,180,255))
            ImageDraw.Draw(img).rectangle((30,40,120,140),fill=(60,190,80,255))
            return img
        def generate_fixture(out,plan,**kw):
            return generate(out,plan,tile_loader=tiles,**kw)
        check=post("/chart-conflicts",payload)
        with patch.object(raster,"generate_images",side_effect=generate_fixture), patch("subprocess.Popen",side_effect=AssertionError("Android spawned a process")):
            post("/build",{**payload,"expectedChart":check["signature"]})
            deadline=time.monotonic()+90
            while self.state.running and time.monotonic()<deadline:
                time.sleep(.05)
        self.assertFalse(self.state.running)
        self.assertEqual(self.state.result,"buildDone",self.state.log)
        self.assertIn("Native AT5 conversion completed",self.state.log)
        self.assertEqual(rt.app.chart_names(),["MobileTest"])
        viewer=json.loads(browser.open(rt.base+"/app-viewer").read())["url"]
        self.assertIn("AT5 Map Viewer",browser.open(rt.base+viewer).read().decode())
        self.assertFalse(json.loads(browser.open(rt.base+"/app-viewer").read())["url"])
        files=list(self.state.charts.glob("*.at5"))
        self.assertEqual(len(files),14)
        out=rt.prepare_export("MobileTest")
        with zipfile.ZipFile(out) as z:
            self.assertEqual(len(z.namelist()),15)
            self.assertIn("ShadedRelief/MobileTest_SOURCE_NOTICES.txt",z.namelist())
            self.assertIsNone(z.testzip())
        check=post("/chart-conflicts",payload)
        self.assertTrue(check["files"])
        with self.assertRaises(urllib.error.HTTPError):
            post("/build",payload)
        # 別オリジンからのPOSTを拒否する。
        bad=urllib.request.Request(rt.base+"/state",b"{}",{"Origin":"https://example.org"})
        with self.assertRaises(urllib.error.HTTPError):
            browser.open(bad)
        with self.assertRaises(urllib.error.HTTPError):
            browser.open(rt.base+"/viewer/"+viewer.split("/")[2]+"/../../state")

if __name__=="__main__":
    unittest.main()
