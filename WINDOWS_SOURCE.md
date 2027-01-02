# Windowsソース版の導入手順

[English](WINDOWS_SOURCE.en.md) | [README（Windowsインストーラー版）](README.md)

従来のZIPまたはGitでソースを取得して、PC上のPythonで実行する場合の手順です。Windowsインストーラー版を使う場合は、このセットアップは不要です。

## 必要なもの

1. Windows 10/11
2. Python 3.9以降 for Windows（py、python、python3 のいずれかで起動できること）
3. 地図タイル取得時と依存ライブラリーの初回インストール時のインターネット接続
4. microSDカード（魚探へデータを移す場合）

## セットアップ

### 1. ファイルを配置

リポジトリの **Code → Download ZIP** からZIPをダウンロードし、PC上の好きな場所へ展開します。Gitで取得した作業フォルダーも利用できます。ファイルの配置先は任意です。

### 2. Pythonを用意

Pythonがまだない場合は、Install_Python.bat をダブルクリックします。WinGetが使えるPCではPython 3.14をインストールし、WinGetがない場合はPython公式ダウンロードページを開きます。画面の案内に従ってください。

すでにPythonを使っている場合は、再インストール不要です。python.orgのインストーラー、Microsoft Store、WinGetなど、どの方法で入れたPythonでも構いません。起動時に py -3、python、python3 の順で利用可能なPythonを自動検出します。**py コマンドは必須ではありません。**

PowerShellで、使えるコマンドのいずれかを実行してPython 3.9以降が表示されることを確認します。

    python --version
    python3 --version
    py -3 --version

Pythonをインストールした直後は、開いているPowerShellやエクスプローラーを閉じて開き直してください。

### 3. 依存ライブラリーをセットアップ

展開したフォルダーでPowerShellを開き、次を実行します。

    powershell -ExecutionPolicy Bypass -File .\setup.ps1

このスクリプトはWindows上で利用可能なPythonを自動検出し、`pip install --user -r requirements.txt` でPillowなど必要なライブラリーをインストールします。PillowはPython本体とは別のライブラリーですが、個別にインストールする必要はありません。内製変換エンジンもPillowを使用します。IMC・SeaBathyはインストールしません。

**これで通常のセットアップは完了です。** ローカル航空写真（GeoTIFF）を利用する場合は、[ローカル航空写真の取り込み](LOCAL_IMAGERY.md#初回セットアップ)の追加セットアップを実行してください。

## 起動方法

展開またはGitで取得したフォルダー内の `Start_AT5_Map_Builder.bat` をダブルクリックします。ブラウザーで範囲設定画面が開きます。以降は [READMEの地図作成手順](README.md#起動と地図作成) の手順2から共通です。

## 困ったとき

既存のPython環境で内製エンジンが `Pillow DDS BC1 encoder unavailable; upgrade Pillow` と表示する場合は、セットアップで使用したPythonのPillowを更新してください。内製エンジンの試験環境などは [AT5_NATIVE.md](./AT5_NATIVE.md) を参照してください。

インストールで困った場合は、このREADMEのURL（https://github.com/tocoma0201/at5-map-builder）をAIサービスに伝えて相談する方法もあります。エラー画面やログを共有する場合は、ユーザー名や個人のフォルダー名などが含まれていないか確認してください。
