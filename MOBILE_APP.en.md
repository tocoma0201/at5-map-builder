# AT5 Map Builder for Android

[日本語](MOBILE_APP.md) | [Desktop README](README.en.md) | [Windows installer](WINDOWS_PACKAGE.en.md)

> Development/test APK. Conversion runs on the device. Previous Elite Ti2 verification of desktop maps does not establish Android compatibility. Test the APK and its output on the device before release. Not for navigation.

## Requirements and installation

- Android 7.0 or later, 64-bit ARM. x86_64 is included for emulator testing.
- Android only; an iOS app has not been implemented.
- Internet access for online maps and sufficient free storage.
- No separate Python, PC, IMC, or SeaBathy installation.

Open a successful test-branch run of [GitHub Actions package builds](https://github.com/tocoma0201/at5-map-builder/actions/workflows/app-packages.yml), download `Android-Test-APK-<run_id>` and unzip it. Transfer the APK to the Android device and open it in the file manager. If Android requests permission to install this file, grant it only for the trusted repository's test APK, and restore the permission afterward. The test APK is debug-signed; an APK with a different signature cannot replace it. Export maps before uninstalling any previous test app.

## Build a map

1. Launch **AT5 Map Builder**.
2. In Menu, choose country/region, map source, zoom and a chart name (up to 24 ASCII letters/digits/hyphens, including a letter).
3. In Map, drag and pinch to navigate. Enable range selection and drag one finger to select a rectangle; alternatively, enter south, west, north and east coordinates in Menu and apply to map.
4. Tap question marks for readable help. Start with a small area at ZL15.
5. Tap Build map. Confirm source rights when required and confirm replacing any matching chart. Cancelling preserves the previous chart.
6. See progress and errors in Log. No PowerShell is needed. Keep the app open until the build completes.
7. Enable Open AT5 Map Viewer after successful build to automatically view the result on success only. Pan, pinch, choose a resolution or Fit, and tap to inspect coordinates. Use Android Back to return to Builder.

## Local aerial imagery (GeoTIFF)

1. Prepare 8-bit RGB/RGBA GeoTIFF files with embedded coordinates and CRS in a folder on the device.
2. In Menu, select Local imagery (any region) and Local aerial imagery / GeoTIFF.
3. Tap Browse to select the imagery folder in Android's file picker. Subfolders are included.
4. The app copies and scans the images, then opens the preview. Enter attribution, choose an area, zoom and chart name, and build as usual. Local imagery conversion does not require internet access.
5. Importing another folder replaces the prior app copy only after successful validation. Remove imported imagery deletes the app copy, not the original files or completed AT5 charts.

A separate copy requires approximately the same free space as the original images; replacement temporarily requires both copies. Start with a few GeoTIFFs. MrSID (.sid), TIFF files without embedded georeferencing and lake-contour overlays are not supported. See [GeoTIFF input requirements](LOCAL_IMAGERY.en.md).

The Android package uses Flet's prebuilt Rasterio, GDAL, PROJ and NumPy wheels with the same imagery processing as the desktop application. If initialization of the libraries fails on a device, the local imagery option is hidden and online map sources remain available.

## Save and view files

- AT5 files and source notices are stored in the app's private directory. No Windows folder path is needed.
- Tap Export AT5 ZIP, select a completed chart, and choose a destination in Android's file-save dialog. The ZIP contains the AT5 set and notices under `ShadedRelief/`.
- Extract the ZIP before copying to the fish-finder SD card; see the [device display guide](TI2_DISPLAY_GUIDE.en.md).
- To view existing AT5 files, tap Open AT5 from device and select all AT5 resolution files for a single chart (extract any ZIP first).
- Do not export/import while building.
- Uninstalling the app deletes its private charts, work files and settings. Export anything important first.

## Differences from Windows

| Feature | Android |
|---|---|
| Online map providers and area selection | Supported |
| Native AT5 generation and validation | On-device |
| IMC / SeaBathy | Not available |
| Local GeoTIFF | On-device imported copy |
| MrSID | Not available |
| PowerShell | Not available; use Log |
| Output | Private storage and ZIP export |
| AT5 Map Viewer | Supported |
| iOS | Not implemented |

As an initial memory safeguard, Android is limited to 16 million selected source pixels, up to 8,192 pixels on either side. Windows is unchanged. Divide large areas or use a lower zoom. Cache, work data and Viewer use additional storage. Resuming a build after process termination or power loss is not supported. The same source terms and safety notices apply as on PC.

### Android build (developers)

The APK uses prebuilt Flet wheels (NumPy 2.4.6, Rasterio 1.5.2 and GDAL 3.13.3). Shared libraries are placed in the APK JNI search path. Architecture-independent PROJ 9.9.0 and GDAL 3.13.3 data files come from pinned, SHA-256-verified conda-forge packages; no Linux executables are bundled. License documents supplied by these wheels and data packages are retained in the APK. Review the full dependency license set before formal distribution. [Flet wheel index](https://pypi.flet.dev/).
