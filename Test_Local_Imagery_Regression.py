"""開発者向け航空写真回帰テスト。元画像はアップロードしません。"""
import argparse
import hashlib
import json
import subprocess
import sys
from pathlib import Path

from PIL import Image

BASELINE = "16caeebde8bfda14602b733729f4087c79af8f13"

def digest(path):
    with path.open("rb") as f:
        h = hashlib.sha256()
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
        return h.hexdigest()

def inventory(root):
    return {p.relative_to(root).as_posix(): digest(p)
            for p in sorted(root.rglob("*")) if p.is_file()}

def raster_snapshot(work):
    meta = json.loads((work / "source-metadata.json").read_text(encoding="utf-8"))
    chunks = {}
    for chunk in meta["chunks"]:
        name = chunk["png"]
        path = work / "imc-input" / name
        with Image.open(path) as im:
            pixels = im.convert("RGBA")
            chunks[name] = {"size": list(pixels.size),
                            "pixels": hashlib.sha256(pixels.tobytes()).hexdigest()}
        pgw = path.with_suffix(".pgw")
        chunks[name]["world"] = [float(v) for v in pgw.read_text().split()]
    return {"bbox": meta["requested_bbox"], "zoom": meta["zoom"], "chunks": chunks}

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("phase", choices=["before", "after"])
    p.add_argument("--repo", type=Path, required=True)
    p.add_argument("--imagery", type=Path, required=True)
    p.add_argument("--save", type=Path, required=True)
    p.add_argument("--bbox", nargs=4, type=float, required=True)
    p.add_argument("--zoom", type=int, default=17)
    p.add_argument("--confirm-imagery-rights", action="store_true", required=True)
    a = p.parse_args()
    repo, imagery, save = (x.resolve() for x in (a.repo, a.imagery, a.save))
    if not imagery.is_dir() or not any(p.suffix.lower() in (".tif", ".tiff") for p in imagery.rglob("*")):
        p.error("航空写真フォルダーにTIFFファイルがありません。")
    if save == imagery or imagery in save.parents or save in imagery.parents:
        p.error("航空写真とは別のフォルダーを保存先に指定してください。")
    commit = subprocess.check_output(["git", "-C", str(repo), "rev-parse", "HEAD"], text=True).strip()
    if a.phase == "before" and commit != BASELINE:
        p.error("修正前の基準コミットを指定してください。")
    if subprocess.check_output(["git", "-C", str(repo), "status", "--porcelain", "--untracked-files=no"], text=True).strip():
        p.error("Git管理対象ファイルに未コミットの変更があります。")
    config = {"bbox": a.bbox, "zoom": a.zoom, "inputs": inventory(imagery)}
    if a.phase == "after":
        before = json.loads((save / "before" / "snapshot.json").read_text(encoding="utf-8"))
        if before["config"] != config:
            p.error("入力ファイルまたは設定が基準データと異なります。")
    phase = save / a.phase
    phase.mkdir(parents=True, exist_ok=False)
    result = {"commit": commit, "config": config, "rasters": {}}
    for engine in ("native",):
        work = phase / engine / "work"
        dest = phase / engine / "AT5"
        dest.mkdir(parents=True)
        cmd = [sys.executable, str(repo / "build_at5_map.py"),
               "--local-imagery", str(imagery), "--confirm-imagery-rights",
               "--bbox", *map(str, a.bbox), "--zoom", str(a.zoom),
               "--backend", engine, "--at5-prefix", "RegressionLocal",
               "--output-dir", str(work), "--copy-to", str(dest), "--refresh"]
        (dest.parent / "command.json").write_text(json.dumps(cmd, indent=2), encoding="utf-8")
        with (dest.parent / "build.log").open("w", encoding="utf-8") as log:
            subprocess.run(cmd, cwd=repo, stdout=log, stderr=subprocess.STDOUT, check=True)
        if not any(dest.glob("*.at5")) and not any(dest.glob("*.AT5")):
            raise RuntimeError("AT5ファイルが生成されませんでした：" + engine)
        result["rasters"][engine] = raster_snapshot(work)
    if inventory(imagery) != config["inputs"]:
        raise RuntimeError("テスト中に入力ファイルが変更されました。")
    (phase / "snapshot.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    if a.phase == "after" and before["rasters"] != result["rasters"]:
        raise SystemExit("不合格：中間画像の画素または座標が変化しました。")
    print("生成・比較処理が完了しました。AT5 Map Viewerで表示を確認してください。")
    print("保存先：", phase)

if __name__ == "__main__":
    main()
