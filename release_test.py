"""Manual release checks. Synthetic data by default; never publish real tiles by default."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile
from unittest.mock import patch
from PIL import Image
from build_map_raster import plan_data, generate_images
from build_at5_map import write_source_notice, validate_at5_output
from map_providers import BASE_MAPS, TILE_SOURCES, test_preset
from seabathy_backend import make_mbtiles, convert, copy_outputs
from test_provider_regression import fake_open

ROOT = Path(__file__).resolve().parent


def cases(sources):
    for source in sources:
        preset = test_preset(source)
        yield source, preset
        if TILE_SOURCES[source].get("overlay"):
            yield source + "-other-overlay", {**preset,
                **({"bbox": test_preset("standard")["bbox"]} if source == "aerial" else {}),
                "lakeContours": not preset["lakeContours"],
                "at5Prefix": preset["at5Prefix"] + ("NoLake" if preset["lakeContours"] else "Lake")}


def source_for(case):
    return case.removesuffix("-other-overlay")


def dms(value, lat):
    direction = ("S" if value < 0 else "N") if lat else ("W" if value < 0 else "E")
    total = round(abs(value) * 36000)
    degree, rem = divmod(total, 36000)
    minute, second = divmod(rem, 600)
    return f'{direction} {degree:02d}°{minute:02d}\'{second/10:04.1f}"'


def sha(data):
    return hashlib.sha256(data).hexdigest()


def manifest(out, plan):
    result = {}
    for chunk in plan["chunks"]:
        with Image.open(out / "imc-input" / chunk["png"]) as img:
            img.load()
            if list(img.size) != chunk["pixels"]:
                raise ValueError("Incorrect chunk dimensions")
            if img.convert("RGB").getextrema() == ((0, 0), (0, 0), (0, 0)):
                raise ValueError("Black/empty chunk")
            result[chunk["png"]] = {"size": list(img.size), "mode": img.mode,
                                    "pixels_sha256": sha(img.tobytes()), "bounds": {k: round(v, 12) for k, v in chunk["bounds"].items()}}
    return result


def selected_sources(mode, approved):
    if mode == "synthetic":
        if approved:
            raise ValueError("Approved sources applies to online/cache mode only")
        return list(BASE_MAPS)
    names = BASE_MAPS if approved == "all" else tuple(x.strip() for x in approved.split(",") if x.strip())
    if not names or set(names) - set(BASE_MAPS) or len(set(names)) != len(names):
        raise ValueError("Explicit approved map source list required (or all)")
    return list(names)


def run_case(case, preset, args, work, artifact):
    source = source_for(case)
    raster = work / case
    plan = plan_data(preset["bbox"], preset["zoom"], 8, source, preset["lakeContours"])
    if plan["tile_count"] > 150:
        raise ValueError("Release test tile budget exceeded")
    chart_name = preset["at5Prefix"]
    if args.mode == "synthetic":
        with patch("map_raster_source.urllib.request.urlopen", side_effect=fake_open), patch("map_raster_source.time.sleep"):
            generate_images(raster, plan, refresh=True)
    elif args.mode == "cache":
        shutil.copytree(args.cache / case / "_tile_cache", raster / "_tile_cache")
        # Fail closed instead of silently retrieving data from the internet.
        with patch("map_raster_source.urllib.request.urlopen", side_effect=RuntimeError("Offline cache miss")):
            generate_images(raster, plan)
    else:
        generate_images(raster, plan, refresh=True)
    metadata = json.loads((raster / "source-metadata.json").read_text(encoding="utf-8"))
    if not metadata["complete"]:
        raise ValueError("Incomplete raster")
    summary = metadata["tile_summary"]
    if summary["alternate_source"]:
        raise ValueError("Requested map replaced by another source")
    if preset["lakeContours"] and summary["optional_missing"] == summary["requested"]:
        raise ValueError("All contour tiles missing")
    snapshot = manifest(raster, plan)
    if args.save_cache:
        shutil.copytree(raster / "_tile_cache", args.save_cache / case / "_tile_cache")
    if args.baseline:
        old = args.baseline.get(case)
        if old is None or old != {"preset": preset, "chunks": snapshot}:
            raise ValueError("Baseline mismatch (preset or pixel/bounds)")
    mbtiles = make_mbtiles(raster / "chart.mbtiles", raster / "imc-input", metadata, chart_name)
    files = convert(args.exe, mbtiles, raster / "at5", chart_name, preset["zoom"])
    validation_path = raster / "at5-validation.json"
    try:
        validate_at5_output(raster / "at5", raster / "source-metadata.json", raster / "imc-input", 1, 8192, args.exe)
    finally:
        if validation_path.is_file():
            reports = artifact / "validation"
            reports.mkdir(exist_ok=True)
            shutil.copy2(validation_path, reports / (case + ".json"))
    dest = artifact / ("synthetic-charts" if args.mode == "synthetic" else "device-charts") / case
    if args.mode == "synthetic" or args.export:
        dest.mkdir(parents=True)
        copy_outputs(files, dest, chart_name)
        metadata["conversion_backend"] = "SeaBathy (experimental)"
        write_source_notice(dest, chart_name, metadata)
        if args.mode == "synthetic":
            (dest / "SYNTHETIC-NOT-A-MAP.txt").write_text("Synthetic test pixels. DO NOT use on waterways.", encoding="utf-8")
    s,w,n,e = preset["bbox"]
    return {"source": source, "case": case, "preset": preset, "chunks": snapshot,
            "center_dms": f"{dms((s+n)/2, True)} / {dms((w+e)/2, False)}",
            "tile_summary": summary, "files": [{"name": f.name, "bytes": f.stat().st_size,
              "sha256": sha(f.read_bytes())} for f in files]}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--exe", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--mode", choices=("synthetic", "online", "cache"), default="synthetic")
    parser.add_argument("--approved-sources", default="")
    parser.add_argument("--export", action="store_true", help="Confirmed permission to redistribute derived charts")
    parser.add_argument("--cache", type=Path, help="External cache directory (case/_tile_cache)")
    parser.add_argument("--save-cache", type=Path, help="Local external storage only; confirmed rights to retain cached tiles")
    parser.add_argument("--baseline", type=Path, help="External approved baseline JSON; use with cache mode")
    args = parser.parse_args(argv)
    args.exe = args.exe.resolve()
    if not args.exe.is_file():
        parser.error("SeaBathy executable not found")
    if args.mode == "cache" and not args.cache:
        parser.error("--cache required")
    if args.baseline and args.mode != "cache":
        parser.error("Baseline comparisons are only valid with fixed cache input")
    if args.baseline:
        args.baseline = json.loads(args.baseline.read_text(encoding="utf-8"))
    sources = selected_sources(args.mode, args.approved_sources)
    if args.save_cache:
        if args.mode != "online":
            parser.error("--save-cache requires online mode")
        args.save_cache.mkdir(parents=True, exist_ok=False)
    args.out.mkdir(parents=True, exist_ok=False)
    (args.out / "README.txt").write_text(
        f"Mode: {args.mode}\nNot navigational charts. Synthetic charts must never be used as maps.\n"
        "Only charts with PASS status are complete. Device rendering is not verified.\n", encoding="utf-8")
    results, baseline = [], {}
    with tempfile.TemporaryDirectory(prefix="at5-release-") as temp:
        for case, preset in cases(sources):
            print(f"=== {case} ===", flush=True)
            try:
                result = run_case(case, preset, args, Path(temp), args.out)
                baseline[case] = {"preset": preset, "chunks": result["chunks"]}
                results.append({**result, "status": "PASS"})
            except Exception as exc:
                print(f"FAIL {case}: {exc}", file=sys.stderr)
                # Do not leave partially exported charts for failed cases.
                for group in ("device-charts", "synthetic-charts"):
                    shutil.rmtree(args.out / group / case, ignore_errors=True)
                results.append({"case": case, "status": "FAIL", "error": str(exc)})
    report = {"mode": args.mode, "version": (ROOT / "VERSION").read_text().strip(),
              "commit": os.getenv("GITHUB_SHA", "local"), "cases": results}
    (args.out / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    (args.out / "baseline-candidate.json").write_text(json.dumps(baseline, ensure_ascii=False, indent=2), encoding="utf-8")
    lines = [f"# AT5 release check ({args.mode})", "", f"Commit: {report['commit']}", "",
             "Not for navigation. Device display requires manual confirmation.", "",
             "| Case | Result | Center (DMS) | AT5 files |", "|---|---|---|---|"]
    for r in results:
        lines.append(f"| {r['case']} | {r['status']} | {r.get('center_dms', '-')} | {len(r.get('files', []))} |")
    summary = "\n".join(lines) + "\n"
    (args.out / "REPORT.md").write_text(summary, encoding="utf-8")
    if os.getenv("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as f:
            f.write(summary)
    return int(any(r["status"] != "PASS" for r in results))


if __name__ == "__main__":
    sys.exit(main())
