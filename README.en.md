# AT5 Map Builder for Lowrance Fish Finders

**[Changelog](./CHANGELOG.en.md)** | [日本語の変更履歴](./CHANGELOG.md)

AT5 Map Builder converts online map tiles and local aerial imagery into AT5 raster maps for compatible Lowrance devices using the native Python engine (default). It is available for Windows, with an Android app under evaluation. Choose an area in the map interface. On Windows, Insight Map Creator (IMC) and SeaBathy are also available as optional conversion engines.

[日本語のREADMEはこちら](./README.md)

> **Device compatibility:** Maps made with this tool have been displayed on a Lowrance Elite Ti2. A user has also reported successful display on an Elite FS series device; the exact FS model and software version have not been confirmed. Other models have not been verified. AT5 raster support and menu behavior vary by model and software version, so check the result on your own device before relying on it.

> If you have verified another model, please share the model name, software version and display results in the [Facebook user community](https://www.facebook.com/groups/4632475730403699/) or [GitHub Discussions](https://github.com/tocoma0201/at5-map-builder/discussions).

## Getting started

Choose the installation method for your device. The Windows installer and Android APK bundle Python and the required libraries, including GeoTIFF dependencies; no separate Python setup is needed.

| Platform | Distribution | Instructions |
| --- | --- | --- |
| Windows 10/11 x64 | Installer (recommended once officially released) | [Windows installer](WINDOWS_PACKAGE.en.md) |
| Android 7.0+ / 64-bit ARM | APK | [Android installation and user guide](MOBILE_APP.en.md) |
| Windows 10/11 | Existing source ZIP/Git + Python | [Requirements and setup](#requirements) |

**The installer and APK are currently development/test builds.** When official packages are attached to a release on [GitHub Releases](https://github.com/tocoma0201/at5-map-builder/releases), download them from that release's Assets. For test downloads, see the corresponding guides. The original Windows source installation remains available until and after the official package release. An iOS app has not been implemented.

### Windows installer

1. Download the installer and extract the ZIP if applicable.
2. Run `AT5MapBuilder-<version>-Windows-x64-Setup.exe` and install the app.
3. Start AT5 Map Builder from the Start menu and continue to [Launch and build a map](#launch-and-build-a-map).

There is no need to install Python or run `setup.ps1`. The source-based installation remains usable. See the [Windows installer guide](WINDOWS_PACKAGE.en.md) for details.

### Android app

Save and install the APK on your Android device, then launch AT5 Map Builder. Build charts on the device, inspect the log and Viewer, and export AT5 files as a ZIP. See the [Android user guide](MOBILE_APP.en.md) for details. IMC and SeaBathy are not available on Android.

**The default native Python engine does not require Insight Map Creator (IMC) or SeaBathy.** This tool handles conversion and validation itself. USGS charts from all three Windows engines have been checked for rendering and zoom on Elite Ti2 (Android device verification remains pending). When using a different device for the first time, start with a small chart and inspect it on that device. If you specifically want to use IMC or SeaBathy on Windows, see [Optional conversion engines](#optional-conversion-engines).

Windows map-building steps are the same for Japan, the United States, Canada, Australia, Argentina and Uruguay. After installation, continue to [Launch and build a map](#launch-and-build-a-map) and [Copy to and display on the fish finder](#copy-to-and-display-on-the-fish-finder).

For source-specific details and examples, see [Japan](#japanese-map-support), [United States](#usgs-map-support), [Canada](#canadian-map-support-version-040), [Australia](#australian-map-support), or [Argentina and Uruguay](#argentina-and-uruguay-map-support). Please also review the [data rights and safe-use notes](#data-rights-and-safe-use).

## Community & Support

Join the [AT5 Map Builder for Lowrance Fish Finders Facebook group](https://www.facebook.com/groups/4632475730403699/) to ask questions, request features, report bugs, and share device compatibility reports and examples. Both English and Japanese posts are welcome. [GitHub Discussions](https://github.com/tocoma0201/at5-map-builder/discussions) remains available as an alternative.

## Features

- Pan the map by dragging and select a rectangular build area.
- Enter the south, west, north and east coordinates directly.
- Select a country or region by its full name to switch to its first map source. The map source menu retains all options in the original order and can still be used directly. Startup continues to restore the saved map or the usual default.
- Choose GSI standard maps or aerial imagery, USGS topographic maps or aerial imagery, Canadian CBMT standard maps or EOX satellite imagery, Australian GA topographic maps or EOX satellite imagery, Argentine IGN standard maps or EOX satellite imagery, or Uruguayan IDE standard maps or aerial imagery.
- Import locally stored georeferenced GeoTIFFs, preview, select an area and build AT5 (additional setup is required only for the Windows source version). See [Local aerial imagery](LOCAL_IMAGERY.en.md).
- Overlay GSI lake contours in Japan or surveyed Manitoba lake contours in Canada.
- Select an output zoom level from ZL15–17 (USGS aerial imagery: ZL15–16).
- See the area, tile count and estimated AT5 size.
- Name each map set so it can be selected in the fish finder's Chart source menu.
- Copy generated AT5 files to any PC folder or directly to an SD card.
- Keep work data separate by map source, zoom and area to avoid mixing images or caches.
- Restore the last area and settings on startup.
- Choose Japanese or English; additional languages may be supported in future updates.
- Switch the fish-finder reference coordinates between DDM (degrees and decimal minutes) and DMS (degrees, minutes and seconds). The center and all four corners use the selected format, which is saved for the next launch.

On first launch, the Windows country or region setting determines the default map source: GSI standard map for Japan, CBMT standard map for Canada, GA topographic map for Australia, IGN standard map for Argentina, IDE standard map for Uruguay, and USGS aerial imagery elsewhere. The initial USGS area is in the United States. The initial interface language follows the Windows display language (English is used for languages other than Japanese or English). You can change the source and language, and the settings are restored next time. The language menu is always labeled **Language**. IMC setup error messages also follow the selected interface language. Build output in the terminal remains in Japanese.

On startup, the tool checks the published version (GitHub's `main/VERSION`) in the background. It shows a small version label in the header only when a newer version is available. Successful checks are cached for 24 hours and failed checks for 6 hours. If the check fails, it remains silent and does not delay startup or map creation. No automatic updates are performed.

## Requirements

This section and the following Setup section apply only to the original Windows source-based installation. Skip them for the installer and Android app.

1. Windows 10 or 11.
2. Python 3.9 or later for Windows, available via `py`, `python` or `python3`.
3. Internet connection for retrieving map tiles and initially installing dependencies.
4. A microSD card if transferring maps to the fish finder.

## Setup

### 1. Extract the tool

Download the ZIP from the repository using **Code → Download ZIP** and extract it to any folder on your PC. You can move the extracted folder later.

### 2. Install Python

If Python is not installed, double-click `Install_Python.bat`. On PCs with WinGet, it installs Python 3.14; otherwise it opens the official Python downloads page. Follow the on-screen instructions.

If Python is already installed, you do not need to reinstall it. Python from python.org, the Microsoft Store or WinGet is supported. The launcher detects available commands in the order `py -3`, `python`, `python3`. **The py command is not required.**

In PowerShell, run whichever of the following commands is available to verify Python 3.9 or later:

    python --version
    python3 --version
    py -3 --version

After installing Python, close and reopen any existing PowerShell or File Explorer windows.

### 3. Set up dependencies

Open PowerShell in the extracted tool folder and run:

    powershell -ExecutionPolicy Bypass -File .\setup.ps1

The script detects Python on Windows and runs `pip install --user -r requirements.txt` to install Pillow and other required libraries. Pillow is separate from Python itself, but you do not need to install it individually. The native conversion engine also uses Pillow. The script does not install IMC or SeaBathy.

**This completes the standard setup.** Continue to [Launch and build a map](#launch-and-build-a-map).

## Troubleshooting setup

If the native engine reports `Pillow DDS BC1 encoder unavailable; upgrade Pillow` in an existing Python environment used by the Windows source version, upgrade Pillow in the Python installation used by setup. See [AT5_NATIVE.md](./AT5_NATIVE.md) for the native engine's tested environment.

If installation is difficult, you can share the repository URL (https://github.com/tocoma0201/at5-map-builder) with an AI assistant for help. Before sharing screenshots or logs, check that they do not reveal usernames or personal folder names.

## Launch and build a map

These steps apply to both Windows distributions. For Android, see the [Android user guide](MOBILE_APP.en.md).

1. For the installer, start AT5 Map Builder from the Start menu. For the source version, double-click `Start_AT5_Map_Builder.bat`. The area selection interface opens in your browser.
2. Drag the map to pan. Turn on **Select area** and drag to select the area to build.
3. Alternatively, enter four decimal-degree values in **Area (south, west, north, east)** and press Enter. Either method updates the selected map rectangle and PowerShell command. Choose DDM or DMS in the center-coordinate display to match your fish finder; expand the corner coordinates if needed.
4. Select the background map and output zoom. Review the estimated size (actual output may differ). Enter a unique alphanumeric name in **Chart name / AT5 filename prefix (required)**, for example `TestUSGS16`. It is used as the AT5 filename prefix and Atlas Description.
5. Leave **Conversion engine** set to **Native Python**, the default. No IMC or SeaBathy configuration is needed.
6. Enter the output folder. The generated PowerShell command at the bottom may be edited if needed. Select **Run in PowerShell** to build the map in a separate window, where progress and details are displayed.

Native Python requires a chart name (1–24 ASCII letters, digits or hyphens, including at least one letter). After conversion, all engines use the native validator by default. Choose **Open existing AT5 (AT5 Map Viewer)** to view generated charts. See [AT5_VALIDATION.md](./AT5_VALIDATION.md). USGS charts from all three engines were verified on Elite Ti2. Viewer is a tool for inspecting AT5 data and is also included in the Android app.

The area, output folder, selected conversion engine and other settings are saved on this PC and restored on the next launch.

The output zoom is ZL15–17, except USGS aerial imagery which is limited to ZL16. Coverage depends on the source. GSI lake contours cover only surveyed lakes; tiles outside that coverage are transparent. Give each map set a different name so the fish finder can distinguish them.

## Copy to and display on the fish finder

The following output instructions apply to Windows. On Android, use [AT5 ZIP export](MOBILE_APP.en.md#save-and-view-files).

The selected output folder receives the generated AT5 files and a `<map-name>_SOURCE_NOTICES.txt` file listing source attribution and usage notices. When no map name is specified, the notice filename includes the source, zoom and area.

To save directly to an SD card, choose the `ShadedRelief` folder at the root of the card used by the fish finder as the output folder. All three engines ask for confirmation before building if the same chart name exists. Only after successful conversion and validation is the chart set and its source notice replaced, including removal of obsolete resolution/split files. Existing data is preserved on conversion, validation, notice or copy failures (if recovery is impossible, e.g. media disconnection, the backup location is reported). Other charts are untouched. The CLI requires interactive confirmation or explicit `--overwrite`. Edited PowerShell commands confirm the actual destination in PowerShell. The destination needs sufficient free space for the new chart while the existing files are retained. The automatic Viewer opens only when the entire build succeeds. Use different map names for different regions on the same card and keep the source-notice file with the AT5 files.

On the fish finder, select the map name specified during the build from **Chart source**. Menu names and operations vary by model. See the [English Elite Ti2 display guide](./TI2_DISPLAY_GUIDE.en.md) for display settings and troubleshooting.

## Optional conversion engines

Normally, use the native Python engine. IMC and SeaBathy are Windows-only and are not bundled with the installer. Expand the relevant instructions only if you want to convert using IMC or SeaBathy, for example to compare outputs or check compatibility. There is no need to install both. All engines use the built-in validator by default. The built-in AT5 Map Viewer is also available; neither tool requires another external engine.

<details>
<summary>Using Insight Map Creator (IMC)</summary>

1. Obtain the Windows x64 version from its distributor and extract the application ZIP as described in the [English IMC installation guide](./IMC_INSTALL.en.md). IMC is not bundled with this repository.
2. **Keep the Sample ZIP unextracted near the application (recommended).** If already extracted, keep the IMC_Sample folder near the application.
3. Select IMC under **Conversion engine**, open **IMC settings**, and use **Browse...** to select `InsightMapCreator.exe`, or paste its path from File Explorer and save.
4. The Raster Mode configuration is read automatically from the nearby Sample. No need to select a separate configuration file. If the application is moved, register its new path.

</details>

<details>
<summary>Using SeaBathy</summary>

1. Download and extract [AT5 Chart Maker v1.5.0](https://github.com/SeaBathy/AT5-Chart-Maker/releases/tag/v1.5.0), keeping the entire directory. SeaBathy is not bundled with this repository. IMC is not required.
2. Select **SeaBathy** under **Conversion engine**, open **SeaBathy settings**, select `program\sat2at5.exe` in the extracted directory and save.
3. Enter a chart name of 1–24 ASCII letters, digits or hyphens, including at least one letter. Rendering and zoom were verified on Elite Ti2. When using a different device, start with a small area and inspect the output.

</details>

## Screenshots

USGS Topo preview of the Florida Keys at ZL16, showing the area selection and output settings:

![USGS Topo selected in the map builder](docs/images/usgs-topo-builder-preview.webp)

Generated AT5 map displayed on a Lowrance Elite Ti2 (chart source: `TestUSGS16`):

![USGS Topo displayed on a Lowrance Elite Ti2](docs/images/usgs-topo-fishfinder.webp)

## Output zoom levels (ZL15, ZL16 and ZL17)

Choose one source tile zoom for each build. Changing this setting does not change the browser preview zoom, and it is not a setting to switch on the fish finder.

| Zoom level | Characteristics |
| --- | --- |
| ZL15 | Lightest option; suitable for relatively wide areas. |
| ZL16 | Intermediate balance of detail and data size. |
| ZL17 | Highest detail and largest tile count for the same area. |

Increasing ZL by one approximately doubles linear pixel detail (halves the ground distance represented by a pixel) and requires about four times as many tiles for the same area. ZL17 may require roughly 16 times as many tiles as ZL15. Processing time and data size increase accordingly; actual output size depends on content and compression. A higher zoom cannot add detail missing from the original source.

## Japanese map support

### Background maps and lake bathymetry

The Japanese background map options are:

| Menu item | Source |
| --- | --- |
| `JP: GSI / Standard map` | Geospatial Information Authority of Japan (GSI) standard map tiles |
| `JP: GSI / Aerial imagery` | GSI seamless aerial-photo tiles |

GSI aerial-photo tiles are available from ZL14. When previewing a wide area, the browser uses the standard map as the background and overlays aerial imagery at zoom levels where it is available. This affects only the preview, not the selected build source.

If **Overlay lake depth contours** is enabled, GSI lake contours are merged into the generated background image. They cannot be toggled separately on the fish finder. To use maps with and without contours, build each separately with different map names. The overlay covers only surveyed lakes published by GSI, not sea depths or unsurveyed lakes, and is unavailable with USGS sources.

GSI seamless aerial imagery combines photographs from different dates and providers. Image quality and acquisition dates vary by location; gaps or seams may appear in areas without photographs or over water. When a GSI aerial tile returns HTTP 404 during a build, a standard-map tile is used instead.

## USGS map support

USGS Topo is officially supported. USGS Imagery Only remains experimental: builds are limited to the rectangle 24–50° N, 125–66° W, including any margin. This rectangle is not an exact national border or NAIP coverage boundary. Alaska and other areas outside it are excluded from builds. Before downloading or converting imagery, verify rights for the selected area, including fallback imagery. The UI requests confirmation at build time; for CLI builds, specify `--confirm-imagery-rights` only after verification. Use Topo if rights cannot be verified. Confirmation is not proof of permission.

**USGS Topo** combines boundaries, place names, transportation, elevation, rivers, lakes and land cover, including elevation contours. Detail and content vary by location and zoom.

**USGS Imagery Only** uses aerial imagery. High-resolution coverage is primarily in the contiguous United States; image resolution and acquisition dates vary. Alaska may have lower resolution, and detailed imagery may be unavailable outside the US. The tool limits aerial imagery to ZL16; ZL17 is disabled when that source is selected. USGS Topo supports ZL15–17.

When USGS tiles are unavailable at the selected zoom (HTTP 404), the builder attempts to fill the missing area using a lower-zoom tile from the same source. This can reduce detail in that area. The build fails if no fallback tile is available. Start with a small area and inspect the results on your device. Check attribution and usage terms for the particular area before publishing or distributing maps.

The preview and source-notice file include the USGS Topo service attribution, including its data providers. See [USGS Topo service and attribution](https://basemap.nationalmap.gov/arcgis/rest/services/USGSTopo/MapServer). Aerial imagery attribution is “USDA, USGS The National Map: Orthoimagery”. See the [National Map terms](https://www.usgs.gov/faqs/what-are-terms-uselicensing-map-services-and-data-national-map) and [Data rights and safe-use notes](./DATA_AND_SAFETY.en.md).

### USGS aerial imagery example on Elite Ti2

USGS aerial imagery maps were successfully generated at ZL16 in the Florida Keys and displayed on a Lowrance Elite Ti2.

![USGS aerial imagery in the map builder](docs/images/usgs-aerial-builder-preview.webp)

![USGS aerial imagery displayed on Elite Ti2](docs/images/usgs-aerial-fishfinder.webp)

Imagery credit: USDA, USGS The National Map: Orthoimagery.

On December 11, 2026, The National Map Help Desk confirmed that most Imagery Only imagery is public domain and welcomed reuse and republication. Commercial imagery used in Alaska is a primary exception. These Florida Keys examples have therefore been restored; the experimental status and existing geographic restrictions remain unchanged.

## Canadian map support (version 0.4.0)

Select “CA: NRCan / Standard map” to use Natural Resources Canada's Canada Basemap Transportation (CBMT). The default area is near Lac du Bonnet, Manitoba. ZL15–17 are available, but source detail varies by location.

### Coverage

| Map data | Provider | Coverage |
| --- | --- | --- |
| Standard map | NRCan (CBMT) | Canada-wide |
| Satellite imagery (2016) | EOX | Canada-wide |
| Lake depth contours | Government of Manitoba (Waterbody Contours) | Surveyed lakes in Manitoba only |
| High-resolution aerial imagery | — | Not yet supported |

Base maps and lake depth contours are retrieved from separate providers and combined in the generated AT5 map.

- “CA: EOX / Satellite imagery (2016)” uses approximately 10 m Sentinel-2 imagery, not high-resolution aerial photography. ZL15–17 upscale ZL14 imagery. The native tile count is limited to 1,000 per build to limit service load.
- Enable “Overlay lake depth contours” on a Canadian base map to rasterize Manitoba Waterbody Contours. Only surveyed lakes are covered. Missing contours mean unknown depth; labels are displayed as supplied by the source.
- The provincial inventory reports no contours for Lac du Bonnet. To test the overlay, use a small area around Gull Lake: `50.403, -96.523, 50.416, -96.502`.
- AT5 maps with lake depth contours overlaid on both base maps were generated at ZL16 for the Gull Lake area and successfully displayed on a Lowrance Elite Ti2. Existing Japanese and US maps were also checked on the same device after this update.

See the [data and safety notice](./DATA_AND_SAFETY.en.md) for terms and attribution.

### Future support for high-resolution aerial imagery and lake depth contours

EOX satellite imagery appears less detailed when zoomed in than the high-resolution aerial imagery available for Japan and the United States. Increasing the output zoom level cannot add detail missing from the source imagery.

Supporting higher-resolution aerial imagery or lake depth contours in other provinces and regions requires additional data sources for those areas. Future support will be considered based on user requests, data coverage, licensing conditions and technical feasibility.

If you would like high-resolution aerial imagery or lake depth contours for a specific area, please contact our [Facebook user community](https://www.facebook.com/groups/4632475730403699/) or [GitHub Discussions](https://github.com/tocoma0201/at5-map-builder/discussions) with the type of data requested and the location name or geographic coordinates. Suggestions for available map data providers are also welcome.

### Gull Lake preview examples (web UI)

<details>
<summary>View the two web UI examples</summary>

The same area of Gull Lake, Manitoba, at output ZL16 with lake depth contours overlaid on both base maps.

![NRCan standard map with Manitoba lake depth contours](docs/images/ca-cbmt-contours-builder-preview.webp)

Credits: Natural Resources Canada (Open Government Licence – Canada); Government of Manitoba (OpenMB Information and Data Use License).

![EOX satellite imagery with Manitoba lake depth contours](docs/images/ca-satellite-contours-builder-preview.webp)

Credits: EOxCloudless https://cloudless.eox.at by EOX IT Services GmbH (Contains modified Copernicus Sentinel data 2016), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Imagery is upscaled and overlaid with Government of Manitoba (OpenMB) depth contours.

</details>

### Gull Lake examples on Elite Ti2

<details>
<summary>View the two Elite Ti2 photographs</summary>

Both AT5 maps were built at ZL16 and displayed at the same location on the fish finder. The original satellite imagery limits the visible detail; the lake depth contours are overlaid on both maps.

| NRCan standard map + depth contours | EOX satellite imagery + depth contours |
| --- | --- |
| ![CBMT map with lake contours on Elite Ti2](docs/images/ca-cbmt-contours-fishfinder.webp) | ![EOX satellite imagery with lake contours on Elite Ti2](docs/images/ca-satellite-contours-fishfinder.webp) |
| Chart source: `TestCBMT16Lake` | Chart source: `TestCAIMG16Lake` |
| Natural Resources Canada (Open Government Licence – Canada); Government of Manitoba (OpenMB Information and Data Use License). | EOxCloudless https://cloudless.eox.at by EOX IT Services GmbH (Contains modified Copernicus Sentinel data 2016), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/); Government of Manitoba (OpenMB Information and Data Use License). Imagery upscaled, overlaid with depth contours and converted to AT5. |

</details>

## Australian map support

- **AU: GA / Topographic map** uses Geoscience Australia's National Base Map (CC BY 4.0). Native tiles reach ZL16; ZL17 is upscaled.
- **AU: EOX / Satellite imagery (2016)** uses the same approximately 10 m imagery as Canada. Output ZL15–17 is upscaled from ZL14. This is not high-resolution aerial photography.
- The supported rectangle covers mainland Australia and Tasmania (9–45° S, 112–154.5° E). The default area is near Sydney. Depth contours are not yet supported.
- Both sources were converted to ZL16 AT5 maps around Sydney Harbour and successfully displayed on a Lowrance Elite Ti2.

Compared with high-resolution aerial imagery available in Japan and the United States, EOX satellite imagery is too coarse for identifying fine shoreline features and small structures. Increasing the output zoom cannot add detail missing from the source. The GA topographic map is recommended when more detailed map features are needed.

Higher-resolution aerial imagery and depth contours may be added in response to user requests, subject to regional data coverage, licensing conditions and technical feasibility. Please share the requested region, coordinates or potential data sources in our [Facebook user community](https://www.facebook.com/groups/4632475730403699/) or [GitHub Discussions](https://github.com/tocoma0201/at5-map-builder/discussions). See [Data rights and safe-use notes](./DATA_AND_SAFETY.en.md) for attribution and terms.

<details>
<summary>View the Elite Ti2 example at Sydney Harbour (GA topographic map, ZL16)</summary>

![GA topographic map of Sydney Harbour on Elite Ti2](docs/images/au-topo-fishfinder.webp)

Chart source: `TestAUGA16`. Credits: © Commonwealth of Australia (Geoscience Australia) 2025; © OpenStreetMap contributors; [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/); other data providers: [National Base Map full credits](https://services.ga.gov.au/gis/rest/services/NationalBaseMap/MapServer). Map converted to AT5 for display.

</details>

## Argentina and Uruguay map support

Version 0.6.0 adds Argentina and Uruguay in response to a request for the Río de la Plata region. Default and device-test areas are near Buenos Aires and Montevideo.

| Region / map | Details |
| --- | --- |
| AR: IGN / Standard map (experimental) | Argenmap. Native ZL16; ZL17 is upscaled. Review the published terms and applicable download and conversion conditions before use. |
| AR: EOX / Satellite imagery (2016) | Approximately 10 m resolution; ZL15 and higher are upscaled. Unsuitable for identifying fine details. |
| UY: IDE / Standard map (experimental) | Capa base IDEuy. Native limit ZL16; ZL17 is upscaled. |
| UY: IDE / Aerial imagery (2017–2018) | National 32 cm / urban 10 cm source imagery; output up to ZL17. |

Geographic limits are rectangular and do not guarantee data coverage. Images may be missing over water or near borders. Depth contours are not supported yet. On December 21, 2026, all four map types were built at ZL16 and displayed on a Lowrance Elite 7 Ti2. Roads and coastlines were distinguishable on both standard maps, and Uruguay's aerial imagery showed coastal detail. EOX imagery is too coarse for detailed fishing-area identification. These tests cover selected small areas only, not accuracy or coverage throughout either country.

The new map sources have a hard limit of 1,000 native tiles per build. Reduce the area or output zoom if needed. See [Data rights and safe-use notes](./DATA_AND_SAFETY.en.md).

### ZL16 preview and device examples

The EOX example is omitted because of its low detail. Expand each example to see the web preview and AT5 display on the Elite 7 Ti2.

<details>
<summary>Argentina: Buenos Aires — IGN standard map</summary>

**Web preview**

![Argentina: Buenos Aires — IGN standard map — Web preview](./docs/images/ar-ign-builder-preview.webp)

**Elite 7 Ti2 — TestARIGN16 (ZL16)**

![Argentina: Buenos Aires — IGN standard map — Elite 7 Ti2](./docs/images/ar-ign-fishfinder.webp)

Source: Instituto Geográfico Nacional (Argentina) / Argenmap; © OpenStreetMap contributors. [IGN](https://www.ign.gob.ar/descargas/tyc3.html) / [OpenStreetMap](https://www.openstreetmap.org/copyright).

</details>

<details>
<summary>Uruguay: Montevideo — IDE standard map</summary>

**Web preview**

![Uruguay: Montevideo — IDE standard map — Web preview](./docs/images/uy-ide-builder-preview.webp)

**Elite 7 Ti2 — TestUYIDE16 (ZL16)**

![Uruguay: Montevideo — IDE standard map — Elite 7 Ti2](./docs/images/uy-ide-fishfinder.webp)

Source: IDE Uruguay / Capa base IDEuy — [Licencia de Datos Abiertos – Uruguay](https://www.gub.uy/agencia-reguladora-compras-estatales/datos-y-estadisticas/datos/licencia-datos-abiertos).

</details>

<details>
<summary>Uruguay: Montevideo — IDE aerial imagery (2017–2018)</summary>

**Web preview**

![Uruguay: Montevideo — IDE aerial imagery (2017–2018) — Web preview](./docs/images/uy-aerial-builder-preview.webp)

**Elite 7 Ti2 — TestUYIMG16 (ZL16)**

![Uruguay: Montevideo — IDE aerial imagery (2017–2018) — Elite 7 Ti2](./docs/images/uy-aerial-fishfinder.webp)

Source: IDE Uruguay / Mosaico Nacional-Urbano 2017–2018 — [Licencia de Datos Abiertos – Uruguay](https://www.gub.uy/agencia-reguladora-compras-estatales/datos-y-estadisticas/datos/licencia-datos-abiertos).

</details>

## Missing tiles

Some providers or locations may not have imagery at ZL17. Fallback imagery may be enlarged to the requested display size, but the detail remains that of the lower zoom.

- **USGS Topo, USGS aerial imagery, GSI standard maps and GA topographic maps:** only HTTP 404 triggers a fallback to the parent zoom of the same source. The corresponding area is cropped and enlarged. The build stops with an error if no fallback is available down to ZL10.
- **GSI seamless aerial imagery:** HTTP 404 is handled by substituting the GSI standard map; some portions may therefore not be photographic.
- **GSI lake maps:** unavailable lake tiles are treated as transparent, preserving the background.
- **Other errors, including HTTP 403, 429 and 500:** these are not treated as missing coverage; the build reports the error and stops.

After the build, counts for direct downloads/cache hits, parent-zoom fallbacks, alternate-source substitutions and missing lake-map tiles are displayed and recorded under `tile_summary` in `source-metadata.json`. The lowest fallback zoom and a warning when all tiles required fallback are also displayed. The log summarizes these results instead of printing a message for every fallback tile.

**Note:** Older versions cached fallback images as original tiles. Use `--refresh` when rebuilding to investigate older output. Reused PNGs are not included in the new tile statistics. Synthesized fallback tiles are no longer cached as original tiles.

## Data rights and safe use

The MIT License applies to this software only. It does not grant rights to the map tiles, generated map data, or IMC. Map services may combine data with different providers, terms, and geographic coverage. Check the current official terms and attribution requirements for the exact area and source you use. The generated source-notice file is a record, not proof that all permissions or legal requirements have been satisfied.

USGS states that much of The National Map data is public domain, but imagery and services can include material with different terms or restrictions. Do not assume that a USGS attribution alone clears every right. See the official service and usage information below.

Generated maps are not official navigational charts. The tool and generated maps are provided “as is”; positional accuracy, completeness, currency, and compatibility with a particular device are not guaranteed. Inspect the output on your device and use official charts, device documentation, and local information when making navigation decisions. To the extent permitted by applicable law, the provider disclaims liability for damages arising from use or inability to use the tool or generated maps. This notice does not exclude liability that cannot legally be excluded.

When publishing or distributing maps made from GSI tiles, approval under Japan's Survey Act may be required depending on the use. Check GSI guidance before publication and credit the source even if approval is not required. The source-notice file records the source, attribution, area and output zoom. Check current official conditions and necessary procedures before using, publishing or distributing generated maps. A disclaimer alone may not eliminate liability in every jurisdiction.

For fuller notes, including GSI-specific requirements, see [Data rights and safe-use notes](./DATA_AND_SAFETY.en.md).

### Official source information

- [USGS Topo service and attribution](https://basemap.nationalmap.gov/arcgis/rest/services/USGSTopo/MapServer)
- [USGS Imagery Only service](https://basemap.nationalmap.gov/arcgis/rest/services/USGSImageryOnly/MapServer)
- [USGS terms for National Map services and data](https://www.usgs.gov/faqs/what-are-terms-uselicensing-map-services-and-data-national-map)
- [GSI tile list, coverage, zoom levels, and attribution (Japanese)](https://maps.gsi.go.jp/development/ichiran.html)
- [GSI guidance on use of survey results (Japanese)](https://www.gsi.go.jp/LAW/2930-index.html)
- [GSI tile usage guidance (Japanese)](https://www.gsi.go.jp/kikakuchousei/kikakuchousei40182.html)

## License

This software is provided under the [MIT License](./LICENSE). Map data, imagery, and IMC remain subject to their respective providers' terms.
