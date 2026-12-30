# AT5 conversion engine acceptance
[日本語](AT5_ENGINE_ACCEPTANCE.md)

Keep the experimental labels until the applicable gates below are met. Scope: unrestricted Atlas v12 opaque RGB raster only; not for navigation.

- Validate structure, indices and coverage at all 14 resolutions; compare source samples at the finest and eligible coarse levels. NOT_SAMPLED is not an image pass.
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
