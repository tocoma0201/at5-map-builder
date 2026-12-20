"""提供元登録と共通ポリシー。地図固有の条件は各提供元モジュールに置く。"""
from . import gsi, usgs, nrcan, eox, manitoba, australia, argentina, uruguay

TILE_SOURCES = {}
REGIONS = {}
for provider in (gsi, usgs, nrcan, eox, manitoba, australia, argentina, uruguay):
    region = provider.REGION
    REGIONS[region["code"]] = region
    for source, info in provider.SOURCES.items():
        if source in TILE_SOURCES:
            raise ValueError(f"Duplicate map source: {source}")
        TILE_SOURCES[source] = {**info, "region": region["code"]}

BASE_MAPS = tuple(key for key, info in TILE_SOURCES.items() if "ui_label" in info)

def region_for(source):
    return REGIONS[TILE_SOURCES[source]["region"]]

def within_bounds(bbox, bounds, *, strict=False):
    south, west, north, east = bbox
    s, w, n, e = bounds
    if strict:
        return s <= south < north <= n and w <= west < east <= e
    return south >= s and west >= w and north <= n and east <= e

def plausible_area(source, bbox):
    region = region_for(source)
    return within_bounds(bbox, region["bounds"], strict=region.get("strict", False))

def validate_area(source, bbox, *, raster=False):
    region = region_for(source)
    if (not raster or region["validate_raster"]) and not plausible_area(source, bbox):
        raise ValueError(region.get("raster_error", region["error"]) if raster else region["error"])

def validate_raster(source, bbox, zoom):
    info = TILE_SOURCES[source]
    validate_area(source, bbox, raster=True)
    if "restricted_bounds" in info and not within_bounds(bbox, info["restricted_bounds"], strict=True):
        raise ValueError(info["restricted_error"])
    minimum, maximum = info.get("min_zoom", 10), info.get("max_zoom", 18)
    if not minimum <= zoom <= maximum:
        raise ValueError(f"{source} のズームレベルは {minimum}～{maximum} で指定してください")

def validate_ui_zoom(source, zoom):
    if zoom > TILE_SOURCES[source].get("max_zoom", 18):
        raise ValueError(TILE_SOURCES[source].get("ui_zoom_error", "出力ズームレベルが提供範囲外です"))

def intersects_tile(source, west, south, east, north):
    bounds = TILE_SOURCES[source].get("tile_bounds")
    if bounds is None:
        return True
    s,w,n,e = bounds
    return not (east < w or west > e or north < s or south > n)

def native_tile(source, zoom, x, y):
    native = min(zoom, TILE_SOURCES[source].get("native_zoom", zoom))
    return native, x >> (zoom-native), y >> (zoom-native)

def test_preset(source):
    """実機テスト用の初期値。呼び出し側で編集できる独立コピーを返す。"""
    from copy import deepcopy
    return deepcopy(TILE_SOURCES[source]["test_preset"])

def ui_configuration(test_mode=False):
    """JSON化可能な公開設定のみを生成（Pythonのレンダラー等を除く）。"""
    keys = ("ui_label", "preview", "overlay", "max_zoom", "ui_zoom_tip",
            "availability", "rights_confirmation", "restricted_bounds",
            "ui_restricted", "ui_confirm")
    if test_mode:
        keys += ("test_preset",)
    return {
        "regions": REGIONS,
        "maps": {
            source: {**{k: info[k] for k in keys if k in info},
                     "region": info["region"]}
            for source, info in sorted(TILE_SOURCES.items(), key=lambda p: p[1].get("ui_order", 999))
            if source in BASE_MAPS
        },
        "overlays": {k: v["preview"] for k, v in TILE_SOURCES.items() if k not in BASE_MAPS},
    }
