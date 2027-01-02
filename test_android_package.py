"""Androidアダプターの実変換、ログ、出典、ZIPとアクセス制限のオフラインテスト。"""
import http.cookiejar
import json
import os
import re
import shutil
import subprocess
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
        self.original_publish = rt.at5_native.publish_stage
        self.saved = (rt.ui.STATE_DIR,rt.ui.STATE_FILE,rt.ui.DEFAULT_COPY_TO,rt.ui.DEFAULT_LANGUAGE)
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
        rt.at5_native.publish_stage=self.original_publish
        rt.ui.state=self.old_state
        rt.ui.STATE_DIR,rt.ui.STATE_FILE,rt.ui.DEFAULT_COPY_TO,rt.ui.DEFAULT_LANGUAGE=self.saved

    def test_android_language_initial_and_explicit_choice(self):
        rt=self.rt
        # 実機のAndroid設定が日本語・日本なら、Pythonのlocaleとは無関係に日本語で開始。
        self.state.set_device_locale("ja","JP")
        initial=self.state.read_saved()
        self.assertEqual(initial["language"],"ja")
        self.assertEqual(initial["baseMap"],rt.ui.REGIONS["JP"]["default_source"])
        self.assertEqual(initial["bbox"],rt.ui.REGIONS["JP"]["default_bbox"])
        self.assertIn('let language="ja";',rt.render_mobile())
        # 旧APKで自動保存された言語は更新時に端末設定へ戻すが、地図や範囲は変えない。
        old={"language":"en","baseMap":"standard","bbox":[35.14,139.13,35.33,139.59]}
        rt.ui.STATE_DIR.mkdir(exist_ok=True)
        rt.ui.STATE_FILE.write_text(json.dumps(old),encoding="utf-8")
        restored=self.state.read_saved()
        self.assertEqual(restored["language"],"ja")
        self.assertEqual(restored["bbox"],old["bbox"])
        self.assertFalse(restored["languageExplicit"])
        # メニューで英語を明示的に選んだ後は、通常の設定保存でも失われない。
        self.state.save({**restored,"language":"en","languageExplicit":True})
        self.assertEqual(self.state.read_saved()["language"],"en")
        self.state.save({"bbox":old["bbox"],"baseMap":"standard"})
        self.assertTrue(self.state.read_saved()["languageExplicit"])
        self.assertEqual(self.state.read_saved()["language"],"en")
        rt.ui.STATE_FILE.unlink()
        self.state.set_device_locale("en","CA")
        self.assertEqual(self.state.read_saved()["language"],"en")
        self.assertEqual(self.state.read_saved()["baseMap"],rt.ui.REGIONS["CA"]["default_source"])

    def test_android_locale_diagnostic_only_when_requested(self):
        rt = self.rt
        self.state.set_device_locale("ja", "JP")
        rt.set_locale_diagnostic(self.state, "Locale diagnostic D1 <test>")
        report = self.state.locale_diagnostic
        self.assertIn("Python device: ja-JP", report)
        self.assertIn("Settings file: False", report)
        self.assertIn("Initial state: ja / standard (explicit=False)", report)
        html = rt.render_mobile(True, report)
        self.assertIn("Locale diagnostic D1 &lt;test&gt;", html)
        self.assertIn('id="androidLocaleLive"', html)
        self.assertNotIn('id="androidLocaleDiagnostic"', rt.render_mobile(True))
        self.assertNotIn('id="androidLocaleDiagnostic"', rt.ui.render_html())
        rt.set_locale_diagnostic(self.state, "")
        self.assertEqual(self.state.locale_diagnostic, "")

    def test_android_output_notice_visible_and_localized(self):
        for geo_enabled in (False, True):
            html = self.rt.render_mobile(geo_enabled)
            # 出力先欄の直下に、ツールチップやタップを必要としない説明を置く。
            self.assertEqual(html.count('id="androidOutputNotice"'), 1)
            field = html.index('id="copyTo"')
            notice = html.index('id="androidOutputNotice"')
            backend = html.index('<label for="backend"')
            self.assertLess(field, notice)
            self.assertLess(notice, backend)
            self.assertIn('aria-describedby="androidOutputNotice"', html)
            self.assertNotIn('data-phone-help="copyTo"', html)
            visible = re.search(r'<p id="androidOutputNotice" class="note warning" data-i18n="outputTip">(.*?)</p>', html)
            self.assertIsNotNone(visible)
            self.assertIn("SDカード直下の ShadedRelief", visible.group(1))
            for language, fragment in (("ja", "SDカード直下の ShadedRelief"), ("en", "ShadedRelief folder at the root of its SD card")):
                translation = re.search(r"Object.assign\(messages\."+language+r",\{phoneBuildNote:.*?outputTip:'([^']+)'",html)
                self.assertIsNotNone(translation)
                self.assertIn(fragment, translation.group(1))
                if language == "ja":
                    self.assertEqual(visible.group(1), translation.group(1))
        windows = self.rt.ui.render_html()
        self.assertNotIn('androidOutputNotice', windows)
        self.assertIn('data-phone-help="copyTo"', windows)

    @unittest.skipUnless(shutil.which("node"), "Node.js is required for update UI tests")
    def test_android_update_notice_separate_from_language(self):
        # 実際の共有HTML・Android HTMLから通知関数とクリック処理を抜き出して確認。
        for mobile in (False, True):
            html=self.rt.render_mobile(True) if mobile else self.rt.ui.render_html()
            header,rest=html.split("</header>",1)
            self.assertEqual(html.count('id="versionUpdate"'),1)
            self.assertEqual(html.count('id="versionNotice"'),1)
            self.assertIn('id="language"',header)
            if mobile:
                self.assertNotIn('id="versionUpdate"',header)
                self.assertTrue(rest.startswith('<button type="button" id="versionUpdate"'))
                self.assertIn("android-update-row",html)
            else:
                self.assertIn('id="versionUpdate"',header)
            scripts=re.search(r"function renderVersionNotice\(\)\{.*?\n\}",html,re.S).group(0)
            handler=re.search(r"document.getElementById\('versionUpdate'\).onclick=.*?;\n",html).group(0)
            request=re.search(r"async function requestPackageUpdate\(\)\{.*?\n\}",html,re.S).group(0)
            open_dialog=re.search(r"function openPackageUpdate\(\)\{.*?\n\}",html,re.S).group(0)
            cancel_ok=re.search(r"document.getElementById\('updateConfirmCancel'\).onclick=.*?;\n.*?;\n",html).group(0)
            code=r"""
const assert=require('node:assert/strict');
let language='ja',newerVersion=null,updateInProgress=false,running=false,buildSubmitting=false,phoneLogData={running:false};
let confirmResult=false,requests=[],confirms=0;
let location={href:''},map={invalidateSize(){}};
const requestAnimationFrame=f=>f();
const elements={versionUpdate:{hidden:true,disabled:true},versionNotice:{},updateConfirmDialog:{open:false,showModal(){this.open=true;},close(){this.open=false;}}};
const document={getElementById:id=>elements[id]||=( {})};
const confirm=()=>{confirms++;return confirmResult;};
const alert=()=>{};
const fetch=async(...a)=>{requests.push(a);return {ok:true,json:async()=>({started:true})};};
"""
            code+=scripts+"\n"+open_dialog+"\n"+request+"\n"+handler+"\n"+cancel_ok
            code+=r"""
(async()=>{
 renderVersionNotice();assert.equal(elements.versionUpdate.disabled,true);
 newerVersion='0.7.1';renderVersionNotice();
 assert.equal(elements.versionUpdate.disabled,false);
 assert.match(elements.versionNotice.textContent,/新版 v0\.7\.1/);
 language='en';renderVersionNotice();assert.match(elements.versionNotice.textContent,/New version v0\.7\.1/);
"""
            if mobile:
                code+=r"""
 assert.equal(elements.versionUpdate.hidden,false);
 elements.versionUpdate.onclick();
 assert.equal(location.href,'at5app://update?version=0.7.1&lang=en');
 running=true;location.href='';elements.versionUpdate.onclick();assert.equal(location.href,'');
 newerVersion=null;renderVersionNotice();assert.equal(elements.versionUpdate.hidden,true);
"""
            else:
                code+=r"""
 elements.versionUpdate.onclick();assert.equal(elements.updateConfirmDialog.open,true);
 elements.updateConfirmCancel.onclick();assert.equal(elements.updateConfirmDialog.open,false);assert.equal(requests.length,0);
 running=true;elements.versionUpdate.onclick();assert.equal(elements.updateConfirmDialog.open,false);
 running=false;elements.versionUpdate.onclick();await elements.updateConfirmOK.onclick();assert.equal(requests[0][0],'/package-update');
 assert.deepEqual(JSON.parse(requests[0][1].body),{version:'0.7.1'});
"""
            code+="})().catch(e=>{console.error(e);process.exit(1)});"
            subprocess.run(["node","-"],input=code,text=True,check=True)

    @unittest.skipUnless(shutil.which("node"), "Node.js is required for the GPS UI test")
    def test_gps_area_and_ui(self):
        # AndroidにだけGPS UIを追加し、共有のPC用HTMLには影響させない。
        for enabled in (False, True):
            html = self.rt.render_mobile(enabled)
            self.assertIn('id="androidGpsOpen" type="button" data-i18n="gpsTitle" hidden', html)
            self.assertIn('id="androidGpsWidth"', html)
            self.assertIn('id="androidGpsHeight"', html)
            for axis in ("Width", "Height"):
                options = re.search(rf'<select id="androidGps{axis}Preset">(.*?)</select>', html, re.S).group(1)
                self.assertIn('<option value="2000" selected>2 km</option>', options)
                self.assertIn('<option value="500">500 m</option>', options)
                self.assertIn('<option value="custom"', options)
            script = re.search(r"<script>(.*?)</script>", html, re.S).group(1)
            subprocess.run(["node", "--check"], input=script, text=True, check=True)
        self.assertNotIn("androidGpsOpen", self.rt.ui.render_html())
        # 実際のGPS画面スクリプトを実行。ネイティブ測位と地図だけを代替する。
        checks = r"""
const assert=require('node:assert/strict'),vm=require('node:vm'),fs=require('node:fs');
const elements={};
const el=id=>elements[id]||=( {
 value:'',hidden:true,disabled:false,textContent:'',open:false,
 addEventListener(name,fn){this[name+'Handler']=fn;},
 showModal(){this.open=true;},
 close(){this.open=false;this.closeHandler();}
});
const messages={ja:{},en:{}};
const calls=[];
let running=false,local=false,intersects=true,region=true,restricted=false;
const location={href:''};
let timerSeq=0;
const timers=new Map();
const ctx=vm.createContext({
 document:{getElementById:el},location,messages,
 setTimeout:(fn,ms)=>{assert.equal(ms,50000);timers.set(++timerSeq,fn);return timerSeq;},
 clearTimeout:id=>timers.delete(id),
 t:(k,...args)=>typeof messages.ja[k]==='function'?messages.ja[k](...args):messages.ja[k],
 running:false,buildSubmitting:false,phoneLogData:{running:false},
 valid:a=>a[0]<a[2]&&a[1]<a[3],selectedSource:()=>restricted?{restricted_bounds:[0,0,1,1]}:{},
 plausibleArea:()=>region,withinBounds:()=>false,baseMapBox:{value:'standard'},
 localSelected:()=>local,localPreview:{bounds:[0,0,1,1]},localIntersects:()=>intersects,
 selectMode:false,toggleSelection(){},showPhoneView:v=>calls.push(['view',v]),
 setBox:(a,save,fit)=>calls.push(['area',Array.from(a),save,fit])
});
vm.runInContext(fs.readFileSync(0,'utf8'),ctx);
const run=s=>vm.runInContext(s,ctx);
const request=()=>Number(location.href.match(/id=(\d+)$/)[1]);
const open=()=>el('androidGpsOpen').onclick();
const apply=()=>el('androidGpsApply').onclick();
const reply=(id,error,fix)=>ctx.androidGpsResult(id,error,fix);
ctx.androidGpsAvailable(false);assert.equal(el('androidGpsOpen').hidden,true);
ctx.androidGpsAvailable(true);assert.equal(el('androidGpsOpen').hidden,false);
// WGS84赤道付近の経度・緯度1度の距離で独立に比較し、縦横を取り違えていないことを確認。
let a=run('gpsArea(0, 0, 5000, 2000)');
assert.ok(Math.abs((a[3]-a[1])*111319.49-5000)<0.2);
assert.ok(Math.abs((a[2]-a[0])*110574.28-2000)<0.2);
const b=run('gpsArea(60, -92, 5000, 2000)');
assert.ok(Math.abs((b[3]-b[1])*55800-5000)<2);
assert.ok(Math.abs((b[2]-b[0])*111412-2000)<0.3);
assert.ok(Math.abs((b[0]+b[2])/2-60)<1e-6);
assert.ok(Math.abs((b[1]+b[3])/2+92)<1e-6);
for(const exp of ['gpsArea(0,179.999,5000,2000)','gpsArea(84.999,0,2000,5000)','gpsArea(0,0,0,1000)','gpsArea(0,0,10,50001)'])
 assert.equal(run(exp),null);
const widthPreset=el('androidGpsWidthPreset'),heightPreset=el('androidGpsHeightPreset');
widthPreset.value='5000';widthPreset.onchange();
heightPreset.value='2000';heightPreset.onchange();
assert.equal(el('androidGpsWidth').hidden,true);assert.equal(el('androidGpsHeight').hidden,true);
assert.equal(run("gpsDimension('Width')"),5000);assert.equal(run("gpsDimension('Height')"),2000);
open();apply();
let id=request();assert.match(location.href,/^at5app:\/\/gps/);
assert.equal(el('androidGpsApply').disabled,true);assert.equal(widthPreset.disabled,true);assert.equal(heightPreset.disabled,true);
reply(id+1,'',[35,139,5]);assert.equal(calls.length,0);
reply(id,'gpsPermission',null);assert.equal(el('androidGpsApply').disabled,false);
assert.match(el('androidGpsStatus').textContent,/許可/);assert.equal(calls.length,0);
assert.equal(timers.size,0);
// ネイティブの応答が消失した場合も、入力を復帰し遅れて届いた測位結果を無視する。
apply();id=request();assert.equal(timers.size,1);
timers.values().next().value();
assert.equal(el('androidGpsApply').disabled,false);
assert.equal(widthPreset.disabled,false);assert.equal(timers.size,0);
assert.match(el('androidGpsStatus').textContent,/取得できません/);
assert.match(location.href,/^at5app:\/\/cancel-gps/);
reply(id,'',[35,139,5]);assert.equal(calls.length,0);
apply();id=request();el('androidGpsCancel').onclick();
assert.match(location.href,/^at5app:\/\/cancel-gps/);
reply(id,'',[35,139,5]);assert.equal(calls.length,0);
open();heightPreset.value='custom';heightPreset.onchange();
assert.equal(el('androidGpsHeight').hidden,false);
el('androidGpsHeight').value='';apply();
assert.match(el('androidGpsStatus').textContent,/整数/);
el('androidGpsHeight').value='2000';apply();id=request();region=false;
reply(id,'',[35,139,5]);assert.match(el('androidGpsStatus').textContent,/対象外/);
region=true;restricted=true;apply();reply(request(),'',[35,139,5]);
assert.match(el('androidGpsStatus').textContent,/対象外/);
restricted=false;local=true;intersects=false;apply();reply(request(),'',[35,139,5]);
assert.match(el('androidGpsStatus').textContent,/航空写真/);
assert.equal(calls.length,0);
local=false;el('androidGpsHeight').value='2300';apply();reply(request(),'',[35,139,7.5]);
assert.equal(el('androidGpsDialog').open,false);assert.equal(calls[0][0],'view');
assert.equal(calls[1][0],'area');assert.deepEqual(calls[1][1],Array.from(run('gpsArea(35,139,5000,2300)')));
assert.deepEqual(calls[1].slice(2),[true,true]);
assert.match(el('androidGpsNotice').textContent,/横5000m × 縦2300m.*8m/);
console.log('GPS dimensions and UI behavior OK');
"""
        subprocess.run(["node", "-e", checks], input=self.rt.ANDROID_GPS_SCRIPT, text=True, check=True)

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

    def test_android_stage_publication(self):
        work = self.folder / "stage.db"
        destination = self.folder / "output.at5stage"
        work.write_bytes(b"verified")
        destination.write_bytes(b"existing")
        with self.assertRaises(FileExistsError):
            self.rt.publish_android_stage(work, destination)
        self.assertEqual(destination.read_bytes(), b"existing")
        self.assertEqual(work.read_bytes(), b"verified")
        destination.unlink()
        with patch("os.replace", side_effect=PermissionError("rename failed")):
            with self.assertRaises(PermissionError):
                self.rt.publish_android_stage(work, destination)
        self.assertFalse(destination.exists())
        self.assertEqual(work.read_bytes(), b"verified")
        with patch("os.link", side_effect=PermissionError("Android hardlinks forbidden")):
            self.rt.publish_android_stage(work, destination)
        self.assertEqual(destination.read_bytes(), b"verified")
        self.assertFalse(work.exists())

    def test_http_access_and_real_build(self):
        rt=self.rt
        with self.assertRaises(urllib.error.HTTPError) as cm:
            urllib.request.urlopen(rt.base+"/state")
        self.assertEqual(cm.exception.code,403)
        browser=urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
        page=browser.open(self.url).read().decode()
        self.assertIn("/assets/leaflet.js",page)
        self.assertIn("at5app://export",page)
        if self.state.geo_enabled:
            self.assertIn('<option value="LOCAL">',page)
            self.assertIn('<option value="local_imagery">',page)
        else:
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
        with patch.object(raster,"generate_images",side_effect=generate_fixture), patch("subprocess.Popen",side_effect=AssertionError("Android spawned a process")), patch("os.link",side_effect=PermissionError("Android hardlinks forbidden")):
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

    def test_local_geotiff_import_and_build(self):
        if not self.state.geo_enabled:
            self.skipTest("Rasterio / GDAL not available")
        rt=self.rt
        import rasterio as rio
        from rasterio.transform import from_origin
        browser=urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
        browser.open(self.url).close()
        def post(path,data):
            request=urllib.request.Request(rt.base+path,json.dumps(data).encode(),{"Content-Type":"application/json","Origin":rt.base})
            return json.loads(browser.open(request).read())
        with self.assertRaises(urllib.error.HTTPError):
            post("/local-imagery-preview",{"folder":str(self.folder)})
        folder=Path(rt.begin_imagery_import())
        with rio.open(folder/"utm.tif","w",driver="GTiff",width=256,height=256,count=3,
                      crs="EPSG:26915",transform=from_origin(508000,3315000,2,2),
                      dtype="uint8",compress="lzw") as ds:
            color=numpy.empty((3,256,256),dtype=numpy.uint8)
            color[0],color[1],color[2]=120,180,60
            ds.write(color)
        self.assertEqual(rt.finish_imagery_import(),str(folder))
        info=post("/local-imagery-preview",{"folder":str(folder)})
        self.assertEqual(info["crs"],["EPSG:26915"])
        self.assertEqual(info["files"],1)
        self.assertEqual(browser.open(rt.base+info["url"]).headers["Content-Type"],"image/png")
        from map_raster_source import world_pixel
        s,w,n,e=info["initial_bbox"]
        x,y=world_pixel((w+e)/2,(s+n)/2,17)
        tile_url=info["tile_url"].format(z=17,x=int(x//256),y=int(y//256))
        self.assertEqual(browser.open(rt.base+tile_url).headers["Content-Type"],"image/png")
        # 新規取り込みの失敗・キャンセルでは現在の写真を保持する。
        broken=Path(rt.begin_imagery_import())
        with self.assertRaises(ValueError):
            rt.finish_imagery_import()
        rt.cancel_imagery_import()
        self.assertFalse(broken.exists())
        self.assertTrue(folder.exists())
        self.assertEqual(self.state.local_preview["signature"],info["signature"])
        payload={"bbox":info["initial_bbox"],"baseMap":"local_imagery","localFolder":str(folder),
                 "localCredit":"GeoTIFF fixture", "zoom":17,"copyTo":str(self.state.charts),
                 "at5Prefix":"MobileLocal","backend":"native","viewAt5":True,"language":"en"}
        with self.assertRaises(urllib.error.HTTPError):
            post("/build",payload)
        payload["confirmImageryRights"]=True
        check=post("/chart-conflicts",payload)
        with patch("subprocess.Popen",side_effect=AssertionError("Android spawned a process")), patch("os.link",side_effect=PermissionError("Android hardlinks forbidden")):
            post("/build",{**payload,"expectedChart":check["signature"]})
            deadline=time.monotonic()+90
            while self.state.running and time.monotonic()<deadline:
                time.sleep(.05)
        self.assertFalse(self.state.running)
        self.assertEqual(self.state.result,"buildDone",self.state.log)
        self.assertEqual(len(list(self.state.charts.glob("*.at5"))),14)
        self.assertIn("GeoTIFF fixture",(self.state.charts/"MobileLocal_SOURCE_NOTICES.txt").read_text())
        viewer=json.loads(browser.open(rt.base+"/app-viewer").read())["url"]
        self.assertIn("AT5 Map Viewer",browser.open(rt.base+viewer).read().decode())
        rt.clear_imagery()
        self.assertFalse(folder.exists())
        self.assertFalse(self.state.read_saved()["localFolder"])
        self.assertEqual(len(list(self.state.charts.glob("*.at5"))),14)

if __name__=="__main__":
    unittest.main()
