"""固定の合成タイルで全提供元のIMC入力・出典を回帰検証する。通信不要。"""
import contextlib
import hashlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from PIL import Image
from build_map_raster import plan_data, generate_images
from build_at5_map import write_source_notice
from test_canada_imagery import sample_vector

CASES = [
    ("standard", [35.14,139.13,35.142,139.132], 16, False),
    ("standard", [35.14,139.13,35.142,139.132], 16, True),
    ("aerial", [35.14,139.13,35.142,139.132], 16, False),
    ("aerial", [35.14,139.13,35.142,139.132], 17, True),
    ("usgs_topo", [24.88,-80.73,24.882,-80.728], 17, False),
    ("usgs_imagery", [24.88,-80.73,24.882,-80.728], 16, False),
    ("cbmt", [50.214,-96.158,50.216,-96.156], 16, False),
    ("cbmt", [50.214,-96.158,50.216,-96.156], 16, True),
    ("ca_satellite", [50.214,-96.158,50.216,-96.156], 17, False),
    ("ca_satellite", [50.214,-96.158,50.216,-96.156], 17, True),
    ("au_topo", [-33.846,151.245,-33.844,151.247], 16, False),
    ("au_topo", [-33.846,151.245,-33.844,151.247], 17, False),
    ("au_satellite", [-33.846,151.245,-33.844,151.247], 16, False),
    ("ar_standard", [-34.606,-58.378,-34.604,-58.376], 17, False),
    ("ar_satellite", [-34.606,-58.378,-34.604,-58.376], 16, False),
    ("uy_standard", [-34.925,-56.19,-34.923,-56.188], 16, False),
    ("uy_imagery", [-34.925,-56.19,-34.923,-56.188], 17, False),
]
FIXTURE = Path(__file__).with_name("test_fixtures") / "provider_baseline.json"

def digest(data):
    return hashlib.sha256(data).hexdigest()

def fake_open(request, **kwargs):
    url = request.full_url
    if url.endswith(".pbf"):
        return io.BytesIO(sample_vector())
    # 位置・タイル・提供元によって異なる画素。補完・合成も検出する。
    seed = hashlib.sha256(url.encode()).digest()
    img = Image.new("RGBA", (256, 256))
    img.putdata([(seed[0], x, y, 160 if "/lake1/" in url else 255)
                 for y in range(256) for x in range(256)])
    stream = io.BytesIO()
    img.save(stream, format="PNG")
    return io.BytesIO(stream.getvalue())

def snapshot(case):
    source, bbox, zoom, overlay = case
    with tempfile.TemporaryDirectory() as tmp, \
         patch("map_raster_source.urllib.request.urlopen", side_effect=fake_open) as requests, \
         patch("map_raster_source.time.sleep"), contextlib.redirect_stdout(io.StringIO()):
        out = Path(tmp)
        plan = plan_data(bbox, zoom, 1, source, overlay)
        plan["build_generated_at_utc"] = "2026-01-01T00:00:00+00:00"
        generate_images(out, plan, refresh=True)
        write_source_notice(out, "Regression", plan)
        files = {}
        for path in sorted((out / "imc-input").iterdir()):
            if path.suffix == ".png":
                with Image.open(path) as image:
                    files[path.name] = [list(image.size), image.mode, digest(image.tobytes())]
            else:
                files[path.name] = digest(path.read_text(encoding="utf-8").encode())
        return {
            "metadata": json.loads((out / "source-metadata.json").read_text(encoding="utf-8")),
            "files": files,
            "notice": digest((out / "Regression_SOURCE_NOTICES.txt").read_text(encoding="utf-8-sig").encode()),
            "urls": [c.args[0].full_url for c in requests.call_args_list],
        }

class ProviderRegressionTests(unittest.TestCase):
    def test_baseline(self):
        expected = json.loads(FIXTURE.read_text(encoding="utf-8"))
        self.assertEqual(len(CASES), len(expected))
        for case, baseline in zip(CASES, expected):
            with self.subTest(source=case[0], zoom=case[2], overlay=case[3]):
                self.assertEqual(snapshot(case), baseline)

if __name__ == "__main__":
    unittest.main()
