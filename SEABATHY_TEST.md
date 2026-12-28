# SeaBathy AT5 Chart Maker — experimental / 試験対応

This branch adds an optional external raster AT5 converter. The native Python engine is the default; IMC and SeaBathy are optional.
SeaBathy is installed separately; no SeaBathy binaries or GPL source are bundled.
内製Pythonが既定です。IMCとSeaBathyは任意選択です。SeaBathyの本体は別途導入してください。

SeaBathy・内製Pythonの出力ファイル名もIMCと同じ `<地図名>_3DTexture_<解像度>[_分割番号].at5` に統一します。SeaBathyのAT5内部は変更しません。異なる地図名のセットを同一フォルダーに置けますが、同一地図名の異なる変換エンジンの結果は混在させないでください。実機での認識は未検証です。

## Windows test / Windowsでの試験

1. Download and extract [AT5 Chart Maker v1.5.0](https://github.com/SeaBathy/AT5-Chart-Maker/releases/tag/v1.5.0). Keep the whole extracted directory.
2. Run `Start_AT5_Map_Builder.bat`. No IMC setup is needed for SeaBathy.
3. Select **SeaBathy (experimental)** under Conversion engine and use **SeaBathy settings** to browse to `program\sat2at5.exe`. Use a new chart name, e.g. `TestSB16` (1–24 ASCII letters/digits/hyphens, at least one letter).
4. Select a small known area (e.g. Sagami Bay), ZL16, and an empty output folder on the PC. Run the build. Check the log and AT5 files.
5. Back up the SD card and test using a separate card if available. Follow the upstream [technical guide](https://github.com/SeaBathy/AT5-Chart-Maker) for file placement (card root). Do not rename the generated AT5 files. Compare against an IMC map of the same area on the Elite Ti2: chart name, coastline, labels, coordinates (DMS), zoom, and map switching. Do not use for navigation.

日英UIで変換エンジンを選択できます。上記手順でSeaBathyのexeを指定し、IMCと同じ小範囲を出力してください。まずPC出力で確認し、既存カードをバックアップしてから実機比較してください。生成済みAT5の同名上書きは行いません。

The existing raster source pipeline is reused: composed PNG → XYZ tiles → TMS MBTiles → sat2at5 → structural verification → output. Existing source notices are retained; the upstream-generated auxiliary files, if any, remain in the per-build work directory with the MBTiles. Source rights and existing coverage limits are unchanged. IMC-only filtering options are not supported. Structural verification does not establish hardware compatibility or positional accuracy.

## Automated test / 自動テスト

```powershell
$env:SEABATHY_EXE = 'C:\path\to\program\sat2at5.exe'
python -m unittest test_seabathy_backend -v
```

Without the environment variable the real-converter test is skipped; other tests use synthetic imagery and a mocked converter.
The Windows smoke workflow uses the official v1.5.0 ZIP with a pinned SHA-256, synthetic imagery, and no credentials.

## Release-wide tests / リリース前総合テスト

See [RELEASE_CHECK.md](RELEASE_CHECK.md) for manual full-source conversion, screenshots, artifacts, and external baseline storage.

## Shared AT5 Validator and Viewer

See [AT5_VALIDATION.md](AT5_VALIDATION.md). All build backends now require
automatic native validation before copying generated charts. Existing downloaded
device-test charts are unaffected. Windows real-converter smoke test now
also checks the shared decoder, validator and viewer.
