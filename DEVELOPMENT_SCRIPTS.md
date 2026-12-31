# 開発者向けスクリプト・Actions一覧

[English](DEVELOPMENT_SCRIPTS.en.md) | [開発・リリース手順](RELEASE_PROCESS.md)

この文書は開発、テスト、配布パッケージの作成を担当する人向けです。個々のスクリプトの目的と実行順序をここで管理します。以下のコマンドは特記がなければリポジトリ直下で実行します。

## 1. 配布パッケージの作成

共通Pythonコードとバージョンはリポジトリ上で一元管理します。WindowsインストーラーとAndroid APKのためにPythonコードを別々に保守する必要はありません。ソースを更新しただけでは配布済みパッケージは更新されないため、配布するコミットを確定した時点で再ビルドします。

GitHub Actions の [Windows installer and Android APK](https://github.com/tocoma0201/at5-map-builder/actions/workflows/app-packages.yml) を手動実行し、対象ブランチを選択します。現在の試験ブランチでは `packaging/**` または同ワークフローの変更時にも自動実行します。通常のPython変更だけではパッケージ作成を自動実行しません。成果物は成功した実行の Artifacts にあります。正式リリースへの添付は別作業であり、現時点で自動公開はしません。

| ファイル | 役割 |
|---|---|
| `.github/workflows/app-packages.yml` | Windows/Androidの作成、検査、成果物アップロード |
| `packaging/windows/stage.py` | Python、依存ライブラリ、アプリを独立ランタイムへ配置 |
| `packaging/windows/Launch_AT5.bat` | インストール済みPythonでUIを起動 |
| `packaging/windows/installer.iss` | Inno Setupのインストール・アンインストール定義 |
| `packaging/android/prepare.py` | 共通PythonとLeafletをAPK用に配置 |
| `packaging/android/stage_geo_native.py` | Android用ネイティブライブラリ、座標変換データ、ライセンス文書を配置 |
| `packaging/android/build.gradle`, `settings.gradle`, `app/build.gradle` | Gradle・Chaquopy・Android SDK・依存関係・ABI・バージョン定義 |
| `packaging/android/android_runtime.py` | Android専用HTTPサーバー、バックグラウンド変換、ファイル管理、Viewer、ZIP |
| `packaging/android/mobile_bc1.py` | Android用BC1圧縮実装 |
| `packaging/android/app/src/main/java/org/at5mapbuilder/mobile/MainActivity.java` | WebView、端末のファイル/フォルダー選択と書き出し |

### Windows x64（ローカル作成）

公式CPython 3.12 x64（Tcl/Tk付き）、Inno Setup 6、依存ライブラリ取得のためのネットワーク接続が必要です。

```powershell
python packaging/windows/stage.py
$version = (Get-Content VERSION -Raw).Trim()
Push-Location packaging/windows
try {
    & "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe" "/DAppVersion=$version" installer.iss
    if ($LASTEXITCODE -ne 0) { throw "Installer compilation failed" }
} finally { Pop-Location }
```

中間配置先は `packaging/windows/stage/`、インストーラー出力は `packaging/windows/dist/`。Actionsでは隔離フォルダーへのインストール、Python/GUI依存ライブラリとアプリのimport、およびアンインストールを確認します。正式配布前にはWindowsで実際のUI起動、地図生成、Viewerを確認します。現段階のインストーラーは未署名です。

### Android（LinuxまたはCIでローカル作成）

Python 3.12、Java 17、Gradle 8.9、Android SDK 35、npm、ネットワーク接続が必要です。ステージングは必ずこの順序で行います（prepare.pyは前回の生成物を削除します）。

```bash
tmp=$(mktemp -d)
mkdir -p "$tmp/leaflet"
npm pack leaflet@1.9.4 --pack-destination "$tmp"
tar -xzf "$tmp/leaflet-1.9.4.tgz" -C "$tmp/leaflet"
cp "$tmp/leaflet/package/LICENSE" "$tmp/leaflet/package/dist/LICENSE"
python packaging/android/prepare.py "$tmp/leaflet/package/dist"
python -m pip install zstandard==0.25.0
python packaging/android/stage_geo_native.py
(cd packaging/android && AT5_BUILD_PYTHON=python gradle --no-daemon :app:assembleDebug)
```

APK出力は `packaging/android/app/build/outputs/apk/debug/`。Pythonパッケージの展開先は `app/src/main/python/at5_bundle/`、ネイティブライブラリは `app/src/main/jniLibs/<ABI>/`（いずれも `packaging/android/` 以下、生成物はGit管理しません）。

Fletの配布済みAndroid用wheel（NumPy 2.4.6、Rasterio 1.5.2、GDAL 3.13.3）とAndroid用共有ライブラリを利用します。PROJ 9.9.0とGDAL 3.13.3のCPU非依存データはconda-forgeの固定パッケージからSHA-256を確認して取り出します。Linux用実行バイナリは同梱しません。wheelとデータパッケージのライセンス文書を収録し、正式配布前に依存ライブラリ全体のライセンスを確認します。[Flet wheel配布元](https://pypi.flet.dev/)。

Androidはarm64-v8a/x86_64、テストAPKのアプリIDは `org.at5mapbuilder.mobile.test`。正式配布用の署名は未設定です。異なる署名鍵で作成されたAPKは上書きインストールできません。重要な地図はアンインストール前に書き出してください。IMC/SeaBathyをAndroidに組み込まない設計です。共有コードのAndroid固有処理はランタイム側で差し替え、Windowsの動作を維持します。

## 2. 自動テスト・診断

| Actions定義（.github/workflows/） | 実行目的 |
|---|---|
| `regression.yml` | 共通Python・JavaScriptの回帰テスト |
| `app-packages.yml` | Windowsインストーラー、Android APKの作成・検査 |
| `android-apk-smoke.yml` | 作成済みAPKの起動・メニュー確認。手動時は成功したパッケージ作成のrun IDを指定 |
| `android-geotiff-test.yml` | 検証専用APKでGeoTIFF再投影、プレビュー、AT5、Viewer、ZIPを確認（合成画像、配布APKへテストは含めない） |
| `device-map-pairs.yml` | 3変換エンジンの同一地図比較。地図の利用・再配布条件を確認したうえで実行 |
| `imc-diagnostic.yml` | WindowsでIMCの合成データ診断 |
| `seabathy-smoke.yml` | WindowsでSeaBathy変換テスト |
| `release-check.yml` | 公開前のAT5・UI総合確認（合成データまたは許可済みオンライン地図） |
| `version-tag.yml` | mainのVERSIONからGitタグを作成 |

オフライン回帰テスト（Python 3.12、Node.js環境）:

```bash
python -m pip install -r requirements.txt -r requirements-local-imagery.txt
python -m unittest discover -v
node test_provider_ui.js
node test_provider_ui.js --test
node --test test_at5_viewer.js
```

再現時は対象コミット、Python・依存ライブラリのバージョン、Actionsのrun IDを記録します。正確な依存バージョン・実行条件は各ワークフローを参照してください。オンライン地図取得・成果物公開は権利確認後のみ実施し、CI成功だけで実機表示を保証しません。

| スクリプト | 目的 |
|---|---|
| `test_*.py`, `test_*.js` | 共通機能、各地図提供元、UI、3エンジン、出力・上書き・モバイルの回帰テスト |
| `test_android_package.py` | AndroidアダプターをPC上で検証 |
| `test_android_geotiff_probe.py` | 実APK内で合成GeoTIFFの取り込みから書き出しまでを検証 |
| `android-emulator-smoke.sh` | adbでAPKを起動・操作し、ログと画面を収集 |
| `check_mobile_layout.py` | スマホ・タブレット・PC画面のレイアウト検証 |
| `capture_release_ui.py` | 公開前確認用のUIキャプチャ |
| `release_test.py` | 地図生成・回帰比較・公開前検証 |
| `build_device_pairs.py` | 同一データの3エンジン実機比較用地図を作成 |
| `benchmark_at5_native.py` | 内製エンジンの性能計測 |
| `diagnose_imc.py`, `inspect_imc_output.py` | IMC診断・出力確認 |
| `imc_ci_license.py` | IMC CI実行時のライセンス確認処理 |

## 3. 共通アプリ・変換処理

| ファイル | 目的 |
|---|---|
| `setup.ps1`, `Install_Python.bat`, `Start_AT5_Map_Builder.bat` | ソース版セットアップ・起動 |
| `Test_AT5_Map_Builder.bat` | 実機確認用のテストモード起動 |
| `at5_map_builder_ui.py` | ブラウザUI、状態管理、ビルド開始 |
| `build_at5_map.py`, `build_map_raster.py` | 地図生成の全体制御、入力ラスタ生成 |
| `map_providers/`, `map_raster_source.py` | 提供元定義・地図座標/画像処理 |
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
