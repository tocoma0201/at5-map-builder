"""カナダ共通の地域設定。"""

REGION = {'code': 'CA',
 'ui_label': {'ja': 'カナダ', 'en': 'Canada'},
 'bounds': [41, -141.5, 84, -52],
 'default_bbox': [50.214233, -96.158783, 50.423633, -95.727683],
 'default_source': 'cbmt',
 'reset': {'ja': 'カナダの初期範囲へ移動しました。', 'en': 'Moved to the default Canadian area.'},
 'mismatch': {'ja': 'カナダ周辺の範囲を指定してください。', 'en': 'Select an area around Canada.'},
 'error': 'CBMT地図はカナダ周辺の範囲を指定してください',
 'validate_raster': True,
 'strict': True}
