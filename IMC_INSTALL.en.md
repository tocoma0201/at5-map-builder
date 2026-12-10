# Installing Insight Map Creator (IMC)

This tool runs the Windows version of Insight Map Creator (IMC) to generate AT5 maps. IMC has its own license and distribution terms and is not included in this repository.

## Download and extract

The distribution package used during project testing was Navico's mapcreator.zip.

- [Navico distribution ZIP](https://s3-eu-west-1.amazonaws.com/navicodigitalassets/AMER/GoFree/mapcreator.zip)
- [ReefMaster forum thread identifying the download](https://reefmaster.com.au/index.php/forum/support/2242-direct-imc-download-link)

Links may change or become unavailable. Verify the provider and downloaded file; do not use executables from unknown sources.

1. Create an `AT5MapBuilder\IMC` folder under your Documents folder.
2. Extract `mapcreator.zip` into that folder. It contains several ZIP files, including the IMC application and samples.
3. Extract the 64-bit Application ZIP whose name contains `Application_x64`. This creates the `IMC_Application_x64` folder (version numbers in filenames may differ).
4. Keep the ZIP whose name contains `Sample` without extracting it. The tool automatically reads the Raster Mode configuration from it. If it has already been extracted, the ZIP may be removed provided the `IMC_Sample` folder remains near `IMC_Application_x64`.
5. Start the tool and specify `InsightMapCreator.exe` from the `IMC_Application_x64` folder in the initial **Set IMC location** dialog. You can right-click the executable in File Explorer, select **Copy as path**, paste it into the field and save.

IMC can run from its extracted folder. If a separate Windows installer is required, follow the instructions included in the distribution package.

## Automatic configuration

IMC performs map conversion from the command line using Raster Mode settings. This tool automatically selects the Raster Mode SAP configuration from the Sample ZIP; you do not need to find or register a configuration file yourself.

Keep the Sample ZIP or extracted `IMC_Sample` folder near `IMC_Application_x64`. The tool reads the Raster Mode settings from either and saves the required configuration in its local application folder. It does not search the entire PC.

If the saved path is wrong or IMC moves, register the executable again under **IMC settings**. If your IMC version or settings screens differ, consult the documentation bundled with IMC.

[Back to the English README](./README.en.md)
