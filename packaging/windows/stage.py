"""Windows用の再配置可能なPythonランタイムとアプリを準備する。"""
from pathlib import Path
import shutil
import subprocess
import sys

if sys.platform != "win32":
    raise SystemExit("Run staging on Windows with official CPython 3.12 x64")
root = Path(__file__).resolve().parents[2]
stage = Path(__file__).parent / "stage"
shutil.rmtree(stage, ignore_errors=True)
runtime = stage / "python"
app = stage / "app"
app.mkdir(parents=True)
source = Path(sys.base_prefix)
# 公式Pythonの通常インストールを使用（embeddable版ではTcl/Tkがない）。
for name in ("DLLs", "Lib", "tcl"):
    shutil.copytree(source/name, runtime/name, ignore=shutil.ignore_patterns(
        "site-packages", "__pycache__", "test", "tests", "idlelib", "*.pyc"))
for f in source.iterdir():
    if f.is_file() and (f.suffix.lower() in (".dll",".exe") or f.name.upper().startswith(("LICENSE","NEWS"))):
        shutil.copy2(f,runtime/f.name)
site = runtime / "Lib/site-packages"
site.mkdir()
subprocess.run([sys.executable,"-m","pip","install","--only-binary=:all:","--target",str(site),
                "-r",str(root/"requirements.txt"),"-r",str(root/"requirements-local-imagery.txt"),
                "Pillow==12.1.1"],check=True)
for f in root.glob("*.py"):
    if not f.name.startswith(("test_","benchmark_","capture_","check_","diagnose_","release_test","build_device_pairs")):
        shutil.copy2(f,app/f.name)
for f in root.glob("*.md"):
    shutil.copy2(f,app/f.name)
for name in ("VERSION","LICENSE","at5-app-icon.ico"):
    shutil.copy2(root/name,app/name)
shutil.copytree(root/"map_providers", app/"map_providers",ignore=shutil.ignore_patterns("__pycache__","*.pyc"))
shutil.copy2(Path(__file__).with_name("Launch_AT5.bat"),stage/"Launch_AT5.bat")
# 別パスから動かして、PCに入っているPythonやpipの設定へ依存していないことを確認。
relocated = stage.parent / "runtime check"
shutil.rmtree(relocated,ignore_errors=True)
shutil.copytree(stage,relocated)
try:
    subprocess.run([str(relocated/"python/python.exe"),"-I","-c",
        "import PIL, rasterio, tkinter, zipfile64, io; from PIL import Image; "
        "b=io.BytesIO(); Image.new('RGB',(256,256)).save(b,format='DDS',pixel_format='DXT1'); "
        "assert b.getvalue()[84:88]==b'DXT1'; assert rasterio.crs.CRS.from_epsg(26915); "
        "print('Portable Python, GeoTIFF, DDS and Tk OK')"],check=True)
    subprocess.run([str(relocated/"python/python.exe"),"-E","-s","-c",
        "import at5_map_builder_ui as ui; assert 'AT5' in ui.render_html()"],
        cwd=relocated/"app",check=True)
finally:
    shutil.rmtree(relocated,ignore_errors=True)
