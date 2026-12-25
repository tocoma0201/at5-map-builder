# 内製AT5変換エンジン（第1段階、実験版）

## 目標・ライセンス境界

AT5 Map Builderの現行MITライセンスを維持するため、既存IMC/SeaBathy
バックエンドをそのまま残し、Pythonの独立実装を追加する。既存のGPL
コンバータのソースやバイナリの同梱・移植は行わない。GPLとの関係について
法的な保証やクリーンルーム開発の保証を意味しない。外部公開前に実装の
由来・依存ライセンス・フォーマット相互運用に関する条件を確認する。

参照するのは公開の機能仕様、既存のBuilderで利用している投影方式・
画像形式、自己作成の非制限AT5ファイルの観察結果のみ。市販・暗号化・
機器制限付き海図や鍵の回避処理は対象外。

## 現在できること

- 入力：既存Builderの source-metadata.json と imc-input のXYZ PNGチャンク。
- Lowrance球面Mercator上の256x256タイルを1～8192 m/pxの各レベルに生成。
- PillowのネイティブDDS/DXT1（BC1）エンコーダを用いる。南から格納。
- SQLite中間ファイルにタイルとハッシュを記録。欠損・重複・範囲・
  解像度・元画像との色比較を内製検証で実施。
- 復号した中間データをブラウザで表示（元画像の表示ではない）。
- 外部IMC/SeaBathy不要で上記を実行。Windows/Linux向けPythonのみ。

**重要：中間ファイル .at5stage はAT5ではなく実機に入れられない。**
Atlas v12のヘッダー・チャート属性・CRC・コンテナの参照情報を
実測したうえで独立実装する必要がある。今回は未確認のバイナリを
.at5として出力することを避けた。既存のAT5 Validator/Viewerの外部
検証器依存もまだ残る。実機テスト・独立した実AT5相互検証を完了するまで
既存バックエンドをデフォルトのまま維持する。

## 操作（Pillow 13.0.0で試験）

```powershell
python at5_native.py build --expected builds/map/source-metadata.json --source-dir builds/map/imc-input --out map.at5stage --finest 1 --coarsest 8192
python at5_native.py verify --input map.at5stage --source-dir builds/map/imc-input --expected builds/map/source-metadata.json
python at5_native.py preview --input map.at5stage --out stage-preview
```

stage-preview/index.html をブラウザで開く。既存BuilderのビルドCLIでも
`--backend native-stage` を明示すれば地図取得後に中間ファイルを作る。
SDカードへのコピーとAT5 Viewer自動起動は拒否する。GUI選択肢は既存
SeaBathy/IMCのまま。中間形式の出力は正式な変換成功と混同しないこと。

## 性能試験（ローカルLinux、人工ノイズ入り2048x2048 RGB PNG、ZL15）
再測定: `python benchmark_at5_native.py`。

- 2,067タイル（14解像度）、生成2.005秒、約1,031タイル/秒。
- ハッシュ・範囲・RGBサンプル検証込み2.307秒。ファイル68,972,544 bytes。
- RGB比較320点、平均絶対誤差1.649/255、閾値超過0。
- CPU/入出力/画質/範囲が違うためSeaBathyとの速度比較には使わない。
- 現時点ではC++全面移行不要。実データ・Windows・大容量を計測後、
  必要ならボトルネックだけをネイティブ化する。現状最近傍サンプリング、
  不透明RGB専用、10万タイル上限、チャンク2個のキャッシュ。
  ベクター・深度データ・GeoTIFF直接入力・透明度・巨大チャート分割未実装。

## 次の段階

1. Windows smoke testの自己生成非制限AT5サンプルを成果物として保存し、
   既存IMC自作AT5と照合してコンテナの仕様を確定する。
2. 中間タイルから正規AT5を書き出す独立ライター、内製の読み戻しと
   整合性検証を作成する。未知・制限付き形式は明示拒否。
3. SeaBathy/IMCによる実出力および実機表示を比較し、速度・画質を測定。
4. 内製版を既定値へ切替。外部版はオプションとして保持する。
