""" Natural Resources Canada の地図提供元定義。"""
from .canada import REGION

SOURCES = {'cbmt': {'name': 'Canada Basemap Transportation (CBMT)',
          'url': 'https://maps.geogratis.gc.ca/wms/CBMT',
          'extension': 'png',
          'attribution': 'Natural Resources Canada | Contains information licensed under the Open Government '
                         'Licence – Canada.',
          'information_url': 'https://open.canada.ca/data/en/dataset/296de17c-001c-4435-8f9a-f5acab632e85',
          'ui_label': {'ja': 'CA: NRCan / 標準地図', 'en': 'CA: NRCan / Standard map'},
          'cli_name': 'CBMT標準地図',
          'notice_name': 'CA: NRCan / CBMT',
          'ui_order': 2,
          'wms_layer': 'CBMT',
          'wms_format': 'image/png',
          'parent_fallback': True,
          'overlay': 'manitoba_contours',
          'availability': {'ja': 'カナダの等深線はマニトバ州の調査済み湖沼のみ。未提供の水域は水深不明です。衛星画像は2016年・約10m解像度（ZL15以上は拡大のみ）です。',
                           'en': 'Depth contours: surveyed lakes in Manitoba only. Missing contours mean '
                                 'unknown depth. Satellite imagery: 2016, about 10 m resolution (ZL15+ is '
                                 'upscaled).'},
          'notices': ['Open Government Licence – Canada: '
                      'https://open.canada.ca/en/open-government-licence-canada/'],
          'preview': [{'url': 'https://maps.geogratis.gc.ca/wms/CBMT',
                       'kind': 'wms',
                       'options': {'layers': 'CBMT',
                                   'version': '1.1.1',
                                   'format': 'image/png',
                                   'transparent': False,
                                   'minZoom': 0,
                                   'maxZoom': 18,
                                   'noWrap': True,
                                   'attribution': 'Natural Resources Canada | Contains information licensed '
                                                  'under the Open Government Licence – Canada.'}}]}}

# 実機テスト用初期値（通常起動時には使用しない）。
SOURCES['cbmt']["test_preset"] = {
    "bbox": [50.409, -96.5138, 50.4102, -96.5125], "at5Prefix": 'TestCBMT16Lake',
    "zoom": 16, "lakeContours": True,
}
