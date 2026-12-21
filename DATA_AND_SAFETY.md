# 地図データの権利・安全に関する案内

English: [DATA_AND_SAFETY.en.md](./DATA_AND_SAFETY.en.md)

この案内は、データの利用許諾や法令上の手続きが不要であることを保証するものではありません。地図ソース、地域、タイル、利用方法によって適用条件が異なります。生成地図を配布・公開する前に、利用者自身で最新の公式条件を確認してください。

## 出典と利用条件

### アルゼンチン：IGN標準地図・EOX衛星画像

- IGN ArgenmapはWeb・GIS向けの無料地図サービスです。[IGNの公開データ利用規約](https://www.ign.gob.ar/descargas/tyc3.html)は、原情報の意味を損なわない範囲での二次利用を認めています。出典・利用条件・入手可能な元データの更新日やメタデータを保持し、元データの無償共有条件を守り、IGNの承認・推奨を示唆しないでください。タイル固有のオフライン取得・AT5変換条件について個別許諾を得たわけではなく、試験対応として公開条件に沿う範囲で利用してください。変換前にUIで条件の確認を求めます（CLI: `--confirm-imagery-rights`）。旧サービス資料には利用時の連絡案内もあり、必要に応じてIGN（argenmap@ign.gob.ar）に確認してください。
- [IGN Argenmap](https://www.ign.gob.ar/AreaServicios/Argenmap/Introduccion)・[OpenStreetMap出典・利用条件](https://www.openstreetmap.org/copyright)を参照し、出典を保持してください。
- EOX衛星画像は既存の2016年レイヤー（CC BY 4.0）と同じです。約10m解像度であり、拡大しても細部は増えません。

### ウルグアイ：IDE標準地図・航空写真

- [IDE Uruguayの地理サービス](https://www.gub.uy/infraestructura-datos-espaciales/geoservicios-ide-uruguay)のCapa base IDEuyおよびORTOFOTOS_2019（2017–2018年撮影）を使用します。
- [ウルグアイのオープンデータライセンス](https://www.gub.uy/agencia-reguladora-compras-estatales/datos-y-estadisticas/datos/licencia-datos-abiertos)を参照し、個別データの条件・第三者権利・サービスの取得制限を確認してください。出典と加工内容を明示し、大量取得を避けてください。
- 両国とも等深線は未実装です。ラプラタ川のFREPLATA等の水深データは、利用条件・測量範囲・精度を確認してから別途検討します。

### オーストラリア：地形図・衛星画像

- Geoscience AustraliaのNational Base Map（2025年版）はサービス情報でCC BY 4.0と明記されています。OpenStreetMapなど第三者のデータも含みます。サービスに記載された全出典と個別の権利・除外条件を確認し、出典記録と改変・AT5変換の記録を保持してください。
- EOXはカナダと同じ2016年版（CC BY 4.0）のみを使います。約10mの元画像を拡大しても詳細は増えません。元タイルの再配布・大量取得を避け、公開画像には出典を表示してください。
- 現時点では水深等深線は提供しません。AusSeabedの水深データは調査範囲・解像度・ライセンスが製品ごとに異なるため、別途検証します。

- [National Base Map（公式サービス・全出典）](https://services.ga.gov.au/gis/rest/services/NationalBaseMap/MapServer)
- [Geoscience Australiaの著作権・除外事項](https://www.ga.gov.au/copyright)
- [OpenStreetMapの出典・ライセンス](https://www.openstreetmap.org/copyright)
- [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)
- [EOXの利用条件](https://cloudless.eox.at/documentation/faq)
- [AusSeabedデータポータル](https://www.ausseabed.gov.au/data)

### カナダ：CBMT標準地図

Natural Resources CanadaのCanada Basemap Transportation（CBMT）をWMSで取得します。公式カタログのライセンスはOpen Government Licence – Canadaです。出典表示を保持し、第三者の権利などライセンス対象外の情報にも注意してください。航海用海図や水深図ではありません。

- [CBMT公式カタログ](https://open.canada.ca/data/en/dataset/296de17c-001c-4435-8f9a-f5acab632e85)
- [Open Government Licence – Canada](https://open.canada.ca/en/open-government-licence-canada/)

### カナダ：衛星画像・マニトバ州の水深等深線

- EOxCloudlessの2016年版（Sentinel-2、約10m）を使用します。この版はCC BY 4.0です。出典を保持し、AT5への拡大・変換を明示してください。スクリーンショット等を公開する際は画像に出典を表示してください。元タイルの生データ再配布・大量取得は避け、提供元のFair Use方針を守ってください。2018年以降の別ライセンスの画像は使用しません。
- マニトバ州のWaterbody ContoursはOpenMB Information and Data Use Licenseで公開されています。州政府の出典表記を保持し、第三者の権利など除外事項を確認してください。調査済み湖沼のみで、等深線のない水域は水深不明です。航行には使用しないでください。
- 高解像度航空写真のImageryRGBは利用条件・提供範囲未確認のため採用していません。

- [EOXの利用条件・出典表示](https://cloudless.eox.at/documentation/faq)
- [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)
- [Manitoba Waterbody Contours公式カタログ](https://open.canada.ca/data/en/dataset/2ad8ae90-3476-be20-0df0-ff2b540deeed)
- [OpenMBライセンス](https://www.gov.mb.ca/asset_library/en/legal/OpenMB-Information-Data-Use-Licence.pdf)

### 米国：USGS地形図

本ツールのUSGS地形図は、USGS The National Mapの **USGS Topo** タイルサービスを利用します。サービスは境界、地名、交通網、等高線、水系、土地被覆、陰影起伏、海底地形などを含む複数のデータを組み合わせています。出典記録にはサービスの著作権表示を記録します。USGSの案内ではThe National Mapのサービス・データはパブリックドメインとされていますが、サービスの出典表示には複数の連邦機関・データ提供元が列挙されています。地図の再配布・公開前に、対象地域と利用方法に適用される最新条件を確認してください。

- [USGS Topo サービス情報・著作権表示](https://basemap.nationalmap.gov/arcgis/rest/services/USGSTopo/MapServer)
- [USGSによるベースマップサービスの説明](https://www.usgs.gov/faqs/what-are-base-map-services-or-urls-used-national-map)
- [The National Map の利用条件・ライセンス](https://www.usgs.gov/faqs/what-are-terms-uselicensing-map-services-and-data-national-map)

### 米国：USGS航空写真

本ツールのUSGS航空写真は、USGS The National Map の **USGS Imagery Only** タイルサービスを利用します。サービスの出典表示は「USDA, USGS The National Map: Orthoimagery」です。The National Mapのサービス・データはパブリックドメインで利用でき、USGSは派生製品やデータにも出典を記載するよう求めています。ただし、タイルサービスは複数の画像ソースを含みます。公式説明では、米国本土の大部分はNAIP画像、アラスカはSPOT画像とされ、アラスカ画像にはライセンス上の制約が記載されています。したがって、本ツールの出典表示だけで、全地域・全タイルの条件確認が完了したとはみなせません。

- [USGS Imagery Only サービス情報・出典表示](https://basemap.nationalmap.gov/arcgis/rest/services/USGSImageryOnly/MapServer)
- [The National Map の利用条件・ライセンス](https://www.usgs.gov/faqs/what-are-terms-uselicensing-map-services-and-data-national-map)
- [USGS画像ソース・提供条件（サービス情報）](https://basemap.nationalmap.gov/arcgis/rest/services/USGSImageryOnly/MapServer)
- [USGSの出典表記案内](https://www.usgs.gov/information-policies-and-instructions/acknowledging-or-crediting-usgs)

### 日本：国土地理院タイル

標準地図、全国最新写真（シームレス）、湖沼図は、タイルごとに利用条件が異なる場合があります。基本測量成果に該当するタイルでは測量法上の申請が必要な場合があり、第三者が権利を持つタイルには個別の条件が適用されることがあります。

- [地理院タイル一覧・個別の出典と利用条件](https://maps.gsi.go.jp/development/ichiran.html)
- [地理院タイル利用上の注意](https://www.gsi.go.jp/kikakuchousei/kikakuchousei40182.html)
- [国土地理院・地図の利用手続](https://www.gsi.go.jp/LAW/2930-index.html)

### 米国向け公開範囲と第三者データ

ツールのソースコードの配布と、取得・変換した地図データの再配布は別です。USGS Topoのサービス説明はパブリックドメインのデータを合成すると明記しています。航空写真は米国本土のNAIPが主ですが、提携先の画像も含まれ、アラスカのSPOT画像には制約があります。第三者画像の権利が確認できない地域では、取得・変換・再配布に先立ち条件を確認してください。全米・全タイルの利用許諾を確認したものではありません。

USGS Topoは正式対応とします。USGS Imagery Onlyは試験対応で、生成範囲を南北緯24～50度（北緯）、西経125～66度の矩形内に限定します（余白を含む）。この矩形は米国本土の国境やNAIPの提供範囲を厳密に示すものではありません。アラスカ等は生成対象外です。航空写真の取得・変換前に、対象範囲と補完に使われる画像の権利を確認してください。UIでは実行時に確認を求め、CLIでは確認済みの場合のみ `--confirm-imagery-rights` を指定します。確認できない場合は地形図を使用してください。確認操作は許諾の証明ではありません。

## 生成地図に同梱する出典記録

ビルドでコピーしたAT5と同じフォルダーに、`<地図名>_SOURCE_NOTICES.txt`（地図名を指定しない場合は背景地図・ズーム・範囲を含む名前）を保存します。ファイルには、選択した背景地図と重ねた湖沼図の出典、公式情報へのリンク、範囲、出力ズーム、ビルド日時を記録します。ビルド日時は画像の撮影日やデータ更新日を示すものではありません。これは出典の記録であって、利用許諾や法令上の手続きが完了した証明ではありません。地図名を変えて複数の地図を作る場合は、それぞれの記録ファイルも保持してください。

データ提供元の規約、出典表示要件、測量法その他の法令は変更されることがあります。出典記録にあるリンク先を、生成地図を使う時点でも確認してください。本ツールのソース表示は、出典表示の要件を満たす保証ではありません。

## 安全性と責任

生成地図は正式な航海用海図ではありません。位置、海岸線、水深、障害物、網羅性、最新性、魚探機器との適合性を保証しません。利用者は生成地図と機器上の表示を自ら確認し、現地情報・正式な海図・機器の説明書を参照したうえで利用方法や航行を判断してください。

本ツールおよび生成地図は現状有姿で提供され、正確性・完全性・特定目的への適合性を保証しません。適用法令で認められる範囲で、提供者は生成地図の利用または利用不能から生じる損害について責任を負いません。この記載は、適用法令により制限できない責任を除外するものではありません。免責文だけで、すべての法域における法的責任を排除できるとは限りません。
