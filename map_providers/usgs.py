"""US の地図提供元定義。"""

REGION = {'code': 'US',
 'ui_label': {'ja': 'アメリカ合衆国', 'en': 'United States'},
 'bounds': [18, -180, 72, -60],
 'default_bbox': [38.9, -77.15, 39.1, -76.85],
 'default_source': 'usgs_imagery',
 'reset': {'ja': '保存範囲がUSGS地図の表示位置と合わないため、米国内の初期範囲へ移動しました。',
           'en': 'The saved area did not match the USGS map view. Moved to the default U.S. area.'},
 'mismatch': {'ja': '選択範囲の座標が米国の範囲外です。USGS地図の表示位置を確認してください。',
              'en': 'The selected coordinates are outside the U.S. area. Check the USGS map position.'},
 'error': 'USGS地図の範囲と座標が一致しません。地図上の選択範囲を確認してください',
 'validate_raster': True,
 'raster_error': 'USGS地図の範囲と座標が一致しません。地図上の選択範囲と南・西・北・東の座標を確認してください',
 'warning_bounds': [24, -125, 50, -66],
 'warning': {'ja': '米国本土以外を含む範囲です。USGSの地図タイルは地域・ズームにより内容や提供状況が異なり、取得できない場合があります。', 'en': 'This area extends beyond the contiguous United States. USGS tile coverage and detail vary by region and zoom level, and some tiles may be unavailable.'}}

SOURCES = {'usgs_imagery': {'name': 'USGS Imagery Only',
                  'url': 'https://basemap.nationalmap.gov/arcgis/rest/services/USGSImageryOnly/MapServer/tile/{z}/{y}/{x}',
                  'extension': 'tile',
                  'attribution': 'USDA, USGS The National Map: Orthoimagery',
                  'information_url': 'https://basemap.nationalmap.gov/arcgis/rest/services/USGSImageryOnly/MapServer',
                  'ui_label': {'ja': 'US: USGS / 航空写真', 'en': 'US: USGS / Aerial imagery'},
                  'cli_name': 'USGS航空写真',
                  'notice_name': 'US: USGS / 航空写真',
                  'ui_order': 5,
                  'parent_fallback': True,
                  'legacy_raster_overlay': 'lake_contours',
                  'max_zoom': 16,
                  'rights_confirmation': True,
                  'restricted_bounds': [24, -125, 50, -66],
                  'restricted_error': 'USGS航空写真は米国本土周辺の限定範囲のみ対応します / USGS imagery is restricted to the '
                                      'contiguous-US bounding region',
                  'rights_error': 'USGS imagery requires verified source rights: --confirm-imagery-rights',
                  'ui_zoom_error': 'USGS航空写真の出力ズームレベルはZL15またはZL16です',
                  'ui_zoom_tip': {'ja': ' USGS航空写真はZL16までです。ZL17のタイルを取得できない地域があるため選択できません。',
                                  'en': ' USGS imagery supports up to ZL16. ZL17 is unavailable because '
                                        'tiles may not exist in some areas.'},
                  'ui_restricted': {'ja': 'USGS航空写真は米国本土周辺の限定範囲のみ対応します。',
                                    'en': 'USGS imagery is restricted to the contiguous-US bounding region.'},
                  'ui_confirm': {'ja': '選択範囲の航空写真について取得・変換の権利を確認済みですか？ 未確認の場合はキャンセルしてください。',
                                 'en': 'Have you verified the rights to download and convert imagery for '
                                       'this area? Cancel if not verified.'},
                  'notices': ['Map services and data available from U.S. Geological Survey, National '
                              'Geospatial Program.',
                              'USGS terms: '
                              'https://www.usgs.gov/faqs/what-are-terms-uselicensing-map-services-and-data-national-map',
                              'USGS credit guidance: '
                              'https://www.usgs.gov/information-policies-and-instructions/acknowledging-or-crediting-usgs',
                              'Imagery coverage and source-specific restrictions: '
                              'https://basemap.nationalmap.gov/arcgis/rest/services/USGSImageryOnly/MapServer'],
                  'preview': [{'url': 'https://basemap.nationalmap.gov/arcgis/rest/services/USGSImageryOnly/MapServer/tile/{z}/{y}/{x}',
                               'options': {'minZoom': 0,
                                           'maxZoom': 18,
                                           'maxNativeZoom': 16,
                                           'noWrap': True,
                                           'bounds': [[24, -125], [50, -66]],
                                           'attribution': 'USDA, USGS The National Map: Orthoimagery'}}]},
 'usgs_topo': {'name': 'USGS Topo',
               'url': 'https://basemap.nationalmap.gov/arcgis/rest/services/USGSTopo/MapServer/tile/{z}/{y}/{x}',
               'extension': 'tile',
               'attribution': 'USGS The National Map: National Boundaries Dataset, 3DEP Elevation Program, '
                              'Geographic Names Information System, National Hydrography Dataset, National '
                              'Land Cover Database, National Structures Dataset, and National Transportation '
                              'Dataset; USGS Global Ecosystems; U.S. Census Bureau TIGER/Line data; USFS '
                              'Road data; Natural Earth Data; U.S. Department of State HIU; NOAA National '
                              'Centers for Environmental Information.',
               'information_url': 'https://basemap.nationalmap.gov/arcgis/rest/services/USGSTopo/MapServer',
               'ui_label': {'ja': 'US: USGS / 地形図', 'en': 'US: USGS / Topographic map'},
               'cli_name': 'USGS地形図',
               'notice_name': 'US: USGS / 地形図',
               'ui_order': 4,
               'parent_fallback': True,
                  'legacy_raster_overlay': 'lake_contours',
               'notices': ['Map services and data available from U.S. Geological Survey, National Geospatial '
                           'Program.',
                           'USGS terms: '
                           'https://www.usgs.gov/faqs/what-are-terms-uselicensing-map-services-and-data-national-map',
                           'USGS credit guidance: '
                           'https://www.usgs.gov/information-policies-and-instructions/acknowledging-or-crediting-usgs'],
               'preview': [{'url': 'https://basemap.nationalmap.gov/arcgis/rest/services/USGSTopo/MapServer/tile/{z}/{y}/{x}',
                            'options': {'minZoom': 0,
                                        'maxZoom': 18,
                                        'maxNativeZoom': 18,
                                        'noWrap': True,
                                        'bounds': [[18, -180], [72, -60]],
                                        'attribution': 'USGS The National Map: National Boundaries Dataset, '
                                                       '3DEP Elevation Program, Geographic Names Information '
                                                       'System, National Hydrography Dataset, National Land '
                                                       'Cover Database, National Structures Dataset, and '
                                                       'National Transportation Dataset; USGS Global '
                                                       'Ecosystems; U.S. Census Bureau TIGER/Line data; USFS '
                                                       'Road data; Natural Earth Data; U.S. Department of '
                                                       'State HIU; NOAA National Centers for Environmental '
                                                       'Information.'}}]}}

# 実機テスト用初期値（通常起動時には使用しない）。
SOURCES['usgs_imagery']["test_preset"] = {
    "bbox": [24.92, -80.64, 24.94, -80.62], "at5Prefix": 'TestUSGS16IMG',
    "zoom": 16, "lakeContours": False,
}
SOURCES['usgs_topo']["test_preset"] = {
    "bbox": [24.92, -80.64, 24.94, -80.62], "at5Prefix": 'TestUSGS16',
    "zoom": 16, "lakeContours": False,
}
