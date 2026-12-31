"""Android用のPythonソースとLeafletをステージングする（生成物はGit管理しない）。"""
from pathlib import Path
import shutil
import sys
root = Path(__file__).resolve().parents[2]
target = Path(__file__).parent / "app/src/main/python/at5_bundle"
shutil.rmtree(target,ignore_errors=True)
target.mkdir(parents=True)
(target / "__init__.py").touch()
# 配布対象を限定。テストデータや既存地図をAPKへ含めない。
for p in root.glob("*.py"):
    if not p.name.startswith(("test_", "check_", "benchmark_", "capture_", "diagnose_", "release_test", "build_device_pairs")):
        shutil.copy2(p,target/p.name)
for name in ("VERSION","LICENSE"):
    shutil.copy2(root/name,target/name)
shutil.copytree(root/"map_providers",target/"map_providers",ignore=shutil.ignore_patterns("__pycache__","*.pyc"))
for name in ("android_runtime.py","mobile_bc1.py"):
    shutil.copy2(Path(__file__).with_name(name),target/name)
leaflet = Path(sys.argv[1]).resolve()
shutil.copytree(leaflet,target/"leaflet")
for name in ("leaflet.js","leaflet.css"):
    if not (target/"leaflet"/name).is_file():
        raise SystemExit("Leaflet distribution required: "+name)
