# Displaying AT5 maps on Lowrance Elite Ti2

## Select the chart source

1. Open **Chart source** from the chart screen menu.
2. Choose the map name (Atlas Description) specified when building the AT5 files, for example `TestUSGS16`.
3. Verify that the complete set of AT5 files for that map name is in the SD card's `ShadedRelief` folder.

If you store multiple map sets on one SD card, give each a unique name when building it. Switch between sets using the Chart source menu. Reusing a name may overwrite files or make sets difficult to distinguish.

## Display settings

- **Photo overlay**: Start with **Land only**.
- **Overlay**: Select **Genesis live** if you want to overlay Genesis Live depth contours.
- **Genesis Live options → Transparency**: Adjust to make the map and contours easy to read.

On the tested device, generated raster maps were not displayed when Photo overlay was Off. A grayed-out Shaded relief option did not prevent the map from displaying.

## If the map is not displayed

- Check that the intended map name is selected under Chart source.
- Check that Photo overlay is not Off.
- Check that the complete AT5 set for that map is in the SD card's ShadedRelief folder.
- Check that your position is within the built area.
- When switching to another map set, select its Chart source again.

Even when the map displays successfully, it is not an official navigational chart. Consult official charts and current navigation information for depths, shallows, obstacles and navigability.

[Back to the English README](./README.en.md)
