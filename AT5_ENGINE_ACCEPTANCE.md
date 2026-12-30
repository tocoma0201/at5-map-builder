# 変換エンジンの正式対応判定
[English](AT5_ENGINE_ACCEPTANCE.en.md)

内製PythonとSeaBathyの「実験的」は、以下の未完了項目が残る限り維持する。
対象は非制限Atlas v12ラスター（不透明RGB）であり、航海用ではない。

## PC検証
- 全14解像度の構造・索引・領域網羅性、元画像との比較（最細と比較可能な粗いレベル）。
  JSONの NOT_SAMPLED は画像比較の合格ではない。小領域では粗いレベルの元画像が1画素未満になる。
- 同一PNGからIMC・SeaBathy・内製で生成。地図名・範囲・ズームを揃え、PNG画素ハッシュ、出力ハッシュ、検証レポート、処理時間を記録する。
- 日本標準（湖沼図あり/なし）、米国航空写真、カナダCBMT（湖沼図あり/なし）、アルゼンチン標準（南・西半球）、大きめの日本標準を代表候補とする。提供元の取得・変換許諾を先に確認する。
- 人工画像で分割出力、欠損・破損拒否、既存地図を失敗時に変更しない動作とViewerの拡大縮小を回帰検証する。

## 実行手順
Windowsのリポジトリ直下で、setup.ps1で依存関係を導入済みとする。以下の例は取得・変換の許諾を確認した提供元だけを指定すること。実行先は新規フォルダーとし、元画像やAT5をGitには登録しない。

```powershell
python build_device_pairs.py --sources standard,usgs_imagery,cbmt,ar_standard --large-jp --imc 'C:\IMC\InsightMapCreator.exe' --sb 'C:\SeaBathy\program\sat2at5.exe' --out 'D:\AT5-device-comparison'
```

外部EXEなしでネットアクセスも不要な人工試験：
```powershell
python build_device_pairs.py --synthetic --engines Native --sources standard,usgs_imagery,cbmt,ar_standard --large-jp --out 'D:\AT5-synthetic'
```
人工画像は実地図として使用しない。各エンジンの REPORT.md、report.json、validation を確認し、FAILは実機試験対象にしない。
GitHub Actions版は手動起動のみ。実地図の成果物アップロードは再配布許諾を確認して明示した場合のみ。通常は検証レポートだけを保管する。

## Elite Ti2での確認
予備SDにエンジンごとの同一地図セットを丸ごと入れ、同名の別エンジンのファイルを混ぜない。既存の地図・Genesis Liveデータは変更しない。
- 地図一覧に現れ、名称選択ができる。
- REPORTの中心座標へ移動し、地物の位置、向き、範囲、色、欠け、境界をIMC・Viewerと比較。
- 実機で表示可能な拡大縮小段階を往復し、描画崩れや停止がない。大きい地図で分割がある場合は境界も確認。
- Genesis Liveとの重ね合わせ、地図切替、再起動後の再表示を確認。
- 機種・ファームウェア、日時、コミット、ファイルSHA256、各項目のPASS/FAIL/未試験、写真を記録。

許諾された固定入力とハッシュ・合格レポートを外部保管し、同条件の再検証を可能にする。元地図の再配布許諾が不明なら公開しない。
内製の由来・ライセンスは [AT5_NATIVE.md](AT5_NATIVE.md) の記録を確認し、正式公開前に独立性・配布条件を確認する。
Windows性能・実機互換性・ライセンスの未確認は、PCのPASSで代替しない。未検証の機種・形式について互換性を保証しない。

## 検証記録（2026-12-30）
コードコミット: 435525eb92b8d45a2c8941c1e183b85e996b54d6。
- Linux回帰: 67件中65合格、外部EXEがない2件はスキップ。Windowsの実EXEを用いた [smoke #13](https://github.com/tocoma0201/at5-map-builder/actions/runs/52660082530) で27件すべて合格（当該2件も合格）。
- Viewer: 4件合格、提供元・実機テストモードUIも合格。
- 内製の人工データ代表7ケース（日本2、米国1、カナダ2、アルゼンチン1、広域日本1）全件合格、各14ファイル。広域日本は266 XYZタイル、551 AT5タイル。
- 広域均一人工データで256〜8192 m/pxの画像比較が全て合格。粗いレベルの意図的な画像破損を検出。
- 人工2048×2048画像の分割試験（14 MiB閾値）: 2,067 AT5タイル、17ファイル、約67.8 MB。変換・検証込み約4〜6秒（Linux、ピークRSS約101 MiB）。Windowsの実地図速度や他エンジンとの比較ではない。
- 現時点では実地図3エンジン比較とElite Ti2表示、配布条件の確認は未完了。今回実地図は取得・公開していない。「実験的」を維持し、ブランチの改名やdevelopへのマージは行っていない。
