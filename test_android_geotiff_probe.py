"""実APK内でFletのAndroid wheelを既存Chaquopyアプリと組み合わせる試験。"""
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
        from at5_bundle.mobile_bc1 import encode_bc1
        from PIL import Image
        fixture = Path(folder) / "geotiff-probe"
        fixture.mkdir(exist_ok=True)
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
        assert len(encode_bc1(img.convert("RGB"))) == 32768
        report.write_text(json.dumps({"ok": True, "numpy":np.__version__, "rasterio":rio.__version__, "gdal":rio.__gdal_version__, "proj":rio.__proj_version__, "center":center, "info":imagery.describe()}))
    except Exception:
        report.write_text(json.dumps({"ok":False,"error":traceback.format_exc()}))
        raise
