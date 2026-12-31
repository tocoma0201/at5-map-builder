# 内製AT5変換エンジン（Atlas v12）

## 完成した範囲

- 入力：既存Builderの source-metadata.json と imc-input のXYZ PNGチャンク。
- Lowrance球面Mercator上の256×256タイルを各解像度 1～8192 m/px に生成。
- PillowのネイティブDDS/DXT1（BC1）エンコーダを使用。
- SQLite中間形式を経て、非制限 Atlas v12 ラスタの実際の .at5 を生成。
  ヘッダー、CRC、非制限整合性マーカー、タイル索引、分割ファイルに対応。
- 全タイルの座標・BC1ペイロードを読み戻して中間データと完全比較。
  さらにValidatorで元画像とのサンプル比較・指定領域の網羅性を検証する。
- 内製エンジンではIMC / sat2at5.exe 不要。GUIの既定値は内製Python。
- SDコピー前にValidatorを実行し、同名地図は確認後、検証・出典作成に成功した場合のみ置き換える。
  Viewerは実AT5から読み戻した画像を表示する。

自己生成したSeaBathy v1.5.0の人工AT5（1 m/px、8192 m/px）2ファイルを
同じタイル、地図名、日付で再構築し、全バイト一致を確認した。
Windowsの外部検証器との相互運用はsmokeテストで追試する。
Elite Ti2でUSGS地図の表示と拡大縮小を確認済み。Cade氏の2015年GeoTIFFも3エンジンで変換しViewer表示確認済み。未検証の機種・IMC形式全般への対応は保証しない。内製版が既定で、SeaBathy/IMCも選択可能。

## ライセンスと由来

Pythonで独立したシリアライザーを記述しGPLプログラムを呼び出さず、
そのソースコード・バイナリを製品に同梱しない。人工AT5の実測のほか、
フォーマット事実・整合性計算の確認にSeaBathy v1.5.0の公開GPL実装
(src/at5.cpp、src/at5.hpp)も参照した。コードや定数表を直接転記していないが、
クリーンルーム実装とはいえず、MITでの配布可否を法的に保証するものではない。
正式公開前にライセンス上の独立性の確認を行うこと。
市販・暗号化・機器制限付き海図や制限解除は対象外。

## CLI（Pillow 13.0.0で試験）

必要に応じて `python -m pip install "Pillow==13.0.0"` を実行する。

```powershell
python build_at5_map.py --backend native --at5-prefix Native01 --bbox 35.140 139.130 35.155 139.150 --zoom 16 --view-at5
python at5_validator.py --native --input builds/map/native-run/at5
python at5_map_viewer.py --native --input builds/map/native-run/at5 --out native-viewer
```

上のパスは例。初回はPC内のフォルダーに保存し、使用する機種で確認する。

中間ファイルを扱う場合：

```powershell
python at5_native.py build --expected builds/map/source-metadata.json --source-dir builds/map/imc-input --out map.at5stage
python at5_native.py verify --input map.at5stage --source-dir builds/map/imc-input
python at5_native.py export --input map.at5stage --out native-at5 --name Native01
```

.at5stage 自体はAT5ではない。export後のファイルがAT5。
exportの単独実行は中間データとの完全比較を行うが、元画像との比較は別途Validatorを使用。
既存の `--backend native-stage` は中間形式専用。

## 性能（人工2048×2048 RGB、ZL15、Linux・Pillow 13.0.0）

`python benchmark_at5_native.py` で再現可能。
- 2,067タイル・14解像度：中間生成1.974秒、検証込み2.234秒。
- 実AT5書き出し・全タイル照合・画像検証0.514秒。合計2.748秒。
- 分割閾値14 MiBの試験で17個、合計67,782,410 bytes。
- 320点のRGB平均絶対誤差1.649/255、閾値超過0点。
- 人工データ、別環境なのでSeaBathyとの性能比較ではない。現時点でC++移行不要。

実機試験と検証記録は [AT5_ENGINE_ACCEPTANCE.md](AT5_ENGINE_ACCEPTANCE.md) を参照。

## 残課題

他機種での実機表示、透明度、ベクター・深度は未対応または未確認。GeoTIFFはBuilderのラスター取込経由で対応する。
近傍サンプリング、不透明RGB専用、最大10万タイル。巨大地図の実運用は未測定。
内製Validatorは構造・索引および整合性マーカーを確認するが、単独で全画像の改変を
検出する保証はない。内製ビルド時は全タイルの完全比較と元画像サンプル確認を追加する。
魚探固有表示や航海用としての正確性を保証するものではない。
