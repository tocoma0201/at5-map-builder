#!/usr/bin/env python3
"""非制限ラスタAT5の構造と、指定された場合は元画像・領域を検証する。"""
import argparse
from functools import lru_cache
import json
import math
from pathlib import Path
import sys

from PIL import Image
from at5_decoder import Unsupported, files_for, open_chart, verifier_path
from at5_raster import TILE, grid, levels_for, projected, source_layout, world_pixel_to_projected


def coverage(tiles, level, bbox, metadata):
    south, west, north, east = bbox
    if not (-85 < south < north < 85 and -180 <= west < east <= 180):
        raise Unsupported("Invalid or antimeridian-crossing expected bounds")
    step = level * TILE
    x0, y0, x1, y1 = grid(bbox, level)
    expected = (x1-x0)*(y1-y0)
    actual = sum(x0 <= x < x1 and y0 <= y < y1 for x,y in tiles)
    if actual != expected:
        raise ValueError(f"{level} m/px: {expected-actual} missing grid tiles in requested bounds")
    # XYZタイルの境界やAT5セルの境界まで広げた生成結果を許容する。
    # その範囲を1セルの丸め誤差以上に超えるタイルは拒否する。
    a,b = metadata["tile_range"]["start"]
    c,d = metadata["tile_range"]["end"]
    w,n = world_pixel_to_projected(a*TILE,b*TILE,metadata["zoom"])
    e,s = world_pixel_to_projected((c+1)*TILE,(d+1)*TILE,metadata["zoom"])
    if any(not (math.floor(w/step)-1 <= x < math.ceil(e/step)+1 and
                math.floor(s/step)-1 <= y < math.ceil(n/step)+1) for x,y in tiles):
        raise ValueError(f"{level} m/px: AT5 tiles outside expected source envelope")
    return expected


def compare_pixels(tiles, level, metadata, source_dir):
    """分散させたサンプル点を比較する。非可逆BC1圧縮の完全一致は要求しない。"""
    @lru_cache(maxsize=16)
    def decoded(key):
        return tiles[key].image()

    total = bad = transparent = 0
    errors = 0.0
    zoom = metadata["zoom"]
    south, west, north, east = metadata["requested_bbox"]
    left, bottom = projected(west, south)
    right, top = projected(east, north)
    # ローカル航空写真では有効な画素が標準サンプル点の間に存在することもある。
    # 元画像から記録された座標を追加し、黒い欠落領域だけで合格させない。
    local_points = {}
    for point in metadata.get("local_sample_pixels", []) if metadata.get("base_map") == "local_imagery" else []:
        if len(point) != 2 or not all(type(v) is int for v in point):
            raise ValueError("Invalid local imagery sample")
        gx,gy = point
        local_points.setdefault((gx//TILE,gy//TILE),set()).add((gx%TILE,gy%TILE))
    local_checked = local_bad = 0
    local_errors = 0.0
    for (left_px, top_px, right_px, bottom_px), png in source_layout(metadata, source_dir):
        x0, y0 = left_px // TILE, top_px // TILE
        x1, y1 = right_px // TILE - 1, bottom_px // TILE - 1
        with Image.open(png) as f:
            img = f.convert("RGBA")
        if img.size != ((x1-x0+1)*TILE, (y1-y0+1)*TILE):
            raise ValueError("Unexpected source dimensions")
        # 元画像の各タイルから、端寄りの位置を含む複数点を抽出する。
        for y in range(y0,y1+1):
            for x in range(x0,x1+1):
                extra = local_points.get((x,y),set())
                for dx,dy in sorted(set(((64,64),(192,64),(128,128),(64,192),(192,192))) | extra):
                    px,py = world_pixel_to_projected(x*TILE+dx+.5,y*TILE+dy+.5,zoom)
                    if not left <= px < right or not bottom <= py < top:
                        continue
                    ref = img.getpixel(((x-x0)*TILE+dx,(y-y0)*TILE+dy))
                    if ref[3] != 255:
                        transparent += 1
                        continue
                    ix,iy = math.floor(px/level),math.floor(py/level)
                    key = (ix//TILE,iy//TILE)
                    if key not in tiles:
                        raise ValueError("Missing sampled AT5 tile")
                    actual = decoded(key).getpixel((ix%TILE,TILE-1-iy%TILE))
                    error = sum(abs(a-b) for a,b in zip(ref[:3],actual[:3]))/3
                    errors += error
                    total += 1
                    if (dx,dy) in extra:
                        local_checked += 1
                        local_errors += error
                        local_bad += actual[3] < 128 or error > 65
                    bad += actual[3] < 128 or error > 65
    if metadata.get("base_map") == "local_imagery" and not local_checked:
        raise Unsupported("No valid local imagery sample points were checked")
    if not total:
        raise Unsupported("No opaque sample points in the requested area; image comparison not established")
    result = {"samples":total,"transparent_source_samples_not_checked":transparent,
              "mean_rgb_absolute_error":round(errors/total,3),"bad_fraction":bad/total,
              "threshold_mean":32,"threshold_bad_fraction":0.10}
    if local_points:
        result["local_imagery_samples"] = local_checked
        result["local_imagery_mean_rgb_absolute_error"] = round(local_errors/local_checked,3)
        result["local_imagery_bad_fraction"] = local_bad/local_checked
        if local_errors/local_checked > 32 or local_bad/local_checked > .10:
            raise ValueError(f"Decoded AT5 differs from local imagery samples: {result}")
    if errors/total > 32 or bad/total > .10:
        raise ValueError(f"Decoded AT5 differs from source samples: {result}")
    if transparent:
        raise Unsupported("Transparent source samples are not supported by this comparison profile")
    return result


def compare_coarse_levels(levels, metadata, source_dir):
    """粗いレベルの安定した画素を、出力画素の投影範囲に基づき比較する。

    異なるエンジンの最近傍・平均化等の差を誤検出しないよう、
    元画像が十分均一で、画素全体が要求領域に、BC1の4×4画素ブロックが
    同一チャンクに収まる点に限定する。
    小領域や高周波画像で比較できないレベルは明示的に記録し、画像合格とはしない。
    """
    if not levels:
        return {}
    from at5_raster import RADIUS
    zoom = metadata["zoom"]
    scale = TILE * (1 << zoom) / (2 * math.pi * RADIUS)
    half = TILE * (1 << zoom) / 2
    south, west, north, east = metadata["requested_bbox"]
    left, bottom = projected(west, south)
    right, top = projected(east, north)
    stats = {level: {"candidates": 0, "samples": 0, "varying_source_samples": 0,
                     "transparent_source_samples": 0, "edge_block_samples": 0, "error_sum": 0.0, "bad": 0}
             for level in levels}
    for (a,b,c,d), png in source_layout(metadata, source_dir):
        with Image.open(png) as f:
            img = f.convert("RGBA")
        if img.size != (c-a,d-b):
            raise ValueError("Unexpected source dimensions")
        w,n = world_pixel_to_projected(a,b,zoom)
        e,s = world_pixel_to_projected(c,d,zoom)
        for level, tiles in levels.items():
            st = stats[level]
            # 1画素全体が元画像と指定範囲に収まる整数画素座標。
            x0 = math.ceil(max(w,left)/level)
            x1 = math.floor(min(e,right)/level)
            y0 = math.ceil(max(s,bottom)/level)
            y1 = math.floor(min(n,top)/level)
            if x0 >= x1 or y0 >= y1:
                continue
            for ty in range(y0//TILE,(y1-1)//TILE+1):
                for tx in range(x0//TILE,(x1-1)//TILE+1):
                    key = (tx,ty)
                    if key not in tiles:
                        raise ValueError(f"{level} m/px: missing sampled AT5 tile")
                    lo,hi = max(x0,tx*TILE),min(x1,(tx+1)*TILE)-1
                    low,high = max(y0,ty*TILE),min(y1,(ty+1)*TILE)-1
                    decoded = None
                    for iy in sorted({low,(low+high)//2,high}):
                        for ix in sorted({lo,(lo+hi)//2,hi}):
                            st["candidates"] += 1
                            # BC1は4×4画素で色の端点を共有するため、ブロック全体の
                            # 参照範囲が均一な場合だけ比較する。端の黒パディングも避ける。
                            bx,by = ix//4*4,iy//4*4
                            if not (w <= bx*level and (bx+4)*level <= e and
                                    s <= by*level and (by+4)*level <= n):
                                st["edge_block_samples"] += 1
                                continue
                            l = max(0,math.floor(half+bx*level*scale-a))
                            r = min(img.width,math.ceil(half+(bx+4)*level*scale-a))
                            t = max(0,math.floor(half-(by+4)*level*scale-b))
                            q = min(img.height,math.ceil(half-by*level*scale-b))
                            if l >= r or t >= q:
                                continue
                            region = img.crop((l,t,r,q))
                            extrema = region.getextrema()
                            if extrema[3] != (255,255):
                                st["transparent_source_samples"] += 1
                                continue
                            if any(high-low > 48 for low,high in extrema[:3]):
                                st["varying_source_samples"] += 1
                                continue
                            if decoded is None:
                                decoded = tiles[key].image()
                            actual = decoded.getpixel((ix%TILE,TILE-1-iy%TILE))
                            # 均一領域の色の範囲からの逸脱を測る。再サンプリング方式差を許容。
                            error = sum(max(lo-v,v-hi,0) for v,(lo,hi) in zip(actual[:3],extrema[:3]))/3
                            st["samples"] += 1
                            st["error_sum"] += error
                            st["bad"] += actual[3] < 128 or error > 65
    results = {}
    for level,st in sorted(stats.items()):
        total = st["samples"]
        mean = st.pop("error_sum")/total if total else None
        bad = st.pop("bad")/total if total else None
        result = {**st, "status":"PASS" if total else "NOT_SAMPLED",
                  "mean_rgb_range_error":round(mean,3) if total else None,
                  "bad_fraction":bad, "threshold_mean":32, "threshold_bad_fraction":.10}
        if not total:
            result["reason"] = ("NO_FULL_SOURCE_PIXEL" if not st["candidates"]
                                else "NO_STABLE_OPAQUE_BLOCK")
        if total and (mean > 32 or bad > .10):
            result["status"] = "FAIL"
            raise ValueError(f"{level} m/px: decoded AT5 differs from coarse source samples: {result}")
        results[str(level)] = result
    return results


def compare_all_levels(levels, finest, metadata, source_dir):
    """既存の最細比較に加え、比較可能な粗いレベルも検査する。"""
    fine = compare_pixels(levels[finest],finest,metadata,source_dir)
    by_level = {str(finest): {"status":"PASS", **fine}}
    by_level.update(compare_coarse_levels({k:v for k,v in levels.items() if k != finest},
                                           metadata,source_dir))
    return fine, by_level


def check_resolution_levels(observed, finest, coarsest, policy="strict"):
    """IMCのMaxは従来の出力上限として扱い、末尾の粗い層だけの省略を記録する。"""
    requested = levels_for(finest, coarsest)
    actual = sorted(observed)
    missing = sorted(set(requested)-set(actual))
    unexpected = sorted(set(actual)-set(requested))
    if policy not in ("strict", "imc-max-bound"):
        raise ValueError(f"Unknown resolution policy: {policy}")
    # 最細層の欠落、途中の欠落、要求外の層、空出力を許容しない。
    if not actual or unexpected or (missing and (
            policy == "strict" or actual != requested[:len(actual)])):
        raise ValueError(f"Resolution levels: missing={missing}, unexpected={unexpected}")
    return {"policy": policy, "requested": requested, "actual": actual,
            "omitted_coarse": missing, "full_requested_range": not missing,
            "status": "COARSE_OMITTED" if missing else "FULL"}


def validate(paths, exe, expected=None, source_dir=None, finest=None, coarsest=None, *,
             resolution_policy="strict"):
    levels = open_chart(paths, exe)
    result = {"levels": {str(k):len(v) for k,v in sorted(levels.items())},
              "verifier":"native" if exe=="native" else "external",
              "scope":"structure_and_index", "image_comparison":None}
    if expected is not None:
        if expected.get("complete") is not True:
            raise ValueError("Incomplete expected source metadata")
        if finest is None or coarsest is None or source_dir is None:
            raise ValueError("Expected metadata requires source directory and resolution range")
        result["resolution_validation"] = check_resolution_levels(
            levels, finest, coarsest, resolution_policy)
        result["coverage_tiles"] = {str(k):coverage(v,k,expected["requested_bbox"],expected) for k,v in levels.items()}
        result["image_comparison"], result["image_comparison_by_level"] = compare_all_levels(levels,finest,expected,source_dir)
        result["scope"] = "raster_structure_coverage_sampled_opaque_rgb"
    return result


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--input",type=Path,required=True)
    decoder = p.add_mutually_exclusive_group()
    decoder.add_argument("--decoder-exe",type=Path)
    decoder.add_argument("--native",action="store_true",help="Use the independent Python Atlas v12 verifier")
    p.add_argument("--expected",type=Path)
    p.add_argument("--source-dir",type=Path)
    p.add_argument("--finest",type=int)
    p.add_argument("--coarsest",type=int)
    p.add_argument("--resolution-policy", choices=("strict", "imc-max-bound"), default="strict",
                   help="IMC only: permit omitted coarsest suffix; verify all generated levels")
    p.add_argument("--report",type=Path)
    a = p.parse_args(argv)
    report = {"status":"ERROR","device_compatibility":"NOT_TESTED"}
    try:
        exe = (verifier_path(a.decoder_exe) if a.decoder_exe else "native")
        expected = json.loads(a.expected.read_text(encoding="utf-8")) if a.expected else None
        report.update(validate(files_for(a.input),exe,expected,a.source_dir,a.finest,a.coarsest,
                               resolution_policy=a.resolution_policy))
        report["status"] = "PASS"
        code = 0
    except Unsupported as exc:
        report.update(status="UNSUPPORTED",error=str(exc))
        code = 2
    except (ValueError, KeyError) as exc:
        report.update(status="FAIL",error=str(exc))
        code = 1
    except Exception as exc:
        report.update(error=str(exc))
        code = 3
    if a.report:
        a.report.write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print(json.dumps(report,ensure_ascii=False,indent=2),flush=True)
    return code


if __name__ == "__main__":
    sys.exit(main())
