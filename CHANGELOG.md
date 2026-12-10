# Changelog

Changes in each published version of Mapará. The numbers follow [semantic versioning](https://semver.org): a change in the first number may change how existing projects open, a change in the second adds features, a change in the third only corrects.

## 1.0.0 (2026-12-10)

First public version.

- Distribution maps from KML/KMZ and CSV records, grouped by file, genus or species, with type localities as stars and legend names in taxonomic italics.
- Shaded relief (Copernicus GLO-90, ETOPO 2022 or your own GeoTIFFs), HydroRIVERS rivers, Natural Earth or HydroLAKES lakes, JRC open water, HydroBASINS basin emphasis, coastline, borders and river names.
- Automatic layout of legend, locator map (by continent), scale bar and north arrow. Export to PNG, TIFF, PDF and SVG at journal widths, with editable text and named SVG groups.
- Project files, a record with every exported figure and a Methods paragraph.
- Points table to include, exclude and check records, and an export of the points used with all original columns.
- Data downloads inside the program, kept between sessions, with a panel of the space used.
- Points, stars and legend symbols drawn with a thin black edge, which keeps their shapes clear on light relief.
- Smaller and Larger buttons to change the size of every taxon at once.
- Default colours in a new order, with the dark blue, easily confused with rivers, moved to sixth place. Default colours and symbols follow each taxon's place among all taxa of the open files, so filters and unticked records never change the look of the others. Projects saved with earlier versions open with the look they had.
- Coordinates: a number is never split to make a text fit (before, 22°30"S was read as 22°03′), seconds without minutes are refused with the reason, a final s that could be seconds or South is refused whatever the letter case, a plus sign with S or W is refused, and ’’, ´ and ‘ are accepted as minute and second signs.
- KML files: an unreadable or empty placemark leaves out only itself, and points very near the Equator are kept. CSV files saved as "CSV (Macintosh)" open, and a repeated column name is reported.
- PNG and TIFF figures are saved in RGB without a transparency channel, which some journal systems handle badly, at any size the program offers. The Methods text and the record say how the map was projected.
- Rivers end at the coastline the map draws, so they no longer cross the sea in wide estuaries such as the Amazon mouth. With Copernicus relief, wide rivers near sea level, such as the lower Xingu, are no longer taken for sea, and the open water shows them.
- Copernicus credit in the form asked for adapted data, open water from a fixed JRC release, and no usage statistics sent by Streamlit however Mapará is started.
- The launchers notice when another copy of Mapará, or another program, is already using its address, explain what to do and, when Enter is pressed, show in the browser what is open there. They never close another program.
- The preview is redrawn only when the zoom passes into another resolution step, so most zoom changes are immediate.
- Figures saved at exactly the chosen width when everything fits. When a legend or labels are wider than the map, the figure is saved wider, with a notice, and nothing is cut.
- A Diagnostic box for reporting problems, which never includes the records, coordinates, taxon names or file names.
- Interface in English, manuals and installation guides in Portuguese and English.

## Before 1.0

Versions 0.1 to 0.19 were development versions, tested by colleagues and reviewed externally. They were not published.
