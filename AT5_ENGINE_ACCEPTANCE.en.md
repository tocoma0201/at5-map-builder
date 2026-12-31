# AT5 conversion engine acceptance
[日本語](AT5_ENGINE_ACCEPTANCE.md)

These are validation procedures for additional chart formats, devices and inputs; see the latest record below for verified scope. Scope: unrestricted Atlas v12 opaque RGB raster only; not for navigation.

- Require all 14 resolutions for Native and SeaBathy. IMC follows the historical Builder behavior: validate every generated level from the finest through its actual maximum and explicitly record the omitted coarsest suffix; reject any missing finest/intermediate or unexpected level. Three-engine comparison is limited to common generated levels, not omitted IMC layers. Validate structure, indices, coverage and source samples at the finest and eligible coarse levels. NOT_SAMPLED is not an image pass.
- Generate IMC, SeaBathy and Native charts from identical PNGs and record source pixel hashes, artifact hashes, reports and elapsed time. Candidate cases: Japan standard with/without contours, US imagery, Canadian CBMT with/without contours, Argentina standard and a larger Japan map. Confirm source rights before downloading/converting.
- Run synthetic regression tests for split output, corruption rejection, preservation of existing files on failure, and viewer zoom.

Windows, after setup.ps1, from the repository root (use only sources approved for download and conversion):
```powershell
python build_device_pairs.py --sources standard,usgs_imagery,cbmt,ar_standard --large-jp --imc 'C:\IMC\InsightMapCreator.exe' --sb 'C:\SeaBathy\program\sat2at5.exe' --out 'D:\AT5-device-comparison'
```
Offline synthetic test (no external EXE):
```powershell
python build_device_pairs.py --synthetic --engines Native --sources standard,usgs_imagery,cbmt,ar_standard --large-jp --out 'D:\AT5-synthetic'
```
Use new output folders. Never use synthetic charts as real maps. Review REPORT.md, report.json and validation reports. Do not device-test failed cases. GitHub Actions runs manually and uploads actual charts only after redistribution permission is explicitly confirmed.

Elite Ti2 test on a spare card, one engine at a time (identical chart names; never mix):
- Chart discovery and selection; position, orientation, coverage, color, gaps and edges compared against Viewer and IMC.
- Repeated zoom at supported levels; split boundaries where present.
- Genesis Live overlay, chart switching and display after restart.
- Record device model, firmware, date, commit, SHA256, pass/fail/not tested by item, and photos.

Keep approved fixed inputs and hashes/reports outside Git. Do not publish charts with uncertain redistribution rights.
Review the native implementation provenance and distribution conditions before release (see AT5_NATIVE.md). PC validation cannot substitute for Windows performance, device compatibility or licensing review. Do not claim compatibility with untested devices/formats.

## Test record (2026-12-30)
Code commit: 435525eb92b8d45a2c8941c1e183b85e996b54d6.
- Linux regression: 65 passed, 2 skipped (external EXE unavailable), 67 total. [Windows smoke #13](https://github.com/tocoma0201/at5-map-builder/actions/runs/52660082530): all 27 passed, including both EXE-dependent tests.
- Viewer: all 4 passed; provider and device-test UI regressions passed.
- All 7 synthetic Native representative cases passed, 14 files each; larger Japan case: 266 XYZ tiles, 551 AT5 tiles.
- Large uniform synthetic area: comparison at 256–8192 m/px passed; intentionally corrupted coarse imagery was detected.
- Synthetic 2048×2048 split test (14 MiB threshold): 2,067 AT5 tiles, 17 files, 67.8 MB, approximately 4–6 seconds including validation on Linux (peak RSS about 101 MiB). Not Windows real-map performance or a comparison with other engines.
- At that point, real-map comparison and Elite Ti2 rendering were still pending. No real maps were downloaded or published in this test; no merge into develop.

## Real-map verification (2026-12-31)

- The project owner verified rendering and zoom on Elite Ti2 using Native-device-maps-52662859246.zip, SB-device-maps-52662859246.zip and IMC-USGS-Ti2-52834965357.zip. All three passed; outside the selection Native/IMC were black and SeaBathy yellowish (transparent in Viewer), an accepted difference.
- Cade’s 2015 imagery (36 GeoTIFFs, EPSG:26915, 1 m/px) was loaded, converted and displayed in Viewer with each engine. Local-imagery device testing, other devices and Genesis Live overlays were not verified in this session.
- The owner approved normal engine labels for Native Python and SeaBathy. Pre-release licensing and distribution review remains separate; source-specific rights checks, device limitations and navigation warnings stay in place.
