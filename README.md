# Lowrance魚群探知機用 AT5地図作成ツール

**[変更履歴（CHANGELOG）](./CHANGELOG.md)** | [English changelog](./CHANGELOG.en.md)

オンライン地図やローカル航空写真から、内製Pythonエンジン（既定）でLowrance機器向けのAT5ラスター地図を作成するツールです。Windows版とAndroid版（評価中）があり、地図範囲は画面で選べます。Windows版ではInsight Map Creator（IMC）とSeaBathyも任意の変換エンジンとして利用できます。

English documentation: [README.en.md](./README.en.md)

> **対応機種について：** 作成したAT5ラスター地図はLowrance Elite Ti2で表示を確認しています。また、ユーザーからElite FSシリーズでも表示できたとの報告をいただいています（FSの個別機種名・ソフトウェアバージョンは未確認です）。その他の機種では表示確認をしていません。AT5ラスター地図への対応や操作メニューは機種・ソフトウェアバージョンにより異なるため、利用前にお使いの機器で確認してください。
>
> 他機種で表示を確認できた方は、機種名・ソフトウェアバージョン・表示結果を[Facebookユーザーコミュニティ](https://www.facebook.com/groups/4632475730403699/)または[GitHub Discussions](https://github.com/tocoma0201/at5-map-builder/discussions)でお知らせください。

## 初めて使う方へ

お使いの端末に合った導入方法を選んでください。WindowsインストーラーとAndroid APKには、Python本体と必要なライブラリー（ローカルGeoTIFF用も含む）が同梱されるため、個別にセットアップする必要はありません。

| 利用環境 | 導入方法 | 手順・説明書 |
| --- | --- | --- |
| Windows 10/11 x64 | インストーラー（正式配布後は推奨） | [Windowsインストーラー版](WINDOWS_PACKAGE.md) |
| Android 7.0以降・64ビットARM | APK | [スマホ版の導入・操作説明書](MOBILE_APP.md) |
| Windows 10/11 | 従来のソース版（ZIP・Git＋Python） | [必要なもの・セットアップ](#必要なもの) |

**現在、インストーラーとAPKは開発・評価用です。** 正式リリースのパッケージが [GitHub Releases](https://github.com/tocoma0201/at5-map-builder/releases) に添付された場合は、その版のAssetsから取得してください。評価版の取得方法は各説明書を参照してください。正式配布までは従来のWindowsソース版を利用できます。iOS版は未実装です。

### Windowsインストーラー版の使い方

1. インストーラーを取得し、必要に応じてZIPを展開します。
2. `AT5MapBuilder-<version>-Windows-x64-Setup.exe` を実行し、インストールします。
3. スタートメニューの「AT5 Map Builder」から起動します。[起動と地図作成](#起動と地図作成)へ進んでください。

Pythonのインストールや `setup.ps1` の実行は不要です。既存のソース版もそのまま利用できます。詳細は [Windowsインストーラー版の説明書](WINDOWS_PACKAGE.md) を参照してください。

### Android版の使い方

APKを端末に保存してインストールし、AT5 Map Builderを起動します。端末内で地図を作成し、ログ・Viewerで確認し、AT5をZIPで書き出せます。詳しくは [スマホ版の説明書](MOBILE_APP.md) を参照してください。Android版ではIMC・SeaBathyは利用しません。

**既定の内製Pythonエンジンを使う場合、Insight Map Creator（IMC）もSeaBathyもインストール不要です。** 変換と検証は本ツールで行います。Windows版の3エンジンのUSGS地図はElite Ti2で表示・拡大縮小を確認済みです（Android版の実機確認は未完了）。初めて利用する機種では、小さな地図を作成して機器上でも確認してください。Windows版で従来の変換エンジンを使いたい場合だけ、[任意の変換エンジン](#任意の変換エンジン)を参照してください。

Windows版の地図作成手順は日本・米国・カナダ・オーストラリア・アルゼンチン・ウルグアイで共通です。導入後は [起動と地図作成](#起動と地図作成)、[魚探へコピーして表示](#魚探へコピーして表示) の順に進んでください。

地図の種類別の詳細・表示例は必要に応じて参照してください：[日本](#日本の地図への対応)・[米国](#usgs地図への対応)・[カナダ](#カナダの地図への対応バージョン040)・[オーストラリア](#オーストラリアの地図への対応)・[アルゼンチン・ウルグアイ](#アルゼンチンウルグアイの地図への対応)。[地図の利用条件と安全上の注意](#法的な注意と安全)もご確認ください。

## ユーザーコミュニティ・サポート

[AT5 Map Builder for Lowrance Fish Finders（Facebookグループ）](https://www.facebook.com/groups/4632475730403699/)では、操作方法の質問、機能改善の要望、不具合報告、機種別の動作報告や活用事例を歓迎します。日本語・英語どちらでも投稿できます。[GitHub Discussions](https://github.com/tocoma0201/at5-map-builder/discussions)も引き続き利用できます。

## できること

- 地図をドラッグして移動し、必要な範囲を矩形で選択
- 範囲を南・西・北・東の緯度経度で直接入力
- 「国・地域」を選択すると、その国の背景地図の先頭項目に切り替わります。背景地図の全項目と並び順は従来どおりで、直接切り替えることもできます。起動時は従来の初期地図または保存した地図を復元します。
- 背景地図は「JP: 国土地理院 / 標準地図」「JP: 国土地理院 / 航空写真」「US: USGS / 地形図」「US: USGS / 航空写真」「CA: NRCan / 標準地図」「CA: EOX / 衛星画像（2016年）」、「AU: GA / 地形図」「AU: EOX / 衛星画像（2016年）」、AR: IGN標準地図・EOX衛星画像、UY: IDE標準地図・航空写真から選択
- ローカルの位置情報付きGeoTIFFをフォルダー単位で取り込み、プレビュー・範囲選択・AT5生成（Windowsソース版のみ追加セットアップが必要）。[ローカル航空写真の使い方](LOCAL_IMAGERY.md)を参照。
- 国土地理院の湖沼図（日本）またはマニトバ州の調査済み湖沼の等深線（カナダ）を背景地図に重ねて出力
- 出力ズームレベルをZL15～17から選択
- 範囲面積・タイル数・AT5容量の概算表示
- 地図セット名を付け、魚探のChart sourceで選べるように設定
- 生成したAT5をPC内の任意フォルダーやSDカードへコピー
- 地図の種類・ズーム・範囲ごとに作業データを分け、異なる画像やキャッシュの混在を防止
- 前回の範囲や設定を次回起動時に復元
- 画面表示を日本語・英語から選択（言語追加は今後の更新で対応）

初回起動時は、Windowsの国または地域の設定が日本なら国土地理院の標準地図、カナダならCBMT標準地図、オーストラリアならGA地形図、アルゼンチンならIGN標準地図、ウルグアイならIDE標準地図、それ以外ならUSGS航空写真を初期選択します。日本以外でUSGSを選んだ場合は、初期表示範囲も米国内になります。画面の初期言語はWindowsの表示言語に合わせ、日本語・英語以外は英語で表示します。地図と表示言語は画面から変更でき、次回起動時も選択が保持されます。画面上部の言語メニューは常に「Language」と表示されます。IMC設定画面のエラーメッセージも選択した言語に対応しています。ビルド中のターミナル出力は日本語です。

起動時に公開版（GitHubの `main/VERSION`）をバックグラウンドで確認し、使用中の版より新しい場合にだけ画面上部へ小さく版番号を表示します。正常な確認結果は24時間、通信失敗は6時間キャッシュします。確認できない場合も通知せず、ツールの起動・地図作成を妨げません。自動更新は行いません。

## 必要なもの

この節と次の「セットアップ」は従来のWindowsソース版のみが対象です。インストーラー版・Android版では不要です。

1. Windows 10/11
2. Python 3.9以降 for Windows（py、python、python3 のいずれかで起動できること）
3. 地図タイル取得時と依存ライブラリーの初回インストール時のインターネット接続
4. microSDカード（魚探へデータを移す場合）

## セットアップ

### 1. ファイルを配置

リポジトリの **Code → Download ZIP** からZIPをダウンロードし、PC上の好きな場所へ展開します。インストール先は任意です。展開先のフォルダーを移動しても構いません。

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

**これで通常のセットアップは完了です。** [起動と地図作成](#起動と地図作成)へ進んでください。

## 困ったとき

Windowsソース版の既存のPython環境で内製エンジンが `Pillow DDS BC1 encoder unavailable; upgrade Pillow` と表示する場合は、セットアップで使用したPythonのPillowを更新してください。内製エンジンの試験環境などは [AT5_NATIVE.md](./AT5_NATIVE.md) を参照してください。

インストールで困った場合は、このREADMEのURL（https://github.com/tocoma0201/at5-map-builder）をAIサービスに伝えて相談する方法もあります。エラー画面やログを共有する場合は、ユーザー名や個人のフォルダー名などが含まれていないか確認してください。

## 起動と地図作成

以下はWindows版共通の操作です。Android版は [スマホ版の説明書](MOBILE_APP.md) を参照してください。

1. インストーラー版はスタートメニューの「AT5 Map Builder」、ソース版は `Start_AT5_Map_Builder.bat` から起動します。ブラウザーで範囲設定画面が開きます。
2. 地図をドラッグして移動します。「範囲選択」をONにしてドラッグすると、作成範囲を指定できます。
3. 地図をドラッグして範囲を選ぶか、「範囲（南, 西, 北, 東）」欄へ4つの数値を入力してEnterを押します。どちらで指定しても、最後に設定した範囲が地図とPowerShellコマンドに反映されます。
4. 「魚探で選ぶ地図名／AT5先頭文字」に、他の地図セットと重ならない英数字名を入力します（例：KanagawaNanbu）。この名前はAT5ファイル名とAtlas Descriptionに設定されます。
5. 「変換エンジン」は既定の「内製Python」のまま使用できます。IMC・SeaBathyの設定は不要です。
6. 出力先フォルダーを入力します。画面下部に生成されたPowerShellコマンドは、必要に応じて編集できます。「PowerShellで実行」を押すと別ウィンドウで地図を作成します。進行状況と詳細はPowerShell側で確認できます。

内製Pythonでは地図名（AT5先頭文字）が必須です（英字を1文字以上含む半角英数字・ハイフン、1～24文字）。変換後の検証は全エンジンで既定の内製Validatorが行い、外部EXEは不要です。「既存AT5を開く（AT5 Map Viewer）」から生成済みAT5を表示できます。詳細は [AT5_VALIDATION.md](./AT5_VALIDATION.md) を参照してください。Elite Ti2で3エンジンのUSGS地図の表示を確認済みです。ViewerはAT5データを確認するツールで、Android版にも搭載しています。

範囲、出力先、選択した変換エンジン、Viewer自動表示などはこのPCのアプリ設定として保存され、次回から再入力は不要です。

出力ズームはZL15～17です。USGS航空写真はZL16までです。背景地図や湖沼図の提供範囲は地図提供元によって異なります。湖沼図（等深線）は日本とマニトバ州の調査済み湖沼のみが対象です。地図セットを複数作る場合は、魚探で区別できるよう、それぞれ異なる地図名を指定してください。

## 魚探へコピーして表示

以下はWindows版の出力方法です。Android版では [AT5のZIP書き出し](MOBILE_APP.md#保存と再確認) を利用します。

指定した出力先には、ビルドで生成したAT5と、その地図の出典・利用上の注意を記録した `<地図名>_SOURCE_NOTICES.txt` がコピーされます。地図名を指定しない場合は、背景地図・ズーム・範囲を含むファイル名になります。SDカードへコピーする場合は、魚探で使うカードの ShadedRelief フォルダーを出力先に指定します。3エンジンとも同名の地図がある場合は、ビルド前に上書き確認を表示します。承認した場合のみ変換・検証成功後に同名セットと出典記録を置き換え、古い解像度・分割ファイルを除去します。変換や検証、出典記録・コピーの失敗時は既存地図を保持します（出力先の切断など復元不能時は回復用ファイルと場所を通知します）。他の地図は変更しません。CLIでは対話確認または明示的な `--overwrite` が必要です。画面で編集したPowerShellコマンドは、実際の出力先をPowerShellで確認します。既存地図を残したまま新地図を一時保存するため、出力先には新地図分の空き容量が必要です。自動Viewer表示はビルド全体が成功した場合のみ行います。別地域の地図を同じカードへ入れる場合は、地図名をそれぞれ異なる値にしてください。出典記録もAT5と一緒に保管してください。

魚探ではChart source一覧から、作成時に指定した地図名を選びます。メニュー名や操作方法は機種により異なります。Ti2での表示設定手順は [TI2_DISPLAY_GUIDE.md](./TI2_DISPLAY_GUIDE.md) を参照してください。

## 任意の変換エンジン

通常は内製Pythonエンジンを使います。IMC・SeaBathyはWindows版のみ対応し、インストーラーには同梱していません。以下は従来方式との比較や互換性確認など、IMCまたはSeaBathyで変換したい方のみ参照してください。両方を導入する必要はありません。変換後の検証にはどのエンジンでも既定の内製Validatorを用います。AT5 Map Viewerも内製機能であり、別の外部エンジンは不要です。

<details>
<summary>Insight Map Creator（IMC）を使用する場合</summary>

1. Windows x64版のIMCを配布元から取得し、[IMC導入手順](./IMC_INSTALL.md)に従って本体ZIPを展開します。IMCは本リポジトリに同梱していません。
2. **Sample ZIPは展開せず、IMC本体の近くに残すことを推奨します。** すでに展開済みなら、IMC_Sampleフォルダーを本体の近くに残してください。
3. ツールの「変換エンジン」でIMCを選び、「IMC設定」を開きます。「参照…」から `InsightMapCreator.exe` を選択するか、エクスプローラーでコピーしたパスを貼り付けて保存します。
4. Raster Mode設定は付属Sampleから自動取得されます。個別に設定ファイルを選ぶ必要はありません。本体を移動した場合はパスを再登録してください。

</details>

<details>
<summary>SeaBathyを使用する場合</summary>

1. [AT5 Chart Maker v1.5.0](https://github.com/SeaBathy/AT5-Chart-Maker/releases/tag/v1.5.0) を取得し、フォルダー全体を展開します。本体は本リポジトリに同梱していません。IMCは不要です。
2. ツールの「変換エンジン」で「SeaBathy」を選び、「SeaBathy設定」を開きます。展開したフォルダーの `program\sat2at5.exe` を指定して保存します。
3. 英字を1文字以上含む半角英数字・ハイフン1～24文字の地図名を指定します。Elite Ti2では表示・拡大縮小を確認済みです。初めて利用する機種では小さな範囲で確認してください。

</details>

## 画面イメージ

![AT5地図範囲設定ツール](docs/images/at5-map-builder-range-ui.webp)

地図範囲の指定、概算容量、出力先の設定を行う画面です。

![Ti2でKanagawaNanbuを表示](docs/images/ti2-chart-source-kanagawa-nanbu.jpg)

Ti2のChart source一覧から「KanagawaNanbu」を選んで表示した例です。

## ズームレベル（ZL15・ZL16・ZL17）

このツールのZLは、地図画像を作成する際の出力ズームレベルです。1回の作成で1つ選びます。魚探で切り替える設定ではありません。ZLを上げるほど細かい地図画像を使えますが、同じ範囲を作るためのタイル数が増え、処理時間やデータ容量も大きくなります。

| ズームレベル | 特徴 |
| --- | --- |
| ZL15 | 3段階の中では最も軽く、比較的広い範囲を作るのに向いています。 |
| ZL16 | ZL15より一段細かく、詳細さとデータ量の中間です。 |
| ZL17 | 最も細かく表示できますが、同じ範囲ではタイル数が最も多くなります。 |

ズームレベルが1段上がるごとに、同じ長さを表すピクセル数は約2倍（1ピクセルが表す地上の範囲は約半分）になり、同じ地理範囲に必要なタイル数は約4倍になります。実際のファイル容量は画像の内容や圧縮率によって変わります。また、元の地図や航空写真に細部がない場所では、ZLを上げても情報は増えません。 ZL15からZL17へ上げると、同じ範囲でタイル数は目安として約16倍になります。

## 日本の地図への対応

### 背景地図と湖沼図

背景には国土地理院の標準地図または全国最新写真（シームレス）を選べます。航空写真タイルはZL14以上で提供されるため、プレビューで広域を表示するときは標準地図を背景にし、航空写真タイルが利用できるズームで写真を重ねます。これはプレビューの表示方法で、作成時に選んだ背景地図は変わりません。湖沼図（等深線）を有効にすると、選んだ背景地図に等深線を重ねて一枚の画像として出力します。湖沼図の等深線は背景地図に焼き込まれるため、魚探上で湖沼図の等深線だけを個別に表示・非表示にはできません。等深線あり・なしを別々に使いたい場合は、設定を変えて地図をそれぞれ作成し、異なる地図名を付けてください。

湖沼図は国土地理院が調査・公開している湖沼の範囲だけで利用できます。海の等深線や未整備の湖沼を追加する機能ではありません。航空写真は全国最新写真（シームレス）の提供状況に従います。複数の時期・提供元の写真を組み合わせたタイルのため、場所によって撮影時期や画質が異なり、写真がない範囲や水面などで空白・継ぎ目が見える場合があります。 ビルド時に航空写真タイルが404で取得できない場合は、そのタイルを標準地図で補って処理を続けます。ZL15～17を切り替えてもブラウザーのプレビュー倍率は変わりません。ZLはAT5作成時の画像解像度を指定します。

### Ti2での航空写真・ZL17地図の表示例

航空写真を背景に選び、ZL17で作成した地図をElite Ti2で表示した例です。地図名「Hiratsuka17Pic」で航空写真、「Hiratsuka17」でZL17の地図を確認しています。

![Elite Ti2で航空写真を使った地図を表示](docs/images/ti2-aerial-chart-source.jpg)

![Elite Ti2でZL17の地図を表示](docs/images/ti2-zl17-chart-source.jpg)

## USGS地図への対応

2026年12月11日、USGS The National Map Help DeskからImagery Onlyサービスの画像の利用・再公開について回答を受け、フロリダキーズの航空写真のWeb UI・Elite Ti2実機表示例を[英語README](./README.en.md#usgs-aerial-imagery-example-on-elite-ti2)に再掲載しました。アラスカの商用画像などの例外があるため、生成範囲の制限と試験対応は維持します。

USGS Topoは正式対応とします。USGS Imagery Onlyは試験対応で、生成範囲を南北緯24～50度（北緯）、西経125～66度の矩形内に限定します（余白を含む）。この矩形は米国本土の国境やNAIPの提供範囲を厳密に示すものではありません。アラスカ等は生成対象外です。航空写真の取得・変換前に、対象範囲と補完に使われる画像の権利を確認してください。UIでは実行時に確認を求め、CLIでは確認済みの場合のみ `--confirm-imagery-rights` を指定します。確認できない場合は地形図を使用してください。確認操作は許諾の証明ではありません。

背景地図に「US: USGS / 地形図」を選ぶと、USGS The National Mapの **USGS Topo** タイルを利用します。境界、地名、交通網、標高、河川・湖沼、土地被覆などをまとめた地形図で、等高線も含まれます。表示される情報や細かさは地域とズームレベルによって異なります。

「US: USGS / 航空写真」はUSGS Imagery Onlyタイルを使います。高解像度の航空写真は主に米国本土を対象とし、地域により画像の解像度や撮影時期が異なります。アラスカなどでは解像度が低く、米国外では詳細な航空写真が利用できない場合があります。航空写真はZL16までのため、選択中はZL17を選べません。USGS Topoは出力ズームZL15～17を選べます。

USGSタイルが提供されない場所では、1段低いズームのタイルから該当部分を補ってビルドを続けます。その範囲は周囲より解像度が低くなる場合があります。補完元のタイルも取得できない場合はビルドが失敗します。まず小さな範囲で取得し、生成結果と機器上の表示を確認してください。米国向けに公開・配布する場合は、対象範囲の出典・利用条件を個別に確認してください。

出典：USGS Topoは、USGSおよび各データ提供元を含むサービスの著作権表示を、出典記録ファイルと地図プレビューに記載します。詳細は[USGS Topoサービス情報・出典表示](https://basemap.nationalmap.gov/arcgis/rest/services/USGSTopo/MapServer)を参照してください。航空写真の出典は「USDA, USGS The National Map: Orthoimagery」です。利用条件については[USGSの案内](https://www.usgs.gov/faqs/what-are-terms-uselicensing-map-services-and-data-national-map)と[地図データの権利・安全に関する案内](./DATA_AND_SAFETY.md)を確認してください。

## カナダの地図への対応（バージョン0.4.0）

背景地図「CA: NRCan / 標準地図」を選ぶと、Natural Resources CanadaのCanada Basemap Transportation（CBMT）を利用できます。初期範囲はマニトバ州Lac du Bonnet周辺です。ZL15～17を選べますが、元データの詳細度は地域によって異なります。まず小範囲で試し、実機表示を確認してください。出典・利用条件は[地図データの権利・安全に関する案内](./DATA_AND_SAFETY.md)を参照してください。

### 対応範囲

| 地図データ | 提供元 | 対応範囲 |
| --- | --- | --- |
| 標準地図 | NRCan（CBMT） | カナダ全域 |
| 衛星画像（2016年） | EOX | カナダ全域 |
| 湖沼等深線 | マニトバ州政府（Waterbody Contours） | マニトバ州の調査済み湖沼のみ |
| 高解像度航空写真 | — | 未対応 |

背景地図と湖沼等深線は別々の提供元から取得し、合成してAT5地図を作成します。

- 「CA: EOX / 衛星画像（2016年）」はSentinel-2の衛星画像（約10m解像度）です。高解像度の航空写真ではありません。ZL15～17ではZL14の画像を拡大して出力します。ネイティブタイル1000枚以内に範囲を限定します。
- カナダの背景地図で「湖沼図（湖の等深線）を重ねる」をオンにすると、マニトバ州のWaterbody Contoursを合成します。調査済み湖沼のみで、等深線がない水域の水深は不明です。数値は提供元のラベルをそのまま描画します。
- Lac du Bonnetは州の台帳に等深線データなしと記載されています。等深線の確認にはGull Lake周辺（50.403, -96.523, 50.416, -96.502）を利用できます。
- Gull Lake周辺では、標準地図・衛星画像のそれぞれに等深線を重ねたAT5地図（ZL16）を作成し、Lowrance Elite Ti2で表示を確認しています。日本・米国の既存地図についても、今回の更新後に同機種で表示を確認しています。

### 高解像度航空写真・湖沼等深線への今後の対応

EOXの衛星画像は、日本や米国で利用できる高解像度航空写真に比べて拡大時に画素が粗く見えます。出力ZLを上げても元画像にない細部は増えません。

高解像度航空写真や他の州・地域の湖沼等深線に対応するには、それぞれの地域で利用可能な地図データの提供元を追加する必要があります。今後は利用者からのリクエストに応じて、データの提供範囲、利用条件、技術的な実現性を調査し、対応を検討します。

高解像度航空写真や湖沼等深線の追加をご希望の場合は、[Facebookユーザーコミュニティ](https://www.facebook.com/groups/4632475730403699/)または[GitHub Discussions](https://github.com/tocoma0201/at5-map-builder/discussions)へ、ご希望のデータの種類、地域名や緯度・経度を添えてご連絡ください。利用可能な地図データの提供元についての情報も歓迎します。

### Gull Lakeの表示例（Web UI）

<details>
<summary>Web UIの比較画像を見る（2枚）</summary>

マニトバ州Gull Lakeの同じ範囲を、ZL16で標準地図と衛星画像に等深線を重ねて比較した例です。

![NRCan標準地図とマニトバ州の湖沼等深線](docs/images/ca-cbmt-contours-builder-preview.webp)

出典：Natural Resources Canada（Open Government Licence – Canada）、Government of Manitoba（OpenMB Information and Data Use License）。

![EOX衛星画像とマニトバ州の湖沼等深線](docs/images/ca-satellite-contours-builder-preview.webp)

出典：EOxCloudless https://cloudless.eox.at by EOX IT Services GmbH (Contains modified Copernicus Sentinel data 2016)、[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)。衛星画像を拡大表示し、Government of Manitoba（OpenMB）の等深線を重ねています。

</details>

同じ範囲をElite Ti2で表示した実機写真2枚は、[英語READMEの実機表示例](./README.en.md#gull-lake-examples-on-elite-ti2)に掲載しています。

## オーストラリアの地図への対応

- **AU: GA / 地形図**：Geoscience AustraliaのNational Base Map（CC BY 4.0）。元タイルはZL16までで、ZL17は拡大表示です。
- **AU: EOX / 衛星画像（2016年）**：カナダと同じ約10m解像度の衛星画像です。ZL15～17はZL14の画像を拡大して出力します。高解像度の航空写真ではありません。
- 対応範囲は本土・タスマニア周辺（南緯9～45度、東経112～154.5度の矩形）です。初期範囲はシドニー周辺です。水深等深線は未対応です。
- シドニー湾周辺で、地形図・衛星画像の両方をZL16のAT5地図に変換し、Lowrance Elite Ti2で表示を確認しました。

EOXの衛星画像は、日本や米国の高解像度航空写真と比べて細部が粗く、護岸や小さな地形の確認には適しません。出力ZLを上げても元画像にない細部は増えないため、詳細な地図が必要な場合はGA地形図を推奨します。

高解像度航空写真や水深等深線は、州・地域ごとのデータ提供範囲、利用条件、技術的な実現性を調査し、要望に応じて対応を検討します。[Facebookユーザーコミュニティ](https://www.facebook.com/groups/4632475730403699/)または[GitHub Discussions](https://github.com/tocoma0201/at5-map-builder/discussions)へ、希望する地域名や座標、データ提供元の情報をお寄せください。出典・利用条件は[地図データの権利・安全に関する案内](./DATA_AND_SAFETY.md)をご覧ください。

<details>
<summary>シドニー湾のElite Ti2実機表示例（GA地形図・ZL16）</summary>

![シドニー湾のGA地形図を表示したElite Ti2](docs/images/au-topo-fishfinder.webp)

Chart source: `TestAUGA16`。出典：© Commonwealth of Australia (Geoscience Australia) 2025、© OpenStreetMap contributors、[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)。その他のデータ提供元：[National Base Mapの全出典](https://services.ga.gov.au/gis/rest/services/NationalBaseMap/MapServer)。地図をAT5へ変換して表示しています。

</details>

## アルゼンチン・ウルグアイの地図への対応

バージョン0.6.0で、ラプラタ川周辺の要望に応えてアルゼンチン・ウルグアイの地図に対応しました。初期範囲・実機テスト用範囲はブエノスアイレスとモンテビデオ周辺です。

| 地域・地図 | 詳細 |
| --- | --- |
| AR: IGN / 標準地図（試験） | Argenmap。ZL16まで、ZL17は拡大のみ。公開利用条件と対象範囲の取得・変換条件を確認して利用してください。 |
| AR: EOX / 衛星画像（2016年） | 約10m解像度。ZL15以上は拡大のみ。細部の判読には不向きです。 |
| UY: IDE / 標準地図（試験） | Capa base IDEuy。ZL16まで、ZL17は拡大のみ。 |
| UY: IDE / 航空写真（2017–2018年） | 全国32cm・市街地10cmの元画像。出力はZL17まで。 |

範囲は両国本土周辺の矩形で制限しますが、全領域のデータ提供を保証するものではありません。水域・国境付近などで画像が欠落することがあります。水深等深線は未対応です。2026年12月21日、4種類すべてをZL16で生成し、Lowrance Elite 7 Ti2で表示確認しました。両国の標準地図では海岸線や道路が判読でき、ウルグアイの航空写真では沿岸の詳細も確認できました。EOXは解像度が低く、詳細な釣り場の識別には適しません。実機確認は選択した小範囲での表示結果であり、全地域の精度や網羅性を保証するものではありません。

新規地図ソースのネイティブタイル取得上限は1,000枚です。範囲を狭めるか、出力ズームを下げてください。出典・利用条件は[地図データの権利・安全に関する案内](./DATA_AND_SAFETY.md)をご覧ください。

### ZL16のプレビューと実機表示例

EOXは解像度が低いため写真の掲載を省略しています。各項目を展開するとWebプレビューとElite 7 Ti2でのAT5表示例を確認できます。

<details>
<summary>アルゼンチン：ブエノスアイレス — IGN標準地図</summary>

**Webプレビュー**

![アルゼンチン：ブエノスアイレス — IGN標準地図 — Web preview](./docs/images/ar-ign-builder-preview.webp)

**Elite 7 Ti2 — TestARIGN16 (ZL16)**

![アルゼンチン：ブエノスアイレス — IGN標準地図 — Elite 7 Ti2](./docs/images/ar-ign-fishfinder.webp)

出典：Instituto Geográfico Nacional (Argentina) / Argenmap; © OpenStreetMap contributors. [IGN](https://www.ign.gob.ar/descargas/tyc3.html) / [OpenStreetMap](https://www.openstreetmap.org/copyright).

</details>

<details>
<summary>ウルグアイ：モンテビデオ — IDE標準地図</summary>

**Webプレビュー**

![ウルグアイ：モンテビデオ — IDE標準地図 — Web preview](./docs/images/uy-ide-builder-preview.webp)

**Elite 7 Ti2 — TestUYIDE16 (ZL16)**

![ウルグアイ：モンテビデオ — IDE標準地図 — Elite 7 Ti2](./docs/images/uy-ide-fishfinder.webp)

出典：IDE Uruguay / Capa base IDEuy — [Licencia de Datos Abiertos – Uruguay](https://www.gub.uy/agencia-reguladora-compras-estatales/datos-y-estadisticas/datos/licencia-datos-abiertos).

</details>

<details>
<summary>ウルグアイ：モンテビデオ — IDE航空写真（2017～2018年）</summary>

**Webプレビュー**

![ウルグアイ：モンテビデオ — IDE航空写真（2017～2018年） — Web preview](./docs/images/uy-aerial-builder-preview.webp)

**Elite 7 Ti2 — TestUYIMG16 (ZL16)**

![ウルグアイ：モンテビデオ — IDE航空写真（2017～2018年） — Elite 7 Ti2](./docs/images/uy-aerial-fishfinder.webp)

出典：IDE Uruguay / Mosaico Nacional-Urbano 2017–2018 — [Licencia de Datos Abiertos – Uruguay](https://www.gub.uy/agencia-reguladora-compras-estatales/datos-y-estadisticas/datos/licencia-datos-abiertos).

</details>

## 地図タイル欠落時の処理

ZL17を指定しても、地域や提供元によってはZL17の画像が存在しない場合があります。
この場合は、地図の「表示サイズ」だけがZL17相当になり、補完部分の情報量は低いZLのままです。

- **USGS地形図・USGS航空写真・日本の標準地図・GA地形図**：タイルがHTTP 404の場合に限り、同じ地図の親ズームから該当領域を切り出して拡大します。ZL10まで取得できなければエラーで中断します。
- **日本の航空写真（全国最新写真・シームレス）**：HTTP 404のタイルは従来どおり日本の標準地図で代替します。写真ではなくなる部分があることに注意してください。
- **日本の湖沼図**：地理院が提供していない湖のタイルは透明として処理し、背景地図は維持します。
- **HTTP 403・429・500等の通信エラー**：地図が存在しないとは断定せず、エラーを報告して中断します。

実行後に「直接取得・キャッシュ利用」「親ズームから補完」「別ソースで代替」
「湖沼図の未提供」を集計表示し、`source-metadata.json` の `tile_summary` に記録します。
補完に使用した最も低いZLや、対象タイルの全件が補完だった場合の警告も表示します。
ログは一枚ずつの補完メッセージを連続表示する代わりに、結果をまとめて表示します。

**注意：** 旧バージョンは補完した画像を元のZLのキャッシュとして保存していました。
旧出力を再調査するときは、再生成コマンドに `--refresh` を付けてください。
また、既存PNGを再利用した場合、その分のタイル状況は新しい集計に含まれません。
今回の変更以降は合成したタイルを元タイルとしてキャッシュしません。

## 法的な注意と安全

- MIT Licenseは本ツールのプログラムに適用されます。国土地理院の地図タイル、生成した地図データ、IMCには適用されません。それぞれの利用条件に従ってください。
- USGS The National Mapのサービスは出典表示を求めています。USGS Topoは複数機関・データ提供元の地理情報を含み、Imagery Onlyも複数の画像ソースを含みます。地域・タイルごとの条件を確認し、USGSの出典表示だけで全ての権利確認や必要な手続きが済むとはみなさないでください。
- 地理院タイルを使った地図を公開・配布する場合は、利用形態に応じて測量法上の承認申請が必要になることがあります。公開前に国土地理院の案内で確認してください。申請が不要な場合も、地図の出典を明記してください。
- ビルドで使った地図ソース・出典・範囲・出力ズームを記録したテキストファイルをAT5と一緒に保存します。この記録は利用許諾や法令上の手続きが完了した証明ではありません。利用者は、生成地図の配布・公開・使用前に、対象地域の最新の公式条件と必要な手続きを確認してください。
- 生成地図は正式な航海用海図ではありません。位置・海岸線・水深・障害物の正確性、完全性、最新性、機器との適合性を保証しません。利用者自身が内容と機器上の表示を確認し、正式な海図・機器の説明書・現地情報を参照して利用方法や航行を判断してください。
- 本ツールおよび生成地図は現状有姿で提供されます。適用法令で認められる範囲で、提供者は生成地図の利用または利用不能から生じる損害について責任を負いません。この記載は、適用法令により制限できない責任を除外するものではありません。免責文だけで全ての法域における法的責任を排除できるとは限りません。
- 詳細：[地図データの権利・安全に関する案内](./DATA_AND_SAFETY.md)。公式情報：[USGS Topo](https://basemap.nationalmap.gov/arcgis/rest/services/USGSTopo/MapServer)、[USGS Imagery Only](https://basemap.nationalmap.gov/arcgis/rest/services/USGSImageryOnly/MapServer)、[The National Mapの利用条件](https://www.usgs.gov/faqs/what-are-terms-uselicensing-map-services-and-data-national-map)、[地理院タイル一覧（対象範囲・ズームレベル・出典）](https://maps.gsi.go.jp/development/ichiran.html)、[国土地理院・測量成果の利用手続](https://www.gsi.go.jp/LAW/2930-index.html)、[地理院タイル利用上の注意](https://www.gsi.go.jp/kikakuchousei/kikakuchousei40182.html)

## ライセンス

本ソフトウェアは [MIT License](./LICENSE) で提供します。地図データ・IMCの権利や利用条件は各提供元に帰属します。
