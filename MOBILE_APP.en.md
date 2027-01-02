# AT5 Map Builder for Android

[日本語](MOBILE_APP.md) | [Windows README](README.en.md)

> Map creation runs on your phone. Rendering can differ by fish finder model and software version, so start with a small map and check the result on your device. Not for navigation.

## Requirements and installation

- Android 7.0 or later, 64-bit ARM. x86_64 is included for emulator testing.
- Android only; an iOS app has not been implemented.
- Internet access for online maps and sufficient free storage.
- No separate Python, PC, IMC, or SeaBathy installation.

When an official APK is attached to a [GitHub release](https://github.com/tocoma0201/at5-map-builder/releases), download it from that release’s Assets. For pre-release testing, open a successful test-branch run of [GitHub Actions package builds](https://github.com/tocoma0201/at5-map-builder/actions/workflows/app-packages.yml), download `Android-Test-APK-<run_id>` before the artifact expires, and unzip it. Transfer the APK to the Android device and open it in the file manager. If Android requests permission to install this file, grant it only for the trusted repository's test APK, and restore the permission afterward. The test APK is debug-signed; an APK with a different signature cannot replace it. Export maps before uninstalling any previous test app.

## Build a map

Tap one of the three tabs at the bottom of the screen to switch views (Android screenshots; Japan is selected in this example).

| Map (on launch) | Menu | Log |
| :---: | :---: | :---: |
| [![Map at startup](docs/images/android-en-map.png)](docs/images/android-en-map.png) | [![Menu view](docs/images/android-en-menu.png)](docs/images/android-en-menu.png) | [![Log view](docs/images/android-en-log.png)](docs/images/android-en-log.png) |
| View the map and select an area | Choose the map source and output settings | Check build progress and errors |

Scroll down in Menu to find the map creation and ZIP export controls. The log is empty before the first build.

When a new official APK is published, an update notification appears below the header, separate from the language selector. Tap it, confirm with OK, then follow Android’s installation confirmation. Android may first ask you to allow installation from this app. Updates between officially signed releases retain maps and settings. Test APKs use a different application ID and signature and do not offer this update feature.

1. Launch **AT5 Map Builder**. The initial language is Japanese on a Japanese-language device, and English otherwise. You can change it at the top of the screen; your choice is remembered. On first launch the map also follows the device region, falling back to the US for unsupported regions.
2. In Menu, choose country/region, map source, zoom and a chart name (up to 24 ASCII letters/digits/hyphens, including a letter).
3. In Map, drag and pinch to navigate. Enable range selection and drag one finger to select a rectangle; alternatively, enter south, west, north and east coordinates in Menu and apply to map.
4. Tap question marks for readable help. Start with a small area at ZL15.
5. Tap Build map. Confirm source rights when required and confirm replacing any matching chart. Cancelling preserves the previous chart.
6. See progress and errors in Log. No PowerShell is needed. Keep the app open until the build completes.
7. Enable Open AT5 Map Viewer after successful build to automatically view the result on success only. Pan, pinch, choose a resolution or Fit, and tap to inspect coordinates. Use Android Back to return to Builder.

## Set an area around your current location (GPS-equipped devices only)

1. Choose your country/region and base map in Menu. On the Map tab, tap **Area around current location**.
2. Choose the width (east–west) and height (north–south) from independent distance menus (default 2 × 2 km). Presets range from 100 m to 50 km; select Custom to enter 10–50,000 m for either axis. For example, 5,000 m wide and 2,000 m high selects a rectangle about 5 km by 2 km centered on your position.
3. Tap **Get location and set area**. When Android asks for permission, choose Precise and allow location only while using the app.
4. The red selection rectangle updates and the map moves to the GPS position. Location accuracy is displayed. Inspect the area and adjust it manually if necessary before building the map normally.

The app uses GNSS satellite positioning and Android’s system fused location when available. Supplemental fixes must be no more than 5 seconds old and accurate within 50 m. Location is requested only when you tap the button and stops on completion, cancellation or leaving the app. If location is disabled, no fix is obtained within 45 seconds including permission handling (the screen also recovers after 50 seconds if the native response is lost), or the area is outside the selected map coverage, the previous selection stays unchanged. The button is not shown on devices without GPS or on Windows. The selected area is saved in the app settings as usual; displaying online maps requests map tiles for that area. Lower the output zoom level for large areas.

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
- You can save the ZIP anywhere. To use the map on the fish finder, extract the ZIP and copy the AT5 set and source notices to the `ShadedRelief` folder at the root of its SD card. Maps in other folders may not be displayed. This notice is also shown below the output field; see the [device display guide](TI2_DISPLAY_GUIDE.en.md).
- To view existing AT5 files, tap Open AT5 from device and select all AT5 resolution files for a single chart (extract any ZIP first).
- Do not export/import while building.
- Uninstalling the app deletes its private charts, work files and settings. Export anything important first.

## Differences from Windows

| Feature | Android |
|---|---|
| Online map providers and area selection | Supported |
| GPS-centered area with independent width and height | GPS-equipped devices only |
| Native AT5 generation and validation | On-device |
| IMC / SeaBathy | Not available |
| Local GeoTIFF | On-device imported copy |
| MrSID | Not available |
| PowerShell | Not available; use Log |
| Output | Private storage and ZIP export |
| AT5 Map Viewer | Supported |
| iOS | Not implemented |

As an initial memory safeguard, Android is limited to 16 million selected source pixels, up to 8,192 pixels on either side. Windows is unchanged. Divide large areas or use a lower zoom. Cache, work data and Viewer use additional storage. Resuming a build after process termination or power loss is not supported. The same source terms and safety notices apply as on PC.
