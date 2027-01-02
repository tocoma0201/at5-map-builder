# 開発者向けスクリプト・Actions一覧

[English](DEVELOPMENT_SCRIPTS.en.md) | [開発・リリース手順](RELEASE_PROCESS.md)

リポジトリ内のスクリプト・モジュールの役割を調べるための開発者向け索引です。実行コマンド、依存バージョン、処理順序は各スクリプト・Actions定義を正とし、この一覧では重複管理しません。

## 1. パッケージ関連

パッケージは [Windows installer and Android APK](https://github.com/tocoma0201/at5-map-builder/actions/workflows/app-packages.yml) で作成します（正式タグ作成時の自動実行・開発時の手動実行）。処理詳細は同ワークフロー定義を参照してください。

| ファイル | 役割 |
|---|---|
| `packaging/windows/stage.py` | Python、依存ライブラリ、アプリを独立ランタイムへ配置 |
| `packaging/windows/Launch_AT5.bat` | インストール済みPythonでUIを起動 |
| `packaging/windows/installer.iss` | Inno Setupのインストール・アンインストール定義 |
| `packaging/android/prepare.py` | 共通PythonとLeafletをAPK用に配置 |
| `packaging/android/stage_geo_native.py` | FletのAndroid用共有ライブラリとPROJ/GDALデータ、ライセンス文書を配置（固定バージョン・ハッシュはスクリプト内） |
| `packaging/android/build.gradle`, `settings.gradle`, `app/build.gradle` | Gradle・Chaquopy・Android SDK・依存関係・ABI・バージョン定義 |
| `packaging/android/android_runtime.py` | Android専用HTTPサーバー、バックグラウンド変換、ファイル管理、Viewer、ZIP |
| `packaging/android/mobile_bc1.py` | Android用BC1圧縮実装 |
| `packaging/android/app/src/main/java/org/at5mapbuilder/mobile/MainActivity.java` | WebView、端末のファイル/フォルダー選択と書き出し |

## 2. 自動テスト・診断

下記のワークフローがテストや診断を呼び出します。具体的な実行条件とコマンドは各YAMLを参照してください。

| Actions定義（.github/workflows/） | 実行目的 |
|---|---|
| `regression.yml` | 共通Python・JavaScriptの回帰テスト |
| `app-packages.yml` | Windowsインストーラー、Android APKの作成・検査 |
| `package-update-test.yml` | 旧版・新版のパッケージを一時生成し、実際の更新と地図・設定の保持を検証 |
| `android-apk-smoke.yml` | APKの起動・メニュー・端末言語と国の初期設定を確認。検証ブランチのパッケージ作成後は自動、手動時はパッケージ作成のrun IDを指定 |
| `android-geotiff-test.yml` | 検証専用APKでGeoTIFF再投影、プレビュー、AT5、Viewer、ZIPを確認（合成画像、配布APKへテストは含めない） |
| `device-map-pairs.yml` | 3変換エンジンの同一地図比較。地図の利用・再配布条件を確認したうえで実行 |
| `imc-diagnostic.yml` | WindowsでIMCの合成データ診断 |
| `seabathy-smoke.yml` | WindowsでSeaBathy変換テスト |
| `release-check.yml` | 公開前のAT5・UI総合確認（合成データまたは許可済みオンライン地図） |
| `version-tag.yml` | 正式署名設定を確認し、mainのVERSIONからGitタグを作成、両パッケージ生成・検査成功後にReleaseへ公開 |

| スクリプト | 目的 |
|---|---|
| `test_android_package.py` | AndroidアダプターとGPS範囲指定画面をPC上で検証 |
| `test_android_geotiff_probe.py` | 実APK内で合成GeoTIFFの取り込みから書き出しまでを検証 |
| `android-emulator-smoke.sh` | adbでAPKを起動・操作し、ログと画面を収集（GPS権限の初回拒否・許可と模擬測位テストも可能） |
| `check_mobile_layout.py` | スマホ・タブレット・PC画面のレイアウト検証 |
| `capture_release_ui.py` | 公開前確認用のUIキャプチャ |
| `release_test.py` | 地図生成・回帰比較・公開前検証 |
| `build_device_pairs.py` | 同一データの3エンジン実機比較用地図を作成 |
| `benchmark_at5_native.py` | 内製エンジンの性能計測 |
| `diagnose_imc.py`, `inspect_imc_output.py` | IMC診断・出力確認 |
| `imc_ci_license.py` | IMC CI実行時のライセンス確認処理 |

### 個別の回帰テスト

| ファイル | 検証対象 |
|---|---|
| `test_at5_native.py`, `test_at5_validation.py` | 内製AT5生成、構造・画像の検証 |
| `test_build_completion.py` | ビルド成功後のViewerと同名地図の保護 |
| `test_canada_imagery.py`, `test_cbmt.py` | カナダ航空写真・水深・CBMT処理 |
| `test_device_mode.py`, `test_device_pairs.py` | 実機テストモードと3エンジン比較 |
| `test_imc_ui_errors.py`, `test_seabathy_backend.py` | IMCの診断表示とSeaBathyアダプター |
| `test_local_imagery.py` | GeoTIFFの位置・色・欠落・AT5変換 |
| `test_mobile_build.py` | スマホ画面からのバックグラウンド実行 |
| `test_provider_registry.py`, `test_provider_regression.py` | 提供元登録・制限・画像生成・出典 |
| `test_provider_ui.js` | 地図提供元のUI切替、実機テストモード |
| `test_at5_viewer.js` | Viewerの解像度、位置・倍率、タッチ操作 |
| `test_release_test.py` | リリース検証処理 |
| `test_requirements_encoding.py` | 日本語Windows等のpip文字コード互換性 |
| `test_tile_fallback.py` | タイル欠落処理 |
| `test_version_check.py` | バージョン通知と通信障害時の動作 |
| `test_package_update.py` | Actions内の仮Release、WindowsインストーラーとAndroid更新操作の検証（使い捨て環境専用） |

## 3. 共通アプリ・変換処理

| ファイル | 目的 |
|---|---|
| `Install_Python.bat` | ソース版のPython導入 |
| `setup.ps1`, `requirements.txt` | ソース版の依存ライブラリセットアップ |
| `Start_AT5_Map_Builder.bat` | ソース版の起動 |
| `Test_AT5_Map_Builder.bat` | 実機確認用のテストモード起動 |
| `at5_map_builder_ui.py` | ブラウザUI、状態管理、ビルド開始 |
| `build_at5_map.py`, `build_map_raster.py` | 地図生成の全体制御、入力ラスタ生成 |
| `map_providers/` | 国・地域別の地図提供元定義（gsi、usgs、canada、nrcan、manitoba、australia、argentina、uruguay、eox） |
| `map_raster_source.py` | 地図座標・画像処理 |
| `local_imagery.py`, `requirements-local-imagery.txt` | ローカルGeoTIFF、座標変換、画像生成と追加依存 |
| `manitoba_contours.py` | マニトバ州湖沼等深線 |
| `at5_native.py`, `at5_raster.py`, `at5_writer.py` | 内製タイル中間処理、ラスタ処理、AT5書き出し |
| `at5_decoder.py`, `at5_validator.py`, `at5_integrity.py` | AT5読み込み・検証・整合性確認 |
| `at5_output.py` | 出力名・既存ファイルの管理 |
| `at5_map_viewer.py` | AT5の確認用Viewer |
| `seabathy_backend.py` | SeaBathyの呼び出し |
| `configure_imc_raster_sap.py`, `configure_imc_keyhole_sap.py`, `create_raster_filter_boundary.py` | IMC変換設定・範囲制御 |
| `version_check.py`, `VERSION` | 更新通知とバージョンの管理 |

新規スクリプトを追加、廃止、移動する際はこの一覧と関連するActionsを更新してください。

## 4. 関連する開発資料

- [開発・リリース手順](RELEASE_PROCESS.md) — ブランチ管理、バージョン、タグ
- [リリース前総合テスト](RELEASE_CHECK.md) — キャッシュ、比較、レポート
- [AT5内製エンジン](AT5_NATIVE.md) / [AT5検証](AT5_VALIDATION.md)
- [3エンジン受入検証](AT5_ENGINE_ACCEPTANCE.md) / [比較結果](AT5_ENGINE_COMPARISON_RESULT.md)
- [AT5ライセンス確認](AT5_LICENSE_REVIEW.md) / [実機テストデータの権利](AT5_DEVICE_TEST_RIGHTS.md)
- [SeaBathy試験](SEABATHY_TEST.md) / [スマホレイアウト確認](MOBILE_LAYOUT.md)
