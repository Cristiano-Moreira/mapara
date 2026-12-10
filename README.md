<p align="center"><img src="docs/images/mapara_logo_dark.png" width="360" alt="Mapará logo"></p>

# MAPARÁ: mapas rápidos de distribuição de peixes

Developed at the Universidade Federal do Rio de Janeiro (UFRJ).

[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.24134574.svg)](https://doi.org/10.5281/zenodo.24134574)
[![Version](https://img.shields.io/github/v/release/Cristiano-Moreira/mapara)](https://github.com/Cristiano-Moreira/mapara/releases)
[![Licence: MIT](https://img.shields.io/badge/licence-MIT-blue.svg)](LICENSE)
[![Tests](https://github.com/Cristiano-Moreira/mapara/actions/workflows/tests.yml/badge.svg)](https://github.com/Cristiano-Moreira/mapara/actions/workflows/tests.yml)

**Mapará** makes publication-ready distribution maps for fish systematics (shaded relief, rivers, lakes and wide rivers, basins, borders, locator map, scale bar, north arrow and river names) from your occurrence records (Google Earth KML/KMZ or a CSV spreadsheet), in a few clicks and without GIS experience.

*O Mapará produz mapas de distribuição prontos para publicação a partir dos seus registros de ocorrência (KML/KMZ do Google Earth ou planilha CSV). O manual completo está em [português](docs/MANUAL_Mapara.pdf) e em [inglês](docs/MANUAL_Mapara_EN.pdf).*

<p align="center">
<img src="docs/images/example_map.jpg" height="420" alt="Example map made with Mapará">
&nbsp;
<img src="docs/images/interface.jpg" height="420" alt="The Mapará interface">
</p>

> **Your records never leave your computer.** Mapará runs on your own computer and never uploads your occurrence records. The internet is used only to download the map layers, which are kept for later maps and downloaded again if you remove them. The optional OpenStreetMap river names send the map area, never the points, to the OpenStreetMap service. The interface opens in your web browser and accepts connections only from that computer.

## What it does

- **Points:** KML/KMZ and CSV (decimal or degrees-minutes-seconds, any common layout, genus/species columns and Darwin Core recognised). Group by file, genus or species, filter, draw type localities as stars, edit legend names in correct taxonomic italics, and use a table to include or exclude points and flag data problems.
- **Map layers:** Copernicus GLO-90 and ETOPO 2022 shaded relief (or a plain map), your own elevation GeoTIFFs, HydroRIVERS rivers, lakes (Natural Earth, HydroLAKES) or the real water surface of wide rivers and lakes (JRC Global Surface Water), HydroBASINS basin emphasis, coastline and political borders, and river names along their course (Natural Earth, optionally OpenStreetMap).
- **Layout:** coordinate frame, legend, locator map, scale bar and north arrow placed automatically in free corners, journal widths (8, 12, 17 cm), and export to PNG, TIFF, PDF and SVG with the citation written inside the file. PDF and SVG text stays editable, and SVG layers come as named groups.
- **Reproducible:** a project file saves the points and every setting, so the same map can be drawn again (your own elevation files are identified, not copied, and must still be on the computer). Every exported figure comes with a record of the data layers, versions and points used, plus a Methods paragraph to adapt.

**What it is not.** Mapará draws occurrence maps for publication. It does not model distributions or run spatial analyses, and it does not replace checking your coordinates (its points table flags common problems, but the records are yours to verify).

## Requirements

- macOS 13 or later, or Windows 10 or 11
- Python 3.13 (recommended, the guides explain how to get it)
- About 2–3 GB of free disk space to start, more if you map several regions, and internet access the first time a region is mapped

## Installing

Download the latest version from the [**Releases**](https://github.com/Cristiano-Moreira/mapara/releases) page (the zip for your system), unzip it, and follow the guide for your system. Each guide exists in English and in Portuguese:

- **macOS:** [`INSTALLATION_Mac.pdf`](docs/INSTALLATION_Mac.pdf) (English) or [`INSTALACAO_Mac.pdf`](docs/INSTALACAO_Mac.pdf) (Português). Double-click `Instalar.command` once, then `Mapara.command` to start.
- **Windows:** [`INSTALLATION_Windows.pdf`](docs/INSTALLATION_Windows.pdf) (English) or [`INSTALACAO_Windows.pdf`](docs/INSTALACAO_Windows.pdf) (Português). Double-click `Instalar.bat` once, then `Mapara.bat` to start.

## Reporting a problem or suggesting an improvement

Open an [**issue**](https://github.com/Cristiano-Moreira/mapara/issues/new/choose) and choose *Report a problem* or *Suggestion*. When reporting a problem, copy the **Diagnostic** box (under the map, in *Details*) into the report. It lists versions, system and the last error, and never includes your records, coordinates, taxon names or file names.

You can also say how you use Mapará in this short [**feedback form**](https://docs.google.com/forms/d/e/1FAIpQLSdiU-e2cgxVm_1iTe2ZkcsXJf0rKohBW4nqGCV5tCCOidsSDA/viewform) (Google Forms, a few minutes, optional).

## How to cite

If you use Mapará in a publication, please cite it:

> Moreira, C. R. (2026) Mapará: mapas rápidos de distribuição de peixes. Version 1.0.0. Computer software. https://doi.org/10.5281/zenodo.24134574

The **Cite this repository** button on this page gives the citation in other formats. Please also credit the data layers shown in your map (below).

## Data sources and credits

| Layer | Source |
|---|---|
| Relief | Copernicus DEM GLO-90 ("produced using Copernicus WorldDEM-90 © DLR e.V. 2010-2014 and © Airbus Defence and Space GmbH 2014-2018 provided under COPERNICUS by the European Union and ESA; all rights reserved"), ETOPO 2022 (NOAA National Centers for Environmental Information) |
| Rivers, basins, lakes | HydroSHEDS: HydroRIVERS, HydroBASINS, HydroLAKES (Lehner & Grill 2013, Messager et al. 2016). Free for scientific, educational and commercial use with attribution |
| Open water (optional) | JRC Global Surface Water (Pekel et al. 2016, *Nature* 540: 418–422). Maps must credit "Source: EC JRC/Google" |
| Borders, coastline, large lakes, river names | Natural Earth (public domain) |
| More river names (optional) | OpenStreetMap. Maps must credit "© OpenStreetMap contributors" |

Mapará reminds you of the required credits in its Export tab.

## How it was made

Mapará was written with the help of an AI assistant (Claude, by Anthropic). The conception, specifications, testing and every decision are the author's. Each change was checked by automated tests and by external review.

## Acknowledgements

Mapará owes much to those who tested it while it was still being built. Thanks to Sara Mortara, Gilberto N. Salvador, Fábio Hepp, Igor Souto-Santos, Gilson Iack Ximenes, Sofia Maia, Bárbara Calegari, Daniela Marín Zúñiga, Fernando Cesar Paiva Dagosta, Lucas Medeiros and José Pombal Jr., who tested earlier versions, made important suggestions, pointed out problems and difficulties, and helped improve the versions that followed.

## For developers

See [`DEVELOPER.md`](DEVELOPER.md) for the code layout, how to run the automatic tests and how to release a new version, and [`CHANGELOG.md`](CHANGELOG.md) for the changes in each version. The same engine can be used from the command line: `python3 relief_map.py --help`.

## Licence

[MIT](LICENSE) © 2026 Cristiano Rangel Moreira. Developed at the Universidade Federal do Rio de Janeiro (UFRJ).
