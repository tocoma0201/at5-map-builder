# リリース前総合テスト / Pre-release checks

SeaBathy試験ブランチ用。通常コミットでは実行しない。mainにワークフローが入った後、
Actions → **Release check (AT5 and UI)** → Run workflow でリリース候補ブランチを選択する。
初回のみ試験ブランチのワークフロー追加時に合成データで自動実行する。

## Modes

- **synthetic** (default): all registered map providers, both supported contour states; synthetic provider responses, real SeaBathy converter, structural verification, browser UI screenshots with synthetic tiles. Never use these images as README map examples or charts for device/navigation. No actual map tiles are downloaded for these tests.
- **online**: enter approved source IDs (comma separated; `all` only if all providers have been reviewed). Uses preset areas and the actual provider services. Select export_maps only if the source terms allow distributing both derived charts and UI screenshots through artifacts of a public repository. Otherwise only reports and hashes are uploaded. No raw tiles are uploaded. A failed source is not silently passed; intentional native zoom limits are reported, alternate-source substitution and entirely missing required contours fail. Online results may vary due to provider availability or updates.
- **cache** (local CLI only): use an external saved cache, no network requests, optionally compare a baseline JSON approved after device testing. Missing cache input fails instead of downloading. Baseline candidates are not automatically promoted.

Known source IDs: standard, aerial, usgs_topo, usgs_imagery, cbmt, ca_satellite, au_topo, au_satellite, ar_standard, ar_satellite, uy_standard, uy_imagery. New entries with test presets are included automatically in synthetic/all tests.

## Artifacts

Actions run → Artifacts → AT5-release-check-<run id>. ZIP includes REPORT.md (DMS coordinates), report.json (AT5 sizes/hash, raster pixel hashes and bounds, fallback statistics), baseline-candidate.json, and permitted device-charts/ and screenshots/ by source. Retention set to seven days. Download before expiration. Synthetic UI captures are visibly synthetic, never actual map screenshots. Actual UI capture is in English, DMS, test-mode banner hidden, with provider attribution visible. Review imagery and labels before adding selected pictures to README. No automatic README edits or release/version changes.

実機テストは成功したケースのAT5だけを別カードのルートへコピーして表示確認してください。実機表示、正確な位置・画質、航行安全はCIでは保証できません。各ケースの出典ファイルは保持し、航行には使用しないでください。

## Fixed-data baseline (local, outside Git)

After reviewing retention/redistribution rights, run on Windows in a clean external folder (do not commit the cache or charts):
```powershell
python release_test.py --exe C:\SeaBathy\program\sat2at5.exe --mode online --approved-sources usgs_topo --export --out D:\AT5-tests\candidate --save-cache D:\AT5-tests\cache
```
Once the device display is confirmed, preserve the candidate's baseline-candidate.json as an approved baseline outside the repository, together with the saved cache. Record the tested commit and device firmware, keep original AT5 separately. To replay:
```powershell
python release_test.py --exe C:\SeaBathy\program\sat2at5.exe --mode cache --approved-sources usgs_topo --cache D:\AT5-tests\cache --baseline D:\AT5-tests\approved.json --out D:\AT5-tests\recheck
```
The replay compares preset, pixel SHA-256 and bounds and rebuilds and verifies AT5. It intentionally does not require byte-identical AT5 because creation metadata varies. Some providers have uncached missing optional tiles: cache replay fails on cache miss; full coverage must be available for this test. Reapprove baseline manually if intentional changes or source data changes are made. Keep the raw cache private and only where terms permit. CI integration of privately held fixed real-data fixtures is a future step.

IMC remains available but this workflow verifies actual SeaBathy only; no IMC binary is bundled. Existing synthetic IMC-input regression tests are still run.
