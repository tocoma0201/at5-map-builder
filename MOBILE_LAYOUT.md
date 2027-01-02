# スマホ表示対応 / Phone layout

## 日本語

このページはWindows上で動く既存ブラウザーUIのスマホ表示について説明します。端末内で動くAndroidテストAPKは別途[スマホ版説明書](MOBILE_APP.md)を参照してください。iOS版は未実装です。既存のローカルサーバーを外部ネットワークに公開する必要はありません。

- 幅600 CSS px以下、または横向きで幅1100 CSS px以下・高さ600 CSS px以下の画面でスマホレイアウトを採用します。通常のPCとiPadサイズは従来の左右分割表示・PowerShell実行のままです。
- Builder：画面下の「地図」「メニュー」「ログ」で切り替えます。地図表示を優先し、メニューは縦スクロールします。範囲選択OFFでは指で地図移動・ピンチ拡大縮小、ONでは指1本で矩形選択ができます。座標欄の「地図に反映」でも指定できます。
- 項目横の「?」をタップすると上部の独立した説明ダイアログが開き、指で内容が隠れません。
- スマホでは内製Pythonのみを使用します。IMC・SeaBathyの選択欄・設定画面は表示せず、バックグラウンド実行APIも他エンジンを拒否します。PC側で保存された変換エンジンや実行ファイルの設定は変更しません。
- スマホの「地図を作成」は設定値を検証してホストPCの別プロセスで実行します。PowerShellウィンドウは起動せず、標準出力・標準エラー、終了結果を「ログ」に表示します。最新500行（最大20万文字）を保持し、コピーできます。メニューと地図を開いている間も変換は続きます。PCから開始したビルドの詳細は従来のPowerShellに表示します。
- Viewer：指で移動、ピンチで既存AT5解像度の切り替え、タップで座標表示、Fit・Redraw・拡大縮小ボタンを操作できます。「?」で操作説明を表示します。PC向けのマウス・ホイール操作は従来のままです。

### 確認手順

1. 開発ブランチを更新し、通常と同じ方法でBuilderを起動。
2. Chrome/Edgeの開発者ツールでデバイスツールバーを有効にし、390×844（縦）、844×390（横）、320×568（小型）などに変更。
3. 地図の移動・範囲選択、メニューのスクロール、ヘルプ、言語切り替え、ログを確認する。変換エンジンは内製Pythonのみ表示されることを確認する。
4. 実際に「地図を作成」するとPCで地図が生成されるため、試す場合は小範囲・専用の空の出力先を使う。実行中に地図／メニューへ移動し、ログに戻って結果を確認する。
5. 既存AT5からViewerを開き、同様にデバイス表示を切り替えて操作する。
6. 768×1024、1024×768などのiPadサイズと通常のPCサイズに戻す。従来の変換エンジン・PowerShellコマンド欄、Viewerの左右／横並びレイアウトが維持されることを確認する。

## English

This page describes the responsive Windows browser UI; its conversion and dialogs run on the Windows host. For the separate on-device Android test APK, see the [Android user guide](MOBILE_APP.en.md). iOS is not implemented. Do not expose the local server to a public network.

- Phone layout applies at widths up to 600 CSS px, or in landscape up to 1100 CSS px wide and 600 CSS px high. Normal desktop and iPad-size browser layouts retain the existing UI and PowerShell execution.
- Use the bottom Map, Menu and Log tabs. Pan and pinch with selection off; drag with one finger to select a rectangle with selection on. Apply typed coordinates with the dedicated button. Tap the question-mark buttons to open readable help dialogs.
- Only the native Python engine is available on phones. IMC and SeaBathy controls are hidden, and the phone build endpoint rejects both. Saved desktop engine and executable settings are kept.
- Build map starts a background subprocess on the host from validated form data; no PowerShell window is opened. The Log view retains recent stdout/stderr (up to 500 lines and 200,000 characters), the result, and supports copying. A build started in desktop PowerShell continues to display details there.
- The Viewer supports touch panning, discrete AT5 resolution changes with pinch gestures, tap-to-show coordinates, large controls, and a help dialog. Desktop mouse and wheel behavior is retained.

Test using the browser's device toolbar at 320 × 568, 390 × 844, 844 × 390 and iPad sizes; switch back to desktop and check all original controls. Actual builds write maps to the host, so use a small area and a separate empty output folder.

## Optional browser regression check

The browser checker uses synthetic fixtures and intercepted HTTP requests, not a real map download or conversion. It does not require IMC or SeaBathy. Run from the repository root with Pillow and Playwright installed, along with the original Leaflet 1.9.4 distribution's `leaflet.js` and `leaflet.css` in a local directory:

```sh
python -m pip install playwright
python -m playwright install chromium
python check_mobile_layout.py --leaflet-dir PATH_TO_LEAFLET_1_9_4
```

An existing Chromium installation can be selected with `--chromium`. Optional `--baseline-builder` (rendered HTML) and `--baseline-viewer` (trusted local Python source from the previous commit) compare desktop screenshots against a pre-change baseline. Screenshots and the temporary fixture directory are written outside the repository.
