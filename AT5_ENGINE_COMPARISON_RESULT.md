# 3エンジン実地図比較結果 / Real-map three-engine comparison

2026-12-30 (JST) の途中経過 / Historical test record. 当時の実機確認は未完了。最新結果は末尾「実地図の確認記録（2026-12-31）」を参照。

## 日本語

- 対象：USGS Topo、Florida / Islamorada、ZL16、bbox (24.92, -80.64, 24.94, -80.62)、中心 N 24°55.800′ / W 080°37.800′。取得25タイル、代替・親ズーム補完0、元RGB PNG 1280×1280。画素SHA256: `a0761ddc51528931935e59b6dd00b9525b0fbf226c0eed0b3d8a686a4b4f9644`。
- 実行コミット：`7c4667c11ef1c17b779203e4b3296d4c4c35701b`。 [Actions run](https://github.com/tocoma0201/at5-map-builder/actions/runs/52662859246)。
- IMCは240秒でタイムアウト。原因未確定。IMCの地図は生成確認できず、比較未成立。
- SeaBathy、内製は同じ元PNGを使用し、内製Validatorで構造・カバレッジ・抽出RGB比較に合格。最細層の79点でRGB平均絶対誤差は各1.426、1.266、bad fractionはともに0。2〜128 m/pxの抽出色比較もPASS、256〜8192 m/pxは構造・カバレッジ確認のみで色比較はNOT_SAMPLED（安定した不透明ブロックがない）。完全な画素一致・実機互換性・全地図の保証ではない。
- 実測（CI、共有PNG準備後、処理時間は参考値）：SeaBathy 1.049秒 / 14 AT5 / 8,284,448 bytes、内製 1.019秒 / 14 AT5 / 5,793,138 bytes。
- ZIPを取得しCRC検査に合格。両エンジンのAT5をViewerで全14層復号、最細層を目視確認。海岸線・道路は表示された。最細層のタイル数がSeaBathy 169、内製110で、生タイルの余白・範囲が違う。必要カバレッジ110は双方合格。画面全体の直接比較ではなく、同一地理座標で比較する必要がある。
- 実機テスト：既存SDを退避し、同じ接頭辞 `TestUSGS16_3DTexture_*.at5` を混在させず各セットを別々に試す。航行用途ではない。地図選択、座標位置、ズーム、欠け、再起動後の表示を確認。
- 配布ZIP: [SeaBathy](https://github.com/tocoma0201/at5-map-builder/actions/runs/52662859246/artifacts/18204661719) / [内製](https://github.com/tocoma0201/at5-map-builder/actions/runs/52662859246/artifacts/18204661728) / [レポート](https://github.com/tocoma0201/at5-map-builder/actions/runs/52662859246/artifacts/18204217774)。期限付き（2027-01-06 JST）。IMC ZIPは地図なし。
- 次の課題：IMCタイムアウト調査、共通元画像で再比較、Elite Ti2実機確認、他の地図・透過画像などの代表ケース、内製コードのライセンスレビュー（[AT5_LICENSE_REVIEW.md](AT5_LICENSE_REVIEW.md)）。この時点ではUI表記を変更せず、ブランチ変更・developマージ・公開もしない。

## English

Same USGS Topo source RGB PNG (1280×1280; 25 tiles; no fallback) was used for both completed conversions. IMC timed out at 240 seconds; its cause and compatibility remain unverified. SeaBathy and Native produced 14 AT5 files each and passed the native structure, coverage and sampled RGB checks. Finest-level sampled mean RGB absolute error: 1.426 and 1.266 respectively (79 samples; bad fraction zero). Color checks at 256–8192 m/px were NOT_SAMPLED, not color PASS. CI elapsed time after shared source preparation: 1.049 and 1.019 seconds; total AT5 sizes 8,284,448 and 5,793,138 bytes. ZIP CRCs and all 14 Viewer levels were verified; finest-level images were visually inspected. Extents differ due to tile coverage/extra tiles (169 vs 110 at 1 m/px; required 110 covered by both). Do not mix identical-prefix files on a card. Test separately, not for navigation. See the linked artifacts above, expiring 2027-01-06 JST. No device test, release or full license clearance is implied. IMC investigation, representative inputs including transparency, device tests and license review are still required.

## 2026-12-30 IMCタイムアウトの追加診断 / IMC timeout investigation

- 人工PNGを使用し、既存のKeyhole処理とPython生成PGWを使うRaster直接処理を分離。実地図の取得・既存実機用出力の変更は行っていない。
- [第1回診断](https://github.com/tocoma0201/at5-map-builder/actions/runs/52747770194)：IMC EXEの取得・展開・起動は成功。両経路とも75秒でタイムアウト、IMCログなし、AT5なし。対象プロセスに可視Qtウィンドウが存在した。
- [第2回診断](https://github.com/tocoma0201/at5-map-builder/actions/runs/52748532861)：停止中のIMCウィンドウを確認し、両経路とも初回起動時の「Software End User License Agreement」画面でOK/CANCELの入力待ちであることを特定。バッチ処理はまだ開始されていない。ライセンスへの同意は行っていない。
- 過去に実Windows環境では通常のKeyhole → Rasterバッチ処理が成功している。今回の診断では変換時間、生成AT5の互換性、直接PGWでの変換可否は評価不能。IMCの通常ビルド経路は変更しない。
- 次：使用許諾条件を確認した上で、開発者がクラウドWindowsでのIMC利用と画面上での同意を明示的に了承した場合のみ、その環境で起動時の契約確認を済ませ、人工入力による通常経路を再検証する。その後に実地図3エンジン比較を再実施する。

English: The synthetic CI diagnostics isolated the blocker to the first-run IMC End User License Agreement screen. Both Keyhole and direct Raster remained at this screen, with no conversion log or AT5 output. No agreement was accepted and no production conversion path was changed. IMC conversion and three-engine real-map comparison remain incomplete.

## 2026-12-30 起動停止解消・比較再試験 / Startup resolved and repeated comparison

- 開発者の今回の検証指示に基づき、公式IMC配布ZIPのSHA-256を固定し、既知の初回起動ダイアログと対象プロセスを照合してOKを操作した。レジストリ等の書換えや未知の画面への入力はしていない。今回のCIのみに限定し、最終ワークフローは自動push起動なし、手動の明示入力（既定false）。
- [人工画像試験](https://github.com/tocoma0201/at5-map-builder/actions/runs/52758933091)：Keyhole 0.331秒、Raster 1.418秒、いずれも終了コード0・Process Complete!。通常経路で11 AT5（1〜1024 m/px）生成。Python生成PGW直接入力は終了コード0だがAT5なし。
- [全解像度再試験](https://github.com/tocoma0201/at5-map-builder/actions/runs/52759233658)：人工画像は2048/4096/8192 m/pxが欠けるため要求全14層検証FAIL。ただし存在する連続11層の独立検証はPASS。PGWの座標値は極めて近いがIMC生成は固定小数表記、Python生成は指数表記を含む。直接入力失敗の原因は未確定。従来Keyhole経路を維持する。
- 同じUSGS Topoの1〜8192 m/px指定では、IMCは4096/8192 m/pxを生成せず全14層検証FAIL、SeaBathyと内製Pythonは14層PASS。欠落が仕様か設定・領域依存かは未確定。既存Validatorの要求レベル検証は緩和しない。
- **[共通1〜1024 m/px比較](https://github.com/tocoma0201/at5-map-builder/actions/runs/52759553715) は3エンジンともPASS（CI全体success）。** USGS Topo、同じZL16、25タイル、1280×1280 PNG、別ソース代替・親ズーム補完とも0。IMCのラスタ再利用後の画素ハッシュ・範囲の一致、3経路のAT5構造・全11層カバレッジ・サンプルRGB、出力名を検証。各11 AT5。最細層79点の平均RGB絶対誤差はIMC 1.118、SeaBathy 1.426、内製1.266（bad fraction全て0）。2〜128 m/pxも抽出色PASS、256〜1024は色NOT_SAMPLED（構造・カバレッジのみ）。[レポートのみのartifact](https://github.com/tocoma0201/at5-map-builder/actions/runs/52759553715/artifacts/18245155491)。地図本体を新たに公開していない。
- 比較専用 `build_device_pairs.py --coarsest 1024` を追加。既定8192、3エンジン同一の要求範囲を検証し、報告書に範囲を明記。Linux人工Native比較もPASS。通常の生成処理・バージョン・ブランチ名称は変更なし。
- 残課題：広域や異なる範囲でのIMC粗い解像度の挙動を確認し、正当な期待値を決定（単に欠落を無視しない）。共通範囲の各実機用地図を準備してElite Ti2で比較、代表ソースとCade氏ローカル航空写真を実機・PCで確認する。当時のUI表記は維持。

English: The startup EULA interruption was resolved for the specifically authorized CI diagnostic using the verified official archive and matching dialog. Keyhole and Raster completed normally. Synthetic and USGS full 1–8192 m/px validation remained FAIL because IMC omitted the coarsest levels. Python-generated PGW direct input still produced no AT5; the exact cause remains unproven. The separate real USGS comparison explicitly requested 1–1024 m/px for all three engines and **passed for IMC, SeaBathy and Native (11 AT5 each)**, including structure, requested coverage and sampled RGB. Finest 79-point mean absolute RGB errors: 1.118, 1.426, 1.266; bad fraction zero. Coarse color samples from 256–1024 m/px were NOT_SAMPLED, not color PASS. Reports only were uploaded. Existing strict full-range validator and default range are unchanged; no release, device compatibility, or wider-range claim. Future CI EULA input is explicit and defaults to false; no automatic push trigger.

## 2026-12-30 従来IMC仕様へのValidator適合 / Restore historical IMC output tolerance

- main/developの公開済み `build_at5_map.py`（同一blob `9c1e58e2427ecf5e9baccff3c1edd531b60a1467`）は、IMCが一部の解像度を生成しなかった場合に警告して生成済みAT5をコピーする。新しい共通ValidatorがMax Resolutionを全層必須と解釈したことで、従来の正常経路をコピー前に誤って拒否していた。IMC自体の障害を新たに調査する必要はない。
- 修正コミット `634fd5c88e7ba75a8f7ee353995e75ceee7729a1`。IMC経路のみ `imc-max-bound`：最細から連続する実生成層をすべて検証し、粗い末尾の未生成層を警告・JSON記録。最細欠落、途中欠落、範囲外、破損、カバレッジ・抽出色の不一致は拒否。これは観測と従来Builderの挙動に基づく互換方針であり、IMCの全領域・全仕様を解明したものではない。内製・SeaBathy・単独CLI既定の全要求層の厳格検証を維持する。
- [IMC人工とUSGS通常1〜8192再検証](https://github.com/tocoma0201/at5-map-builder/actions/runs/52761382251)：CI success。人工画像の通常Keyhole→Rasterと生成済み11層PASS（2048/4096/8192を記録）。Python生成PGW直接経路はAT5なし、通常経路には影響なし。
- 実地図USGS Topo ZL16、25タイル、1280×1280 PNG、補完・代替0。同一PNGを用いた通常1〜8192 m/px指定でIMC 12 AT5（4096/8192はCOARSE_OMITTED）、SeaBathy 14 AT5、内製Python 14 AT5、**全エンジンPASS、共通1〜2048 m/pxの12層**。最細79点平均RGB絶対誤差1.118/1.426/1.266、bad fraction 0。粗い層で色抽出不可はNOT_SAMPLED。IMC未生成2層は検証済みではない。[レポート](https://github.com/tocoma0201/at5-map-builder/actions/runs/52761382251/artifacts/18245057186)（地図本体のアップロードなし）。
- IMCを用いない環境の回帰検証：Linux全80件中67成功・13スキップ（Optional Rasterio未導入11・Windows SeaBathy実EXEなし2）、追加・変更後の対象18件中16成功・2スキップ。地図提供元UI、実機テストUI、Viewer4件成功。[IMCを導入しないWindows SeaBathy smoke](https://github.com/tocoma0201/at5-map-builder/actions/runs/52761382260) は全40件成功。IMCなしのビルド、内製単独・Viewer・コピー、SeaBathy実変換とローカルGeoTIFF、粗い層欠落の拒否条件を確認。
- IMCの粗い層について従来動作との不整合は解消。次は実機・実データ検証。今回の限定的なCI初回起動確認のためのpushトリガーは撤去済み。バージョン・ブランチ名・当時のUI表記は維持、マージ・公開なし。

English: The public main/develop Builder already warned and copied generated AT5 files if IMC omitted levels. The new common validator incorrectly rejected this prior behavior. IMC alone now uses an explicit maximum-bound policy that accepts only an omitted coarse suffix; validates the finest through actual maximum, rejects gaps, unexpected levels, damage, missing coverage and pixel mismatches; and records the omitted levels. Native, SeaBathy and standalone validation remain strict. The normal requested 1–8192 m/px USGS test passed on all engines: IMC 12 files (4096/8192 omitted); SeaBathy and Native 14 each; shared generated range 1–2048 (12 levels). The IMC-free Windows smoke test passed all 40 tests. Linux regression and UI/Viewer checks passed as described above. This is compatibility with observed and historical Builder behavior, not a proof of all IMC implementation details, omitted layers, or device rendering.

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
