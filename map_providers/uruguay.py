"""ウルグアイIDEの地図提供元定義（試験対応）。"""

REGION = {
    "code": "UY",
    "ui_label": {"ja": "ウルグアイ", "en": "Uruguay"},
    "bounds": [-36, -59, -30, -53],
    "default_bbox": [-34.94, -56.20, -34.90, -56.16],
    "default_source": "uy_standard",
    "reset": {"ja": "ウルグアイの初期範囲へ移動しました。", "en": "Moved to the default Uruguayan area."},
    "mismatch": {"ja": "ウルグアイ周辺の範囲を指定してください。", "en": "Select an area around Uruguay."},
    "error": "ウルグアイ周辺の範囲を指定してください",
    "validate_raster": True,
    "strict": True,
}
INFO = "https://www.gub.uy/infraestructura-datos-espaciales/geoservicios-ide-uruguay"
LICENSE = "https://www.gub.uy/agencia-reguladora-compras-estatales/datos-y-estadisticas/datos/licencia-datos-abiertos"
BASE_URL = ("https://mapas.ide.uy/geoserver-vectorial/gwc/service/wmts/rest/"
            "capa_base_ideuy_ideuy/default/EPSG:3857/EPSG:3857:{z}/{y}/{x}?format=image/png")
IMAGE_URL = ("https://mapas.ide.uy/geoserver-raster/gwc/service/wmts/rest/"
             "ortofotos:ORTOFOTOS_2019/raster/EPSG:3857/EPSG:3857:{z}/{y}/{x}?format=image/jpeg")
TEST_BBOX = [-34.925, -56.19, -34.910, -56.17]
BOUNDS = [[-36, -59], [-30, -53]]

def source(name, url, label, order, prefix, native, availability):
    credit = "IDE Uruguay / " + name + " — Licencia de Datos Abiertos – Uruguay"
    options = {"minZoom": 0, "maxZoom": 18, "maxNativeZoom": native,
               "noWrap": True, "bounds": BOUNDS, "attribution": credit}
    preview = {"url": url, "options": options}
    info = {
        "name": name, "url": url, "extension": "tile", "attribution": credit,
        "information_url": INFO, "ui_label": label, "cli_name": label["ja"],
        "notice_name": "UY: IDE / " + name, "ui_order": order, "native_zoom": native,
        "native_tile_limit": 1000, "native_tile_limit_error": "IDE Uruguayのネイティブタイルは1000枚以内にしてください",
        "availability": availability, "preview": [preview],
        "notices": ["Licencia de Datos Abiertos – Uruguay: " + LICENSE,
                    "Source and dataset: IDE Uruguay / " + name + " — " + INFO,
                    "Do not bulk-download; verify local service limits. Coverage is not guaranteed outside Uruguay.",
                    "Raster tiles resampled where needed and converted to AT5; not a nautical chart."],
        "test_preset": {"bbox": TEST_BBOX.copy(), "at5Prefix": prefix, "zoom": 16, "lakeContours": False},
    }
    return info

SOURCES = {
    "uy_standard": source("Capa base IDEuy", BASE_URL,
        {"ja": "UY: IDE / 標準地図（試験）", "en": "UY: IDE / Standard map (experimental)"},
        10, "TestUYIDE16", 16, {"ja": "ウルグアイ周辺。ZL17は拡大のみ。国外の地図・水深等深線は未対応。",
                                "en": "Uruguay region. ZL17 is upscaled. Coverage outside Uruguay and depth contours are not supported."}),
    "uy_imagery": source("Mosaico Nacional-Urbano 2017-2018", IMAGE_URL,
        {"ja": "UY: IDE / 航空写真（2017–2018年）", "en": "UY: IDE / Aerial imagery (2017–2018)"},
        11, "TestUYIMG16", 17, {"ja": "ウルグアイ全国32cm、市街地10cmの元画像。出力はZL17までの詳細。国外・水域は未撮影箇所あり。等深線未対応。",
                                "en": "Uruguay national 32 cm / urban 10 cm source imagery. Output detail up to ZL17. Coverage gaps outside Uruguay and over water; no depth contours."}),
}
