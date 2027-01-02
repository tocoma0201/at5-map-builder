# AT5地図作成続き、その3 → その4

更新日：2026-12-31 JST

最新の実機確認・3エンジン対応状況は末尾の2026-12-31記録を参照。以下の12月30日の作業経過は履歴として残す。

## 作業開始時に確認すること

- リポジトリ：tocoma0201/at5-map-builder。
- 作業ブランチは **test/imc-sb-device-maps**。今回も開発方針により同じブランチで実施。開発者の明示承認前に改名・developマージ・main反映・リリース・VERSION更新をしない。
- ローカル航空写真対応の開始時点のコミット：5a45c0fc00c4b0c7449e01af6f42b8ebdf43296f。最新コミットはブランチから確認する。未コミット変更を消さない。
- 日本語コミット・日本語コメント、日英UIとユーザー文書を維持。通常の作業はChatGPT Webから。必要時のみWindowsのCodexで大容量実データの検証を依頼する。
- 公開版 v0.6.0。開発ブランチでは内製Python既定、IMC/SeaBathy任意。内製ValidatorとViewerを使用。実機確認済みの2エンジン名は通常表記に更新済み。

## 実機確認・3エンジン比較の残件（12月30日時点）

[比較結果](AT5_ENGINE_COMPARISON_RESULT.md)、[合格基準](AT5_ENGINE_ACCEPTANCE.md)、[ライセンスレビュー](AT5_LICENSE_REVIEW.md)を参照。USGS Topoの同一元PNGでSeaBathy/内製は合格、IMCは240秒タイムアウトで未完。Elite Ti2実機は未確認。公開前の比較は代表ケース・エンジン変更時等に行い、通常の地図生成では内製Validatorによる自動検証を行う。Viewer/Validatorは機器互換性を保証しない。
比較ZIPのActions成果物は上記比較文書のリンク、期限2027-01-06 JST。地図名接頭辞が同じセットをSDで混在させない。

## 利用者要望（ローカル写真）

新規オンライン配信元の追加ではなく、ローカルフォルダーの航空写真から任意範囲をAT5化。特定地域限定にしない。
提供された原画像は検証専用。外部送信・Git登録・公開再配布しない。複数GB規模のGeoTIFF（内部UTM座標、8bit RGB+Undefined、外部TFW矛盾）とMrSIDを別々に検証する。第四バンドはαと断定しない。MrSIDのGDALドライバーは未導入で実復号未確認。

## 今回追加した機能

- local_imagery.py：内部GeoTIFF地理情報、RGB/明示α/マスク/NoData、Web Mercator再投影、チャンク単位のモザイクとプレビュー。MrSID混在は明示拒否。
- build_map_raster.py / build_at5_map.py：既存PNG/KML/PGW→各AT5変換経路へ接続。ローカル入力のキャッシュ分離。透明・欠落は黒に合成し、要求範囲に有効画素がない場合は中止。
- at5_map_builder_ui.py：通常モードにローカル航空写真、フォルダー選択、プレビュー、出典、権利確認。既存背景地図と国選択、既存テストモードは維持。
- at5_validator.py：ローカル有効画素からの追加サンプル比較。
- setup.ps1 -LocalImagery、requirements-local-imagery.txt、test_local_imagery.py、Linux回帰CI、既存Windows smoke testへの人工GeoTIFF比較追加、日英操作文書を追加。
- 人工GeoTIFFでUTM、TFW矛盾、第4バンド、独立マスクとAlphaの併用、外部マスク変更検出、欠落、内製AT5生成・検証を試験。提供された実データ、Windows UI、IMCローカル入力、実機は未確認。SeaBathy人工GeoTIFF比較はWindows smoke testで合格。

## 12月30日時点の予定（履歴）

1. PCでブランチを更新し、`powershell -ExecutionPolicy Bypass -File .\setup.ps1 -LocalImagery` を実行する。GeoTIFFだけのフォルダーを指定してプレビューする。ZL17の小範囲を内製Pythonで空のPCフォルダーに生成。Validator/Viewer、実際の位置、黒余白、速度、ピークRAM、一時ファイル容量を確認。大容量プレビューの速度も確認。
2. 同一元画像でIMC/SeaBathyのローカル入力比較。IMCタイムアウト解消。必要に応じて改善し回帰テスト。
3. 実機確認の時間が取れたらElite Ti2実機で既存比較データとローカル地図を確認。実機互換性を判定するまでは当時の表記を維持する予定だった。
4. MrSID対応は後続：ドライバー/SDKの利用・配布条件と実復号を確認し、必要なら利用者側でGeoTIFFへ事前変換。透過出力は別課題（現状黒背景）。地図素材・依存ライセンス確認を公開条件にする。
5. 合格基準を満たしてからブランチ改名・develop統合・バージョン更新・告知を開発者と確認。
6. 今後：C-MAPは自動巡回せず、手動で見つけた地域を候補化。地域追加の手順化・ローカルLLMによる候補実装、開発レビュー、利用規約/法的リスク確認、代表地図の回帰テスト方式。Windows/Androidパッケージ化後にv1.0構想。

## 2026-12-30 再開・回収後の確認

- 開発ブランチ先頭 `5a45c0fc` を基準に回収したコードを照合し、旧ファイル削除なしで反映する。外部画像・画像由来AT5・個人PCのパスはコミットしない。
- Alphaと独立有効領域マスクの併用を修正し、外部マスク／オーバービュー更新の検出を追加。曖昧なAlphaとRGB NoDataの併用は拒否する。欠落範囲だけを選んだ場合は完了マニフェストやAT5を生成しない。
- Linux（Python 3.12、Rasterio 1.5.2／GDAL 3.12.2、Pillow 13.0.0）で78件中75件成功、Windows実変換3件をスキップ。ローカルGeoTIFF人工テスト10件成功。通常UI／実機テストモードUIのJS回帰とViewer4件成功。
- 既存のWindows SeaBathy smoke testで人工GeoTIFFと内製／SeaBathyの同一PNG比較を追加。実装コミット `6e76100dd779b13b9666745999d5397e20edc445` の [Windows smoke test](https://github.com/tocoma0201/at5-map-builder/actions/runs/52735397282) で全38件成功（ローカルGeoTIFF関連11件を含む）。SeaBathyと内製Pythonの同一元PNGに対するValidator合格・有効画素抽出を確認した。Windows実データ／GUI／IMC／Elite Ti2は未検証。
- 実データ検証では、まずプレビューの検出数・CRS・範囲・時間を記録。次に写真内部の小範囲をZL17で生成し、Validatorの結果・有効画素の抽出数・位置と色・AT5容量・処理時間・ピークメモリ・一時ファイル容量を記録する。必要なら画像境界・欠落領域の小範囲も生成する。どの計測値が測定不能だったかも記す。初回と再試行を区別し、既存の実機テストデータを上書きしない。
- 報告には使用コミット、Python／Rasterio／GDAL版、成功・失敗ログ（秘密情報を除外）、定量結果と未確認事項のみを含め、元画像・画像を含むスクリーンショット・変換地図を外部へ送らない。実機確認は別工程。

## 2026-12-30 IMC検証追加診断

- `diagnose_imc.py` と `.github/workflows/imc-diagnostic.yml` を追加（人工画像のみ）。[第1回](https://github.com/tocoma0201/at5-map-builder/actions/runs/52747770194)ではKeyholeとRaster直接入力の両方が75秒でタイムアウト、ログ生成前に停止。
- [第2回](https://github.com/tocoma0201/at5-map-builder/actions/runs/52748532861)の対象ウィンドウ画像で初回起動時のIMC使用許諾契約画面を確認。変換開始前の入力待ちであり、変換の性能や互換性は未評価。契約への同意は未実施。
- 開発者が当該規約を確認しクラウドWindowsでの利用・同意を明示的に承認した場合にのみ、当該環境で契約確認を済ませて通常のKeyhole→Raster→Validator試験を再開。IMCの通常ビルド処理、ローカル航空写真機能、既存実機比較データは変更していない。詳細は [比較結果](AT5_ENGINE_COMPARISON_RESULT.md)。

## 2026-12-30 IMC起動解消・共通解像度比較

- 開発者の今回の検証指示で公式IMCの既知の初回起動画面を確認して操作し、CIでKeyhole→Rasterの正常実行を確認。後続は自動push起動を停止し、手動入力既定false。通常ビルドは変更していない。
- [人工試験](https://github.com/tocoma0201/at5-map-builder/actions/runs/52758933091) でKeyhole/Rasterは正常完了、11 AT5生成。Python生成PGWを直接入力する試験ではAT5なし。新たなPGW診断は `diagnose_imc.py` に保存し、Keyhole必須の現実装を維持。
- [全14層要求の再試験](https://github.com/tocoma0201/at5-map-builder/actions/runs/52759233658) で人工画像は2048/4096/8192、USGS実地図は4096/8192 m/pxをIMCが生成せずFAIL。人工画像の実在11層は独立検証PASS。粗い層を省く条件は未確定。
- **[同じUSGS実地図の共通1〜1024 m/px、3エンジン比較](https://github.com/tocoma0201/at5-map-builder/actions/runs/52759553715) 全PASS、11 AT5ずつ。** 最細79点RGB平均絶対誤差IMC 1.118／SeaBathy 1.426／内製1.266、bad fraction全て0。2〜128 m/px抽出色PASS、256〜1024は色NOT_SAMPLED。詳細は [比較結果](AT5_ENGINE_COMPARISON_RESULT.md)、[検証報告artifact](https://github.com/tocoma0201/at5-map-builder/actions/runs/52759553715/artifacts/18245155491)。地図本体は新規アップロードなし。
- `build_device_pairs.py --coarsest 1024` で同一解像度の比較を再現可能。既定8192の厳格検証は維持。次工程はIMC粗い解像度欠落の仕様・条件を追跡し、共通範囲の実機テストセットを準備すること。Elite Ti2実機とCade氏のローカル実データはまだ未検証。当時のUI表記・バージョン・ブランチ名は変更せず、マージ／公開もしない。

## 2026-12-30 IMC従来動作との判定不整合解消

- 公開main/developのBuilderは元々IMCの解像度省略を警告・コピーしていた。新しい共通Validatorが誤って全要求解像度必須としたことが原因。IMC自体の問題ではない。
- 修正 `634fd5c88e7ba75a8f7ee353995e75ceee7729a1` でIMCだけ明示の `imc-max-bound` を使い最細から連続する生成層をすべて検証、粗い末尾のみ省略可。JSONの resolution_validation に要求・実生成・省略層・全範囲の有無を記録。最細・途中・範囲外・破損・網羅性・色の不一致は引き続き拒否。内製Python・SeaBathy・独立CLI既定はstrict。比較報告には各エンジンの実生成層、省略層、共通範囲を明記。
- [通常1〜8192のIMC・3エンジン再試験](https://github.com/tocoma0201/at5-map-builder/actions/runs/52761382251) 全PASS。IMC人工11層合格、USGS実地図IMC12層（4096/8192省略）・SeaBathy14層・内製14層合格、共通1〜2048。レポートのみ、実機用の新規地図配布なし。Python PGW直接入力はAT5なし、既存Keyhole経路は正常。
- 開発者指示「IMCを使わない環境で不具合が出ないか注意」への確認：[独立したIMC未導入Windows smoke](https://github.com/tocoma0201/at5-map-builder/actions/runs/52761382260) 40/40合格。Linux80件（67成功、13任意依存・外部EXEスキップ）、対象18件（16成功、2外部EXEスキップ）、通常・テストモードUI、Viewer4件も合格。
- IMC粗解像度の追加調査を実機試験の前提にしない。Maxの詳細な内部条件は未確定だが、従来の許容動作と保守的な検証を両立できた。次はElite Ti2実機の同一地図比較、Cade氏の実データをPCで確認。当時のUI表記・バージョン・ブランチ名を維持。今回の自動起動は終了、マージ・公開なし。

## 2026-12-30 スマホ向けBuilder / Viewer

- 電話サイズ限定のCSS・タッチ操作を追加。地図／メニュー／ログの下部タブ、44px操作目標、矩形選択・座標反映・ピンチ、独立ヘルプダイアログ。iPadサイズは既存のPCレイアウト。Viewerも指で移動・ピンチで解像度切替・座標表示に対応。
- スマホの変換エンジンは内製Pythonのみ。外部エンジン設定は非表示、専用 `/build` APIもIMC/SeaBathyを拒否。PCの保存済みエンジンとパスは保持。PC/iPadの `/powershell`、編集可能なコマンド欄、通常ビルドエンジン・Validatorは従来通り。
- スマホのビルドはホストPCでバックグラウンド実行し、標準出力・標準エラーと終了結果をブラウザーに表示。画像権利確認を維持、ログ最新500行・最大20万文字、コピー対応。PCのPowerShellビルドはウィンドウで詳細を確認する。
- Linux回帰86件中73件成功、13件任意依存・外部EXEをスキップ。追加のモバイルバックグラウンド6件（実サブプロセスで標準出力・標準エラー、既存保存設定維持、権利、外部エンジン拒否、成功/失敗）全合格。通常・テストモードUIとViewer5件合格。
- Chromium 131による人工画像・APIモックのUI試験：320×568、390×844、412×915、844×390、iPad相当768×1024/1024×768/834×1194、PC1366×900。PCの修正前後比較はBuilder 99画素（最大色差2/255、レイアウト差なし）、Viewer完全一致。タッチ範囲選択、ピンチ、ログ失敗表示、日英ヘルプ、外部エンジン設定の保持、PCへリサイズ復帰を確認。実ブラウザーのJS例外なし。
- [スマホ表示対応と確認手順](MOBILE_LAYOUT.md)と任意の再現試験 `check_mobile_layout.py` を追加。Android/iOSのネイティブアプリ・端末側のファイル管理・実機ブラウザーは未対応／未検証。実ブラウザー試験は地図生成APIモック、ホストPC本番変換・魚探実機は引き続き開発者確認。バージョン・ブランチ名・当時のUI表記は変更なし、マージ／公開なし。

## 2026-12-31 実機確認用3エンジンZIP作成 / Verified Ti2 test chart ZIPs

- 開発者のIMC実機確認用AT5の再準備依頼により、既存のUSGS Topo限定範囲（Florida / Islamorada、ZL16、bbox 24.92,-80.64,24.94,-80.62、中心 DMS N 24°55′48.0″ / W 080°37′48.0″）で再生成。他の地図提供元は対象外。元画像・EXEは配布しない。
- [Actions run 52834965357](https://github.com/tocoma0201/at5-map-builder/actions/runs/52834965357)、実行コミット `cd7bfdb08b863e355ebbe265242e560266f22b6d`、全工程 success。元PNG画素SHA256 `a0761ddc51528931935e59b6dd00b9525b0fbf226c0eed0b3d8a686a4b4f9644` は初回と完全一致。IMC 12 AT5（8,216,169 bytes、4096/8192 m/px省略）、SB 14 AT5（8,284,448 bytes）、Native 14 AT5（5,793,138 bytes）すべてPASS。共通1–2048 m/px。各ZIPを取得しCRCおよび全AT5 SHA256がレポートと一致することを確認。
- 実機用ZIP（有効期限 2027-01-07 05:36 JST頃）：[IMC](https://github.com/tocoma0201/at5-map-builder/actions/runs/52834965357/artifacts/18275718364) / [SeaBathy](https://github.com/tocoma0201/at5-map-builder/actions/runs/52834965357/artifacts/18275302410) / [Native](https://github.com/tocoma0201/at5-map-builder/actions/runs/52834965357/artifacts/18275733426)。[検証レポート](https://github.com/tocoma0201/at5-map-builder/actions/runs/52834965357/artifacts/18276670013)。Ti2ではSDのShadedReliefに `usgs_topo` 内のAT5一式と出典を入れ、同じTestUSGS16名の別エンジンを混ぜない。航海用ではない。Ti2実機互換性は未確認。
- 一度限りのpush起動は `ae209d34137a76400f10f426460739e25d6ab93e` で解除。今後の手動 `export_usgs_test_maps` 既定false、IMC初回同意入力も既定false。生成エンジン・PC UIコードの変更なし、develop/mainマージ・公開リリースなし。

## 2026-12-31 Elite Ti2実機確認・SeaBathy範囲外の透明処理

- 開発者による同一Elite Ti2・同じ表示設定での実機試験。使用したZIPは `Native-device-maps-52662859246.zip`、`SB-device-maps-52662859246.zip`、`IMC-USGS-Ti2-52834965357.zip`。3種類とも表示正常、拡大・縮小も正常との報告。内製・SBの実機写真を確認（写真本体はGitに登録しない）。画像のカーソル表示は N 24°55′48.1″ / W 80°37′48.1″。依頼座標と実質一致。
- **Elite Ti2の基本地図表示・拡大縮小：3エンジンともPASS（開発者実機報告）。** 同一USGS Topo/ZL16/元画像ハッシュを比較済み。今回の報告だけからGenesis Live重ね合わせ、再起動後の再表示、他地域、分割出力、現在のファームウェア版を合格とはしない。正式対応判定の残項目を維持。
- SeaBathyのみ地図外が黄色、IMC・内製は黒。実際に試験された3 ZIPの全AT5を読み取り専用デコーダーで復号し、元PNGの地理範囲外に画素中心を持つ格納済みBC1画素を集計。1 m/pxのSeaBathyは範囲外1,788,328画素中1,776,134画素がRGBA(0,0,0,0)（約99.3%）、内部画素の透明は0。IMCは同範囲外1,788,328画素中1,779,189画素がRGBA(0,0,0,255)、透明0。内製は格納タイル範囲が異なり、範囲外248,320画素が全てRGBA(0,0,0,255)、透明0。境界の色は再サンプリング・BC1の影響。共通1〜2048 m/px全12レベルでSBは範囲外に透明画素、IMC・内製は透明0。黄色に相当する不透明画素（R,G>150,B<80）はこの集計で0。
- SeaBathy v1.5.0の公開実装 [src/dxt1.hpp](https://github.com/SeaBathy/AT5-Chart-Maker/blob/v1.5.0/src/dxt1.hpp#L112-L166) は欠測をDXT1の透明インデックスへ変換する。黒のRGB値でもalphaが異なる。Ti2の故障・設定差ではなく出力仕様差。透明部分に背景色が現れていると判断。背景の詳細な描画レイヤーは未特定。外部SeaBathy本体や出力の改変は行わず、差異を明記する。内製Pythonの将来の透明出力を検討するための実機知見。
- 今回は記録追加のみ。既存PCコード・変換処理・当時のUI表記・バージョン・ブランチ名を変更せず、develop/mainにはマージしない。

English: The developer verified normal chart display and zoom in/out on the same Elite Ti2 for all three exact ZIP sets. Native and IMC show black outside the imagery; SeaBathy shows yellow. Decoding the actual artifacts established SeaBathy's BC1 no-data alpha is zero, whereas Native/IMC use opaque black. SeaBathy's v1.5.0 encoder intentionally uses transparent BC1 indices. The device background is exposed; the exact underlying layer was not established. No engine modification. Other device acceptance gates remain untested.

## 実地図の確認記録（2026-12-31）

- 作者によるElite Ti2実機確認：Native-device-maps-52662859246.zip、SB-device-maps-52662859246.zip、IMC-USGS-Ti2-52834965357.zip は全て地図表示・拡大縮小が正常。範囲外はNative/IMCが黒、SeaBathyが黄色系（Viewer上は透明）。表示差は許容。
- Cade氏提供の2015年GeoTIFF（36枚、EPSG:26915、1 m/px）をローカル画像として読み込み、3エンジンでAT5生成・Viewer表示を確認。ローカル地図のTi2試験、他機種、Genesis Live重ね合わせ等は今回未確認。
- 作者の承認により内製Python・SeaBathyのエンジン名を通常表記に変更。公開前のライセンス・配布条件の確認は別途残る。提供元固有の利用条件、機種ごとの検証、航海用途への注意は維持。

- 同名地図の置換確認を3方式で統一。変換・検証・出典作成・コピー完了後にViewerを開く。テストブランチのみ、develop/main未反映。
