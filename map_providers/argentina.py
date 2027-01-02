"""アルゼンチンの地図提供元定義（試験対応）。"""
from copy import deepcopy
from .australia import SOURCES as AU_SOURCES

REGION = {
    "code": "AR",
    "ui_label": {"ja": "アルゼンチン", "en": "Argentina"},
    "bounds": [-56, -74, -21, -52],
    "default_bbox": [-34.62, -58.39, -34.58, -58.35],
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
        "rights_error": "Confirm the applicable IGN Argenmap terms before download and offline conversion: --confirm-imagery-rights",
        "restricted_bounds": REGION["bounds"],
        "restricted_error": REGION["error"],
        "ui_restricted": REGION["mismatch"],
        "ui_confirm": {
            "ja": "IGNの公開利用条件と対象範囲の取得・AT5変換条件を確認しましたか？ 条件を満たせない場合はキャンセルしてください。",
            "en": "Have you reviewed the applicable IGN terms for downloading and offline AT5 conversion? Cancel if you cannot comply.",
        },
        "availability": {
            "ja": "アルゼンチン本土周辺の試験対応。ZL17は拡大のみ。AT5化の利用条件は要確認。水深等深線は未対応。",
            "en": "Experimental mainland Argentina coverage. ZL17 is upscaled. Review applicable offline conversion terms. Depth contours are not supported.",
        },
        "notices": [
            "IGN Argenmap: " + INFO,
            "OpenStreetMap attribution: https://www.openstreetmap.org/copyright",
            "IGN data licensing policy: https://www.ign.gob.ar/descargas/tyc3.html",
            "Review applicable tile service terms and retain source credits and available original data dates/metadata. No individual IGN approval is claimed.",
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
