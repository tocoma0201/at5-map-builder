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
    "cbmt": {
        "name": "Canada Basemap Transportation (CBMT)",
        "url": "https://maps.geogratis.gc.ca/wms/CBMT",
        "extension": "png",
        "attribution": "Natural Resources Canada | Contains information licensed under the Open Government Licence – Canada.",
        "information_url": "https://open.canada.ca/data/en/dataset/296de17c-001c-4435-8f9a-f5acab632e85",
    },
    "ca_satellite": {
        "name": "EOxCloudless Sentinel-2 (2016)",
        "url": "https://tiles.maps.eox.at/wms",
        "extension": "tile",
        "wms_layer": "s2cloudless_3857",
        "attribution": "EOxCloudless https://cloudless.eox.at by EOX IT Services GmbH (Contains modified Copernicus Sentinel data 2016)",
        "information_url": "https://cloudless.eox.at/documentation/faq",
    },
    "manitoba_contours": {
        "name": "Manitoba Waterbody Contours",
        "url": "https://tiles.arcgis.com/tiles/mMUesHYPkXjaFGfS/arcgis/rest/services/Manitoba_Waterbody_Contours_VectorTile/VectorTileServer/tile/{z}/{y}/{x}.pbf",
        "extension": "png",
        "attribution": "Contains information from the Government of Manitoba, licensed under the OpenMB Information and Data Use License (Manitoba.ca/OpenMB)",
        "information_url": "https://open.canada.ca/data/en/dataset/2ad8ae90-3476-be20-0df0-ff2b540deeed",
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


# CBMT WMS: XYZの256px範囲をEPSG:3857のGetMapに変換する。
def tile_url(source, z, x, y):
    info = TILE_SOURCES[source]
    if source not in ("cbmt", "ca_satellite"):
        return info["url"].format(z=z, x=x, y=y)
    from urllib.parse import urlencode
    half = math.pi * 6378137
    step = 2 * half / (2 ** z)
    bbox = (-half + x * step, half - (y + 1) * step,
            -half + (x + 1) * step, half - y * step)
    return info["url"] + "?" + urlencode({
        "SERVICE": "WMS", "VERSION": "1.1.1", "REQUEST": "GetMap",
        "LAYERS": info.get("wms_layer", "CBMT"), "STYLES": "", "SRS": "EPSG:3857",
        "BBOX": ",".join(f"{v:.9f}" for v in bbox),
        "WIDTH": TILE_SIZE, "HEIGHT": TILE_SIZE, "FORMAT": "image/jpeg" if source == "ca_satellite" else "image/png",
        "TRANSPARENT": "FALSE",
    })


# 地図タイルをキャッシュから再利用するか、通信して取得する。
def fetch_tile(z, x, y, cache_dir, refresh=False, source="standard",
               optional=False, trace=None):
    """404の扱いをソースごとに分ける。合成した代替タイルはキャッシュしない。"""
    from PIL import Image

    if source not in TILE_SOURCES:
        raise ValueError(f"未対応の地図タイルです: {source}")
    info = TILE_SOURCES[source]
    if source == "manitoba_contours":
        west, north = inverse_world_pixel(x*TILE_SIZE, y*TILE_SIZE, z)
        east, south = inverse_world_pixel((x+1)*TILE_SIZE, (y+1)*TILE_SIZE, z)
        if east < -102 or west > -88 or north < 49 or south > 60:
            if trace is not None:
                trace["kind"] = "optional_missing"
            return Image.new("RGBA", (TILE_SIZE, TILE_SIZE))
    # 衛星画像はネイティブ上限ZL14までを取得し、以降は画像拡大のみ。
    if source == "ca_satellite" and z > 14:
        shift = z - 14
        parent = fetch_tile(14, x >> shift, y >> shift, cache_dir, refresh,
                            source=source)
        side = TILE_SIZE // (1 << shift)
        left = (x % (1 << shift)) * side
        top = (y % (1 << shift)) * side
        if trace is not None:
            trace.update(kind="parent", effective_zoom=14)
        return parent.crop((left, top, left + side, top + side)).resize(
            (TILE_SIZE, TILE_SIZE), Image.Resampling.LANCZOS)
    tile = cache_dir / source / str(z) / str(x) / f"{y}.{info['extension']}"

    # 旧版で作った補完キャッシュの識別はできない。再検査には --refresh を使う。
    if tile.is_file() and not refresh:
        try:
            with Image.open(tile) as img:
                img.load()
                if img.size == (TILE_SIZE, TILE_SIZE):
                    result = img.convert("RGBA")
                    if source == "manitoba_contours" and not result.getbbox() and trace is not None:
                        trace["kind"] = "optional_missing"
                    return result
        except (OSError, ValueError):
            print("キャッシュを再取得:", tile)

    url = tile_url(source, z, x, y)
    req = urllib.request.Request(
        url, headers={"User-Agent": "AT5MapBuilder/1.0",
                      "Accept": "image/png,image/jpeg,image/*;q=0.8"}
    )
    for attempt in range(2):
        try:
            try:
                with urllib.request.urlopen(req, timeout=25) as response:
                    data = response.read()
            except urllib.error.HTTPError as exc:
                if exc.code == 404:
                    if optional:
                        if trace is not None:
                            trace["kind"] = "optional_missing"
                        return Image.new("RGBA", (TILE_SIZE, TILE_SIZE), (0, 0, 0, 0))
                    if source == "aerial":
                        if trace is not None:
                            trace["kind"] = "alternate_source"
                            trace["substitute"] = "standard"
                        return fetch_tile(z, x, y, cache_dir, refresh, source="standard")
                    if source in ("standard", "usgs_topo", "usgs_imagery", "cbmt") and z > 10:
                        if trace is not None:
                            trace["kind"] = "parent"
                            trace["effective_zoom"] = min(
                                trace.get("effective_zoom", z), z - 1)
                        parent = fetch_tile(z - 1, x // 2, y // 2, cache_dir,
                                            refresh, source=source, trace=trace)
                        left = (x % 2) * (TILE_SIZE // 2)
                        top = (y % 2) * (TILE_SIZE // 2)
                        return parent.crop(
                            (left, top, left + TILE_SIZE // 2, top + TILE_SIZE // 2)
                        ).resize((TILE_SIZE, TILE_SIZE), Image.Resampling.LANCZOS)
                raise
            if source == "manitoba_contours":
                from manitoba_contours import render
                try:
                    result = render(data)
                except (IndexError, StopIteration, KeyError, ValueError, OSError, RuntimeError) as exc:
                    raise ValueError("Invalid Manitoba vector tile") from exc
                if not result.getbbox() and trace is not None:
                    trace["kind"] = "optional_missing"
                tile.parent.mkdir(parents=True, exist_ok=True)
                import tempfile
                with tempfile.NamedTemporaryFile(dir=tile.parent, suffix=".png", delete=False) as tmp:
                    temporary = Path(tmp.name)
                try:
                    result.save(temporary, format="PNG")
                    temporary.replace(tile)
                finally:
                    temporary.unlink(missing_ok=True)
                time.sleep(0.15)
                return result
            with Image.open(io.BytesIO(data)) as img:
                img.load()
                if img.size != (TILE_SIZE, TILE_SIZE):
                    raise ValueError(f"画像サイズが不正: {img.size}")
                result = img.convert("RGBA")
            tile.parent.mkdir(parents=True, exist_ok=True)
            tile.write_bytes(data)
            time.sleep(0.15)
            return result
        except (OSError, ValueError, urllib.error.URLError) as exc:
            if attempt:
                raise RuntimeError(
                    f"地図タイル取得失敗: {source} z{z}/x{x}/y{y} "
                    f"({url}, {exc})"
                ) from exc
            time.sleep(1.5)
