# AT5 Map Builder for Lowrance Fish Finders

This Windows tool downloads map tiles and uses Insight Map Creator (IMC) to build AT5 raster maps for compatible Lowrance devices. Select an area in the browser-based map interface, configure the output, and run the generated PowerShell command.

[日本語のREADMEはこちら](./README.md)

> **Device compatibility:** Maps made with this tool have been displayed on a Lowrance Elite Ti2. A user has also reported successful display on an Elite FS series device; the exact FS model and software version have not been confirmed. Other models have not been verified. AT5 raster support and menu behavior vary by model and software version, so check the result on your own device before relying on it.

> **Operating system:** Windows 10/11 only. IMC is a Windows application, so this workflow does not run on macOS or Linux.

## Screenshots

### USGS map previews in the builder

These screenshots show the same Florida Keys area with USGS Topo and USGS aerial imagery selected in the browser map interface. They are builder previews, not images captured from the fish finder.

![USGS Topo selected in the map builder](docs/images/usgs-topo-builder-preview.webp)

![USGS aerial imagery selected in the map builder](docs/images/usgs-aerial-builder-preview.webp)

### USGS Topo displayed on a Lowrance fish finder

This user-provided photo shows a generated USGS Topo map displayed on a Lowrance fish finder. The chart source shown on the device is `TestUSGS15`.

![USGS Topo displayed on a Lowrance fish finder](docs/images/usgs-topo-fishfinder.webp)

## Map sources

The background map menu includes:

| Menu item | Source and notes |
| --- | --- |
| `US: USGS / Topographic` | USGS The National Map USGS Topo tiles. The service combines data from multiple agencies and providers; visible detail varies by location and zoom. |
| `US: USGS / Aerial imagery` | USGS Imagery Only tiles. Coverage, image resolution, and acquisition dates vary by location. |
| `JP: GSI Japan / Standard map` | Geospatial Information Authority of Japan (GSI) standard map tiles. |
| `JP: GSI Japan / Aerial imagery` | GSI seamless aerial-photo tiles. |

The lake bathymetry overlay is based on GSI lake-map tiles and is available only where GSI has published surveyed lake maps. When enabled, the bathymetry lines are merged into the generated map image. They are not a separate layer that can be toggled on the fish finder.

## Zoom levels

Choose one output zoom level, ZL15, ZL16, or ZL17. It controls the source tile detail used to build the map; it is not a setting to switch on the fish finder. Increasing the zoom level by one approximately doubles linear pixel detail and requires roughly four times as many tiles for the same geographic area. Actual output size depends on the source imagery and compression. A higher zoom cannot add detail that is absent from the original source.

USGS aerial imagery is limited to ZL16 in this tool. USGS Topo and GSI standard map support ZL15–17.

## Area selection and building

1. Start the tool with `Start_AT5_Map_Builder.bat`.
2. Pan the map. Turn on **Select area** and drag to draw the build area, or enter four coordinates in south, west, north, east order.
3. Choose a background source and output zoom level. The displayed estimated map size is an estimate; actual output can differ.
4. Enter a unique chart name using letters and numbers. This name is used for the generated AT5 files and the chart source label.
5. Set the output folder and configure the location of `InsightMapCreator.exe` when prompted.
6. Select **Run in PowerShell**. The terminal shows build progress and details.

The tool creates raster inputs and runs IMC. It does not write to an SD card automatically. The selected output folder receives the generated AT5 files and a `<chart-name>_SOURCE_NOTICES.txt` file recording the source and usage notices. Keep that notice file with the map files.

### Missing tiles

For USGS Topo, USGS aerial imagery, and GSI standard-map tiles, an HTTP 404 response triggers a fallback to the same source at a lower zoom. Fallback areas may have less detail than surrounding tiles. If no lower-zoom tile can be retrieved, the build stops with an error. Other HTTP errors, such as 403, 429, or 500, are reported as errors rather than treated as missing coverage. GSI aerial-photo tiles that return 404 are filled with the GSI standard map; GSI lake-map tiles that are unavailable are treated as transparent.

## Data rights and safe use

The MIT License applies to this software only. It does not grant rights to the map tiles, generated map data, or IMC. Map services may combine data with different providers, terms, and geographic coverage. Check the current official terms and attribution requirements for the exact area and source you use. The generated source-notice file is a record, not proof that all permissions or legal requirements have been satisfied.

USGS states that much of The National Map data is public domain, but imagery and services can include material with different terms or restrictions. Do not assume that a USGS attribution alone clears every right. See the official service and usage information below.

Generated maps are not official navigational charts. The tool and generated maps are provided “as is”; positional accuracy, completeness, currency, and compatibility with a particular device are not guaranteed. Inspect the output on your device and use official charts, device documentation, and local information when making navigation decisions. To the extent permitted by applicable law, the provider disclaims liability for damages arising from use or inability to use the tool or generated maps. This notice does not exclude liability that cannot legally be excluded.

For fuller notes, including GSI-specific requirements, see [Data rights and safe-use notes](./DATA_AND_SAFETY.md).

### Official source information

- [USGS Topo service and attribution](https://basemap.nationalmap.gov/arcgis/rest/services/USGSTopo/MapServer)
- [USGS Imagery Only service](https://basemap.nationalmap.gov/arcgis/rest/services/USGSImageryOnly/MapServer)
- [USGS terms for National Map services and data](https://www.usgs.gov/faqs/what-are-terms-uselicensing-map-services-and-data-national-map)
- [GSI tile list, coverage, zoom levels, and attribution (Japanese)](https://maps.gsi.go.jp/development/ichiran.html)
- [GSI guidance on use of survey results (Japanese)](https://www.gsi.go.jp/LAW/2930-index.html)

## License

This software is provided under the [MIT License](./LICENSE). Map data, imagery, and IMC remain subject to their respective providers' terms.
