"""Command-line use of Mapará (the same engine the interface uses).

Examples
  python3 relief_map.py --kml records.kml -o map.pdf
  python3 relief_map.py --extent -49 -42 -19 -9 --kml records.kml -o map.tif
  python3 relief_map.py --kml records.kml --rivers . --borders states \\
          --inset auto --basins . --scalebar --north-arrow -o fig1.pdf
  python3 relief_map.py --style my_style.json --csv records.csv -o fig2.png

All options:  python3 relief_map.py --help
"""
from __future__ import annotations

import argparse
import json

from .layout import CORNERS, parse_interval
from .relief import PRESETS
from .render import render

# Settings that belong to the data of one map, never saved in a style.
NOT_STYLE = {"kml", "csv", "extent", "output", "style", "save_style", "labels"}


def build_parser():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--style", help="load settings from a saved style (.json)")
    ap.add_argument("--save-style", metavar="FILE",
                    help="save the current settings as a style (.json)")
    ap.add_argument("--kml", nargs="+", help="KML/KMZ file(s); one group per file")
    ap.add_argument("--csv", nargs="+", help="CSV file(s): lon, lat [, species] [, type]")
    ap.add_argument("--group-by", choices=("file", "folder"), default="file",
                    help="one group per KML file, or per folder inside the KML")
    ap.add_argument("--labels", nargs="+", help="legend names, one per group, in order")
    ap.add_argument("--colors", nargs="+", help="point colours, one per group")
    ap.add_argument("--sizes", nargs="+", type=float,
                    help="point size per group (default: --point-size for all)")
    ap.add_argument("--markers", nargs="+",
                    help="point symbols per group: o s ^ D v p h <")
    ap.add_argument("--legend", default="auto",
                    choices=("auto", "none", "always") + CORNERS,
                    help="auto = only when there is more than one group")
    ap.add_argument("--legend-title", default="", help="optional legend title")
    ap.add_argument("--legend-sections", nargs="+",
                    help="a heading per group (e.g. its genus); a heading line is "
                         "drawn where it changes")
    ap.add_argument("--type-label", default="Type locality",
                    help="legend text for the star, e.g. 'Localidade-tipo'")
    ap.add_argument("--legend-italic", action=argparse.BooleanOptionalAction,
                    default=True, help="italicise names (sp., cf., aff. stay upright)")
    ap.add_argument("--extent", nargs=4, type=float, metavar=("W", "E", "S", "N"),
                    help="map extent in decimal degrees (default: from points)")
    ap.add_argument("--margin", type=float, default=1.0,
                    help="degrees added around points for the auto extent")
    ap.add_argument("--dem", nargs="+", help="local GeoTIFF(s) instead of Copernicus")
    ap.add_argument("--elevation", choices=("auto", "copernicus", "etopo"),
                    default="auto",
                    help="relief source: Copernicus 90 m (land) or ETOPO 2022 "
                         "(~450 m, with sea floor); auto uses ETOPO only when one "
                         "pixel of the exported figure is at least 15 arc-seconds "
                         "(so ETOPO never costs detail)")
    ap.add_argument("--preset", choices=PRESETS, default="regional")
    ap.add_argument("--relief", action=argparse.BooleanOptionalAction, default=True,
                    help="shaded relief; --no-relief draws flat land and sea")
    ap.add_argument("--land-color", default="#f1eee4")
    ap.add_argument("--sea-color", default="#d6e4ec")
    ap.add_argument("--green", type=float, default=1.0,
                    help="how far green extends up the slopes: >1 more green "
                         "(e.g. 1.5), <1 less (e.g. 0.7); relative presets only")
    ap.add_argument("--exaggeration", type=float, default=2.0,
                    help="vertical exaggeration for the hillshade")
    ap.add_argument("--rivers", help="HydroRIVERS .shp file (or the folder containing it)")
    ap.add_argument("--river-min-area", type=float,
                    help="smallest river shown, as drainage area in km2 "
                         "(default: chosen from the map size)")
    ap.add_argument("--river-width", nargs=2, type=float, default=(0.25, 1.6),
                    metavar=("MIN", "MAX"), help="line width range in points")
    ap.add_argument("--river-color", default="#1d3a57")
    ap.add_argument("--river-alpha", type=float, default=1.0)
    ap.add_argument("--lakes", help="'naturalearth', or a HydroLAKES .shp file/folder")
    ap.add_argument("--lake-min-area", type=float,
                    help="smallest HydroLAKES lake shown, km2 (default from map size)")
    ap.add_argument("--lake-color", default="#1d3a57")
    ap.add_argument("--north-style", choices=("fish", "classic"), default="fish",
                    help="north arrow: Mapará's fish-tail arrow or the classic one")
    ap.add_argument("--river-labels", nargs="+", metavar="NAME[@POS][:below]",
                    help="write these river names along their course, e.g. "
                         "Tapajós Xingu@0.4 Iriri@0.6:below (POS 0-1 along the "
                         "river; default: the best stretch)")
    ap.add_argument("--river-label-prefix", choices=("Rio", "R.", "none"),
                    default="Rio")
    ap.add_argument("--river-label-size", type=float, default=7.0)
    ap.add_argument("--river-label-spacing", type=float, default=0.0,
                    help="extra space between the letters of river names "
                         "(0 = normal, 1 = wide)")
    ap.add_argument("--inset-box-color", default="#b3262d",
                    help="colour of the map-area box in the locator map")
    ap.add_argument("--coast-from-relief", action="store_true",
                    help="trace the coastline from the Copernicus relief instead "
                         "of Natural Earth (so line, relief and water agree)")
    ap.add_argument("--river-label-word-spacing", type=float, default=0.0,
                    help="extra space between the words of river names "
                         "(0 = normal, 1 = wide)")
    ap.add_argument("--state-countries", nargs="+", metavar="COUNTRY",
                    help="draw state borders only for these countries "
                         "(Natural Earth names, e.g. Brazil Argentina)")
    ap.add_argument("--river-label-color", default="#1d3a57")
    ap.add_argument("--river-label-italic", action=argparse.BooleanOptionalAction,
                    default=True)
    ap.add_argument("--osm-names", action="store_true",
                    help="also use OpenStreetMap river names already fetched for "
                         "this area (the interface fetches them)")
    ap.add_argument("--open-water", action="store_true",
                    help="fill the real surface of wide rivers and lakes (JRC "
                         "Global Surface Water; blocks must be downloaded first, "
                         "e.g. in the interface)")
    ap.add_argument("--water-permanence", type=int, default=50,
                    help="open water: %% of the time a place must be water "
                         "(25, 50 or 75)")
    ap.add_argument("--borders", choices=("none", "countries", "states", "both"),
                    default="none", help="political borders (Natural Earth)")
    ap.add_argument("--border-width", type=float, default=0.8,
                    help="default width for country lines (states: 60%%)")
    styles = ("solid", "dashed", "long dashes", "dotted", "dash-dot")
    ap.add_argument("--country-color", default="#3d3d3d")
    ap.add_argument("--country-width", type=float, default=None, help="points")
    ap.add_argument("--country-style", choices=styles, default="solid")
    ap.add_argument("--state-color", default="#5a5a5a")
    ap.add_argument("--state-width", type=float, default=None, help="points")
    ap.add_argument("--state-style", choices=styles, default="dashed")
    ap.add_argument("--coastline", action=argparse.BooleanOptionalAction,
                    default=True, help="draw the coastline (Natural Earth)")
    ap.add_argument("--coast-color", default="#4a4a4a")
    ap.add_argument("--coast-width", type=float, default=0.5, help="points")
    ap.add_argument("--inset", default="none", choices=("none", "auto") + CORNERS,
                    help="corner for the locator map "
                         "(auto = the free corner with fewest points)")
    ap.add_argument("--inset-size", type=float, default=0.3,
                    help="inset width as a fraction of the map width")
    ap.add_argument("--inset-extent", nargs=4, type=float,
                    default=(-82, -34, -56, 13), metavar=("W", "E", "S", "N"))
    ap.add_argument("--points-over-stars", action="store_true",
                    help="draw the points above the type-locality stars, so a "
                         "point under a star can be seen")
    ap.add_argument("--inset-region", default=None,
                    choices=("auto", "sa", "nca", "eu", "af", "as", "oc", "world"),
                    help="area of the locator map instead of --inset-extent: auto "
                         "(the continent of the map) or a region")
    ap.add_argument("--basins", help="HydroBASINS folder: highlight in the inset the "
                                     "basin(s) containing the points")
    ap.add_argument("--basin-level", type=int, default=3,
                    help="HydroBASINS level 1-12 (higher = smaller basins)")
    ap.add_argument("--basin-ids", nargs="+", type=int,
                    help="highlight these HYBAS_IDs instead of the points' basins")
    ap.add_argument("--basin-color", default="#3f7896")
    ap.add_argument("--basin-shade", type=float, default=0.0,
                    help="darken the main map outside the basin(s): 0 (off) to 0.7")
    ap.add_argument("--basin-outline", action=argparse.BooleanOptionalAction,
                    default=False, help="draw the basin boundary on the main map")
    ap.add_argument("--scalebar", action=argparse.BooleanOptionalAction, default=False)
    ap.add_argument("--scalebar-fraction", type=float, default=0.22,
                    help="longest scale bar as a fraction of the map width")
    ap.add_argument("--north-arrow", action=argparse.BooleanOptionalAction,
                    default=False)
    ap.add_argument("--furniture", default="auto", choices=("auto",) + CORNERS,
                    help="corner for the scale bar and north arrow")
    ap.add_argument("--interval", type=parse_interval, default="auto",
                    help="coordinate interval in degrees (0.5 = 30′), or 'auto' "
                         "to choose from the map size")
    ap.add_argument("--grid-format", choices=("dm", "deg"), default="dm",
                    help="dm = 48°00′W, deg = 48°W")
    ap.add_argument("--label-sides", nargs="+", default=["top", "bottom", "left", "right"],
                    choices=("top", "bottom", "left", "right"))
    ap.add_argument("--rotate-lat", action=argparse.BooleanOptionalAction, default=True,
                    help="rotate latitude labels vertically")
    ap.add_argument("--gridlines", action=argparse.BooleanOptionalAction,
                    default=False, help="draw graticule lines")
    ap.add_argument("--grid-color", default="#ffffff")
    ap.add_argument("--grid-width", type=float, default=0.6, help="points")
    ap.add_argument("--grid-alpha", type=float, default=0.8, help="0-1")
    ap.add_argument("--grid-style", choices=("solid", "dashed", "dotted"),
                    default="solid")
    ap.add_argument("--font", default="Arial")
    ap.add_argument("--data-dir", default="natural_earth",
                    help="folder where Natural Earth borders are stored")
    ap.add_argument("--point-size", type=float, default=7)
    ap.add_argument("--element-scale", default="auto",
                    help="size of symbols, boxes and text relative to a 17 cm "
                         "figure; 'auto' scales down for narrower figures")
    ap.add_argument("--star-scale", type=float, default=2.2,
                    help="type-locality star size relative to the symbol size")
    ap.add_argument("--fontsize", type=float, default=8,
                    help="coordinate labels on the frame")
    ap.add_argument("--legend-fontsize", type=float, default=8)
    ap.add_argument("--scalebar-fontsize", type=float, default=7)
    ap.add_argument("--name-fontsize", type=float, default=6)
    ap.add_argument("--spread-names", action=argparse.BooleanOptionalAction,
                    default=True, help="move overlapping names apart, with "
                                       "leader lines where needed")
    ap.add_argument("--point-names", choices=("none", "all", "type"), default="none",
                    help="write each point's name next to it (all, or type "
                         "localities only)")
    ap.add_argument("--width-cm", type=float, default=17.0, help="figure width")
    ap.add_argument("--dpi", type=int, default=600)
    ap.add_argument("--auto-dpi", type=int, default=None,
                    help="dpi used to choose the elevation source in 'auto' "
                         "(default: --dpi); the app passes the export dpi")
    ap.add_argument("--max-quality", action="store_true",
                    help="relief computed at twice the pixel resolution from "
                         "Copernicus, rivers not simplified. Slow, large files.")
    ap.add_argument("--cache", default=".relief_cache")
    ap.add_argument("-o", "--output", default="map.png",
                    help="output file (.png .tif .pdf .svg)")
    return ap


def main(argv=None):
    ap = build_parser()
    first, _ = ap.parse_known_args(argv)
    if first.style:
        with open(first.style, encoding="utf-8") as fh:
            saved = json.load(fh)
        known = {a.dest for a in ap._actions}
        unknown = sorted(set(saved) - known)
        if unknown:
            print(f"Ignoring unknown settings in style: {unknown}")
        ap.set_defaults(**{k: v for k, v in saved.items() if k in known})
        print(f"Loaded style {first.style}")
    args = ap.parse_args(argv)
    if args.save_style:
        style = {k: v for k, v in vars(args).items() if k not in NOT_STYLE}
        with open(args.save_style, "w", encoding="utf-8") as fh:
            json.dump(style, fh, indent=2, ensure_ascii=False)
        print(f"Saved style {args.save_style}")
        if not (args.kml or args.csv or args.extent):
            return
    render(args)
