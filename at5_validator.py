#!/usr/bin/env python3
"""Validate unrestricted raster AT5, optionally against independent source metadata."""
import argparse
from functools import lru_cache
import json
import math
from pathlib import Path
import sys

from PIL import Image
from at5_decoder import (TILE, Unsupported, files_for, open_chart, projected,
                         verifier_path, world_pixel_to_projected)


def coverage(tiles, level, bbox, metadata):
    south, west, north, east = bbox
    if not (-85 < south < north < 85 and -180 <= west < east <= 180):
        raise Unsupported("Invalid or antimeridian-crossing expected bounds")
    left, bottom = projected(west, south)
    right, top = projected(east, north)
    step = level*TILE
    x0, y0 = math.floor(left/step), math.floor(bottom/step)
    x1, y1 = math.ceil(right/step), math.ceil(top/step)
    expected = (x1-x0)*(y1-y0)
    actual = sum(x0 <= x < x1 and y0 <= y < y1 for x,y in tiles)
    if actual != expected:
        raise ValueError(f"{level} m/px: {expected-actual} missing grid tiles in requested bounds")
    # Generators may pad to source XYZ tile boundaries, then to AT5 tile edges.
    # Reject tiles beyond that envelope (one cell of rounding tolerance).
    a,b = metadata["tile_range"]["start"]
    c,d = metadata["tile_range"]["end"]
    w,n = world_pixel_to_projected(a*TILE,b*TILE,metadata["zoom"])
    e,s = world_pixel_to_projected((c+1)*TILE,(d+1)*TILE,metadata["zoom"])
    if any(not (math.floor(w/step)-1 <= x < math.ceil(e/step)+1 and
                math.floor(s/step)-1 <= y < math.ceil(n/step)+1) for x,y in tiles):
        raise ValueError(f"{level} m/px: AT5 tiles outside expected source envelope")
    return expected


def compare_pixels(tiles, level, metadata, source_dir):
    """Sample spatially distributed source pixels; BC1 is lossy, not exact."""
    @lru_cache(maxsize=16)
    def decoded(key):
        return tiles[key].image()

    total = bad = transparent = 0
    errors = 0.0
    zoom = metadata["zoom"]
    south, west, north, east = metadata["requested_bbox"]
    left, bottom = projected(west, south)
    right, top = projected(east, north)
    for chunk in metadata["chunks"]:
        x0,y0 = chunk["start"]
        x1,y1 = chunk["end"]
        png = (source_dir / chunk["png"]).resolve()
        if not png.is_relative_to(source_dir.resolve()):
            raise ValueError("PNG outside source directory")
        with Image.open(png) as f:
            img = f.convert("RGBA")
        if img.size != ((x1-x0+1)*TILE, (y1-y0+1)*TILE):
            raise ValueError("Unexpected source dimensions")
        # Multiple points per source tile, including edge-near points.
        for y in range(y0,y1+1):
            for x in range(x0,x1+1):
                for dx,dy in ((64,64),(192,64),(128,128),(64,192),(192,192)):
                    px,py = world_pixel_to_projected(x*TILE+dx+.5,y*TILE+dy+.5,zoom)
                    if not left <= px < right or not bottom <= py < top:
                        continue
                    ref = img.getpixel(((x-x0)*TILE+dx,(y-y0)*TILE+dy))
                    if ref[3] < 128:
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
                    bad += actual[3] < 128 or error > 65
    if not total:
        raise Unsupported("No opaque sample points in the requested area; image comparison not established")
    result = {"samples":total,"transparent_source_samples_not_checked":transparent,
              "mean_rgb_absolute_error":round(errors/total,3),"bad_fraction":bad/total,
              "threshold_mean":32,"threshold_bad_fraction":0.10}
    if errors/total > 32 or bad/total > .10:
        raise ValueError(f"Decoded AT5 differs from source samples: {result}")
    if transparent:
        raise Unsupported("Transparent source samples are not supported by this comparison profile")
    return result


def validate(paths, exe, expected=None, source_dir=None, finest=None, coarsest=None):
    levels = open_chart(paths, exe)
    result = {"levels": {str(k):len(v) for k,v in sorted(levels.items())},
              "verifier":"native" if exe=="native" else "external",
              "scope":"structure_and_index", "image_comparison":None}
    if expected is not None:
        if expected.get("complete") is not True:
            raise ValueError("Incomplete expected source metadata")
        if finest is None or coarsest is None or source_dir is None:
            raise ValueError("Expected metadata requires source directory and resolution range")
        required = set()
        m = finest
        if finest < 1 or coarsest > 8192 or finest & (finest-1) or coarsest & (coarsest-1) or finest > coarsest:
            raise ValueError("Invalid expected resolution range")
        while m <= coarsest:
            required.add(m)
            m *= 2
        if set(levels) != required:
            raise ValueError(f"Resolution levels: missing={sorted(required-set(levels))}, unexpected={sorted(set(levels)-required)}")
        result["coverage_tiles"] = {str(k):coverage(v,k,expected["requested_bbox"],expected) for k,v in levels.items()}
        result["image_comparison"] = compare_pixels(levels[finest],finest,expected,source_dir)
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
    p.add_argument("--report",type=Path)
    a = p.parse_args(argv)
    report = {"status":"ERROR","device_compatibility":"NOT_TESTED"}
    try:
        exe = ("native" if a.native else verifier_path(a.decoder_exe))
        expected = json.loads(a.expected.read_text(encoding="utf-8")) if a.expected else None
        report.update(validate(files_for(a.input),exe,expected,a.source_dir,a.finest,a.coarsest))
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
