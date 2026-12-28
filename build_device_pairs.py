"""同じラスタから実機比較用AT5を作成し、確認済みの出典だけを出力する。"""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

from build_at5_map import write_source_notice, validate_at5_output
from build_map_raster import generate_images, plan_data
from release_test import cases, dms, manifest, selected_sources, sha, source_for
from seabathy_backend import make_mbtiles, convert, copy_outputs

ROOT = Path(__file__).resolve().parent


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--imc", type=Path)
    p.add_argument("--sb", type=Path)
    p.add_argument("--sources", required=True)
    p.add_argument("--out", type=Path, required=True)
    a = p.parse_args()
    sources = selected_sources("online", a.sources)
    out = a.out.resolve()
    out.mkdir(parents=True, exist_ok=False)
    rows = []
    used_names = {"IMC": set(), "SB": set()}
    for engine in ("IMC", "SB"):
        (out / engine).mkdir()
    with tempfile.TemporaryDirectory(prefix="at5-pairs-") as temp:
        for case, preset in cases(sources):
            source = source_for(case)
            raster = Path(temp) / case
            plan = plan_data(preset["bbox"], preset["zoom"], 8, source, preset["lakeContours"])
            s,w,n,e = preset["bbox"]
            row = {"case": case, "preset": preset,
                   "center_dms": f"{dms((s+n)/2, True)} / {dms((w+e)/2, False)}"}
            rows.append(row)
            print(f"=== {case}: {row['center_dms']} ===", flush=True)
            try:
                if plan["tile_count"] > 150:
                    raise ValueError("Tile budget exceeded")
                generate_images(raster, plan, refresh=True)
                metadata = json.loads((raster / "source-metadata.json").read_text(encoding="utf-8"))
                summary = metadata["tile_summary"]
                if not metadata["complete"] or summary["alternate_source"]:
                    raise ValueError("Incomplete or substituted map")
                if preset["lakeContours"] and summary["optional_missing"] == summary["requested"]:
                    raise ValueError("All contour tiles missing")
                snapshot = manifest(raster, plan)
                row.update(chunks=snapshot, tile_summary=summary)
            except Exception as exc:
                row["raster_error"] = str(exc)
                print(f"Raster failed: {exc}", flush=True)
                continue
            for engine, exe in (("SB", a.sb), ("IMC", a.imc)):
                dest = out / engine / case
                try:
                    if not exe or not exe.is_file():
                        raise RuntimeError(f"{engine} executable unavailable")
                    dest.mkdir()
                    name = preset["at5Prefix"]
                    if engine == "SB":
                        mbtiles = make_mbtiles(raster / "chart.mbtiles", raster / "imc-input", metadata, name)
                        files = convert(exe, mbtiles, raster / "sb-at5", name, preset["zoom"])
                        validate_at5_output(raster / "sb-at5", raster / "source-metadata.json", raster / "imc-input", 1, 8192, exe)
                        copy_outputs(files, dest, name)
                    else:
                        # 準備済みラスタとキャッシュをそのまま複製する。
                        # IMC経路でPNGを再利用し、処理後も画素ハッシュを照合する。
                        imc_raster = raster.parent / (case + "-imc")
                        shutil.copytree(raster / "imc-input", imc_raster / "imc-input")
                        shutil.copytree(raster / "_tile_cache", imc_raster / "_tile_cache")
                        shutil.copy2(raster / "source-metadata.json", imc_raster)
                        cmd = [sys.executable, str(ROOT / "build_at5_map.py"),
                               "--imc-exe", str(exe), "--decoder-exe", str(a.sb), "--output-dir", str(imc_raster),
                               "--copy-to", str(dest), "--at5-prefix", name,
                               "--base-map", source, "--zoom", str(preset["zoom"]),
                               "--bbox", *map(str, preset["bbox"]), "--confirm-imagery-rights"]
                        if preset["lakeContours"]:
                            cmd.append("--lake-contours")
                        subprocess.run(cmd, check=True, timeout=240, cwd=ROOT)
                        if manifest(imc_raster, plan) != snapshot:
                            raise ValueError("IMC raster differs from shared input")
                    files = sorted(dest.glob("*.at5"))
                    if not files or any(not f.stat().st_size for f in files):
                        raise ValueError("No or empty AT5")
                    # 地図セットを同一フォルダーに集約できることを確認する。
                    names = {f.name.casefold() for f in files}
                    if (len(names) != len(files) or names & used_names[engine]
                            or any(not f.name.startswith(f"{name}_3DTexture_") for f in files)):
                        raise ValueError("AT5 names cannot be combined without collision")
                    write_source_notice(dest, name, {**metadata, "conversion_backend": engine})
                    row[engine] = {"status": "PASS", "files": [
                        {"name": f.name, "bytes": f.stat().st_size, "sha256": sha(f.read_bytes())}
                        for f in files]}
                    used_names[engine].update(names)
                except Exception as exc:
                    shutil.rmtree(dest, ignore_errors=True)
                    row[engine] = {"status": "FAIL", "error": str(exc)}
                    print(f"{engine} failed: {exc}", flush=True)
                finally:
                    reports = out / engine / "validation"
                    reports.mkdir(exist_ok=True)
                    candidates = [raster / "sb-at5-validation.json"] if engine == "SB" else sorted((raster.parent / (case + "-imc")).glob("imc-output-*-validation.json"))
                    for report_path in candidates:
                        if report_path.is_file():
                            shutil.copy2(report_path, reports / (case + ".json"))
    lines = ["# IMC / SeaBathy device map comparison", "",
             "Test only; not navigational charts. Use one engine at a time, on a spare card.",
             "Copy all AT5 files for a selected case to the card root without renaming.",
             "Same map names for both engines: do not mix them on one card.",
             "PASS includes raster validation (coverage and sampled RGB), NOT device rendering or exact pixel equivalence.", "",
             "| Case | Center (DMS) | IMC | SB |", "|---|---|---|---|"]
    for r in rows:
        def status(engine):
            v = r.get(engine, {})
            return v.get("status", "FAIL") + (f" ({len(v['files'])} AT5)" if "files" in v else "")
        lines.append(f"| {r['case']} | {r['center_dms']} | {status('IMC')} | {status('SB')} |")
    report = "\n".join(lines) + "\n"
    for engine in ("IMC", "SB"):
        (out / engine / "REPORT.md").write_text(report, encoding="utf-8")
        (out / engine / "report.json").write_text(json.dumps({"commit": os.getenv("GITHUB_SHA", "local"),
            "cases": rows}, ensure_ascii=False, indent=2), encoding="utf-8")
    print(report)
    if os.getenv("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as f:
            f.write(report)
    return int(any(r.get(e, {}).get("status") != "PASS" for r in rows for e in ("IMC", "SB")))


if __name__ == "__main__":
    sys.exit(main())
