<p align="center"><img src="docs/images/mapara_logo_dark.png" width="360" alt="Mapará logo"></p>

# MAPARÁ: mapas rápidos de distribuição de peixes

**Mapará** makes publication-ready distribution maps for fish systematics (shaded relief, rivers, lakes and wide rivers, basins, borders, locator map, scale bar, north arrow and river names) from your occurrence records (Google Earth KML/KMZ or a CSV spreadsheet), in a few clicks and without GIS experience.

*O Mapará produz mapas de distribuição prontos para publicação a partir dos seus registros de ocorrência (KML/KMZ do Google Earth ou planilha CSV). O manual completo está em [português](docs/MANUAL_Mapara.pdf) e em [inglês](docs/MANUAL_Mapara_EN.pdf).*

<p align="center"><img src="docs/images/example_map.jpg" width="520" alt="Example map made with Mapará"></p>

## What it does

- **Points:** KML/KMZ and CSV (decimal or degrees-minutes-seconds, any common layout, genus/species columns and Darwin Core recognised). Group by file, genus or species, filter, draw type localities as stars, edit legend names in correct taxonomic italics, and use a table to include or exclude points and flag data problems.
- **Map layers:** Copernicus GLO-90 and ETOPO 2022 shaded relief (or a plain map), your own elevation GeoTIFFs, HydroRIVERS rivers, lakes (Natural Earth, HydroLAKES) or the real water surface of wide rivers and lakes (JRC Global Surface Water), HydroBASINS basin emphasis, coastline and political borders, and river names along their course (Natural Earth, optionally OpenStreetMap).
- **Layout:** coordinate frame, legend, locator map, scale bar and north arrow placed automatically in free corners, journal widths (8, 12, 17 cm), and export to PNG, TIFF, PDF and SVG with the citation written inside the file.
- Runs **on your own computer**: the interface opens in your web browser, accepts connections only from that computer, and your records never leave your machine. Data layers are downloaded once, when needed, and kept.

## Installing

Download the latest version from the **Releases** page on the right (or **Code → Download ZIP**), unzip it, and follow the guide for your system. Each guide exists in English and in Portuguese:

- **macOS:** [`docs/INSTALLATION_Mac.pdf`](docs/INSTALLATION_Mac.pdf) (English) or [`docs/INSTALACAO_Mac.pdf`](docs/INSTALACAO_Mac.pdf) (Português). Double-click `Instalar.command` once, then `Mapara.command` to start.
- **Windows:** [`docs/INSTALLATION_Windows.pdf`](docs/INSTALLATION_Windows.pdf) (English) or [`docs/INSTALACAO_Windows.pdf`](docs/INSTALACAO_Windows.pdf) (Português). Double-click `Instalar.bat` once, then `Mapara.bat` to start.

Mapará is tested with Python 3.13 (the automatic tests also pass on 3.12 and 3.14, on Linux). The guides explain how to install it. The Python packages it uses are listed in [`requirements.txt`](requirements.txt).

## How to cite

If you use Mapará in a publication, please cite it:

> Moreira, C. R. (2026) Mapará: mapas rápidos de distribuição de peixes. Version 0.19.10. Computer software.

The **Cite this repository** button on this page gives the citation in other formats. Please also credit the data layers shown in your map (below).

## Data sources and credits

| Layer | Source |
|---|---|
| Relief | Copernicus DEM GLO-90 (© DLR e.V. 2010–2014 and © Airbus Defence and Space GmbH 2014–2018, provided under COPERNICUS by the European Union and ESA), ETOPO 2022 (NOAA National Centers for Environmental Information) |
| Rivers, basins, lakes | HydroSHEDS: HydroRIVERS, HydroBASINS, HydroLAKES (Lehner & Grill 2013, Messager et al. 2016). Free for scientific, educational and commercial use with attribution |
| Open water (optional) | JRC Global Surface Water (Pekel et al. 2016, *Nature* 540: 418–422). Maps must credit "Source: EC JRC/Google" |
| Borders, coastline, large lakes, river names | Natural Earth (public domain) |
| More river names (optional) | OpenStreetMap. Maps must credit "© OpenStreetMap contributors" |

Mapará reminds you of the required credits in its Export tab.

## For developers

See [`DEVELOPER.md`](DEVELOPER.md) for the code layout, how to run the automatic tests and how to release a new version. The same engine can be used from the command line: `python3 relief_map.py --help`.

## Licence

[MIT](LICENSE) © 2026 Cristiano Rangel Moreira.
