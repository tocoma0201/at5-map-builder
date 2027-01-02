# Changelog

[日本語の変更履歴](./CHANGELOG.md) | [README](./README.en.md)

The main features and improvements in each version of AT5 Map Builder are listed newest first.
The latest public version is [v0.7.0](#v070--2027-01-02).

## v0.7.0 - 2027-01-02

[Git tag](https://github.com/tocoma0201/at5-map-builder/tree/v0.7.0)

Main changes since v0.6.0.

### Installation

- When a new official version is published, a notification appears. Click the version (or the separate update notification on Android) and confirm to update.

- Added a Windows installer. You no longer need to install Python separately, and you can start the application from the Start menu after installation.

### Map creation

- Added the Country / region selector, making it easier to choose a background map by country.
- Added Native Python (the default) and SeaBathy to the Conversion engine menu. You can now create AT5 maps without installing IMC. IMC is still available.
- A chart name (the name used to select the map on your fish finder) is now required when using Native Python or SeaBathy.
- After creating an AT5 map, the application now automatically checks the file structure, resolutions, selected area and image content against samples from the original image. If the checks fail, the map is not copied to the destination folder or SD card.

### Map creation from local aerial imagery

- You can now create AT5 maps from your own aerial photography. Choose a folder containing georeferenced GeoTIFF files, preview the imagery and select the area to convert.
- Import multiple 8-bit color or grayscale GeoTIFF (.tif / .tiff) images at once. MrSID (.sid) is not supported. See [Create maps from local aerial imagery in the README](./README.en.md#create-maps-from-local-aerial-imagery) for supported formats and folder preparation.

### AT5 Map Viewer

- Added a map viewer for inspecting existing AT5 maps without a fish finder or SD card. Select Open existing AT5 (AT5 Map Viewer) to open and view the files.
- Added the Open AT5 Map Viewer after successful build checkbox. When enabled, the Viewer opens automatically after a successful map build. The preference is remembered when you restart the application.
- The Viewer supports panning, zooming with the mouse wheel or +/− buttons, selecting the resolution, fitting the map to the window and checking latitude and longitude.

### Smartphone support

- Added a layout for small smartphone screens. Switch between the Map, Menu and Log tabs, use touch gestures to pan, zoom and select a map area, and tap the ? buttons for help. Build progress and error messages appear in the Log tab. The Viewer also supports touch controls. The PC and iPad layouts remain unchanged.
- Added an Android app. Create AT5 maps directly on your phone from online maps or local aerial imagery, inspect them in the Viewer and save the results as ZIP files, without using a PC. [Android user guide](./MOBILE_APP.en.md)

- On the first launch, the app uses the Android device's language and region settings.
- On GPS-equipped Android devices, select a map area centered on your current location by selecting its east–west width and north–south height independently from distance menus or entering custom values in meters.

### Notes

- The Android app supports the Native Python engine only. Startup and basic operation were verified on an OPPO Reno 13A. Maps created on Android have not yet been checked on a fish finder. An iOS app is not available.
- IMC and SeaBathy must be installed and configured separately if you choose to use them on Windows.
- The Viewer and automatic checks do not guarantee compatibility with your fish finder or navigational safety.

## v0.6.0 - 2026-12-21

[Git tag](https://github.com/tocoma0201/at5-map-builder/tree/v0.6.0)

- Added IGN Argenmap standard maps (experimental) and EOX satellite imagery for Argentina.
- Added IDE standard maps (experimental) and IDE aerial imagery (2017–2018) for Uruguay.
- Fixed the map view so it moves to the selected country's initial area when switching background maps.
- Added fish finder display examples from Buenos Aires and Montevideo to the README.

**Notes:** Depth contours are not supported for the newly added countries. EOX satellite imagery has approximately 10 m resolution and is unsuitable for fine detail. Check each map provider's terms and coverage.

## v0.5.0 - 2026-12-20

[Git tag](https://github.com/tocoma0201/at5-map-builder/tree/v0.5.0)

- Added Geoscience Australia (GA) topographic maps and EOX satellite imagery for mainland Australia and the surrounding Tasmania area.
- Where individual GA map images are unavailable, the application can fill in the missing areas using wider-area map images.
- Improved IMC configuration error messages and troubleshooting guidance in Japanese and English.

**Notes:** Australian depth contours are not supported. EOX satellite imagery is not high-resolution aerial photography.

## v0.4.0 - 2026-12-14

[Git tag](https://github.com/tocoma0201/at5-map-builder/tree/v0.4.0)

- Added Canadian NRCan CBMT standard maps and EOX satellite imagery (2016).
- Added the ability to overlay depth contours for surveyed lakes in Manitoba on background maps and include them in the output.
- Added an update notification at the top of the screen on startup when a newer version is available.
- Added a test mode with preset areas for trying out different map sources.

**Notes:** Lake depth contours are limited to surveyed lakes. EOX satellite imagery has approximately 10 m resolution; high-resolution aerial imagery is not supported.

## v0.3.1 - 2026-12-11

[Git tag](https://github.com/tocoma0201/at5-map-builder/tree/v0.3.1)

- Restored the Florida Keys USGS aerial imagery preview and fish finder display examples in the English README.
- USGS aerial imagery remains experimental, with geographic restrictions and usage terms that must be checked.

## v0.3.0 - 2026-12-10

[Git tag](https://github.com/tocoma0201/at5-map-builder/tree/v0.3.0)

- Added support for USGS Topo maps and experimental support for USGS Imagery Only aerial photography in the United States.
- Added Japanese and English interface languages and English documentation.
- Added coordinate display for finding the map on a fish finder, with selectable degrees and decimal minutes (DDM) or degrees, minutes and seconds (DMS).
- Added a file containing map attribution, the selected area, output zoom and usage notices, saved alongside the AT5 files.
- Added information about the Facebook user community, data rights and safe use.
- Improved the map view and attribution when switching background maps.
- Where individual US or Japanese standard map images are unavailable, missing areas can be filled using wider-area images. These areas may have lower resolution.
- Improved communication error messages and settings saving.

**Notes:** USGS aerial imagery output is limited to ZL16 and an area around the contiguous United States. Alaska and other areas are excluded. Usage terms must be checked.

## v0.2.0 - 2026-11-25

[Git tag](https://github.com/tocoma0201/at5-map-builder/tree/v0.2.0)

- Added GSI nationwide seamless aerial imagery alongside Japanese standard maps.
- Added the ability to overlay GSI lake depth contours on background maps.
- Added selectable output zoom levels ZL15, 16 and 17, with size estimates based on the selected zoom level.
- Improved wide-area aerial imagery previews. Where aerial imagery is unavailable, the standard map is used instead.
- Improved build progress display and starting another build after completion.
- Added fish finder display examples for aerial imagery and ZL17 maps to the README.

**Notes:** Lake depth contours are different from marine depth contours and Genesis Live recordings.

## v0.1.1 - 2026-11-21

[Git tag](https://github.com/tocoma0201/at5-map-builder/tree/v0.1.1)

Initial public release (Windows)

- Create AT5 raster maps for Lowrance devices from Japanese GSI standard maps using IMC. Released under the MIT license.
- Select a rectangular map area in a browser or enter coordinates directly. View estimated area, tile count and output size.
- Choose a chart name and output folder and copy the generated AT5 files to a PC folder or SD card.
- Includes IMC configuration and saving and restoring previous map creation settings.
- A map of Kanagawa Prefecture was verified on a Lowrance Elite Ti2.

---

The release date and Git tag of a version in preparation will be added upon public release.
