# Windowsインストーラー版

[English](WINDOWS_PACKAGE.en.md) | [README](README.md) | [Android版](MOBILE_APP.md)

Windows 10/11 x64向けテストインストーラーです。従来のZIP・Git・Pythonを使う導入方法も引き続き利用できます。

1. [パッケージ作成Actions](https://github.com/tocoma0201/at5-map-builder/actions/workflows/app-packages.yml) の成功したテストブランチ実行から `Windows-x64-Installer-<run_id>` をダウンロード・展開します。
2. `AT5MapBuilder-<version>-Windows-x64-Setup.exe` を起動します。現在はコード署名のない評価用インストーラーです。配布元とビルド結果を確認できる場合だけ実行してください。
3. ユーザー専用フォルダーへインストールします（既定: %LOCALAPPDATA%\Programs\AT5MapBuilder）。Python本体、Tcl/Tk、Pillow、GeoTIFF用rasterioなどを同梱するため、別途Pythonのインストールやsetup.ps1の実行は不要です。
4. スタートメニューから AT5 Map Builder を起動します。従来のブラウザUI、PowerShellビルド、Viewerが利用できます。
5. IMC・SeaBathyは同梱していません。必要な場合のみ従来の方法で個別に設定してください。

既存Git作業ツリーとシステムPythonには書き込みません。従来のユーザー設定（%LOCALAPPDATA%\AT5MapBuilder）は共通です。作業データはインストールフォルダー内に生成されるため、アップデート・削除前には必要な成果物を別の場所へ保存してください。アンインストールはWindowsの設定から実行できます。作成した地図を自動削除する仕組みは入れていません。

## 開発者向け

公式CPython 3.12 x64、Inno Setup 6を使います。リポジトリ直下で `python packaging/windows/stage.py` を実行し、`packaging/windows/installer.iss` をISCCでコンパイルします。GitHub Actionsではランタイムの再配置、インストール先でのimport、アンインストールを確認します。正式配布前に実機で起動・ビルド・Viewerも確認してください。
