# Local aerial imagery import

[日本語](LOCAL_IMAGERY.md) | [README](README.en.md)

Convert georeferenced GeoTIFFs stored on your computer to AT5 without relying on a particular country or online imagery provider. Imagery processing is local; the feature does not transmit the imagery to external services. Loading browser mapping libraries may still require an internet connection.

## Setup

- [Windows installer](README.en.md#installation): the required libraries are bundled; no additional setup is needed.
- [Android app](MOBILE_APP.en.md#local-aerial-imagery-geotiff): the required libraries are bundled. Follow the Android guide for importing an imagery folder from the device.
- Windows source version: the extra setup below is required only for this feature. Open PowerShell in the repository folder:

```powershell
powershell -ExecutionPolicy Bypass -File .\setup.ps1 -LocalImagery
```

This installs the additional Rasterio dependency (including GDAL). The regular setup is sufficient for online map sources.

## Workflow

These instructions apply to Windows. For Android, follow the linked Android user guide above.

1. Start the regular AT5 Map Builder and choose Local aerial imagery as the map source.
2. Choose the directory containing GeoTIFFs, then select Load and preview. Check the detected file count, coordinate systems and source resolutions. Initially the whole imagery extent is shown; zoom in for detail directly from the original imagery. Use Fit all imagery to return to the overview without changing the selected build area. Preview zoom is independent of output ZL.
3. Enter attribution if applicable, choose ZL15–17, a chart name and a PC output directory. Confirm your rights to convert and use the imagery, then build.
4. Check the automatic Validator result and open the generated chart in AT5 Map Viewer. Reading an image and verifying AT5 rendering on a device are separate checks.

## Inputs and limitations

- Searches subdirectories for 8-bit RGB/RGBA or single-band grayscale GeoTIFFs and RGB with an undefined fourth band. An undefined band is not treated as alpha. Other band layouts and higher bit depths are not supported.
- Uses internal GeoTIFF CRS and affine georeferencing, ignoring external TFW/PAM information. Rejects images without internal georeferencing. Reprojects images to Web Mercator and mosaics in sorted file order, with later valid pixels on top.
- Respects explicit alpha, NoData and independent validity masks. Explicit alpha and an independent mask can coexist; combined explicit alpha and RGB NoData are rejected as unsupported. The current AT5 pipeline assumes opaque RGB, so missing and transparent areas are composited on black. Valid black pixels are not made transparent. A build aborts if the requested area contains no valid pixels.
- MrSID is not supported. Keep MrSID separate from the GeoTIFF folder, and keep different acquisition years separate. Check the source's usage conditions before converting or distributing imagery.
- The preview uses a reduced overview for wide views and 256-pixel source-derived tiles when zoomed in, with an in-memory cache limited to 128 tiles. AT5 generation still processes bounded chunks instead of decompressing the entire collection at once. Performance, memory usage and preview time on large real datasets remain to be measured.
- Connects to all three existing conversion engines. Linux automated tests use Native Python. The synthetic shared-input comparison with SeaBathy also passed in the [Windows smoke test](https://github.com/tocoma0201/at5-map-builder/actions/runs/52735397282). Cade’s 2015 GeoTIFF data was converted and displayed in Viewer with all three engines. Manitoba grayscale GeoTIFF (7005490neg.tif) was converted with Native Python and displayed in Viewer. Existing color imagery was visually compared in Viewer before and after the change. Device testing of local-imagery charts has not been performed. Not for navigation.

## CLI

Pass `--local-imagery <folder>`, optional `--imagery-credit <attribution>` and `--confirm-imagery-rights` to `build_at5_map.py`. Continue to use the existing area, zoom and engine options. See `python build_at5_map.py --help` for exact arguments.
