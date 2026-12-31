"""Flet Android wheelsの共有ライブラリをAndroidのJNI検索パスに配置する。"""
from pathlib import Path
import subprocess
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

def main():
    target = ROOT / "app/src/main/jniLibs"
    for abi, tag in (("arm64-v8a", "arm64_v8a"), ("x86_64", "x86_64")):
        dest = target / abi
        dest.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory() as temp:
            subprocess.run([sys.executable, "-m", "pip", "download",
                            "--index-url", "https://pypi.flet.dev",
                            "--only-binary=:all:", "--no-deps", "--platform",
                            "android_24_"+tag, "--python-version", "3.12",
                            "--dest", temp, *[f"{p}=={v}" for p,v in NATIVE.items()]], check=True)
            for wheel in sorted(Path(temp).glob("*.whl")):
                with zipfile.ZipFile(wheel) as archive:
                    for entry in archive.namelist():
                        name = entry.rsplit("/",1)[-1]
                        if name.startswith("lib") and name.endswith(".so"):
                            data = archive.read(entry)
                            path = dest / name
                            if path.exists() and path.read_bytes() != data:
                                raise ValueError("Conflicting native library: "+name)
                            path.write_bytes(data)
                            print(abi, wheel.name, entry, flush=True)
                        elif name == "proj.db" or "license" in entry.lower():
                            print("data/notice:", entry, flush=True)
        if not (dest / "libc++_shared.so").is_file():
            raise RuntimeError("Missing Android C++ runtime for "+abi)

if __name__ == "__main__":
    main()
