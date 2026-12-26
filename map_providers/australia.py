"""オーストラリアの地図提供元定義。"""
from copy import deepcopy
from .eox import SOURCES as EOX_SOURCES

REGION = {
    "code": "AU",
    "ui_label": {"ja": "オーストラリア", "en": "Australia"},
    "bounds": [-45, 112, -9, 154.5],
    "default_bbox": [-34.05, 151.0, -33.75, 151.35],
    "default_source": "au_topo",
    "reset": {"ja": "オーストラリアの初期範囲へ移動しました。", "en": "Moved to the default Australian area."},
    "mismatch": {"ja": "オーストラリア本土・タスマニア周辺の範囲を指定してください。",
                 "en": "Select an area around mainland Australia or Tasmania."},
    "error": "オーストラリア本土・タスマニア周辺の範囲を指定してください",
    "validate_raster": True,
    "strict": True,
}

GA_URL = "https://services.ga.gov.au/gis/rest/services/NationalBaseMap/MapServer"
GA_CREDIT = "© Commonwealth of Australia (Geoscience Australia) 2025; © OpenStreetMap contributors; CC BY 4.0; other data providers: " + GA_URL
EOX_CREDIT = ("EOxCloudless https://cloudless.eox.at by EOX IT Services GmbH "
              "(Contains modified Copernicus Sentinel data 2016 & 2017)")
TEST_BBOX = [-33.846, 151.245, -33.831, 151.265]

SOURCES = {
    "au_topo": {
        "name": "Geoscience Australia National Base Map",
        "url": GA_URL + "/export",
        "extension": "tile",
        "arcgis_export": True,
        "attribution": GA_CREDIT,
        "information_url": GA_URL,
        "ui_label": {"ja": "AU: GA / 地形図", "en": "AU: GA / Topographic map"},
        "cli_name": "Geoscience Australia 地形図",
        "notice_name": "AU: GA / National Base Map",
        "ui_order": 6,
        "native_zoom": 16,
        "parent_fallback": True,
        "availability": {
            "ja": "豪州本土・タスマニア周辺。ZL17は拡大のみ。水深等深線は未対応です。",
            "en": "Mainland Australia and Tasmania region. ZL17 is upscaled. Depth contours are not supported.",
        },
        "notices": [
            "CC BY 4.0: https://creativecommons.org/licenses/by/4.0/",
            "OpenStreetMap attribution: https://www.openstreetmap.org/copyright",
            "Geoscience Australia copyright and exclusions: https://www.ga.gov.au/copyright",
            "Full source credits and third-party materials: " + GA_URL,
            "Raster tiles resampled where needed and converted to AT5; not a nautical chart.",
        ],
        "preview": [{
            "url": GA_URL + "/export",
            "kind": "arcgis_export",
            "options": {"minZoom": 0, "maxZoom": 18, "maxNativeZoom": 16,
                        "noWrap": True, "bounds": [[-45, 112], [-9, 154.5]],
                        "attribution": GA_CREDIT},
        }],
        "test_preset": {"bbox": TEST_BBOX.copy(), "at5Prefix": "TestAUGA16",
                        "zoom": 16, "lakeContours": False},
    },
}

# 同じEOX 2016レイヤー、取得制限、ネイティブ解像度を再利用する。
# カナダ用の等深線・地域情報・テスト条件は持ち込まない。
satellite = deepcopy(EOX_SOURCES["ca_satellite"])
satellite.pop("overlay")
satellite.update(
    attribution=EOX_CREDIT,
    ui_label={"ja": "AU: EOX / 衛星画像（2016年）", "en": "AU: EOX / Satellite imagery (2016)"},
    notice_name="AU: EOX / Sentinel-2 2016",
    ui_order=7,
    availability={
        "ja": "豪州本土・タスマニア周辺。衛星画像は2016年・約10m解像度（ZL15以上は拡大のみ）。水深等深線は未対応です。",
        "en": "Mainland Australia and Tasmania region. Satellite imagery: 2016, about 10 m resolution (ZL15+ is upscaled). Depth contours are not supported.",
    },
    test_preset={"bbox": TEST_BBOX.copy(), "at5Prefix": "TestAUIMG16",
                 "zoom": 16, "lakeContours": False},
)
satellite["preview"][0]["options"].update(
    attribution=EOX_CREDIT, bounds=[[-45, 112], [-9, 154.5]],
)
satellite["notices"].append(
    "2016 imagery attribution and fair use: https://cloudless.eox.at/license-non-commercial; "
    "keep attribution visible in published screenshots and static media; do not redistribute raw tiles."
)
SOURCES["au_satellite"] = satellite
