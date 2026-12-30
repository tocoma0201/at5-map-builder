# 3エンジン実地図比較結果 / Real-map three-engine comparison

2026-12-30 (JST) — **未完了 / INCOMPLETE**. Device compatibility: NOT_TESTED.

## 日本語

- 対象：USGS Topo、Florida / Islamorada、ZL16、bbox (24.92, -80.64, 24.94, -80.62)、中心 N 24°55.800′ / W 080°37.800′。取得25タイル、代替・親ズーム補完0、元RGB PNG 1280×1280。画素SHA256: `a0761ddc51528931935e59b6dd00b9525b0fbf226c0eed0b3d8a686a4b4f9644`。
- 実行コミット：`7c4667c11ef1c17b779203e4b3296d4c4c35701b`。 [Actions run](https://github.com/tocoma0201/at5-map-builder/actions/runs/52662859246)。
- IMCは240秒でタイムアウト。原因未確定。IMCの地図は生成確認できず、比較未成立。
- SeaBathy、内製は同じ元PNGを使用し、内製Validatorで構造・カバレッジ・抽出RGB比較に合格。最細層の79点でRGB平均絶対誤差は各1.426、1.266、bad fractionはともに0。2〜128 m/pxの抽出色比較もPASS、256〜8192 m/pxは構造・カバレッジ確認のみで色比較はNOT_SAMPLED（安定した不透明ブロックがない）。完全な画素一致・実機互換性・全地図の保証ではない。
- 実測（CI、共有PNG準備後、処理時間は参考値）：SeaBathy 1.049秒 / 14 AT5 / 8,284,448 bytes、内製 1.019秒 / 14 AT5 / 5,793,138 bytes。
- ZIPを取得しCRC検査に合格。両エンジンのAT5をViewerで全14層復号、最細層を目視確認。海岸線・道路は表示された。最細層のタイル数がSeaBathy 169、内製110で、生タイルの余白・範囲が違う。必要カバレッジ110は双方合格。画面全体の直接比較ではなく、同一地理座標で比較する必要がある。
- 実機テスト：既存SDを退避し、同じ接頭辞 `TestUSGS16_3DTexture_*.at5` を混在させず各セットを別々に試す。航行用途ではない。地図選択、座標位置、ズーム、欠け、再起動後の表示を確認。
- 配布ZIP: [SeaBathy](https://github.com/tocoma0201/at5-map-builder/actions/runs/52662859246/artifacts/18204661719) / [内製](https://github.com/tocoma0201/at5-map-builder/actions/runs/52662859246/artifacts/18204661728) / [レポート](https://github.com/tocoma0201/at5-map-builder/actions/runs/52662859246/artifacts/18204217774)。期限付き（2027-01-06 JST）。IMC ZIPは地図なし。
- 次の課題：IMCタイムアウト調査、共通元画像で再比較、Elite Ti2実機確認、他の地図・透過画像などの代表ケース、内製コードのライセンスレビュー（[AT5_LICENSE_REVIEW.md](AT5_LICENSE_REVIEW.md)）。本結果で実験的表示を解除せず、ブランチ変更・developマージ・公開もしない。

## English

Same USGS Topo source RGB PNG (1280×1280; 25 tiles; no fallback) was used for both completed conversions. IMC timed out at 240 seconds; its cause and compatibility remain unverified. SeaBathy and Native produced 14 AT5 files each and passed the native structure, coverage and sampled RGB checks. Finest-level sampled mean RGB absolute error: 1.426 and 1.266 respectively (79 samples; bad fraction zero). Color checks at 256–8192 m/px were NOT_SAMPLED, not color PASS. CI elapsed time after shared source preparation: 1.049 and 1.019 seconds; total AT5 sizes 8,284,448 and 5,793,138 bytes. ZIP CRCs and all 14 Viewer levels were verified; finest-level images were visually inspected. Extents differ due to tile coverage/extra tiles (169 vs 110 at 1 m/px; required 110 covered by both). Do not mix identical-prefix files on a card. Test separately, not for navigation. See the linked artifacts above, expiring 2027-01-06 JST. No device test, release or full license clearance is implied. IMC investigation, representative inputs including transparency, device tests and license review are still required.
