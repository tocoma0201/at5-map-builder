# 実地図3エンジン比較：初回検証の取得・配布条件（2026-12-30）

- 今回の一回限りの対象：USGS Topo（既存テスト範囲、フロリダ州、ZL16、緯度24.92〜24.94／経度-80.64〜-80.62）。地図名 TestUSGS16。
- 公式利用条件：https://www.usgs.gov/faqs/what-are-terms-uselicensing-map-services-and-data-national-map
- 公式サービスの説明・出典：https://basemap.nationalmap.gov/arcgis/rest/services/USGSTopo/MapServer
- 公式出典案内：https://www.usgs.gov/information-policies-and-instructions/acknowledging-or-crediting-usgs
- 公式サービス説明では米国The National Mapとその他のパブリックドメインデータを使用。サービスの全出典を生成時のSOURCE_NOTICESに保持し、指定した小範囲だけを取得・変換し、試験用AT5を配布する。元タイル・第三者EXEは成果物に含めない。米国地形図以外の権利を承認するものではない。
- 生成元のPNG画素・座標を統一して3エンジンを比較する。Validatorが不合格の地図は出力から削除。実機検証は別途必要。
- 日本、カナダ、航空写真、アルゼンチンについては今回の公開ZIPの対象外。全地域・全サービスのライセンスの保証ではない。

English: This one-off test and resulting chart artifacts are limited to the existing USGS Topo Florida test preset, ZL16. The official service describes its underlying data as public domain; retain all source notices, no raw tiles or third-party executables in the artifacts. Other sources are not approved by this record. Test only, not for navigation. Device validation and native implementation license review remain separate gates.
