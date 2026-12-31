# Changelog

[日本語の変更履歴](./CHANGELOG.md) | [README](./README.en.md)

Notable changes to AT5 Map Builder are listed newest first.
Dates are the commit dates of the corresponding Git tags in Japan Standard Time. Earlier entries were reconstructed from [Git tags](https://github.com/tocoma0201/at5-map-builder/tags) and commit history.
The latest public version is [v0.6.0](#v060--2026-12-21).

## Unreleased

Changes on the development branch; not yet included in a public release.

### Added and improved

- Updated engine labels and documentation after Elite Ti2 verification. Added a shared overwrite confirmation and failure-safe replacement for all engines, and persisted the automatic Viewer preference.

- Added local GeoTIFF folder input, georeferencing, RGB/mask processing, preview, area selection, AT5 conversion and sampled valid-pixel checks. Rasterio is optional. Cade’s 2015 GeoTIFF was verified in Viewer with all three engines; MrSID is not supported.

- Added coarse-resolution image checks with explicit unsampled reasons, a shared-input three-engine comparison tool, and engine test criteria.

- AT5 Map Viewer switches actual AT5 resolutions via mouse wheel or +/- buttons, calculates scale from projected coordinates without accumulation, and stops at the available limits. Redraw and reload retain the view; Fit displays the selected raw tile extent.
- Fixed native Viewer/Validator reading IMC raster output whose original embedded filename differs from the chart-prefixed copied filename.
- Default to the native Python engine and validator; show IMC or SeaBathy settings only for the selected engine, with consistent dialogs. Open existing AT5 charts directly from the builder UI.
- Added a country/region menu using full country names. Selecting a country switches to its first map source in the existing list, retaining direct map selection and startup restoration.
- AT5 conversion using SeaBathy, retaining the existing IMC conversion path.
- Standardized SeaBathy and native Python AT5 output filenames to the existing IMC chart-name-first convention; device-test output checks for naming collisions.
- Device-test tools to generate comparable IMC and SeaBathy AT5 maps from the same source imagery.
- AT5 Map Viewer: reads generated AT5 files and displays the decoded maps in a browser by resolution level.
- AT5 Validator: automatically checks structure, required resolutions, area coverage and sampled source imagery after conversion and before copying; failed validation prevents copying.
- Native Python AT5 engine for unrestricted Atlas v12 raster files, selectable from the GUI and CLI without an external conversion executable.
- Pre-release build checks, screenshots and artifact storage; separate Linux fixture-based regression tests and Windows real-conversion tests.
- Shared conversion and validation code and reorganized source comments.

### Limitations and pre-release checks

- Native Python is the default converter. USGS charts from all three engines were verified for rendering and zoom on Elite Ti2. Other devices remain untested.
- Viewer/Validator checks supported raster structures and imagery; it does not guarantee device-specific rendering, Genesis Live overlays or navigational safety.
- The licensing independence of the native engine requires review before official release.
- See [AT5_NATIVE.md](./AT5_NATIVE.md) and [AT5_VALIDATION.md](./AT5_VALIDATION.md) for details.

## v0.6.0 - 2026-12-21

[Git tag](https://github.com/tocoma0201/at5-map-builder/tree/v0.6.0)

### Added

- Argentina: IGN Argenmap standard maps (experimental) and EOX satellite imagery.
- Uruguay: IDE standard maps (experimental) and IDE aerial imagery (2017–2018).

### Improved and fixed

- Correctly apply the selected region's initial extent when switching countries.
- Refined initial extents, zoom and tile-fetch limits, usage notices and attribution for the new providers.
- Generated all four maps around Buenos Aires and Montevideo at ZL16 and verified display on an Elite 7 Ti2. Added device examples to the Japanese and English READMEs.

### Limitations

- Depth contours are not supported for the new regions. EOX satellite imagery has approximately 10 m resolution and is unsuitable for fine detail.
- Check the applicable provider terms, including IGN's, before use. Coverage and accuracy across all regions are not guaranteed.

## v0.5.0 - 2026-12-20

[Git tag](https://github.com/tocoma0201/at5-map-builder/tree/v0.5.0)

- Added Geoscience Australia (GA) topographic maps and EOX satellite imagery for mainland Australia and the surrounding Tasmania area.
- Added parent-zoom fallback for missing GA topographic tiles.
- Improved Japanese and English IMC configuration errors and troubleshooting guidance.
- Generated both map types around Sydney Harbour at ZL16 and verified display on an Elite Ti2.
- Australian depth contours are not supported. EOX satellite imagery is not high-resolution aerial photography.

## v0.4.0 - 2026-12-14

[Git tag](https://github.com/tocoma0201/at5-map-builder/tree/v0.4.0)

### Added

- Canadian NRCan CBMT standard maps and EOX satellite imagery (2016).
- Depth contour overlays for surveyed Manitoba lakes.
- Asynchronous check for available public versions at startup.
- Dedicated device-test mode, provider-specific presets and F8 toggle for screenshots.

### Improved and verified

- Separated map provider modules and introduced low-overhead regression tests using fixed data.
- Isolated test output names and improved contour previews.
- Verified standard maps and satellite imagery with contours around Gull Lake, as well as existing Japanese and US maps, on an Elite Ti2.
- Contours are limited to surveyed lakes. EOX satellite imagery has approximately 10 m resolution; high-resolution aerial imagery is not supported.

## v0.3.1 - 2026-12-11

[Git tag](https://github.com/tocoma0201/at5-map-builder/tree/v0.3.1)

- Following a response from the USGS The National Map Help Desk, restored Florida Keys aerial imagery examples of the web preview and device display in the English README.
- Experimental status, geographic restrictions and usage checks remain in place because exceptions exist, including commercial imagery in Alaska.

## v0.3.0 - 2026-12-10

[Git tag](https://github.com/tocoma0201/at5-map-builder/tree/v0.3.0)

### Added

- Official support for USGS Topo topographic maps and experimental support for USGS Imagery Only aerial imagery.
- Japanese/English UI switching and bilingual documentation.
- DDM/DMS coordinate display, switching and persistence for verifying map extents on fish finders.
- Source, extent, zoom and usage notices saved alongside generated AT5 files.
- Facebook user community information and documentation on data rights and safe use.

### Improved and fixed

- Improved country, extent and attribution updates when changing map sources.
- Introduced shared parent-zoom fallback for HTTP 404 missing tiles in USGS maps and Japanese standard maps, with fetch summaries and reduced-resolution warnings.
- Serialized settings saves, improved communication error reporting and prevented repeated save requests caused by invalid map names.
- Generated Florida Keys topographic maps and aerial imagery at ZL16 and verified display on an Elite Ti2.

### Limitations

- USGS aerial imagery output is limited to ZL16 and a bounding box around the contiguous United States; Alaska and other areas are excluded. Usage conditions must be checked before download and conversion.

## v0.2.0 - 2026-11-25

[Git tag](https://github.com/tocoma0201/at5-map-builder/tree/v0.2.0)

- Added GSI nationwide seamless aerial imagery alongside Japanese standard maps.
- Added GSI lake depth contour overlays.
- Added selectable output zoom levels ZL15, 16 and 17, with zoom-dependent size estimates.
- Improved wide-area aerial previews and substituted standard maps for unavailable aerial tiles.
- Improved build status, button control and restarting builds after completion.
- Separated working data by map type, zoom and extent; documented aerial imagery and ZL17 display examples on Elite Ti2.
- Lake contours are not marine depth contours or Genesis Live recordings.

## v0.1.1 - 2026-11-21

[Git tag](https://github.com/tocoma0201/at5-map-builder/tree/v0.1.1)

### Initial public release

- Released a Windows tool under the MIT license to build AT5 raster maps from Japanese GSI tiles using IMC.
- Browser-based rectangular extent selection, direct coordinate entry and estimates of area, tile count and output size.
- Named map sets and copying generated AT5 maps to PC folders or SD cards.
- IMC configuration, automatic detection of Raster Mode SAP files, settings persistence and Python installation/launch instructions.
- Verified a map of Kanagawa Prefecture on a Lowrance Elite Ti2.
- Introduced version tag management using VERSION and GitHub Actions.

---

Record future changes under Unreleased and, at release time, finalize the version and date in both languages. Add the newest public release at the top of the release list, immediately below Unreleased.

