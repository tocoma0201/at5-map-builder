# AT5 Map Viewer / Validator

## 日本語

全変換エンジンのビルド後検証と独立CLIのValidator/Viewerは、既定で外部EXE不要の
内製Pythonデコーダーを使う。対応は確認済みの非制限Atlas v12ラスタ形式に限定する。
必要な場合だけCLIの `--decoder-exe` で別途インストールした SeaBathy AT5 Chart Maker
v1.5.0 の `sat2at5.exe` を外部診断器として明示指定できる。
タイル索引の解析、BC1画像の復号、座標・画像の検証、ブラウザ表示は Python 側。
SeaBathyのソースコードやバイナリは同梱しない。非制限形式と確認できないファイルは拒否する。

### Builder から使う

- 変換エンジンの既定は内製Python。IMC設定・SeaBathy設定は選択したエンジンでのみ表示し、sat2at5.exe はSeaBathy変換時のみ必要。
- 変換後、コピー前に CLI Validator が自動実行される。失敗・未対応時はビルド失敗。
  既存のSDカード向け出力を検証失敗で更新しない。作業フォルダーには JSON を保存。
- 同名地図への出力は3エンジン共通の確認を経て、変換・検証・出典作成・一時コピー成功後に一組で置き換える。
- 「作成成功後にAT5 Map Viewerを開く」をチェックすると、変換・検証・指定先へのコピー・出典記録がすべて成功した場合に限り、AT5から読み戻した画像を
  解像度別に表示するブラウザ用 index.html を作業フォルダー内に生成する。
  Viewer の作成失敗は警告とし、地図作成・検証の成功結果とは区別する。
- 「既存AT5を開く（AT5 Map Viewer）」から生成済みAT5を開ける。同じ先頭文字の既知のファイル名は同じフォルダーから自動選択される。明示的な複数選択も可能。
- IMCで内製Validatorが受理しない形式を生成した場合は未対応または不合格となる。
  未対応形式や個別地図は必要に応じて実機で別途確認する。

### 単独利用（PowerShell）

```powershell
python at5_map_viewer.py --input 'D:\maps\one-chart' --out 'D:\maps\viewer'
python at5_validator.py --input 'D:\maps\one-chart' --report 'D:\maps\structure.json'
python at5_validator.py --input 'D:\maps\one-chart' --expected 'D:\build\source-metadata.json' --source-dir 'D:\build\imc-input' --finest 1 --coarsest 8192 --report 'D:\maps\validation.json'
```

入力は同一地図のAT5ファイル1個またはフォルダー。異なる地図を混ぜない。
レポートの終了コード: 0=合格（検証範囲は scope に記載）、1=不合格、
2=未対応、3=実行エラー。期待値なしの単独検査は構造・索引のみ。
ビルド時の解像度判定はエンジン別に行う。内製Python・SeaBathyと単独CLIの既定は全要求解像度の厳格一致。
IMCに限り、従来のBuilderと同様にMax Resolutionを出力上限として扱い、最細から連続する生成済み解像度の末尾の粗い層だけが省略された場合は警告付きで受理する。最細・途中の層の欠落、要求外の層は拒否する。
全生成層の構造・領域・抽出画素検証は変えない。JSONの resolution_validation に要求・実際の層・省略した粗い層・全要求範囲の有無を記録する。省略された層を検証済みとは扱わない。
単独CLIでIMCの生成結果を明示的に検査する場合のみ `--resolution-policy imc-max-bound` を追加する。IMC未導入環境や他のエンジンの判定は変わらない。
選択領域のタイル網羅性、
余分な領域の検出（元XYZ範囲とAT5の端部パディングを許容）、
最細解像度の元画像との複数点RGB比較と、粗い全解像度の均一・不透明なBC1ブロックの色範囲比較を実行。
粗いレベルで比較可能な画素がない場合は、JSONの image_comparison_by_level に NOT_SAMPLED と理由を記録する。構造・網羅性の検査は省略しない。BC1の非可逆圧縮・再サンプリング
を考慮した暫定閾値（平均誤差32/255以下、65超または透明化した点10%以下）を
使用する。画素全数の一致・不透明以外の入力・ベクター・他Atlasバージョンは
保証しない。透明な入力サンプルは未対応とする。

Viewerは北が上、解像度の切替、スクロール・拡大縮小、カーソルの緯度経度を
表示するオフラインの概要表示（各レベル最大2048px）。地図上のホイールで
細かい／粗い解像度に切り替え、利用可能な上下限で停止する。通常表示は最細レベルを
基準とする地理座標中心の拡大縮小、ドラッグで移動する。Fitは選択中の生タイル
全体を表示する（黒い余白内での地図の位置は解像度別のタイル格子による）。
RedrawとF5は解像度・表示位置を保持する。元PNGや外部地図を
代替表示しない。全精細タイルのオンデマンド表示は後続課題。

### 検証範囲と残課題

- Pythonの人工バイナリ・画像による単体試験、既存の回帰テスト。
- Windows上の実際のSeaBathy変換を既存のsmokeテストで検査する。
  IMC出力のバリエーション、実データでの閾値、処理時間、大容量の挙動は要実測。
- Elite Ti2では3エンジンのUSGS地図の表示・拡大縮小を確認済み。個々の地図の実機互換性、魚探固有の描画、Genesis Liveとの重ね合わせは自動検証の対象外。
- 航海用海図ではない。

## English

The shared viewer/validator reads generated unrestricted Atlas v12 raster
files. It uses the independent Python integrity checker and decoder by default.
An external SeaBathy v1.5.0 `sat2at5` verifier is optional via explicit
`--decoder-exe` for diagnostics. No third-party executable or source is bundled.
All builder backends call the validator before copying maps; unsupported
or invalid output fails the build. The optional viewer is an offline
overview with selectable resolutions, zoom and cursor coordinates. The mouse
wheel switches raster levels and stops at the available limits. Normal zoom preserves
the projected center; drag pans the map. Fit displays the selected raw tile extent,
including padding from the tile grid. Redraw and reload retain resolution and center. The builder
can also open existing AT5 files without running a conversion. Selecting one
recognized prefixed file includes its same-chart siblings in the folder.
See the commands above. Native, SeaBathy and standalone validation default to strict equality with all requested levels. Only the IMC builder opts into `--resolution-policy imc-max-bound`, reflecting historical Builder behavior: the coarsest suffix may be omitted, but the finest level and every level up to the actual maximum must be present; unexpected levels are rejected. All generated levels still undergo the same checks. The JSON resolution_validation records requested, actual and omitted levels and whether the full requested range exists. Omitted layers are not validated. IMC is never needed by the other engines.
The full build checks tile coverage and sampled opaque RGB at the finest level, plus stable opaque BC1 block color-range checks at coarser levels. Levels without eligible samples are explicitly marked NOT_SAMPLED in image_comparison_by_level; structural and coverage checks still apply. It is not exhaustive
pixel equality, alpha validation, or proof of device compatibility.

Format reference: [SeaBathy technical reference v1.5.0](https://github.com/SeaBathy/AT5-Chart-Maker/blob/v1.5.0/docs/TECHNICAL.md)
and its public raster layout observations; implementation is Python and does
not derive keys or open restricted charts.

### 内製エンジンとの関係

内製変換エンジンは中間形式から実AT5を生成し、内製Validatorで検証する。
実機互換性・ライセンス境界などの詳細は [AT5_NATIVE.md](AT5_NATIVE.md)。
