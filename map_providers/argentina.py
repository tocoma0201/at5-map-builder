"""アルゼンチンの地図提供元定義（試験対応）。"""
from copy import deepcopy
from .australia import SOURCES as AU_SOURCES

REGION = {
    "code": "AR",
    "bounds": [-56, -74, -21, -52],
    "default_bbox": [-34.65, -58.49, -34.48, -58.30],
    "default_source": "ar_standard",
    "reset": {"ja": "アルゼンチンの初期範囲へ移動しました。", "en": "Moved to the default Argentine area."},
    "mismatch": {"ja": "アルゼンチン本土周辺の範囲を指定してください。", "en": "Select an area around mainland Argentina."},
    "error": "アルゼンチン本土周辺の範囲を指定してください",
    "validate_raster": True,
    "strict": True,
}
INFO = "https://www.ign.gob.ar/AreaServicios/Argenmap/Introduccion"
URL = "https://wms.ign.gob.ar/geoserver/gwc/service/tms/1.0.0/capabaseargenmap@EPSG%3A3857@png/{z}/{x}/{-y}.png"
CREDIT = "Instituto Geográfico Nacional (Argentina) / Argenmap; © OpenStreetMap contributors"
TEST_BBOX = [-34.606, -58.378, -34.591, -58.358]
BOUNDS = [[-56, -74], [-21, -52]]
SOURCES = {
    "ar_standard": {
        "name": "IGN Argentina Argenmap",
        "url": URL, "extension": "tile", "attribution": CREDIT,
        "information_url": INFO,
        "ui_label": {"ja": "AR: IGN / 標準地図（試験）", "en": "AR: IGN / Standard map (experimental)"},
        "cli_name": "IGN Argentina 標準地図",
        "notice_name": "AR: IGN / Argenmap",
        "ui_order": 8, "native_zoom": 16,
        "native_tile_limit": 1000,
        "native_tile_limit_error": "IGNのネイティブタイルは1000枚以内にしてください",
        "rights_confirmation": True,
        "rights_error": "IGN Argenmap requires verified download and offline conversion rights: --confirm-imagery-rights",
        "restricted_bounds": REGION["bounds"],
        "restricted_error": REGION["error"],
        "ui_restricted": REGION["mismatch"],
        "ui_confirm": {
            "ja": "IGNの地図を取得・AT5化してオフライン利用する許諾を確認済みですか？ 未確認ならキャンセルしてください。",
            "en": "Have you confirmed permission from IGN for downloading and offline AT5 conversion? Cancel if not verified.",
        },
        "availability": {
            "ja": "アルゼンチン本土周辺の試験対応。ZL17は拡大のみ。AT5化の利用許諾は要確認。水深等深線は未対応。",
            "en": "Experimental mainland Argentina coverage. ZL17 is upscaled. Confirm offline conversion rights. Depth contours are not supported.",
        },
        "notices": [
            "IGN Argenmap: " + INFO,
            "OpenStreetMap attribution: https://www.openstreetmap.org/copyright",
            "Offline download, conversion and redistribution rights for Argenmap tiles must be confirmed with IGN before use.",
            "Resampled where needed and converted to AT5; not a nautical chart.",
        ],
        "preview": [{"url": URL, "options": {"minZoom": 0, "maxZoom": 18,
                    "maxNativeZoom": 16, "noWrap": True, "bounds": BOUNDS, "attribution": CREDIT}}],
        "test_preset": {"bbox": TEST_BBOX.copy(), "at5Prefix": "TestARIGN16", "zoom": 16, "lakeContours": False},
    },
}
satellite = deepcopy(AU_SOURCES["au_satellite"])
satellite.update(
    ui_label={"ja": "AR: EOX / 衛星画像（2016年）", "en": "AR: EOX / Satellite imagery (2016)"},
    notice_name="AR: EOX / Sentinel-2 2016", ui_order=9,
    availability={"ja": "アルゼンチン本土周辺。約10m解像度（ZL15以上は拡大のみ）。水深等深線は未対応。",
                  "en": "Mainland Argentina region. About 10 m resolution (ZL15+ is upscaled). Depth contours are not supported."},
    test_preset={"bbox": TEST_BBOX.copy(), "at5Prefix": "TestARIMG16", "zoom": 16, "lakeContours": False},
)
satellite["preview"][0]["options"]["bounds"] = BOUNDS
SOURCES["ar_satellite"] = satellite
