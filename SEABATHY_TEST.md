# SeaBathy AT5 Chart Maker 利用ガイド

[English](./SEABATHY_TEST.en.md) | [AT5 Map Builder 日本語README](./README.md)

## はじめに

AT5 Map Builderの既定の変換エンジンは内製Pythonです。SeaBathyは、変換結果の比較や互換性確認などを行いたい方のための任意の外部変換エンジンです。SeaBathyを利用する場合にもInsight Map Creator（IMC）は不要です。

SeaBathy本体は別途インストールしてください。本リポジトリにはSeaBathyの実行ファイルやGPLソースコードを同梱していません。Elite Ti2でUSGS地図の表示・拡大縮小を確認済みです。その他の機種での互換性は保証しません。生成された地図を航海用として使用しないでください。

## 1. Windowsでのセットアップ

1. [日本語READMEのセットアップ手順](./README.md#セットアップ)に従ってAT5 Map BuilderとPythonを用意し、`setup.ps1` を実行して依存ライブラリーをインストールします。
2. SeaBathyの公式リリースから [AT5 Chart Maker v1.5.0](https://github.com/SeaBathy/AT5-Chart-Maker/releases/tag/v1.5.0) を取得します。
3. ZIPをPC内の任意の場所に展開します（例：`C:\SeaBathy`）。実行ファイルだけを取り出さず、フォルダー全体を保持してください。
4. `Start_AT5_Map_Builder.bat` をダブルクリックし、ブラウザーで地図設定画面を開きます。
5. 「変換エンジン」で「SeaBathy」を選択します。
6. 「SeaBathy設定」を開き、「参照…」から展開先の `program\sat2at5.exe` を選択して保存します（例：`C:\SeaBathy\program\sat2at5.exe`）。SeaBathyを選択した場合のみこの設定が表示されます。IMCの設定は不要です。

## 2. AT5地図を生成する

1. 最初は相模湾など、表示結果を確認しやすい小さな地域を選択します。背景地図の利用条件を確認してください。
2. 出力ズームレベルをZL16に設定します。
3. 地図名（AT5先頭文字）に地図名（例：`TestSB16`）を入力します。地図名は必須で、半角英数字・ハイフン1～24文字、英字を1文字以上含めます。
4. 初回は出力先にPC内のフォルダーを指定します。最初から魚探用SDカードへ出力しないでください。
5. 必要に応じて「作成成功後にAT5 Map Viewerを開く」をチェックし、「PowerShellで実行」を押します。
6. PowerShellのログで変換と内製Validatorによる検証が成功したことを確認し、出力フォルダー内のAT5と出典記録ファイルを確認します。

既存のラスター画像処理を再利用し、合成PNG → XYZタイル → TMS方式のMBTiles → SeaBathy（sat2at5）でAT5変換 → 内製Validatorによる検証 → 出力の順で処理します。検証に失敗した地図は出力先へコピーしません。SeaBathyはIMC専用のフィルター設定には対応していません。元地図の利用条件と提供範囲の制限も引き続き適用されます。

## 3. 出力ファイルと地図名

SeaBathy・内製PythonのAT5ファイル名はIMCと同じ形式に統一しています。SeaBathyが生成したAT5の内部は変更しません。

```text
TestSB16_3DTexture_1.at5
TestSB16_3DTexture_2.at5
...
TestSB16_3DTexture_8192.at5
TestSB16_SOURCE_NOTICES.txt
```

分割されたファイルには解像度の後に分割番号が付きます（`<地図名>_3DTexture_<解像度>_<分割番号>.at5`）。

- 異なる地図名の地図セットは、同じ出力フォルダーに保存できます。
- 同名の地図がある場合、3エンジンともビルド前に上書き確認します。承認した場合のみ変換・検証成功後に一組で置き換え、失敗時は既存地図を保持します。
- 同一地図名で異なる変換エンジンの出力を混在させないでください。
- 出典と注意事項を記録した `<地図名>_SOURCE_NOTICES.txt` はAT5と一緒に保管してください。MBTilesおよびSeaBathyが生成する補助ファイル（存在する場合）はビルドごとの作業フォルダーに残ります。

## 4. AT5 Map Viewerと実機で確認する

### PC上での確認

生成時にViewerの起動を選択するか、UIの「既存AT5を開く（AT5 Map Viewer）」から生成済みAT5を表示できます。ViewerはAT5を読み戻した結果を表示します。内製ValidatorとViewerの使用に外部IMC・SeaBathyは必要ありません（SeaBathyでの変換自体にはSeaBathyが必要です）。

解像度を切り替えて地図の表示範囲や画像を確認してください。構造、必要解像度、網羅性、元画像とのサンプル比較による検証に合格しても、実機互換性や地理的な正確性、航行安全を保証するものではありません。詳細は [AT5 Validator / Viewer](./AT5_VALIDATION.md) を参照してください。

### 魚探での確認

1. 既存のSDカードをバックアップし、可能であれば別のテスト用SDカードを使用します。
2. ファイル配置は対象機器の手順を確認してください。AT5 Map Builderの通常手順では `ShadedRelief` フォルダーを使用します。SeaBathyの[開発元の技術ガイド](https://github.com/SeaBathy/AT5-Chart-Maker/blob/v1.5.0/docs/TECHNICAL.md)にはカード直下への配置案内もあるため、実機での認識は機種別に確認してください。ファイル名は変更せず、同じ地図セットを重複配置しないでください。
3. 魚探のChart sourceから作成した地図名を選択し、同一地域のIMC生成地図があれば比較してください。Elite Ti2の操作手順は [TI2_DISPLAY_GUIDE.md](./TI2_DISPLAY_GUIDE.md) を参照してください。
4. 次の項目を確認します。

| 確認項目 | 確認内容 |
| --- | --- |
| 地図名 | Chart sourceで識別できるか |
| 表示範囲・海岸線 | 指定地域が表示され、既知の地形と一致するか |
| 地名・画像 | 欠落、崩れ、異常な色がないか |
| 座標 | 同じ位置の緯度・経度（DMSなど）を比較する |
| 拡大・縮小と地図切替 | 各倍率で表示でき、別地図へ切り替えられるか |

実機での確認結果は機種名・ファームウェアバージョンとともに、[GitHub Discussions](https://github.com/tocoma0201/at5-map-builder/discussions)などでお知らせください。生成地図は正式な航海用海図ではありません。

## 5. 開発者向け自動テスト

通常の地図作成には不要です。リポジトリのフォルダーでPowerShellを開き、実際のSeaBathyの実行ファイルを指定して実行します。Pythonコマンドはセットアップに使用したものに合わせてください。

```powershell
$env:SEABATHY_EXE = 'C:\path\to\program\sat2at5.exe'
python -m unittest test_seabathy_backend -v
```

環境変数 `SEABATHY_EXE` を指定しない場合、実際の外部変換器を使用するテストはスキップされます。それ以外のテストでは人工画像と模擬変換器を使用します。WindowsのsmokeテストではSHA-256を固定した公式v1.5.0 ZIPと人工画像を使用し、認証情報は不要です。実変換器テストには共通デコーダー・Validator・Viewerの確認も含まれます。

## 6. リリース前総合テスト

全地図ソースを対象にした手動変換テスト、画面イメージ、成果物、外部に保管する比較基準については [RELEASE_CHECK.md](./RELEASE_CHECK.md) を参照してください。通常の利用者が実行する必要はありません。

関連資料：[日本語README](./README.md) | [地図データの権利・安全上の注意](./DATA_AND_SAFETY.md) | [AT5 Validator / Viewer](./AT5_VALIDATION.md)
