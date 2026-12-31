"""実APK内でGeoTIFFの再投影・プレビュー・AT5生成・Viewer・ZIPを検証する。"""
from pathlib import Path
import json
import traceback

def run(folder):
    report = Path(folder) / "geotiff-probe.json"
    try:
        import numpy as np
        import rasterio as rio
        from rasterio.transform import from_origin
        from local_imagery import Imagery
        from at5_bundle import android_runtime as rt
        import http.cookiejar
        import urllib.request
        import time
        import zipfile
        assert rt.app.geo_enabled, rt.app.geo_error
        fixture = Path(rt.begin_imagery_import())
        path = fixture / "utm.tif"
        with rio.open(path, "w", driver="GTiff", width=256, height=256, count=3,
                      crs="EPSG:26915", transform=from_origin(508000, 3315000, 2, 2),
                      dtype="uint8", compress="lzw") as ds:
            rgb = np.empty((3,256,256), dtype=np.uint8)
            rgb[0], rgb[1], rgb[2] = 120, 180, 60
            ds.write(rgb)
        imagery = Imagery(fixture)
        img = imagery.render(imagery.bounds, (256,256))
        center = img.getpixel((128,128))
        assert center == (120,180,60,255), center
        assert len(rt.encode_bc1(img.convert("RGB"))) == 32768
        assert rt.finish_imagery_import() == str(fixture)
        browser = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
        html = browser.open(rt.base+"/start?key="+rt.token,timeout=20).read().decode()
        assert '<option value="LOCAL">' in html
        def post(endpoint,data):
            req=urllib.request.Request(rt.base+endpoint,json.dumps(data).encode(),{"Content-Type":"application/json","Origin":rt.base})
            return json.loads(browser.open(req,timeout=30).read())
        info=post("/local-imagery-preview",{"folder":str(fixture)})
        assert info["crs"]==["EPSG:26915"]
        assert browser.open(rt.base+info["url"],timeout=20).read(8)==b"\x89PNG\r\n\x1a\n"
        from map_raster_source import world_pixel
        s,w,n,e=info["initial_bbox"]
        x,y=world_pixel((w+e)/2,(s+n)/2,17)
        tile=info["tile_url"].format(z=17,x=int(x//256),y=int(y//256))
        assert browser.open(rt.base+tile,timeout=20).read(8)==b"\x89PNG\r\n\x1a\n"
        payload={"bbox":info["initial_bbox"],"baseMap":"local_imagery","localFolder":str(fixture),
                 "localCredit":"Android GeoTIFF probe","zoom":17,"copyTo":str(rt.app.charts),
                 "at5Prefix":"MobileProbe","backend":"native","viewAt5":True,"language":"en",
                 "confirmImageryRights":True}
        check=post("/chart-conflicts",payload)
        post("/build",{**payload,"expectedChart":check["signature"]})
        until=time.monotonic()+100
        while rt.app.running and time.monotonic()<until:
            time.sleep(.25)
        assert not rt.app.running, "Timed out"
        assert rt.app.result=="buildDone",rt.app.log[-5000:]
        count=len(list(rt.app.charts.glob("MobileProbe*.at5")))
        assert count==14,count
        viewer=json.loads(browser.open(rt.base+"/app-viewer",timeout=20).read())["url"]
        assert "AT5 Map Viewer" in browser.open(rt.base+viewer,timeout=20).read().decode()
        archive=rt.prepare_export("MobileProbe")
        with zipfile.ZipFile(archive) as z:
            assert len(z.namelist())==15
            assert z.testzip() is None
        rt.clear_imagery()
        assert not fixture.exists()
        report.write_text(json.dumps({"ok":True,"numpy":np.__version__,"rasterio":rio.__version__,
                                       "gdal":rio.__gdal_version__,"proj":rio.__proj_version__,
                                       "center":center,"info":info,"at5_files":count,"viewer":True,"zip":True}))
    except Exception:
        report.write_text(json.dumps({"ok":False,"error":traceback.format_exc()}))
        raise
