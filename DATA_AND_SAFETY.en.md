# Map data, rights, and safety notice

[日本語版](./DATA_AND_SAFETY.md)

This notice does not grant permission or establish that no legal procedure is required. Terms may vary by source, geographic area, individual tile, and use. Before distributing or publishing a generated map, users must check the current official terms themselves.

## Sources and terms

### Argentina: IGN standard map and EOX satellite imagery

- IGN Argenmap is a free web and GIS mapping service. [IGN's published data licensing policy](https://www.ign.gob.ar/descargas/tyc3.html) permits reuse that preserves the meaning of the original information. Retain attribution, terms, available source-data dates and metadata; respect the free-sharing condition and do not imply IGN endorsement. No individual permission for offline tile downloading or AT5 conversion has been obtained; this is experimental support based on the published terms, subject to any applicable service-specific conditions. The UI requests confirmation before building (CLI: `--confirm-imagery-rights`). Older service documentation also requests notification of use; contact IGN (argenmap@ign.gob.ar) where necessary.
- See [IGN Argenmap](https://www.ign.gob.ar/AreaServicios/Argenmap/Introduccion) and [OpenStreetMap attribution and terms](https://www.openstreetmap.org/copyright); retain the source credits.
- The EOX satellite imagery uses the existing 2016 layer (CC BY 4.0), with approximately 10 m resolution. Upscaling does not add detail.

### Uruguay: IDE standard map and aerial imagery

- Uses Capa base IDEuy and ORTOFOTOS_2019 (captured in 2017–2018) from [IDE Uruguay geoservices](https://www.gub.uy/infraestructura-datos-espaciales/geoservicios-ide-uruguay).
- Review the [Uruguay Open Data Licence](https://www.gub.uy/agencia-reguladora-compras-estatales/datos-y-estadisticas/datos/licencia-datos-abiertos), dataset-specific conditions, third-party rights and service limits. Retain credits, identify modifications and avoid bulk downloads.
- No depth contour overlay is implemented in either country. Río de la Plata bathymetry (including FREPLATA) requires separate verification of terms, survey coverage and accuracy.

### Australia: topographic map and satellite imagery

- Geoscience Australia's National Base Map (2025) identifies CC BY 4.0 in its service metadata. It also includes third-party datasets, including OpenStreetMap. Review all service credits, dataset-specific rights and exclusions; retain attribution and identify modifications and AT5 conversion.
- Only the EOX 2016 layer (CC BY 4.0), also used for Canada, is included. Upscaling its approximately 10 m imagery does not add detail. Avoid raw tile redistribution and bulk downloading; show the attribution in published imagery.
- No depth contour overlay is available yet. AusSeabed bathymetry needs separate verification of survey coverage, resolution and product-specific terms.

- [National Base Map service and full credits](https://services.ga.gov.au/gis/rest/services/NationalBaseMap/MapServer)
- [Geoscience Australia copyright and exclusions](https://www.ga.gov.au/copyright)
- [OpenStreetMap attribution and licensing](https://www.openstreetmap.org/copyright)
- [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)
- [EOX usage terms](https://cloudless.eox.at/documentation/faq)
- [AusSeabed data portal](https://www.ausseabed.gov.au/data)

### Canada: CBMT standard map

The tool retrieves Natural Resources Canada's Canada Basemap Transportation (CBMT) through WMS. The official catalog lists the Open Government Licence – Canada. Retain attribution and check exclusions, including third-party rights. This is not a nautical chart or a depth-contour map.

- [Official CBMT catalog](https://open.canada.ca/data/en/dataset/296de17c-001c-4435-8f9a-f5acab632e85)
- [Open Government Licence – Canada](https://open.canada.ca/en/open-government-licence-canada/)

### Canada: satellite imagery and Manitoba depth contours

- The EOxCloudless 2016 Sentinel-2 layer (approximately 10 m) is published under CC BY 4.0. Preserve attribution and identify resampling and AT5 conversion. Embed attribution visibly in published screenshots and other static media. Avoid redistribution of raw tiles and bulk downloading; follow the provider's fair-use policy. Later vintages with different licences are not used.
- Manitoba Waterbody Contours is published under the OpenMB Information and Data Use License. Retain the provincial attribution and check exclusions, including third-party rights. It covers surveyed lakes only; missing contours mean unknown depth. Do not use for navigation.
- The high-resolution provincial ImageryRGB service is excluded because its applicable terms and coverage have not been verified.

- [EOX terms and attribution](https://cloudless.eox.at/documentation/faq)
- [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)
- [Manitoba Waterbody Contours catalog](https://open.canada.ca/data/en/dataset/2ad8ae90-3476-be20-0df0-ff2b540deeed)
- [OpenMB licence](https://www.gov.mb.ca/asset_library/en/legal/OpenMB-Information-Data-Use-Licence.pdf)

### United States: USGS topographic map

This tool uses the **USGS Topo** tile service from USGS The National Map. It combines boundaries, geographic names, transportation, contours, hydrography, land cover, shaded relief, bathymetry, and other data themes. The generated source notice records the service copyright text, which lists multiple federal agencies and data providers. USGS states that National Map services and data are public domain, but users should check current terms for the specific area and use before redistributing or publishing a map.

- [USGS Topo service information and copyright text](https://basemap.nationalmap.gov/arcgis/rest/services/USGSTopo/MapServer)
- [USGS description of base map services](https://www.usgs.gov/faqs/what-are-base-map-services-or-urls-used-national-map)
- [The National Map terms and licensing](https://www.usgs.gov/faqs/what-are-terms-uselicensing-map-services-and-data-national-map)

### United States: USGS aerial imagery

This tool uses the **USGS Imagery Only** tile service from USGS The National Map. Its service credit is “USDA, USGS The National Map: Orthoimagery.” The National Map states that its services and data are in the public domain and asks users to credit the source in derived products and data. However, the imagery service combines multiple sources. USGS describes NAIP as the primary source for most of the conterminous United States and SPOT imagery for Alaska; it notes licensing restrictions for Alaska imagery. The tool's attribution alone does not establish that every tile or region has been cleared for every use.

- [USGS Imagery Only service information and credit](https://basemap.nationalmap.gov/arcgis/rest/services/USGSImageryOnly/MapServer)
- [The National Map terms and licensing](https://www.usgs.gov/faqs/what-are-terms-uselicensing-map-services-and-data-national-map)
- [USGS imagery sources and coverage (service information)](https://basemap.nationalmap.gov/arcgis/rest/services/USGSImageryOnly/MapServer)
- [USGS credit guidance](https://www.usgs.gov/information-policies-and-instructions/acknowledging-or-crediting-usgs)

### Japan: Geospatial Information Authority of Japan (GSI) tiles

Terms may differ among standard maps, seamless aerial imagery, and lake maps. Some tiles may require procedures under Japan's Survey Act, and tiles containing third-party material may have additional terms.

- [GSI tile list, individual credits, and terms](https://maps.gsi.go.jp/development/ichiran.html)
- [GSI tile usage notes](https://www.gsi.go.jp/kikakuchousei/kikakuchousei40182.html)
- [GSI map use procedures](https://www.gsi.go.jp/LAW/2930-index.html)

### US publication scope and third-party data

Distribution of the tool's source code is distinct from redistribution of downloaded or converted maps. The USGS Topo service describes its inputs as public-domain data. Imagery is primarily NAIP in the contiguous US, but includes partner imagery, and Alaska SPOT imagery has restrictions. Verify conditions before downloading, converting or redistributing imagery where third-party rights are unclear. No blanket clearance for all US regions or tiles is claimed.

USGS Topo is officially supported. USGS Imagery Only remains experimental: builds are limited to the rectangle 24–50° N, 125–66° W, including any margin. This rectangle is not an exact national border or NAIP coverage boundary. Alaska and other areas outside it are excluded from builds. Before downloading or converting imagery, verify rights for the selected area, including fallback imagery. The UI requests confirmation at build time; for CLI builds, specify `--confirm-imagery-rights` only after verification. Use Topo if rights cannot be verified. Confirmation is not proof of permission.

## Source record included with generated maps

The build copies a `<map-name>_SOURCE_NOTICES.txt` file alongside the AT5 files. If no map name is set, the filename includes the source, zoom, and bounds. The file records the selected base map and any lake-map overlay, links to official source information, the requested bounds, output zoom, and build time. The build timestamp is not the imagery capture date or source-data update date. The file is a source record, not proof of permission or legal compliance. Keep the corresponding notice file with each map set.

Provider terms, attribution requirements, and laws can change. Recheck the linked official sources when using a generated map. The tool's source labels do not guarantee that all attribution requirements have been met.

## Safety and responsibility

Generated maps are not official navigational charts. Accuracy, completeness, currency, or compatibility with a fish finder is not guaranteed for positions, shorelines, depths, hazards, or other content. Users must check the generated map and its display on their device, consult current local information, official charts, and the device manual, and decide how to use the map and whether to navigate with it.

The tool and generated maps are provided “as is,” without warranties of accuracy, completeness, or fitness for a particular purpose. To the extent permitted by applicable law, the providers disclaim liability for damages arising from use or inability to use generated maps. This notice does not exclude liability that cannot be limited under applicable law. A disclaimer alone may not eliminate legal liability in every jurisdiction.
