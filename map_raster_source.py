#!/usr/bin/env python3
"""XYZ地図タイルの取得と座標計算に使う共通関数。"""
import argparse
import io
import json
import math
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from xml.sax.saxutils import escape

TILE_SIZE = 256
TILE_SOURCES = {
    "standard": {
        "name": "標準地図",
        "url": "https://cyberjapandata.gsi.go.jp/xyz/std/{z}/{x}/{y}.png",
        "extension": "png",
        "attribution": "国土地理院（地理院タイル）",
        "information_url": "https://maps.gsi.go.jp/development/ichiran.html",
    },
    "aerial": {
        "name": "全国最新写真（シームレス）",
        "url": "https://cyberjapandata.gsi.go.jp/xyz/seamlessphoto/{z}/{x}/{y}.jpg",
        "extension": "jpg",
        "attribution": "地理院タイル（全国最新写真・シームレス） | 国土地理院",
        "information_url": "https://maps.gsi.go.jp/development/ichiran.html",
    },
    "usgs_imagery": {
        "name": "USGS Imagery Only",
        # ArcGISタイルAPIは /z/row/column の順で指定する。
        "url": "https://basemap.nationalmap.gov/arcgis/rest/services/USGSImageryOnly/MapServer/tile/{z}/{y}/{x}",
        # 画像形式がタイルごとに異なるため、形式に依存しない拡張子で保存する。
        "extension": "tile",
        "attribution": "USDA, USGS The National Map: Orthoimagery",
        "information_url": "https://basemap.nationalmap.gov/arcgis/rest/services/USGSImageryOnly/MapServer",
    },
    "usgs_topo": {
        "name": "USGS Topo",
        # ArcGISタイルAPIは /z/row/column の順で指定する。
        "url": "https://basemap.nationalmap.gov/arcgis/rest/services/USGSTopo/MapServer/tile/{z}/{y}/{x}",
        "extension": "tile",
        "attribution": "USGS The National Map: National Boundaries Dataset, 3DEP Elevation Program, Geographic Names Information System, National Hydrography Dataset, National Land Cover Database, National Structures Dataset, and National Transportation Dataset; USGS Global Ecosystems; U.S. Census Bureau TIGER/Line data; USFS Road data; Natural Earth Data; U.S. Department of State HIU; NOAA National Centers for Environmental Information.",
        "information_url": "https://basemap.nationalmap.gov/arcgis/rest/services/USGSTopo/MapServer",
    },
    "lake_contours": {
        "name": "湖沼図（等深線）",
        "url": "https://cyberjapandata.gsi.go.jp/xyz/lake1/{z}/{x}/{y}.png",
        "extension": "png",
        "attribution": "国土地理院（地理院タイル：湖沼図）",
        "information_url": "https://maps.gsi.go.jp/development/ichiran.html",
    },
}


# Web Mercatorの経緯度をワールドピクセル座標へ変換する。
def world_pixel(lon, lat, zoom):
    lat = max(-85.05112878, min(85.05112878, lat))
    n = TILE_SIZE * (2 ** zoom)
    x = (lon + 180.0) / 360.0 * n
    rad = math.radians(lat)
    y = (1.0 - math.asinh(math.tan(rad)) / math.pi) / 2.0 * n
    return x, y


# ワールドピクセル座標をWeb Mercatorの経緯度へ戻す。
def inverse_world_pixel(x, y, zoom):
    n = TILE_SIZE * (2 ** zoom)
    lon = 360.0 * x / n - 180.0
    lat = math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * y / n))))
    return lon, lat


# bboxとズームから必要なXYZタイルと画像切り出し範囲を計算する。
def make_plan(bbox, zoom, source="standard"):
    south, west, north, east = bbox
    if not (-85 < south < north < 85 and -180 < west < east < 180):
        raise ValueError("bboxには SOUTH WEST NORTH EAST の順で正しい座標を指定してください")
    if not 10 <= zoom <= 18:
        raise ValueError("この試験版はズーム10～18に限定しています")
    if source not in TILE_SOURCES:
        raise ValueError(f"未対応の地図タイルです: {source}")
    left, bottom = world_pixel(west, south, zoom)
    right, top = world_pixel(east, north, zoom)
    x1, y1 = math.floor(left / 256), math.floor(top / 256)
    x2, y2 = math.ceil(right / 256) - 1, math.ceil(bottom / 256) - 1
    crop_left, crop_top = math.floor(left), math.floor(top)
    crop_right, crop_bottom = math.ceil(right), math.ceil(bottom)
    west2, north2 = inverse_world_pixel(crop_left, crop_top, zoom)
    east2, south2 = inverse_world_pixel(crop_right, crop_bottom, zoom)
    return {
        "bbox": bbox, "zoom": zoom,
        "tile_start": [x1, y1], "tile_end": [x2, y2],
        "tile_count": (x2 - x1 + 1) * (y2 - y1 + 1),
        "pixels": [crop_right - crop_left, crop_bottom - crop_top],
        "crop_global": [crop_left, crop_top, crop_right, crop_bottom],
        "kml_bounds": {"west": west2, "east": east2, "north": north2, "south": south2},
        "tile_source": TILE_SOURCES[source]["name"],
        "attribution": TILE_SOURCES[source]["attribution"],
    }


# 地図タイルをキャッシュから再利用するか、通信して取得する。
def fetch_tile(z, x, y, cache_dir, refresh=False, source="standard", optional=False):
    from PIL import Image  # Pillowはダウンロード処理実行時だけ必要

    if source not in TILE_SOURCES:
        raise ValueError(f"未対応の地図タイルです: {source}")
    source_info = TILE_SOURCES[source]
    tile = cache_dir / source / str(z) / str(x) / f"{y}.{source_info['extension']}"
    if tile.is_file() and not refresh:
        try:
            with Image.open(tile) as img:
                img.load()
                if img.size == (TILE_SIZE, TILE_SIZE):
                    return img.convert("RGBA")
        except (OSError, ValueError):
            print("キャッシュを再取得:", tile)
    url = source_info["url"].format(z=z, x=x, y=y)
    req = urllib.request.Request(
        url, headers={
            "User-Agent": "AT5MapBuilder/1.0",
            "Accept": "image/png,image/*;q=0.8",
        }
    )
    for attempt in range(2):
        try:
            try:
                with urllib.request.urlopen(req, timeout=25) as response:
                    data = response.read()
            except urllib.error.HTTPError as exc:
                # 湖沼図は整備された湖の範囲外ではタイルがないため透明で扱う。
                if optional and exc.code == 404:
                    result = Image.new("RGBA", (TILE_SIZE, TILE_SIZE), (0, 0, 0, 0))
                    tile.parent.mkdir(parents=True, exist_ok=True)
                    result.save(tile, format="PNG")
                    return result
                # USGSのキャッシュ地図には、特に海岸付近で未提供タイルがある。
                # その場合は親タイルの同じ領域を切り出して拡大し、範囲全体の
                # ビルドが404だけで失敗しないようにする。
                if source in ("usgs_imagery", "usgs_topo") and exc.code == 404 and z > 10:
                    parent = fetch_tile(
                        z - 1, x // 2, y // 2, cache_dir, refresh,
                        source=source,
                    )
                    left = (x % 2) * (TILE_SIZE // 2)
                    top = (y % 2) * (TILE_SIZE // 2)
                    result = parent.crop((left, top, left + TILE_SIZE // 2,
                                          top + TILE_SIZE // 2)).resize(
                                              (TILE_SIZE, TILE_SIZE),
                                              Image.Resampling.LANCZOS,
                                          )
                    tile.parent.mkdir(parents=True, exist_ok=True)
                    result.save(tile, format="PNG")
                    print(
                        f"USGSタイルなし。z{z-1}の親タイルから補完します: "
                        f"z{z}/x{x}/y{y}"
                    )
                    return result
                # 航空写真が未提供の場所は、プレビューと同じ標準地図で補う。
                if source == "aerial" and exc.code == 404:
                    print(f"航空写真タイルなし。標準地図で補います: z{z}/x{x}/y{y}")
                    result = fetch_tile(
                        z, x, y, cache_dir, refresh, source="standard"
                    )
                    tile.parent.mkdir(parents=True, exist_ok=True)
                    result.convert("RGB").save(tile, format="JPEG", quality=95)
                    return result
                raise
            with Image.open(io.BytesIO(data)) as img:
                img.load()
                if img.size != (TILE_SIZE, TILE_SIZE):
                    raise ValueError(f"画像サイズが不正: {img.size}")
                result = img.convert("RGBA")
            tile.parent.mkdir(parents=True, exist_ok=True)
            tile.write_bytes(data)
            time.sleep(0.15)  # 連続アクセスを抑える
            return result
        except (OSError, ValueError, urllib.error.URLError) as exc:
            if attempt:
                raise RuntimeError(f"地図タイルの取得に失敗: {url} ({exc})") from exc
            time.sleep(1.5)




