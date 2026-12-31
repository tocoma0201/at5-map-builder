"""Flet Android wheelsの共有ライブラリをAndroidのJNI検索パスに配置する。"""
from pathlib import Path
import hashlib
import shutil
import sqlite3
import subprocess
import tarfile
import urllib.request
import sys
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parent
NATIVE = {
    "flet-libcpp-shared": "27.3.13750724",
    "flet-libgdal": "3.13.3",
    "flet-libproj": "9.9.0",
    "flet-libtiff": "4.7.2",
    "flet-libcurl": "8.23.0",
    "flet-libjpeg": "3.2.1",
    "flet-libpsl": "0.23.3",
}

BUNDLE = ROOT / "app/src/main/python/at5_bundle"
DATA_PACKAGES = (
    ("proj", "proj-9.9.0-h3767062_1.conda",
     "6eb8006173fbcc1548dad7104e2c021175322661d5fd25105763822b7ad99de1"),
    ("gdal", "libgdal-core-3.13.3-h312e237_17.conda",
     "7de06230ece2b5f0bc0b5d1cb56242822489556422660161bb7a7bc31948d1bf"),
)

def stage_data():
    # FletのネイティブwheelはPROJ/GDALのデータを同梱しない。
    # conda-forgeの同バージョンパッケージからCPUに依存しないデータのみを取得。
    import zstandard
    for kind, filename, digest in DATA_PACKAGES:
        url = "https://conda.anaconda.org/conda-forge/linux-64/" + filename
        with tempfile.TemporaryDirectory() as temp:
            package = Path(temp) / filename
            with urllib.request.urlopen(url, timeout=60) as src, package.open("wb") as out:
                shutil.copyfileobj(src, out)
            if hashlib.sha256(package.read_bytes()).hexdigest() != digest:
                raise ValueError("Data package checksum mismatch: "+filename)
            with zipfile.ZipFile(package) as archive:
                for name in archive.namelist():
                    if not name.endswith(".tar.zst"):
                        continue
                    with archive.open(name) as src, zstandard.ZstdDecompressor().stream_reader(src) as stream, tarfile.open(fileobj=stream, mode="r|") as tar:
                        for entry in tar:
                            path = Path(entry.name)
                            if not entry.isfile() or path.is_absolute() or ".." in path.parts:
                                continue
                            if entry.name.startswith("share/"+kind+"/"):
                                dest = BUNDLE / "geo_data" / kind / Path(*path.parts[2:])
                            elif entry.name.startswith("info/licenses/"):
                                dest = BUNDLE / "third_party_geo_licenses" / filename / Path(*path.parts[2:])
                            else:
                                continue
                            dest.parent.mkdir(parents=True, exist_ok=True)
                            with tar.extractfile(entry) as src, dest.open("wb") as out:
                                shutil.copyfileobj(src,out)
    db = BUNDLE / "geo_data/proj/proj.db"
    with sqlite3.connect(db) as con:
        assert con.execute("select value from metadata where key='PROJ.VERSION'").fetchone()[0] == "9.9.0"
    assert (BUNDLE / "geo_data/gdal/LICENSE.TXT").is_file()

def main():
    stage_data()
    target = ROOT / "app/src/main/jniLibs"
    wheels = {**NATIVE, "numpy":"2.4.6", "rasterio":"1.5.2", "GDAL":"3.13.3"}
    for abi, tag in (("arm64-v8a", "arm64_v8a"), ("x86_64", "x86_64")):
        dest = target / abi
        dest.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory() as temp:
            subprocess.run([sys.executable, "-m", "pip", "download",
                            "--index-url", "https://pypi.flet.dev",
                            "--only-binary=:all:", "--no-deps", "--platform",
                            "android_24_"+tag, "--python-version", "3.12",
                            "--dest", temp, *[f"{p}=={v}" for p,v in wheels.items()]], check=True)
            for wheel in sorted(Path(temp).glob("*.whl")):
                with zipfile.ZipFile(wheel) as archive:
                    for entry in archive.namelist():
                        name = entry.rsplit("/",1)[-1]
                        if entry.startswith("opt/lib/") and name.startswith("lib") and name.endswith(".so"):
                            data = archive.read(entry)
                            path = dest / name
                            if path.exists() and path.read_bytes() != data:
                                raise ValueError("Conflicting native library: "+name)
                            path.write_bytes(data)
                            print(abi, wheel.name, entry, flush=True)
                        elif ".dist-info/licenses/" in entry:
                            path = BUNDLE / "third_party_geo_licenses" / abi / entry
                            path.parent.mkdir(parents=True, exist_ok=True)
                            path.write_bytes(archive.read(entry))
        if not (dest / "libc++_shared.so").is_file():
            raise RuntimeError("Missing Android C++ runtime for "+abi)

if __name__ == "__main__":
    main()
