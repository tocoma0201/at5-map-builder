""" EOX の地図提供元定義。"""
from .canada import REGION

SOURCES = {'ca_satellite': {'name': 'EOxCloudless Sentinel-2 (2016)',
                  'url': 'https://tiles.maps.eox.at/wms',
                  'extension': 'tile',
                  'wms_layer': 's2cloudless_3857',
                  'attribution': 'EOxCloudless https://cloudless.eox.at by EOX IT Services GmbH (Contains '
                                 'modified Copernicus Sentinel data 2016)',
                  'information_url': 'https://cloudless.eox.at/documentation/faq',
                  'ui_label': {'ja': 'CA: EOX / 衛星画像（2016年）', 'en': 'CA: EOX / Satellite imagery (2016)'},
                  'cli_name': 'EOX衛星画像（2016年）',
                  'notice_name': 'CA: EOX / Sentinel-2 2016',
                  'ui_order': 3,
                  'wms_format': 'image/jpeg',
                  'native_zoom': 14,
                  'native_tile_limit': 1000,
                  'native_tile_limit_error': 'EOX衛星画像はサーバー負荷を抑えるためネイティブタイル1000枚以内にしてください',
                  'overlay': 'manitoba_contours',
                  'availability': {'ja': 'カナダの等深線はマニトバ州の調査済み湖沼のみ。未提供の水域は水深不明です。衛星画像は2016年・約10m解像度（ZL15以上は拡大のみ）です。',
                                   'en': 'Depth contours: surveyed lakes in Manitoba only. Missing contours '
                                         'mean unknown depth. Satellite imagery: 2016, about 10 m resolution '
                                         '(ZL15+ is upscaled).'},
                  'notices': ['CC BY 4.0: https://creativecommons.org/licenses/by/4.0/',
                              'Sentinel-2 imagery (2016, about 10 m): resampled and converted to AT5; no '
                              'additional native detail at ZL15–17.',
                              'Provider terms / attribution: https://cloudless.eox.at/documentation/faq'],
                  'preview': [{'url': 'https://tiles.maps.eox.at/wms',
                               'kind': 'wms',
                               'options': {'layers': 's2cloudless_3857',
                                           'version': '1.1.1',
                                           'format': 'image/jpeg',
                                           'transparent': False,
                                           'minZoom': 0,
                                           'maxZoom': 18,
                                           'noWrap': True,
                                           'maxNativeZoom': 14,
                                           'attribution': 'EOxCloudless https://cloudless.eox.at by EOX IT '
                                                          'Services GmbH (Contains modified Copernicus '
                                                          'Sentinel data 2016)'}}]}}

# 実機テスト用初期値（通常起動時には使用しない）。
SOURCES['ca_satellite']["test_preset"] = {
    "bbox": [50.403, -96.523, 50.416, -96.502], "at5Prefix": 'TestCAIMG16Lake',
    "zoom": 16, "lakeContours": True,
}
