#!/usr/bin/env python3
"""指定した範囲の地図タイルから、IMC用の分割PNG＋KMLを作成する。"""
import argparse
from datetime import datetime, timezone
import json
import math
import sys
from pathlib import Path
from xml.sax.saxutils import escape

from map_raster_source import (
    TILE_SIZE, fetch_tile, inverse_world_pixel, make_plan,
)

# 初回表示用の例。範囲はUIで自由に変更できます。
DEFAULT_BBOX = (35.140, 139.130, 35.330, 139.590)
DEFAULT_ZOOM = 15
DEFAULT_CHUNK_TILES = 8
from map_providers import BASE_MAPS, TILE_SOURCES, validate_raster, native_tile

# タイル範囲をIMCの最大画像サイズに合わせて分割する。
def make_chunks(bbox, zoom, chunk_tiles, source="standard"):
    """地図のXYZタイル範囲を重複・隙間なく分割する（外縁はタイル端）。"""
    if not 1 <= chunk_tiles <= 8:
        raise ValueError("--chunk-tiles は1〜8で指定してください（画像1辺最大2048px）")
    coverage = make_plan(bbox, zoom, source=source)
    x1, y1 = coverage["tile_start"]
    x2, y2 = coverage["tile_end"]
    chunks = []
    for y in range(y1, y2 + 1, chunk_tiles):
        for x in range(x1, x2 + 1, chunk_tiles):
            end_x = min(x + chunk_tiles - 1, x2)
            end_y = min(y + chunk_tiles - 1, y2)
            west, north = inverse_world_pixel(x * TILE_SIZE, y * TILE_SIZE, zoom)
            east, south = inverse_world_pixel((end_x + 1) * TILE_SIZE,
                                              (end_y + 1) * TILE_SIZE, zoom)
            name = f"map_z{zoom}_x{x}_y{y}"
            chunks.append({
                "name": name,
                "png": f"{name}.png",
                "start": [x, y],
                "end": [end_x, end_y],
                "tiles": (end_x - x + 1) * (end_y - y + 1),
                "pixels": [(end_x - x + 1) * TILE_SIZE,
                           (end_y - y + 1) * TILE_SIZE],
                "bounds": {"west": west, "east": east,
                           "north": north, "south": south},
            })
    assert sum(c["tiles"] for c in chunks) == coverage["tile_count"]
    return coverage, chunks


# 画像ピクセルと緯度経度を対応付けるPGWを書き出す。
def write_world_file(input_dir, chunk):
    """GroundOverlayのLatLonBoxと同じ範囲をPGWに記録する。"""
    bounds = chunk["bounds"]
    width, height = chunk["pixels"]
    pixel_x = (bounds["east"] - bounds["west"]) / width
    pixel_y = -(bounds["north"] - bounds["south"]) / height
    center_x = bounds["west"] + pixel_x / 2
    center_y = bounds["north"] + pixel_y / 2
    content = "\n".join((
        f"{pixel_x:.17g}", "0", "0", f"{pixel_y:.17g}",
        f"{center_x:.17g}", f"{center_y:.17g}", ""
    ))
    path = input_dir / (Path(chunk["png"]).stem + ".pgw")
    temp = path.with_name(path.name + ".tmp")
    try:
        temp.write_text(content, encoding="ascii")
        temp.replace(path)
    finally:
        if temp.exists():
            temp.unlink()


# 分割画像を地理座標上に配置するGroundOverlay KMLを作る。
def overlays_kml(chunks):
    """IMC Keyhole Modeでファイル指定するKML。PNGを同じフォルダに配置。"""
    parts = ['<?xml version="1.0" encoding="UTF-8"?>',
             '<kml xmlns="http://www.opengis.net/kml/2.2">',
             '  <Document>',
             '    <name>AT5 Map Builder raster</name>']
    for chunk in chunks:
        bounds = chunk["bounds"]
        parts.extend([
            '    <GroundOverlay>',
            f'      <name>{escape(chunk["name"])}</name>',
            f'      <Icon><href>{escape(chunk["png"])}</href></Icon>',
            '      <LatLonBox>',
            f'        <north>{bounds["north"]:.12f}</north>',
            f'        <south>{bounds["south"]:.12f}</south>',
            f'        <east>{bounds["east"]:.12f}</east>',
            f'        <west>{bounds["west"]:.12f}</west>',
            '        <rotation>0</rotation>',
            '      </LatLonBox>',
            '    </GroundOverlay>',
        ])
    parts.extend(['  </Document>', '</kml>', ''])
    return '\n'.join(parts)


# 緯度に応じた経度補正を行い、指定海里分だけ範囲を広げる。
def expand_bbox_nm(bbox, margin_nm):
    """指定した海里分だけ範囲を全周へ広げる（緯度経度近似）。"""
    if margin_nm < 0:
        raise ValueError("--margin-nm は0以上で指定してください")
    south, west, north, east = bbox
    lat_pad = margin_nm / 60.0
    mid_lat = (south + north) / 2.0
    lon_pad = margin_nm / (60.0 * math.cos(math.radians(mid_lat)))
    return south - lat_pad, west - lon_pad, north + lat_pad, east + lon_pad


# 地図ソースとズーム範囲を確認し、取得内容をマニフェストに記録する。
def plan_data(bbox, zoom, chunk_tiles, base_map="standard", lake_contours=False, local=None, credit=None):
    if local is not None:
        if lake_contours:
            raise ValueError("Local imagery does not support lake contours")
        from local_imagery import SOURCE, ATTRIBUTION, intersects, projected
        coverage, chunks = make_chunks(bbox, zoom, chunk_tiles)
        if not intersects(local.bounds, projected(bbox)):
            raise ValueError("選択範囲に航空写真がありません / No imagery in selected area")
        return {
            "schema_version": 2, "preset": "custom", "base_map": SOURCE,
            "lake_contours": False, "zoom": zoom, "requested_bbox": list(bbox),
            "chunk_tiles": chunk_tiles, "tile_count": coverage["tile_count"],
            "tile_range": {"start": coverage["tile_start"], "end": coverage["tile_end"]},
            "chunk_count": len(chunks), "chunks": chunks, "attribution": credit or ATTRIBUTION,
            "base_source_url": None, "local_signature": local.signature,
            "local_file_count": len(local.rasters), "local_crs": local.describe()["crs"],
            "local_nodata": "black (opaque RGB; transparent AT5 not supported)",
            "overlay_source": None, "overlay_source_url": None,
            "build_generated_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        }
    if base_map not in BASE_MAPS:
        raise ValueError("--base-map は " + "、".join(BASE_MAPS) + " のいずれかを指定してください")
    validate_raster(base_map, bbox, zoom)
    if lake_contours and not 11 <= zoom <= 17:
        raise ValueError("湖沼図（等深線）のズームレベルは11～17です")

    coverage, chunks = make_chunks(bbox, zoom, chunk_tiles, source=base_map)
    base_source = TILE_SOURCES[base_map]
    # 旧CLIの湖沼図指定は互換性のため維持（UIでは非対応のソースは選択不可）。
    overlay_key = base_source.get("overlay") or base_source.get("legacy_raster_overlay")
    if lake_contours and not overlay_key:
        raise ValueError("この地図提供元は等深線に対応していません")
    overlay_source = TILE_SOURCES[overlay_key] if lake_contours else None
    if "native_tile_limit" in base_source:
        native, _ = make_chunks(bbox, min(zoom, base_source["native_zoom"]), chunk_tiles, source=base_map)
        if native["tile_count"] > base_source["native_tile_limit"]:
            raise ValueError(base_source["native_tile_limit_error"])
    return {
        "schema_version": 2,
        "preset": "custom",
        "base_map": base_map,
        "lake_contours": lake_contours,
        "zoom": zoom,
        "requested_bbox": list(bbox),
        "chunk_tiles": chunk_tiles,
        "tile_count": coverage["tile_count"],
        "tile_range": {"start": coverage["tile_start"],
                       "end": coverage["tile_end"]},
        "chunk_count": len(chunks),
        "chunks": chunks,
        "attribution": base_source.get("attribution", "国土地理院（地理院タイル）"),
        "base_source_url": base_source["url"],
        "base_source_information_url": base_source.get("information_url"),
        "overlay_source": overlay_key if lake_contours else None,
        "overlay_source_url": overlay_source["url"] if overlay_source else None,
        "overlay_attribution": overlay_source.get("attribution") if overlay_source else None,
        "overlay_source_information_url": overlay_source.get("information_url") if overlay_source else None,
        "build_generated_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }


# 既存マニフェストが今回の生成条件と一致するか比較する。
def is_same_plan(saved, expected):
    fields = ("schema_version", "preset", "base_map", "lake_contours",
              "zoom", "requested_bbox", "chunk_tiles", "tile_count",
              "tile_range", "chunk_count", "chunks", "base_source_url",
              "overlay_source_url", "local_signature")
    if expected.get("local_signature"):
        fields += ("attribution",)
    return all(saved.get(field) == expected.get(field) for field in fields)


# 既存フォルダーの内容を調べ、安全に再利用できるか確認する。
def validate_output_directory(out, plan):
    """既存の平塚パイロットや異なる設定の出力を上書きしない。"""
    out = out.resolve()
    input_dir = out / "imc-input"
    manifest_path = out / "source-metadata.json"
    if manifest_path.exists():
        saved = json.loads(manifest_path.read_text(encoding="utf-8"))
        if not is_same_plan(saved, plan):
            raise ValueError("既存の出力と設定が異なります。別の --out を指定してください")
    elif input_dir.exists() and any(input_dir.iterdir()):
        raise ValueError("出力先に既存のIMC入力があります。別の --out を指定してください")
    expected = {c["png"] for c in plan["chunks"]}
    expected.add("map_overlays.kml")
    expected.update(c["png"][:-4] + ".kml" for c in plan["chunks"])
    expected.update(c["png"][:-4] + ".pgw" for c in plan["chunks"])
    if input_dir.exists():
        unknown = [p.name for p in input_dir.iterdir() if p.name not in expected]
        if unknown:
            raise ValueError(f"出力先に想定外のファイルがあります: {unknown[:5]}")


# タイルを取得して分割PNGを作り、完了後にKMLとメタデータを保存する。
def generate_images(out, plan, refresh=False, tile_loader=fetch_tile, local=None):
    """出力を前回と同じ条件で再開できる。完了前の生成物はIMCに渡さない。"""
    try:
        from PIL import Image
    except ImportError as exc:
        raise RuntimeError("Pillowが必要: py -m pip install pillow") from exc

    validate_output_directory(out, plan)
    input_dir = out / "imc-input"
    input_dir.mkdir(parents=True, exist_ok=True)
    cache_dir = out / "_tile_cache"
    metadata_path = out / "source-metadata.json"
    metadata_path.write_text(json.dumps({**plan, "complete": False},
                                        ensure_ascii=False, indent=2) + "\n",
                             encoding="utf-8")
    tile_summary = {
        "requested": 0,
        "direct_or_cached": 0,
        "parent_fallback": 0,
        "alternate_source": 0,
        "optional_missing": 0,
        "lowest_effective_zoom": None,
        "reused_png_chunks": 0,
    }
    refreshed_native = set()
    local_valid_pixels = 0
    local_samples = []
    if local is not None:
        # ローカルは変更を見落とさないよう、毎回再描画する。
        refresh = True
    for i, chunk in enumerate(plan["chunks"], 1):
        png = input_dir / chunk["png"]
        # 途中で停止しても、完成したPNGは再利用できる。--refreshは再取得する。
        if png.is_file() and not refresh:
            try:
                with Image.open(png) as check:
                    check.verify()
                with Image.open(png) as check:
                    if check.size == tuple(chunk["pixels"]):
                        tile_summary["reused_png_chunks"] += 1
                        print(f"[{i}/{plan['chunk_count']}] 既存PNGを再利用: {png.name}")
                        continue
            except OSError:
                print("不完全なPNGを再生成:", png.name)
        if local is not None:
            from local_imagery import xyz_bounds, projected
            b = xyz_bounds(chunk["start"], chunk["end"], plan["zoom"])
            rgba = local.render(b, tuple(chunk["pixels"]))
            # 指定範囲内の実データを検査。外縁のタイル余白だけの画像は成功にしない。
            w,s,e,n = b
            rw,rs,re,rn = projected(plan["requested_bbox"])
            width,height = rgba.size
            left = max(0, math.ceil((rw-w)/(e-w)*width-.5))
            right = min(width, math.ceil((re-w)/(e-w)*width-.5))
            top = max(0, math.ceil((n-rn)/(n-s)*height-.5))
            bottom = min(height, math.ceil((n-rs)/(n-s)*height-.5))
            if right > left and bottom > top:
                import numpy as np
                mask = np.asarray(rgba.getchannel("A").crop((left,top,right,bottom)))
                valid_pixels = np.flatnonzero(mask)
                local_valid_pixels += len(valid_pixels)
                # 小領域・欠落領域でも実画像の画素が比較されるように分散点を残す。
                if len(valid_pixels):
                    for index in np.linspace(0,len(valid_pixels)-1,min(9,len(valid_pixels)),dtype=int):
                        y,x = divmod(int(valid_pixels[index]), right-left)
                        local_samples.append([chunk["start"][0]*TILE_SIZE+left+x,
                                              chunk["start"][1]*TILE_SIZE+top+y])
            # 現行AT5の不透明RGB仕様に合わせ、欠落/Alphaは黒背景へ合成。
            # 本物の黒画素は有効なまま保持する。
            image = Image.new("RGB", rgba.size)
            image.paste(rgba, mask=rgba.getchannel("A"))
            temp = png.with_suffix(".tmp")
            try:
                image.save(temp, format="PNG")
                temp.replace(png)
            finally:
                temp.unlink(missing_ok=True)
            print(f"[{i}/{plan['chunk_count']}] ローカル再投影: {png.name}")
            continue
        x1, y1 = chunk["start"]
        x2, y2 = chunk["end"]
        image = Image.new("RGBA", tuple(chunk["pixels"]))
        for y in range(y1, y2 + 1):
            for x in range(x1, x2 + 1):
                offset = ((x - x1) * TILE_SIZE, (y - y1) * TILE_SIZE)
                tile_trace = {}
                tile_refresh = refresh
                native, nx, ny = native_tile(plan["base_map"], plan["zoom"], x, y)
                if native < plan["zoom"]:
                    key = (nx, ny)
                    tile_refresh = refresh and key not in refreshed_native
                    refreshed_native.add(key)
                base_tile = tile_loader(
                    plan["zoom"], x, y, cache_dir, tile_refresh,
                    source=plan["base_map"], trace=tile_trace,
                )
                tile_summary["requested"] += 1
                kind = tile_trace.get("kind")
                if kind == "parent":
                    tile_summary["parent_fallback"] += 1
                    effective_zoom = tile_trace["effective_zoom"]
                    previous = tile_summary["lowest_effective_zoom"]
                    tile_summary["lowest_effective_zoom"] = (
                        effective_zoom if previous is None else min(previous, effective_zoom)
                    )
                elif kind == "alternate_source":
                    tile_summary["alternate_source"] += 1
                else:
                    tile_summary["direct_or_cached"] += 1
                image.alpha_composite(base_tile.convert("RGBA"), dest=offset)
                if plan["lake_contours"]:
                    contour_trace = {}
                    contour_tile = tile_loader(
                        plan["zoom"], x, y, cache_dir, refresh,
                        source=plan.get("overlay_source") or "lake_contours", optional=True, trace=contour_trace,
                    )
                    if contour_trace.get("kind") == "optional_missing":
                        tile_summary["optional_missing"] += 1
                    image.alpha_composite(contour_tile.convert("RGBA"), dest=offset)
        temp = input_dir / (png.stem + ".tmp")
        try:
            image.convert("RGB").save(temp, format="PNG", optimize=True)
            temp.replace(png)
        finally:
            if temp.exists():
                temp.unlink()
        print(f"[{i}/{plan['chunk_count']}] 完成: {png.name}")

    if local is not None:
        if not local_valid_pixels:
            raise ValueError("選択範囲に有効な航空写真がありません / No valid imagery pixels in selected area")
        plan["local_valid_pixels"] = local_valid_pixels
        plan["local_sample_pixels"] = local_samples
        print(f"ローカル有効画素: {local_valid_pixels:,} / 欠落範囲は黒背景（透明AT5未対応）")
    print()
    print("地図タイル取得結果（今回描画した背景タイル）:")
    print(f"  取得・キャッシュ利用: {tile_summary['direct_or_cached']} 枚")
    print(f"  親ズームから補完: {tile_summary['parent_fallback']} 枚")
    print(f"  別の地図ソースで代替: {tile_summary['alternate_source']} 枚")
    if plan["lake_contours"]:
        print(f"  湖沼図の未提供（透明処理）: {tile_summary['optional_missing']} 枚")
        if tile_summary["requested"] and tile_summary["optional_missing"] == tile_summary["requested"]:
            print("警告: 今回描画した範囲に等深線がありません。水深不明のため航行に使用しないでください。")
    if tile_summary["lowest_effective_zoom"] is not None:
        print(f"  親タイル補完で使った最も低いZL: {tile_summary['lowest_effective_zoom']}")
    if tile_summary["reused_png_chunks"]:
        print(f"  既存PNG再利用: {tile_summary['reused_png_chunks']} 件"
              "（再利用分のタイル取得状況は集計対象外）")
    if tile_summary["requested"] and tile_summary["parent_fallback"] == tile_summary["requested"]:
        print("警告: 今回描画した背景タイルはすべて親ズームから補完されています。"
              "指定ZLの細部は得られていません。")
    elif tile_summary["parent_fallback"]:
        print("注意: 一部の背景タイルは低いZLからの拡大です。")
    if tile_summary["reused_png_chunks"] and not refresh:
        print("注意: 既存PNG・旧版の補完済みキャッシュを検証する場合は"
              " --refresh を付けて再実行してください。")

    # PNGと同じLatLonBoxからPGWを生成し、Keyhole Modeの手作業を省く。
    # PGWはWGS84緯度経度で、KML GroundOverlayの外枠に一致させる。
    for chunk in plan["chunks"]:
        write_world_file(input_dir, chunk)

    # すべてのPNGが完成した場合だけKMLを出力。
    (input_dir / "map_overlays.kml").write_text(
        overlays_kml(plan["chunks"]), encoding="utf-8")
    # 複数GroundOverlayをIMCで一括処理できない場合のフォールバック。
    for chunk in plan["chunks"]:
        (input_dir / (chunk["name"] + ".kml")).write_text(
            overlays_kml([chunk]), encoding="utf-8")
    metadata_path.write_text(json.dumps({**plan, "complete": True, "tile_summary": tile_summary},
                                        ensure_ascii=False, indent=2) + "\n",
                             encoding="utf-8")
    print("KML:", (input_dir / "map_overlays.kml").resolve())
    print("PGW: PNGごとに同じLatLonBoxから自動生成済み")
    print(f"地図: {plan['base_map'] if local is not None else TILE_SOURCES[plan['base_map']]['cli_name']}"
          + (" ＋ 湖沼図（等深線）" if plan["lake_contours"] else ""))
    print("IMC Raster Mode: imc-input をSource Folder、出力フォルダー内のimc-outputをWork Directoryに指定")
    print("このツールはAT5化・SDカードへの書き込みを行いません")


# 引数を検証し、タイル取得計画と画像生成を実行する。
def main(argv=None):
    parser = argparse.ArgumentParser(description="指定範囲の分割ラスターIMC入力データを作成")
    parser.add_argument("--bbox", nargs=4, type=float, default=DEFAULT_BBOX,
                        metavar=("SOUTH", "WEST", "NORTH", "EAST"))
    parser.add_argument("--zoom", type=int, default=DEFAULT_ZOOM)
    parser.add_argument("--base-map", choices=BASE_MAPS, default="standard",
                        help="背景地図の種類")
    parser.add_argument("--lake-contours", action="store_true",
                        help="湖沼図（等深線）を背景地図に重ねる")
    parser.add_argument("--chunk-tiles", type=int, default=DEFAULT_CHUNK_TILES)
    parser.add_argument("--out", type=Path, help="別のズーム・設定には別の出力先を使用")
    parser.add_argument("--max-tiles", type=int, default=1000,
                        help="警告を出す目安タイル数（超過しても処理を続行。標準1000）")
    parser.add_argument("--margin-nm", type=float, default=0,
                        help="地図範囲の四辺に加える余白（海里）")
    parser.add_argument("--dry-run", action="store_true", help="ダウンロードや書込みなし")
    parser.add_argument("--refresh", action="store_true", help="キャッシュと出力PNGを再取得")
    parser.add_argument("--confirm-imagery-rights", action="store_true", help="Confirm source rights for the selected imagery area before download/conversion")
    parser.add_argument("--local-imagery", type=Path, help="ローカルGeoTIFFフォルダー（オンライン地図の代わり）")
    parser.add_argument("--imagery-credit", help="ローカル画像の出典・権利者")
    args = parser.parse_args(argv)
    if TILE_SOURCES[args.base_map].get("rights_confirmation") and not args.confirm_imagery_rights:
        parser.error(TILE_SOURCES[args.base_map]["rights_error"])
    local = None
    if args.local_imagery is not None:
        from local_imagery import Imagery, RIGHTS_ERROR
        if not args.confirm_imagery_rights:
            parser.error(RIGHTS_ERROR)
        if args.base_map != "standard" or args.lake_contours:
            parser.error("Local imagery cannot be combined with online sources or contours")
        local = Imagery(args.local_imagery)
    elif args.imagery_credit:
        parser.error("--imagery-credit requires --local-imagery")
    base_bbox = tuple(args.bbox)
    bbox = expand_bbox_nm(base_bbox, args.margin_nm)
    zoom = args.zoom
    chunk_tiles = args.chunk_tiles
    plan = plan_data(bbox, zoom, chunk_tiles, args.base_map, args.lake_contours, local, args.imagery_credit)
    if args.margin_nm:
        plan["margin_nm"] = args.margin_nm
        plan["base_bbox"] = list(base_bbox)
    bbox_tag = "-".join(("m" if v < 0 else "p") + f"{round(abs(v)*1_000_000):09d}" for v in bbox)
    map_tag = "local-"+local.signature[:12] if local else args.base_map.replace("_", "-")
    if args.lake_contours:
        map_tag += "-lake"
    default_out = Path("builds") / f"map-{map_tag}-z{zoom}-{bbox_tag}"
    if args.margin_nm:
        default_out = Path(f"{default_out}-margin-{args.margin_nm:g}nm")
    out = args.out or default_out
    print(f"範囲: {bbox} / ZL{zoom}" + (f"（元範囲から各辺{args.margin_nm:g}海里拡張）" if args.margin_nm else ""))
    print(f"取得タイル: {plan['tile_count']} 枚 / PNG: {plan['chunk_count']} 枚")
    print(f"保存先: {out.resolve()}")
    print(f"出典: {plan['attribution']}"
          + (f" + {plan['overlay_attribution']}" if plan["lake_contours"] else ""))
    for chunk in plan["chunks"]:
        print(f"  {chunk['png']}: {chunk['pixels'][0]}x{chunk['pixels'][1]} px ({chunk['tiles']}タイル)")
    if args.max_tiles < 1:
        raise ValueError("--max-tiles は1以上で指定してください")
    if plan["tile_count"] > args.max_tiles:
        print(
            f"警告: タイル数 {plan['tile_count']} 枚が目安 {args.max_tiles} 枚を超えています。"
            "処理を続行します。",
            file=sys.stderr,
        )
    if args.dry_run:
        print("ドライラン完了：ネットワーク通信・ファイル作成は行いませんでした")
        return
    generate_images(out, plan, refresh=args.refresh, local=local)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, RuntimeError, KeyboardInterrupt) as exc:
        print("エラー:", exc, file=sys.stderr)
        sys.exit(1)
