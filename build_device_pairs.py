"""同じラスタから実機比較用AT5を作成し、確認済みの出典だけを出力する。"""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
from unittest.mock import patch

from at5_native import convert as convert_native
from at5_raster import levels_for
from at5_writer import export_at5
from test_provider_regression import fake_open

from build_at5_map import write_source_notice, validate_at5_output
from build_map_raster import generate_images, plan_data
from release_test import cases, dms, manifest, selected_sources, sha, source_for
from seabathy_backend import make_mbtiles, convert, copy_outputs

ROOT = Path(__file__).resolve().parent


ENGINES = ("IMC", "SB", "Native")


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--imc", type=Path)
    p.add_argument("--sb", type=Path)
    p.add_argument("--sources", required=True)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--engines", default=",".join(ENGINES))
    p.add_argument("--coarsest", type=int, default=8192, help="全エンジン共通の比較上限 (m/px)")
    p.add_argument("--synthetic", action="store_true", help="人工画像のみ。実機用ではない")
    p.add_argument("--large-jp", action="store_true", help="標準地図の大きめの比較範囲を追加")
    a = p.parse_args(argv)
    try:
        levels_for(1, a.coarsest)
    except ValueError as exc:
        p.error(str(exc))
    engines = tuple(a.engines.split(","))
    if not engines or set(engines) - set(ENGINES) or len(set(engines)) != len(engines):
        p.error("--engines: IMC,SB,Native の組み合わせを指定")
    if a.synthetic and "IMC" in engines:
        p.error("人工画像の試験はNative/SBのみ。IMCの再取得を避けるため")
    if a.large_jp and "standard" not in a.sources.split(",") and a.sources != "all":
        p.error("--large-jp requires standard in --sources")
    sources = selected_sources("online", a.sources)
    out = a.out.resolve()
    out.mkdir(parents=True, exist_ok=False)
    rows = []
    used_names = {e: set() for e in engines}
    for engine in engines:
        (out / engine).mkdir()
    with tempfile.TemporaryDirectory(prefix="at5-pairs-") as temp:
        matrix = list(cases(sources))
        if a.large_jp:
            matrix.append(("standard-large", {"bbox":[35.285,139.28,35.315,139.33],
                "zoom":17, "lakeContours":False, "at5Prefix":"TestJPLarge17"}))
        for case, preset in matrix:
            source = "standard" if case == "standard-large" else source_for(case)
            raster = Path(temp) / case
            plan = plan_data(preset["bbox"], preset["zoom"], 8, source, preset["lakeContours"])
            s,w,n,e = preset["bbox"]
            row = {"case": case, "preset": preset,
                   "center_dms": f"{dms((s+n)/2, True)} / {dms((w+e)/2, False)}"}
            rows.append(row)
            print(f"=== {case}: {row['center_dms']} ===", flush=True)
            try:
                if plan["tile_count"] > (350 if case == "standard-large" else 150):
                    raise ValueError("Tile budget exceeded")
                if a.synthetic:
                    with patch("map_raster_source.urllib.request.urlopen", side_effect=fake_open), patch("map_raster_source.time.sleep"):
                        generate_images(raster, plan, refresh=True)
                else:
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
            for engine in engines:
                exe = {"SB":a.sb, "IMC":a.imc, "Native":None}[engine]
                started = time.perf_counter()
                dest = out / engine / case
                try:
                    if engine != "Native" and (not exe or not exe.is_file()):
                        raise RuntimeError(f"{engine} executable unavailable")
                    dest.mkdir()
                    name = preset["at5Prefix"]
                    if engine == "Native":
                        stage = raster / "native.at5stage"
                        convert_native(metadata, raster / "imc-input", stage, 1, a.coarsest)
                        export_at5(stage, raster / "native-at5", name)
                        validate_at5_output(raster / "native-at5", raster / "source-metadata.json",
                                            raster / "imc-input", 1, a.coarsest, "native")
                        for f in (raster / "native-at5").glob("*.at5"):
                            shutil.copy2(f, dest)
                    elif engine == "SB":
                        mbtiles = make_mbtiles(raster / "chart.mbtiles", raster / "imc-input", metadata, name)
                        files = convert(exe, mbtiles, raster / "sb-at5", name, preset["zoom"], 1, a.coarsest)
                        validate_at5_output(raster / "sb-at5", raster / "source-metadata.json", raster / "imc-input", 1, a.coarsest, "native")
                        copy_outputs(files, dest, name)
                    else:
                        # 準備済みラスタとキャッシュをそのまま複製する。
                        # IMC経路でPNGを再利用し、処理後も画素ハッシュを照合する。
                        imc_raster = raster.parent / (case + "-imc")
                        shutil.copytree(raster / "imc-input", imc_raster / "imc-input")
                        shutil.copytree(raster / "_tile_cache", imc_raster / "_tile_cache")
                        shutil.copy2(raster / "source-metadata.json", imc_raster)
                        cmd = [sys.executable, str(ROOT / "build_at5_map.py"),
                               "--backend", "imc", "--imc-exe", str(exe), "--output-dir", str(imc_raster),
                               "--copy-to", str(dest), "--at5-prefix", name,
                               "--base-map", source, "--zoom", str(preset["zoom"]),
                               "--bbox", *map(str, preset["bbox"]), "--max-resolution", str(a.coarsest), "--confirm-imagery-rights"]
                        if preset["lakeContours"]:
                            cmd.append("--lake-contours")
                        subprocess.run(cmd, check=True, timeout=240, cwd=ROOT)
                        if manifest(imc_raster, plan) != snapshot:
                            raise ValueError("IMC raster differs from shared input")
                    if engine == "IMC":
                        validation_paths = sorted(imc_raster.glob("imc-output-*-validation.json"))
                        if len(validation_paths) != 1:
                            raise ValueError("Expected one IMC validation report")
                        validation_path = validation_paths[0]
                    else:
                        validation_path = raster / ({"SB":"sb","Native":"native"}[engine] + "-at5-validation.json")
                    validation = json.loads(validation_path.read_text(encoding="utf-8"))
                    if validation.get("status") != "PASS":
                        raise ValueError("Expected a successful validation report")
                    resolution_validation = validation["resolution_validation"]
                    files = sorted(dest.glob("*.at5"))
                    if not files or any(not f.stat().st_size for f in files):
                        raise ValueError("No or empty AT5")
                    # 地図セットを同一フォルダーに集約できることを確認する。
                    names = {f.name.casefold() for f in files}
                    if (len(names) != len(files) or names & used_names[engine]
                            or any(not f.name.startswith(f"{name}_3DTexture_") for f in files)):
                        raise ValueError("AT5 names cannot be combined without collision")
                    write_source_notice(dest, name, {**metadata, "conversion_backend": engine})
                    if a.synthetic:
                        (dest / "SYNTHETIC-NOT-A-MAP.txt").write_text("Synthetic test pixels. Never use for navigation.", encoding="utf-8")
                    row[engine] = {"status": "PASS", "device_compatibility":"NOT_TESTED",
                                   "resolution_validation": resolution_validation, "files": [
                        {"name": f.name, "bytes": f.stat().st_size, "sha256": sha(f.read_bytes())}
                        for f in files]}
                    used_names[engine].update(names)
                except Exception as exc:
                    shutil.rmtree(dest, ignore_errors=True)
                    row[engine] = {"status": "FAIL", "error": str(exc)}
                    print(f"{engine} failed: {exc}", flush=True)
                finally:
                    row[engine]["elapsed_seconds"] = round(time.perf_counter()-started,3)
                    reports = out / engine / "validation"
                    reports.mkdir(exist_ok=True)
                    candidates = (sorted((raster.parent / (case + "-imc")).glob("imc-output-*-validation.json"))
                                  if engine == "IMC" else [raster / ({"SB":"sb","Native":"native"}[engine] + "-at5-validation.json")])
                    for report_path in candidates:
                        if report_path.is_file():
                            shutil.copy2(report_path, reports / (case + ".json"))
            if all(row.get(e, {}).get("status") == "PASS" for e in engines):
                row["common_generated_levels"] = sorted(set.intersection(*[
                    set(row[e]["resolution_validation"]["actual"]) for e in engines]))
    lines = ["# AT5 engine device map comparison", "",
             "SYNTHETIC: NOT REAL MAPS; do not use on waterways." if a.synthetic else "Real map inputs; local device tests only unless redistribution is permitted.",
             "Test only; not navigational charts. Use one engine at a time, on a spare card.",
             "Copy all AT5 files for a selected case to the card root without renaming.",
             "Same map names across engines: do not mix them on one card.",
             f"Shared requested resolution: 1–{a.coarsest} m/px. IMC may omit only the coarsest suffix; no claim for omitted levels.",
             "SeaBathy and Native must produce every requested level. IMC must pass all generated levels starting at 1 m/px.",
             "PASS includes raster validation (coverage and sampled RGB), NOT device rendering or exact pixel equivalence.", "",
             "| Case | Center (DMS) | " + " | ".join(engines) + " | Common generated levels (m/px) |",
             "|---|---|" + "---|"*(len(engines)+1)]
    for r in rows:
        def status(engine):
            v = r.get(engine, {})
            omitted = v.get("resolution_validation", {}).get("omitted_coarse", [])
            note = f"; omitted {', '.join(map(str, omitted))} m/px" if omitted else ""
            return v.get("status", "FAIL") + (f" ({len(v['files'])} AT5{note})" if "files" in v else "")
        common = r.get("common_generated_levels", [])
        common_range = f"{common[0]}–{common[-1]} ({len(common)} levels)" if common else "NOT_ESTABLISHED"
        lines.append(f"| {r['case']} | {r['center_dms']} | " + " | ".join(status(e) for e in engines) + f" | {common_range} |")
    report = "\n".join(lines) + "\n"
    revision = os.getenv("GITHUB_SHA")
    if not revision:
        try:
            revision = subprocess.check_output(["git","rev-parse","HEAD"], cwd=ROOT, text=True, stderr=subprocess.DEVNULL).strip()
        except (OSError, subprocess.CalledProcessError):
            revision = "unknown"
    for engine in engines:
        (out / engine / "REPORT.md").write_text(report, encoding="utf-8")
        (out / engine / "report.json").write_text(json.dumps({"commit": revision, "mode":"synthetic" if a.synthetic else "online",
            "engines":engines, "resolution_range":[1, a.coarsest], "device_compatibility":"NOT_TESTED", "cases": rows}, ensure_ascii=False, indent=2), encoding="utf-8")
    print(report)
    if os.getenv("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as f:
            f.write(report)
    return int(any(r.get(e, {}).get("status") != "PASS" for r in rows for e in engines))


if __name__ == "__main__":
    sys.exit(main())
