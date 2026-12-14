"""カナダの衛星画像・水深ベクトルタイルのネットワーク不要テスト。"""
import gzip
import io
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from urllib.parse import urlparse, parse_qs
from PIL import Image
from build_map_raster import plan_data
from build_at5_map import write_source_notice
from map_raster_source import fetch_tile, tile_url, world_pixel
from manitoba_contours import render

BBOX = [50.214233, -96.158783, 50.423633, -95.727683]
def vi(n):
    out = bytearray()
    while n >= 128:
        out.append((n & 127) | 128)
        n >>= 7
    return bytes(out) + bytes([n])

def blob(n, data):
    return vi(n*8+2)+vi(len(data))+data

def integer(n, value):
    return vi(n*8)+vi(value)

def sample_vector():
    geom = b"".join(map(vi,[9, 1024, 1024, 10, 6144, 6144]))
    feature = integer(3,2) + blob(4,geom)
    layer = blob(1,b"Contours_Joins")+blob(2,feature)+integer(5,4096)+integer(15,2)
    return blob(3,layer)

class CanadaImageryTests(unittest.TestCase):
    def test_layer_and_plan(self):
        fields = parse_qs(urlparse(tile_url("ca_satellite",14,3800,5500)).query)
        self.assertEqual(fields["LAYERS"],["s2cloudless_3857"])
        p = plan_data(BBOX, 16, 8, "ca_satellite", True)
        self.assertEqual(p["overlay_source"],"manitoba_contours")
        self.assertEqual(plan_data(BBOX,15,8,"cbmt",False)["overlay_source"],None)
        with self.assertRaises(ValueError):
            plan_data([49,-102,55,-90],16,8,"ca_satellite")

    def test_vector_lines_and_empty(self):
        img = render(gzip.compress(sample_vector()))
        self.assertEqual(img.getpixel((128,128)),(205,137,102,255))
        self.assertIsNone(render(b"").getbbox())

    @patch("map_raster_source.time.sleep")
    def test_satellite_native_cache(self,_):
        stream = io.BytesIO()
        Image.new("RGB",(256,256),"green").save(stream,format="PNG")
        with tempfile.TemporaryDirectory() as tmp, patch("map_raster_source.urllib.request.urlopen", side_effect=lambda *a,**kw:io.BytesIO(stream.getvalue())) as request:
            trace={}
            self.assertEqual(fetch_tile(16,15200,22000,Path(tmp),source="ca_satellite",trace=trace).size,(256,256))
            self.assertEqual(trace["effective_zoom"],14)
            fetch_tile(16,15201,22000,Path(tmp),source="ca_satellite")
            self.assertEqual(request.call_count,1)

    @patch("map_raster_source.time.sleep")
    def test_contour_empty_cached(self,_):
        x,y = (int(n//256) for n in world_pixel(-96.51,50.41,16))
        with tempfile.TemporaryDirectory() as tmp, patch("map_raster_source.urllib.request.urlopen",side_effect=lambda *a,**kw:io.BytesIO(b"")) as request:
            for _ in range(2):
                trace={}
                self.assertIsNone(fetch_tile(16,x,y,Path(tmp),source="manitoba_contours",optional=True,trace=trace).getbbox())
                self.assertEqual(trace["kind"],"optional_missing")
            self.assertEqual(request.call_count,1)

    def test_notice(self):
        with tempfile.TemporaryDirectory() as tmp:
            write_source_notice(Path(tmp),"TestCA",plan_data(BBOX,16,8,"ca_satellite",True))
            text = next(Path(tmp).glob("*SOURCE_NOTICES.txt")).read_text(encoding="utf-8")
            self.assertIn("CC BY 4.0",text)
            self.assertIn("OpenMB",text)
            self.assertNotIn("国土地理院 / 湖沼図",text)

if __name__ == "__main__":
    unittest.main()
