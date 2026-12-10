"""Draws a whole map from a set of options (an argparse-like namespace).

The drawing runs as a sequence of short steps sharing one MapContext:

  points  ->  extent  ->  figure  ->  background (relief or plain)  ->  water
  ->  boundaries  ->  basin emphasis  ->  frame  ->  symbols and legend entries
  ->  point names  ->  corner elements  ->  final width, signature, save

Points can come from files named in the options (command line) or be handed
over directly as `args.points` (the interface does this), so the interface
never has to write temporary files.
"""
from __future__ import annotations

import logging
import math
import re
import sys
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path

import threading
import time

import matplotlib
import numpy as np
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure
from matplotlib.lines import Line2D
from matplotlib.ticker import FixedLocator

from .elevation import build_dem, elevation_source
from .geo import draw_lines, natural_earth, polygon_patch, read_geoms
from .layout import (allocate_corners, auto_extent, dms_formatter,
                     draw_borders, draw_furniture, draw_inset, furniture_size,
                     locator_area,
                     nice_interval, place_names)
from .meta import APP_NAME, CITATION_EN, VERSION
from .points import (DEFAULT_COLORS, DEFAULT_MARKERS, read_csv,
                     read_kml, taxon_label)
from .relief import shaded_relief
from .water import (basins_for_points, draw_rivers, load_lakes_used,
                    load_rivers, map_area_km2)


STRAIGHT_LINES_NOTICE = (
    "**Possible straight lines across wide rivers or lakes.** On this map, some small "
    "rivers seem to cross a wide river or lake as straight, parallel lines. They are "
    "probably not real channels. HydroRIVERS was computed from the terrain, and on a "
    "flat water surface there is no slope to follow, so the computed course of a "
    "tributary can run straight across the water to the main channel. Check these "
    "rivers on the map. To show the water surface over them, choose *open water: "
    "rivers and lakes (JRC)* in 2 · Map → Lakes and water surfaces.")


@dataclass
class MapContext:
    args: object
    pts: list                       # (lon, lat, name, is_type, group)
    groups: list                    # group keys in legend order
    extent: tuple = ()
    fig: object = None
    ax: object = None
    map_w: float = 0.0              # map size in inches
    map_h: float = 0.0
    res: float = 0.0                # degrees per printed pixel
    basin: object = None
    handles: list = field(default_factory=list)
    boxes: dict = field(default_factory=dict)   # corner boxes (axes fraction)
    used: list = field(default_factory=list)    # data actually used (provenance)
    grid: object = None                          # the relief grid, if drawn
    relief_sea: object = None                    # its sea pixels (from coastlines)
    relief_failed: bool = False
    _cop_land: object = None                     # Copernicus land, worked out once
    _cop_outlines: bool = False                  # ... with Natural Earth outlines

    def use(self, what, dataset, version, ref=None, credit="", ok=True, files=()):
        """Record one data source as actually used (or wanted but missing)."""
        self.used.append(dict(what=what, dataset=dataset, version=version, ref=ref,
                              credit=credit, ok=ok, files=list(files)))

    _inside: list = None

    @property
    def inside(self):
        if self._inside is None:
            w, e, s, n = self.extent
            self._inside = [q for q in self.pts if w <= q[0] <= e and s <= q[1] <= n]
        return self._inside


# ------------------------------------------------------------------ options
def scale_elements(args):
    """Narrow figures (e.g. one journal column) get proportionally smaller
    symbols, boxes and text, so the map is not crowded. Text never goes below
    5.5 pt."""
    k = args.element_scale
    if k in (None, "auto"):
        k = min(1.0, max(0.55, args.width_cm / 17.0))
    k = float(k)
    args._k = k
    kt = max(0.75, k)
    args.point_size *= k
    if args.sizes:
        args.sizes = [float(z) * k for z in args.sizes]
    for name in ("fontsize", "legend_fontsize", "scalebar_fontsize",
                 "name_fontsize"):
        setattr(args, name, max(5.5, getattr(args, name) * kt))
    if k < 1:
        print(f"Narrow figure: symbols x{k:.2f}, text x{kt:.2f}")


def set_fonts(args):
    matplotlib.rcParams["font.family"] = "sans-serif"
    matplotlib.rcParams["font.sans-serif"] = [args.font, "Arial", "Helvetica",
                                       "Liberation Sans", "DejaVu Sans"]
    matplotlib.rcParams["mathtext.fontset"] = "custom"
    matplotlib.rcParams["mathtext.it"] = f"{args.font}:italic"
    matplotlib.rcParams["mathtext.rm"] = args.font
    # text stays text in vector files: TrueType fonts embedded in PDF (journals
    # refuse Type 3), and real text in SVG, editable in Illustrator or Inkscape
    matplotlib.rcParams["pdf.fonttype"] = 42
    matplotlib.rcParams["ps.fonttype"] = 42
    matplotlib.rcParams["svg.fonttype"] = "none"
    logging.getLogger("matplotlib.font_manager").setLevel(logging.ERROR)


# ------------------------------------------------------------------ points
def load_points(args):
    """Points and groups: handed over by the interface (args.points) or read
    from the KML/CSV files named in the options. Legend text is kept apart
    in args._display, so two groups with the same legend text never merge."""
    if getattr(args, "points", None) is not None:
        pts = list(args.points)
        groups = list(getattr(args, "points_order", None)
                      or dict.fromkeys(q[4] for q in pts))
    else:
        pts, used = [], set()
        for f in args.kml or []:
            got = read_kml(f, args.group_by)
            if args.group_by == "file" and got:
                label = got[0][4]
                if label in used:
                    label = f"{label} ({Path(f).name})"
                    got = [q[:4] + (label,) for q in got]
                used.add(label)
            pts += got
        for f in args.csv or []:
            pts += read_csv(f)
        groups = list(dict.fromkeys(q[4] for q in pts))
    args._display = {g: g for g in groups}
    if args.labels:
        if len(args.labels) != len(groups):
            sys.exit(f"--labels gave {len(args.labels)} name(s) but the files "
                     f"contain {len(groups)} group(s): {groups}")
        args._display = {g: (lab.strip() if lab and lab.strip() else g)
                         for g, lab in zip(groups, args.labels)}
    if pts or args.kml or args.csv:
        for g in groups:
            n = sum(q[4] == g for q in pts)
            t = sum(q[4] == g and q[3] for q in pts)
            print(f"Group '{g}': {n} point(s), {t} type locality")
        if not pts:
            print("WARNING: no points found - the map will have none.")
    return pts, groups


# ------------------------------------------------------------------ steps
def choose_extent(c):
    a = c.args
    if a.extent:
        c.extent = tuple(a.extent)
        w, e, s, n = c.extent
        if not (w < e and s < n):
            raise ValueError(f"the map area is empty or inverted (west {w}, east "
                             f"{e}, south {s}, north {n}): west must be smaller than "
                             f"east and south smaller than north")
        if not (-180 <= w and e <= 180 and -90 <= s and n <= 90):
            raise ValueError("the map area goes beyond -180..180 / -90..90")
    elif c.pts:
        c.extent = auto_extent(c.pts, a.margin, a.interval, a.width_cm)
    else:
        sys.exit("Give --extent or a points file to derive it from.")
    west, east = c.extent[:2]
    if a.interval == "auto":
        a.interval = nice_interval(east - west, a.width_cm)
        print(f"Coordinate interval: {a.interval:g}° (auto)")


def make_figure(c):
    """Figure of the chosen width; height follows the geographic aspect."""
    west, east, south, north = c.extent
    aspect = 1.0 / math.cos(math.radians((south + north) / 2))
    width_in = c.args.width_cm / 2.54
    c.map_w = width_in * 0.80
    c.map_h = c.map_w * (north - south) / (east - west) * aspect
    # A figure with its own drawing canvas, independent of matplotlib's global
    # state and of the screen backend: safe when two maps are drawn at the
    # same time (e.g. two browser tabs).
    c.fig = Figure(figsize=(width_in, c.map_h / 0.80))
    FigureCanvasAgg(c.fig)
    c.ax = c.fig.add_axes([0.10, 0.10, 0.80, 0.80])
    c.res = (east - west) / (c.map_w * c.args.dpi)   # one printed pixel
    return aspect


MAX_RELIEF_CELLS = 150e6      # upper bound; see memory.relief_cell_limit()


def _draw_plain(c):
    """Flat land on a flat sea (the plain map, or when the relief fails)."""
    a, ax = c.args, c.ax
    west, east, south, north = c.extent
    ax.set_facecolor(a.sea_color)
    land = read_geoms(natural_earth("land10", a.data_dir),
                      (west - 1, south - 1, east + 1, north + 1))
    _record_ne(c, "Land outlines (plain map)", "land10")
    if len(land):
        ax.add_artist(polygon_patch(land, facecolor=a.land_color,
                                   edgecolor="none", zorder=0.5))


def draw_background(c, aspect):
    """Shaded relief, or flat land on a flat sea."""
    a, ax = c.args, c.ax
    west, east, south, north = c.extent
    if a.relief:
        # The elevation source follows the EXPORT pixel size, so preview and
        # exported file always use the same data.
        pixel_arcsec = (east - west) * 3600 / (c.map_w * (a.auto_dpi or a.dpi))
        source, dem_res = a.elevation, c.res
        # decide the source now (Auto -> Copernicus or ETOPO), so drawing, notice
        # and record all name the source actually used or attempted
        if not a.dem and source == "auto" and not a.max_quality:
            source = elevation_source(c.extent, "auto", pixel_arcsec)
        if a.max_quality:
            ss, budget = 2.0, 80e6                   # relief pixels (memory guard)
            cells = (east - west) / (c.res / ss) * (north - south) / (c.res / ss)
            if cells > budget:
                ss = max(1.0, ss * math.sqrt(budget / cells))
                print(f"Maximum quality: supersampling reduced to {ss:.2f}x "
                      f"to stay within memory")
            dem_res = c.res / ss
            if source == "auto":
                source = ("merged" if elevation_source(c.extent, "auto", pixel_arcsec)
                          == "etopo" else "copernicus")
        cells = (east - west) / dem_res * (north - south) / dem_res
        from .memory import relief_cell_limit
        limit = relief_cell_limit()           # what fits in THIS computer's memory
        if cells > limit:
            dem_res *= math.sqrt(cells / limit)
            print(f"WARNING: the relief was computed at {dem_res * 3600:.0f}″ instead "
                  f"of the export resolution, to stay within memory - use a lower "
                  f"dpi or a smaller figure for full detail")
        print(f"Extent {c.extent}; DEM grid {dem_res * 3600:.1f} arc-sec "
              f"(~{dem_res * 111:.2f} km)")
        try:
            grid = build_dem(c.extent, dem_res, a.dem, cache_dir=Path(a.cache),
                             source=source, pixel_arcsec=pixel_arcsec)
        except Exception as exc:  # noqa: BLE001 - never lose the map for the relief
            # name what actually failed: the user's own file, or a download
            if a.dem:
                names = ", ".join(Path(f).name for f in a.dem)
                dataset, advice = (f"own elevation file ({names})",
                                   "check that the file exists and opens (e.g. in "
                                   "QGIS), or use the built-in relief")
            else:
                dataset = {"copernicus": "Copernicus DEM GLO-90",
                           "etopo": "ETOPO 2022",
                           "merged": "Copernicus DEM GLO-90 + ETOPO 2022"}.get(
                    source, "Copernicus DEM GLO-90")
                advice = "check the internet connection and redraw"
            print(f"WARNING: the relief could not be obtained from {dataset} "
                  f"({str(exc).splitlines()[0] if str(exc) else type(exc).__name__}); "
                  f"the map is drawn without relief - {advice}.")
            print("Elevation source: failed")
            c.use("Relief", dataset, "not obtained", None, "", ok=False)
            c.relief_failed = True
            _draw_plain(c)
            ax.set_xlim(west, east)
            ax.set_ylim(south, north)
            ax.set_aspect(aspect)
            return
        print(f"Elevation source: {getattr(grid, 'source', '?')}")
        c.grid = grid
        _record_relief(c, getattr(grid, "source", "?"))
        c.relief_sea = sea_mask(grid, a.data_dir)     # also for basin emphasis
        if getattr(grid, "source", "") == "copernicus" and _cop_ne_coast(c):
            land = _copernicus_land(c)
            if land is not None and c._cop_outlines:
                c.relief_sea = ~land[0]
        img = shaded_relief(grid, a.preset, a.exaggeration, a.green,
                            sea=c.relief_sea)
        if getattr(grid, "fill_failed", None):
            # own relief only where the own file has data; the rest is a plain
            # map (land and sea) underneath
            _draw_plain(c)
            alpha = np.where(np.isfinite(grid.data), 255, 0).astype("uint8")
            img = np.dstack([img, alpha])
        ax.imshow(img, extent=(grid.west, grid.west + grid.ncols * grid.res,
                               grid.north - grid.nrows * grid.res, grid.north),
                  interpolation="antialiased", origin="upper", zorder=0.6
                  if getattr(grid, "fill_failed", None) else 0)
    else:
        print(f"Extent {c.extent}")
        print("Elevation source: none")
        _draw_plain(c)
    ax.set_xlim(west, east)
    ax.set_ylim(south, north)
    ax.set_aspect(aspect)


def sea_mask(grid, data_dir):
    """True where the grid is sea, from Natural Earth land outlines; None if
    the outlines are not available (then elevation decides)."""
    if getattr(grid, "source", "") not in ("etopo", "merged"):
        return None
    try:
        return ~_ne_land(grid, data_dir)
    except Exception as exc:  # noqa: BLE001 - fall back to elevation
        print(f"Coastline mask not available ({exc}); sea decided by elevation.")
        return None


def _ne_land(grid, data_dir):
    """Natural Earth land (bool) on the cells of a grid."""
    from rasterio.features import rasterize
    from rasterio.transform import from_origin
    g = read_geoms(natural_earth("land10", data_dir),
                   (grid.west - 1, grid.north - grid.nrows * grid.res - 1,
                    grid.west + grid.ncols * grid.res + 1, grid.north + 1))
    if not len(g):
        return np.zeros(grid.data.shape, bool)
    return rasterize(((geom, 1) for geom in g), out_shape=grid.data.shape,
                     transform=from_origin(grid.west, grid.north, grid.res,
                                           grid.res), fill=0, dtype="uint8").view(bool)


# How far from the Natural Earth sea the Copernicus "no value or 0 m" still
# counts as sea: covers the generalised outline lying off the real coast,
# without reaching up wide rivers at sea level (1.0.0, lower Xingu).
SEA_REACH_KM = 3.0


def _cop_ne_coast(c):
    """The map draws the Natural Earth coastline (not the one traced from the
    Copernicus relief)."""
    return not getattr(getattr(c, "args", None), "coast_from_relief", False)


def _copernicus_land(c):
    """(land mask, extent) from the Copernicus relief of this map, or None.
    Copernicus has no values over the sea (and 0 m on its surface), but also
    none, or 0 m, over wide rivers near sea level such as the lower Xingu and
    Tapajós. So no value or 0 m is sea only where Natural Earth shows sea, or
    within SEA_REACH_KM of it (1.0.0). When the map draws the Natural Earth
    coastline, all of the Natural Earth sea is sea too, as with ETOPO, so the
    sea, the coastline and the rivers agree (Amazon channel and estuary).
    Without the Natural Earth outlines the elevation alone decides, as before."""
    g = c.grid
    if g is None or getattr(g, "source", "") != "copernicus":
        return None
    if getattr(c, "_cop_land", None) is not None:
        return c._cop_land
    z = g.data
    land = np.isfinite(z) & (z > 0)
    ne = None
    if not land.all():
        data_dir = getattr(getattr(c, "args", None), "data_dir", None)
        try:
            ne = _ne_land(g, data_dir) if data_dir else None
        except Exception as exc:  # noqa: BLE001 - elevation alone decides
            print(f"Coastline mask not available ({exc}); sea decided by elevation.")
            ne = None
        if ne is not None:
            ne_sea = ~ne
            if ne_sea.any():
                land = land | ~_near_sea(ne, g, SEA_REACH_KM)
                if _cop_ne_coast(c):
                    land = land & ne
            else:
                land = np.ones_like(land)
    c._cop_land = (land, (g.west, g.west + g.ncols * g.res,
                          g.north - g.nrows * g.res, g.north))
    c._cop_outlines = ne is not None or bool(land.all())
    return c._cop_land


def _map_land(c):
    """(land mask, extent) of what this map shows as land, for cutting the
    rivers at the coast; None where nothing is cut (own elevation files, whose
    gaps have no value either)."""
    g = getattr(c, "grid", None)
    if g is not None:
        src = getattr(g, "source", "")
        if src == "copernicus":
            land = _copernicus_land(c)
            # without the outlines, missing values may be rivers: cut nothing
            if land is None or not getattr(c, "_cop_outlines", False):
                return None
            if _cop_ne_coast(c):        # the sea is the Natural Earth one
                return land
            return _without_small_sea(land[0], g), land[1]
        if src not in ("etopo", "merged"):
            return None
        sea = getattr(c, "relief_sea", None)
        land = ~sea if sea is not None else np.isfinite(g.data) & (g.data > 0)
        return land, (g.west, g.west + g.ncols * g.res,
                      g.north - g.nrows * g.res, g.north)
    # plain map (or the relief failed): the Natural Earth land it is drawn with
    from .geo import Grid
    west, east, south, north = c.extent
    res = min(c.res, (east - west) / 200, (north - south) / 200)
    pg = Grid(west, east, south, north, res)
    try:
        land = _ne_land(pg, getattr(c.args, "data_dir", None))
    except Exception:  # noqa: BLE001 - no outlines: nothing to cut against
        return None
    return land, (pg.west, pg.west + pg.ncols * pg.res,
                  pg.north - pg.nrows * pg.res, pg.north)


# With the coastline traced from the Copernicus relief, its "sea" cells cut
# the rivers when they reach the edge of the map (the open sea, however little
# of it is in the frame) or form a body of at least SMALL_SEA_KM2 inside it.
# Smaller patches inside the map are gaps of the relief within wide channels,
# which would otherwise break a river into dashes (1.0.0, Amazon channel).
SMALL_SEA_KM2 = 250.0


def _without_small_sea(land, g):
    sea = ~land
    if not sea.any():
        return land
    import scipy.ndimage as ndi
    lab = np.empty(sea.shape, np.int32)
    n = ndi.label(sea, structure=np.ones((3, 3), bool), output=lab)
    mid = math.radians(g.north - g.nrows * g.res / 2)
    cell = (g.res * 110.574) * (g.res * 111.320 * math.cos(mid))
    counts = np.zeros(n + 1, np.int64)
    for i in range(0, lab.shape[0], 256):        # in strips: no 64-bit copy
        counts += np.bincount(lab[i:i + 256].ravel(), minlength=n + 1)
    sizes = counts * cell
    keep = sizes >= SMALL_SEA_KM2
    keep[np.concatenate([lab[0], lab[-1], lab[:, 0], lab[:, -1]])] = True
    keep[0] = False
    return ~keep[lab]


def _near_sea(ne_land, g, km):
    """True within km of the Natural Earth sea. Worked out on blocks of about
    a quarter of km (so a fine grid costs little memory); the reach is
    therefore exact to within one block."""
    import scipy.ndimage as ndi
    sea = ~ne_land
    dy = g.res * 110.574
    dx = g.res * 111.320 * math.cos(math.radians(g.north - g.nrows * g.res / 2))
    f = max(1, int(km / 4 / max(dy, dx)))
    h, w = sea.shape
    H, W = -(-h // f), -(-w // f)
    if f > 1:
        pad = np.zeros((H * f, W * f), bool)
        pad[:h, :w] = sea
        coarse = pad.reshape(H, f, W, f).any(axis=(1, 3))
        del pad
    else:
        coarse = sea
    dist = ndi.distance_transform_edt(~coarse, sampling=(dy * f, dx * f))
    near = (dist <= km)
    del dist
    if f > 1:
        near = np.repeat(np.repeat(near, f, axis=0), f, axis=1)[:h, :w]
    return near | sea


def _has_sea(land):
    return not bool(land[0].all())


# The notice Copernicus asks for when its data are adapted, as a shaded relief
# is (1.0.0rc11, audit). Quoted as given, semicolon included.
COPERNICUS_CREDIT = ("produced using Copernicus WorldDEM-90 © DLR e.V. 2010-2014 and "
                     "© Airbus Defence and Space GmbH 2014-2018 provided under "
                     "COPERNICUS by the European Union and ESA; all rights reserved")


def _record_relief(c, source):
    a = c.args
    if source in ("copernicus", "merged"):
        c.use("Relief", "Copernicus DEM GLO-90", "90 m (AWS open data)", "copernicus",
              COPERNICUS_CREDIT)
    if source in ("etopo", "merged"):
        c.use("Relief" + (" (sea floor)" if source == "merged" else ""), "ETOPO 2022",
              "15 arc-second", "etopo", "NOAA National Centers for Environmental "
              "Information")
    if source == "files":
        g = c.grid
        cov = getattr(g, "coverage", 1.0) if g is not None else 1.0
        # the names and hashes the grid was read from (not the files' current
        # state), so the record always describes the relief actually drawn
        files = getattr(g, "files", None) or [(Path(f).name, file_hash(f))
                                                for f in (a.dem or [])]
        c.use("Relief", "own elevation file(s)",
              ", ".join(f"{n} (sha256 {h[:12]})" for n, h in files)
              + f"; {cov * 100:.0f}% of the map",
              None, "", files=[Path(f).name for f in (a.dem or [])])
        fill = getattr(g, "fill", None) if g is not None else None
        if fill:
            _record_relief(c, fill)
        failed = getattr(g, "fill_failed", None) if g is not None else None
        if failed:
            c.use("Relief (rest of the map)", "ETOPO 2022" if failed == "etopo"
                  else "Copernicus DEM GLO-90", "not obtained", None, "", ok=False)


def _record_ne(c, what, layer):
    from .geo import NE_LAYERS
    f = Path(c.args.data_dir).expanduser() / (Path(NE_LAYERS[layer]).name + ".version")
    v = f.read_text().strip() if f.exists() else "unknown"
    c.use(what, "Natural Earth", f"release {v}" if v != "unknown" else
          "release unknown (downloaded before Mapará recorded it)",
          "naturalearth", "Natural Earth")


def file_hash(path):
    """SHA-256 of a file (to identify an elevation file in records/projects),
    computed once per version of the file."""
    from .geo import file_sha256
    return file_sha256(path)


def draw_water(c):
    a, ax = c.args, c.ax
    if a.lakes:
        min_la = a.lake_min_area or float(f"{map_area_km2(c.extent) / 50000:.1g}")
        lakes, got = load_lakes_used(a.lakes, c.extent, min_la, a.data_dir, a.cache)
        if a.lakes == "naturalearth":
            _record_ne(c, "Large lakes", "lakes")
        else:
            # what the loader actually used for this map, not what exists
            c.use("Lakes", "HydroLAKES", "v1.0", "hydrolakes",
                  "HydroSHEDS (www.hydrosheds.org)", ok=got["loaded"],
                  files=got["files"])
        if len(lakes):
            ax.add_artist(polygon_patch(lakes, facecolor=a.lake_color,
                                       edgecolor=a.lake_color, linewidth=0.2,
                                       zorder=1.5))
    if a.rivers:
        min_a = a.river_min_area or float(f"{map_area_km2(c.extent) / 2000:.1g}")
        print(f"Rivers: showing reaches draining >= {min_a:g} km2 "
              f"(change with --river-min-area)")
        vector = str(a.output).lower().endswith((".pdf", ".svg"))
        tol = 0.0 if (a.max_quality or vector) else c.res * 0.5
        lines, area = load_rivers(a.rivers, c.extent, min_a, a.cache, tolerance=tol)
        from .water import clip_rivers_to_land
        lines, area = clip_rivers_to_land(lines, area, _map_land(c))
        if (c.grid is not None and not getattr(a, "open_water", False)
                and getattr(c.grid, "source", "") in ("copernicus", "merged")):
            from .water import FLAT_WATER_MIN_LINES, straight_lines_over_water
            if straight_lines_over_water(lines, area, c.grid) >= FLAT_WATER_MIN_LINES:
                print("WARNING: " + STRAIGHT_LINES_NOTICE)
        from .water import rivers_files
        files = [f.name for f in rivers_files(a.rivers, c.extent)]
        c.use("Rivers", "HydroRIVERS", "v1.0", "hydrosheds",
              "HydroSHEDS (www.hydrosheds.org)", ok=bool(files), files=files)
        draw_rivers(ax, lines, area, min_a, a.river_width, a.river_color,
                    a.river_alpha)
    if getattr(a, "open_water", False):
        from .openwater import draw_open_water
        from .openwater import tiles_for, reduced_path
        ok = draw_open_water(ax, c.extent, a.cache, a.water_permanence, a.river_color,
                             target_res=c.res, data_dir=a.data_dir,
                             land_grid=_copernicus_land(c))
        dates = sorted({time.strftime("%Y-%m-%d", time.localtime(
            reduced_path(a.cache, n).stat().st_mtime))
            for n, _ in tiles_for(c.extent) if reduced_path(a.cache, n).exists()})
        c.use("Open water", "JRC Global Surface Water",
              f"occurrence 1984-2021, water at least {a.water_permanence}% of the "
              f"time; blocks retrieved {', '.join(dates) or 'unknown'} from the "
              f"folder VER5-0 (dataset v1.4)", "jrc", "Source: EC JRC/Google", ok=bool(ok),
              files=[n for n, _ in tiles_for(c.extent)])


def draw_boundaries(c):
    a = c.args
    west, east, south, north = c.extent
    if a.coastline:
        land = _copernicus_land(c) if getattr(a, "coast_from_relief", False) else None
        if land is not None and _has_sea(land):
            # the coastline traced from the relief itself: line, relief and
            # open water agree exactly
            g_, extent_ = land
            c.ax.contour(g_.astype("float32"), levels=[0.5], extent=extent_,
                         origin="upper", colors=[a.coast_color],
                         linewidths=a.coast_width, zorder=2.9)
            print("Coastline traced from the Copernicus relief")
            c.use("Coastline", "Copernicus DEM GLO-90", "traced from the relief",
                  "copernicus", COPERNICUS_CREDIT)
        else:
            if getattr(a, "coast_from_relief", False):
                print("Coastline from Natural Earth (tracing it from the relief "
                      "needs Copernicus relief)")
            g = read_geoms(natural_earth("coastline", a.data_dir),
                           (west - 1, south - 1, east + 1, north + 1))
            draw_lines(c.ax, g, a.coast_color, a.coast_width, zorder=2.9)
            _record_ne(c, "Coastline", "coastline")
    if a.borders != "none":
        cw = a.country_width if a.country_width is not None else a.border_width
        sw = a.state_width if a.state_width is not None else a.border_width * 0.6
        draw_borders(c.ax, c.extent, a.borders, a.data_dir, dict(
            country_color=a.country_color, country_width=cw,
            country_style=a.country_style, state_color=a.state_color,
            state_width=sw, state_style=a.state_style),
            state_countries=getattr(a, "state_countries", None) or None)
        if a.borders in ("countries", "both"):
            _record_ne(c, "Country borders", "countries")
        if a.borders in ("states", "both"):
            _record_ne(c, "State borders", "states")


def draw_basin_emphasis(c):
    """Darken outside / outline the HydroBASINS basin(s) of the points."""
    import shapely
    a = c.args
    west, east, south, north = c.extent
    if not a.basins or not (a.inset != "none" or a.basin_shade > 0
                            or a.basin_outline):
        return
    c.basin = basins_for_points(a.basins, a.basin_level, c.pts, a.basin_ids)
    c.use("Basin emphasis", "HydroBASINS", f"v1c, level {a.basin_level}",
          "hydrosheds", "HydroSHEDS (www.hydrosheds.org)", ok=c.basin is not None)
    if c.basin is None:
        return
    if a.basin_shade > 0:
        outside = shapely.difference(
            shapely.box(west - 1, south - 1, east + 1, north + 1), c.basin)
        if not outside.is_empty:
            _darken_land(c, outside, a.basin_shade)
    if a.basin_outline:
        c.ax.add_artist(polygon_patch(c.basin, facecolor="none",
                                     edgecolor="#222222", linewidth=0.8,
                                     zorder=3.6))


def _darken_land(c, outside, alpha):
    """Darken the land outside the basins; the sea keeps its colour. The
    land is exactly the land the background shows: the relief's own land
    pixels (relief.relief_land, the rule its colours use), or the Natural
    Earth land of a plain map. The inner edges follow
    the basin outlines as vectors."""
    import shapely
    from matplotlib.colors import ListedColormap
    a, ax, g = c.args, c.ax, c.grid
    dark = "#141414"
    if g is not None and not getattr(g, "fill_failed", None):
        from .relief import relief_land
        land = relief_land(g, a.preset, c.relief_sea)
        if land.all():                      # no sea on this map
            ax.add_artist(polygon_patch(outside, facecolor=dark, alpha=alpha,
                                        edgecolor="none", zorder=3.5))
            return
        xlim, ylim, aspect = ax.get_xlim(), ax.get_ylim(), ax.get_aspect()
        im = ax.imshow(np.ma.masked_array(np.ones(land.shape, "uint8"), mask=~land),
                       cmap=ListedColormap([dark]), vmin=0, vmax=1, alpha=alpha,
                       extent=(g.west, g.west + g.ncols * g.res,
                               g.north - g.nrows * g.res, g.north),
                       origin="upper", interpolation="antialiased", zorder=3.5)
        ax.set_xlim(xlim)                   # imshow must not move the frame
        ax.set_ylim(ylim)
        ax.set_aspect(aspect)
        clip = polygon_patch(outside, facecolor="none", edgecolor="none")
        clip.set_transform(ax.transData)
        im.set_clip_path(clip)
        return
    west, east, south, north = c.extent
    try:
        land = read_geoms(natural_earth("land10", a.data_dir),
                          (west - 1, south - 1, east + 1, north + 1))
        outside = shapely.intersection(outside, shapely.union_all(land)) \
            if len(land) else outside
    except Exception as exc:  # noqa: BLE001 - without outlines: darken all
        print(f"Land outlines not available ({exc}); the sea is darkened too.")
    if not outside.is_empty:
        ax.add_artist(polygon_patch(outside, facecolor=dark, alpha=alpha,
                                    edgecolor="none", zorder=3.5))


def draw_frame(c):
    """Coordinate ticks and labels (never exactly on a corner) and grid lines."""
    a, ax = c.args, c.ax
    west, east, south, north = c.extent
    step = a.interval
    for axis, (lo, hi) in (("x", (west, east)), ("y", (south, north))):
        ticks = [t for t in np.arange(math.ceil(lo / step) * step, hi + 1e-9, step)
                 if lo + 1e-9 < t < hi - 1e-9]
        getattr(ax, f"{axis}axis").set_major_locator(FixedLocator(ticks))
        getattr(ax, f"{axis}axis").set_major_formatter(
            dms_formatter(axis, a.grid_format, (lo, hi)))
    sides = set(a.label_sides)
    ax.tick_params(direction="out", length=3, width=0.6, labelsize=a.fontsize,
                   top=True, right=True, bottom=True, left=True,
                   labeltop="top" in sides, labelbottom="bottom" in sides,
                   labelleft="left" in sides, labelright="right" in sides)
    if a.rotate_lat:
        for lab in ax.get_yticklabels(which="both"):
            lab.set_rotation(90)
            lab.set_verticalalignment("center")
    for spine in ax.spines.values():
        spine.set_linewidth(0.8)
    if a.gridlines:
        # plain lines: above relief, rivers and basin shading, below points
        style = {"solid": "-", "dashed": (0, (5, 3)), "dotted": (0, (1, 2))}
        kw = dict(color=a.grid_color, linewidth=a.grid_width, alpha=a.grid_alpha,
                  linestyle=style[a.grid_style], zorder=3.8)
        for x in np.arange(math.ceil(west / step) * step, east + 1e-9, step):
            if west < x < east:
                ax.plot([x, x], [south, north], **kw)
        for y in np.arange(math.ceil(south / step) * step, north + 1e-9, step):
            if south < y < north:
                ax.plot([west, east], [y, y], **kw)


# the edge of every symbol (points, stars, legend): black draws the shape on
# light relief, where a white edge vanished (1.0.0rc7)
EDGE, EDGE_WIDTH = "black", 0.7


def group_size(c, i):
    sizes = list(c.args.sizes or [])
    return float(sizes[i]) if i < len(sizes) else c.args.point_size


def draw_points(c):
    """One colour and symbol per group; type localities as stars. Also builds
    the legend entries."""
    a = c.args
    inside = set(map(id, c.inside))
    outside = [q for q in c.pts if id(q) not in inside]
    if outside:
        print(f"WARNING: {len(outside)} point(s) fall outside the map extent, e.g. "
              f"lon {outside[0][0]}, lat {outside[0][1]}")
    colors = (a.colors or []) + DEFAULT_COLORS
    markers = (a.markers or []) + DEFAULT_MARKERS
    for i, g in enumerate(c.groups):
        col, mk = colors[i % len(colors)], markers[i % len(markers)]
        ms = group_size(c, i)
        sub = [q for q in c.pts if q[4] == g]
        other = [q for q in sub if not q[3]]
        types = [q for q in sub if q[3]]
        over = getattr(a, "points_over_stars", False)
        gid = "points-" + re.sub(r"[^A-Za-z0-9]+", "-", str(
            a._display.get(g, g))).strip("-")
        if other:     # above the stars when asked (a thinner rim), so both show
            c.ax.plot([q[0] for q in other], [q[1] for q in other], ls="none",
                      marker=mk, ms=ms, mfc=col, mec=EDGE,
                      mew=0.5 if over else EDGE_WIDTH, zorder=6 if over else 4,
                      gid=gid)
        if types:
            c.ax.plot([q[0] for q in types], [q[1] for q in types], ls="none",
                      marker="*", ms=ms * a.star_scale, mfc=col, mec=EDGE,
                      mew=EDGE_WIDTH, zorder=5, gid=gid.replace("points-", "stars-", 1))
            if over:      # the star's outline stays on top: never covered
                c.ax.plot([q[0] for q in types], [q[1] for q in types], ls="none",
                          marker="*", ms=ms * a.star_scale, mfc="none",
                          mec=EDGE, mew=EDGE_WIDTH, zorder=6.5,
                          gid=gid.replace("points-", "star-outlines-", 1))
        c.handles.append(Line2D([], [], ls="none", marker=mk, ms=ms, mfc=col,
                                mec=EDGE, mew=EDGE_WIDTH,
                                label=taxon_label(a._display.get(g, g),
                                                  a.legend_italic)))
    if a.legend_sections and len(a.legend_sections) == len(c.handles):
        # a heading (e.g. the genus) before each new section
        with_heads, last = [], None
        for h, sec in zip(c.handles, a.legend_sections):
            if sec and sec != last:
                with_heads.append(Line2D([], [], ls="none", marker=None,
                                         label=taxon_label(sec, a.legend_italic)))
            with_heads.append(h)
            last = sec
        c.handles = with_heads
    # the star's legend entry whenever a star is drawn; with one taxon (legend
    # shown with Legend > always) it takes that taxon's colour
    if any(q[3] for q in c.inside):
        c.handles.append(Line2D([], [], ls="none", marker="*",
                                ms=a.point_size * a.star_scale,
                                mfc=colors[0] if len(c.groups) == 1 else "#555555",
                                mec=EDGE, mew=EDGE_WIDTH, label=a.type_label))


def draw_point_names(c):
    import matplotlib.patheffects as pe
    a = c.args
    if a.point_names == "none":
        return
    shown = [q for q in c.inside if q[2] and (a.point_names == "all" or q[3])]
    size_of = {g: group_size(c, i) for i, g in enumerate(c.groups)}
    halo = [pe.withStroke(linewidth=2.2, foreground="white")]
    place_names(c.fig, c.ax, shown, c.inside, size_of, a, halo)


def draw_corner_elements(c):
    """Inset, legend and scale bar / north arrow, each in its own corner."""
    a = c.args
    pad_y = 0.015 * c.map_w / c.map_h
    requests = []
    if a.inset != "none":
        region = getattr(a, "inset_region", None)
        if region:                    # the interface's Region menu
            name, a.inset_extent = locator_area(c.extent, region)
            print(f"Locator map: {name}" + (" (auto)" if region == "auto" else ""))
        iw, ie, is_, in_ = a.inset_extent
        ih = (a.inset_size * c.map_w * (in_ - is_) / (ie - iw)
              / math.cos(math.radians((is_ + in_) / 2)))
        requests.append(("inset", a.inset, a.inset_size, ih / c.map_h))
    show_legend = a.legend != "none" and (len(c.groups) > 1 or a.legend != "auto")
    if show_legend and c.handles:
        longest = max(len(re.sub(r"\$\\mathit\{|\}\$", "", h.get_label()))
                      for h in c.handles)
        if a.legend_title:
            longest = max(longest, len(a.legend_title))
        rows = len(c.handles) + (1 if a.legend_title else 0)
        lw = (longest * 0.55 * a.legend_fontsize + 40) / 72
        lh = (rows * 1.7 * a.legend_fontsize + 14) / 72
        where = "auto" if a.legend in ("auto", "always") else a.legend
        requests.append(("legend", where, lw / c.map_w, lh / c.map_h))
    if a.scalebar or a.north_arrow:
        fw, fh = furniture_size(a, c.map_w, c.extent)
        requests.append(("scale bar", a.furniture, fw / c.map_w, fh / c.map_h))
    placed = allocate_corners(requests, c.extent, c.pts, pad_y)
    c.boxes = {k: v[1] for k, v in placed.items()}
    if "inset" in placed:
        _record_ne(c, "Locator map", "land50")
        draw_inset(c.ax, placed["inset"][1], c.extent, tuple(a.inset_extent),
                   a.data_dir, c.basin, a.basin_color,
                   box_color=getattr(a, "inset_box_color", "#b3262d"))
    if "legend" in placed:
        leg = c.ax.legend(handles=c.handles,
                          loc=placed["legend"][0].replace("-", " "),
                          fontsize=a.legend_fontsize, title=a.legend_title or None,
                          title_fontproperties={"size": a.legend_fontsize,
                                                "weight": "bold"},
                          frameon=True, framealpha=0.85, edgecolor="none",
                          borderaxespad=0.6, handletextpad=0.4)
        leg.set_zorder(11)
    if "scale bar" in placed:
        draw_furniture(c.ax, placed["scale bar"][1], c.extent, a, c.map_w, c.map_h)


def draw_river_names(c):
    """Names of the chosen rivers, following their course."""
    a = c.args
    labels = getattr(a, "river_labels", None)
    if not labels:
        return
    from .rivernames import draw_river_labels, label_text, rivers_in
    rivers = rivers_in(c.extent, a.data_dir, a.cache,
                       use_osm=getattr(a, "osm_names", False))
    # labels given as plain names (command line) become full records
    recs = []
    by_key = {r["key"]: r for r in rivers}
    from .rivernames import key_of
    for lab in labels:
        if isinstance(lab, str):
            name, _, rest = lab.partition("@")
            pos, _, side = rest.partition(":")
            r = by_key.get(key_of(name))
            recs.append({"key": key_of(name),
                         "text": label_text(r["name"] if r else name,
                                            a.river_label_prefix),
                         "pos": float(pos) if pos else None,
                         "side": -1 if side == "below" else 1})
        else:
            recs.append(lab)
    c.fig.canvas.draw()                # final positions of everything
    avoid = []
    ms = a.point_size * c.fig.dpi / 72
    for q in c.inside:
        x, y = c.ax.transData.transform((q[0], q[1]))
        avoid.append((x, y, ms))
    for box in c.boxes.values():
        x0, y0, w, h = box
        (X0, Y0), (X1, Y1) = c.ax.transAxes.transform([(x0, y0), (x0 + w, y0 + h)])
        avoid.append(((X0 + X1) / 2, (Y0 + Y1) / 2, math.hypot(X1 - X0, Y1 - Y0) / 2))
    placed = draw_river_labels(c.ax, c.extent, rivers, recs,
                               {"size": a.river_label_size,
                                "color": a.river_label_color,
                                "italic": a.river_label_italic, "halo": 2.2,
                                "spacing": getattr(a, "river_label_spacing", 0.0),
                                "word_spacing": getattr(a, "river_label_word_spacing",
                                                        0.0)},
                               avoid) or []
    srcs = {s for _, s in placed}
    if "Natural Earth" in srcs:
        _record_ne(c, "River names", "rivers")
    if "OpenStreetMap" in srcs:
        c.use("River names", "OpenStreetMap", "names fetched for this area", "osm",
              "© OpenStreetMap contributors")


def fit_final_width(c):
    """Make the FINAL figure (map + coordinate labels) exactly the chosen
    width: labels keep their size in points, so the map itself is scaled."""
    fig, ax = c.fig, c.ax
    target = c.args.width_cm / 2.54
    # a few passes: after the map is scaled the labels around it can change a
    # little (other fonts, e.g. on a Mac), so the width is measured again
    for _ in range(4):
        renderer = fig.canvas.get_renderer()
        tight_w = fig.get_tightbbox(renderer).width + 2 * 0.05     # inches
        ax_w = ax.get_window_extent(renderer).width / fig.dpi
        if ax_w <= 0 or abs(tight_w - target) / target <= 0.001:
            break
        factor = (target - (tight_w - ax_w)) / ax_w
        if factor <= 0.2:
            break
        fw, fh = fig.get_size_inches()
        fig.set_size_inches(fw * factor, fh * factor)


def final_box(c, pad=0.05):
    """The part of the figure saved: everything drawn plus a small margin,
    exactly the chosen width. A box worked out by the saving itself
    ("tight") is measured with the text of the export resolution, which other
    fonts (e.g. on a Mac) make slightly wider or narrower than the layout, so
    a 8 cm figure came out as 7.9 or 8.05 cm. The margin (0.05 in) absorbs
    those small differences of the text.
    When what is drawn does not fit in the chosen width (a legend or labels
    wider than the map can be), nothing is ever cut: the figure is saved as
    wide as it needs and a notice says so."""
    from matplotlib.transforms import Bbox
    tb = c.fig.get_tightbbox(c.fig.canvas.get_renderer())        # inches
    target = c.args.width_cm / 2.54
    need = tb.width + 2 * pad
    if need > target * 1.002:
        print(f"WARNING: The figure does not fit in {c.args.width_cm:g} cm: the "
              f"legend or the coordinate labels are wider than the map. It was "
              f"saved {need * 2.54:.1f} cm wide so that nothing is cut. To keep "
              f"{c.args.width_cm:g} cm, shorten the legend text, use smaller "
              f"text sizes or choose a wider figure.")
        target = need
    # raster images are cut at whole pixels: + half a pixel makes the width
    # round to the nearest pixel instead of losing one (not for PDF and SVG)
    raster = str(c.args.output).lower().endswith((".png", ".tif", ".tiff"))
    width = target + (0.5 / c.args.dpi if raster else 0.0)
    x0 = tb.x0 - pad + (need - width) / 2
    return Bbox.from_bounds(x0, tb.y0 - pad, width, tb.height + 2 * pad)


def saved_size(c, box):
    """The size of the file actually written (for the figure record): the
    width chosen, the width and height saved and, for PNG and TIFF, the
    pixels, read back from the file itself."""
    out = {"chosen_cm": float(c.args.width_cm), "dpi": int(c.args.dpi),
           "width_cm": box.width * 2.54, "height_cm": box.height * 2.54,
           "enlarged": box.width * 2.54 > c.args.width_cm * 1.002, "px": None}
    if str(c.args.output).lower().endswith((".png", ".tif", ".tiff")):
        try:
            from PIL import Image
            limit, Image.MAX_IMAGE_PIXELS = Image.MAX_IMAGE_PIXELS, None
            try:                     # only the header is read, any size is fine
                with Image.open(c.args.output) as im:
                    w, h = im.size
            finally:
                Image.MAX_IMAGE_PIXELS = limit
            out.update(px=(w, h), width_cm=w / c.args.dpi * 2.54,
                       height_cm=h / c.args.dpi * 2.54)
        except Exception:  # noqa: BLE001 - the box size is kept
            pass
    return out


def draw_signature(c):
    """Mapará's graphic signature (described in the manual): a short diagonal
    stroke leaving the lower-right corner of the frame. Coordinate ticks are
    always perpendicular to the frame, so it can never be read as one."""
    bb = c.ax.get_window_extent(c.fig.canvas.get_renderer())
    d = 1.1 * c.fig.dpi / 25.4 / math.sqrt(2)          # 1.1 mm long
    c.ax.plot([1, 1 + d / bb.width], [0, -d / bb.height], transform=c.ax.transAxes,
              color="black", lw=0.8, clip_on=False, solid_capstyle="butt",
              zorder=20)


def citation_metadata(output):
    """The citation, written inside the file in each format's own way."""
    out = str(output).lower()
    soft = f"{APP_NAME} {VERSION}"
    if out.endswith(".png"):
        return {"metadata": {"Software": soft, "Description": CITATION_EN}}
    if out.endswith(".pdf"):
        return {"metadata": {"Creator": soft, "Subject": CITATION_EN}}
    if out.endswith(".svg"):
        return {"metadata": {"Creator": soft, "Description": CITATION_EN}}
    if out.endswith((".tif", ".tiff")):          # TIFF text tags are plain ASCII
        def ascii_(s):
            return unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()
        return {"pil_kwargs": {"tiffinfo": {305: ascii_(soft), 270: ascii_(CITATION_EN)}}}
    return {}


_PIL_LIMIT = threading.Lock()


def save_figure(fig, output, dpi, box):
    """Write the figure with the citation inside. PNG and TIFF are written in
    RGB, with no transparency channel: the figure has no transparent part,
    and some journal submission systems handle that channel badly
    (1.0.0rc11). PDF and SVG are written by matplotlib as before.

    rc12, from the rc11 review: the image Mapara has just drawn is opened by
    Pillow with its size limit raised only to that image's own size and only
    for that moment (a 17 cm figure at 2400 dpi is above Pillow's default
    limit). The limit is never switched off. The image is converted once,
    without the extra full-size copies of rc11 (measured, see memory.RGB_PIXEL)."""
    meta = citation_metadata(output)
    out = str(output).lower()
    if not out.endswith((".png", ".tif", ".tiff")):
        fig.savefig(output, dpi=dpi, bbox_inches=box, **meta)
        return
    import io
    from PIL import Image, PngImagePlugin
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=dpi, bbox_inches=box)
    with buf.getbuffer() as view:                 # PNG header: width, height
        head = bytes(view[16:24])
    pixels = int.from_bytes(head[:4], "big") * int.from_bytes(head[4:], "big")
    buf.seek(0)
    with _PIL_LIMIT:
        old = Image.MAX_IMAGE_PIXELS
        if old is not None:
            Image.MAX_IMAGE_PIXELS = max(old, pixels)
        try:
            im = Image.open(buf)
            im.load()
        finally:
            Image.MAX_IMAGE_PIXELS = old
    del buf
    if im.mode == "RGBA" and im.getextrema()[3][0] < 255:   # never expected
        white = Image.new("RGBA", im.size, (255, 255, 255, 255))
        im = Image.alpha_composite(white, im)
    rgb = im.convert("RGB")
    del im
    if out.endswith(".png"):
        info = PngImagePlugin.PngInfo()
        for k, v in meta["metadata"].items():
            info.add_itxt(k, v)
        rgb.save(output, format="PNG", dpi=(dpi, dpi), pnginfo=info)
    else:                                         # TIFF: lossless, much smaller
        rgb.save(output, format="TIFF", dpi=(dpi, dpi), compression="tiff_lzw",
                 tiffinfo=meta["pil_kwargs"]["tiffinfo"])


HIDDEN_POINTS_NOTICE = (
    "**Points possibly hidden under other symbols.** At this map scale, some points "
    "may be covered by another symbol and be hard to see. {lines}{advice} No point "
    "is moved.")
HIDDEN_STAR_ADVICE = (" To see both, tick *Draw points over the stars* in "
                      "1 · Points → Type locality (star).")
STAR_CORE = 0.4        # a star covers what lies within 40 % of its outer radius


def hidden_points(c):
    """Points of a taxon that another symbol covers at the figure's final
    size: {taxon: {"star": n, "<other taxon>": n}}. Only counts, nothing is
    moved. Order of drawing: other points by taxon (a later taxon on top),
    then the stars above everything, unless points are drawn over stars."""
    a = c.args
    order = {g: i for i, g in enumerate(c.groups)}
    pts = [q for q in c.inside if q[4] in order]
    if len(pts) < 2:
        return {}
    over = getattr(a, "points_over_stars", False)
    stars = not over and any(q[3] for q in pts)
    if not stars and len({q[4] for q in pts if not q[3]}) < 2:
        return {}                     # one taxon and no star: nothing can hide
    xy = c.ax.transData.transform([(q[0], q[1]) for q in pts]) * 72.0 / c.fig.dpi
    size = {g: group_size(c, i) for i, g in enumerate(c.groups)}
    return _hidden(pts, xy, order, size, a.star_scale, over)


def _hidden(pts, xy, order, size, star_scale, over):
    """The counting behind hidden_points. A point can only be covered by a
    star (unless points are drawn over stars) or by a point of a taxon drawn
    later, so each taxon is checked only against those. Records at the same
    position with the same taxon give the same answer, so each position is
    checked once and counted for all its records (no record is merged or
    moved). Among several symbols covering a point the first in the file
    order is named, as before."""
    from scipy.spatial import cKDTree
    reach = max(max(size.values()) / 2,
                STAR_CORE * max(size.values()) * star_scale / 2)
    # possible covering symbols, one per position, taxon and kind (the first
    # in file order, which is the one named when it covers)
    first = {}
    for j, q in enumerate(pts):
        first.setdefault((float(xy[j][0]), float(xy[j][1]), q[4], bool(q[3])), j)
    cover = sorted(first.values())
    # the records to check: not stars, one per position and taxon
    groups = {}
    for i, p in enumerate(pts):
        if not p[3]:
            groups.setdefault((float(xy[i][0]), float(xy[i][1]), p[4]), []).append(i)
    out = {}
    by_taxon = {}
    for (x, y, t), members in groups.items():
        by_taxon.setdefault(t, []).append(((x, y), len(members)))
    for t, spots in by_taxon.items():
        cand = [j for j in cover if (pts[j][3] and not over) or
                (not pts[j][3] and order[pts[j][4]] > order[t])]
        if not cand:
            continue
        tree = cKDTree(xy[cand])
        rp = size[t] / 2
        where = np.array([s for s, _ in spots])
        for (spot, n), near in zip(spots, tree.query_ball_point(where, reach)):
            for k in sorted(near):
                j = cand[k]
                q = pts[j]
                d = float(np.hypot(spot[0] - xy[j][0], spot[1] - xy[j][1]))
                if q[3]:                                # a star
                    hit = d <= STAR_CORE * size[q[4]] * star_scale / 2
                    key = "star"
                else:
                    rq = size[q[4]] / 2
                    hit = rq >= 0.8 * rp and d <= rq - 0.5 * rp
                    key = q[4]
                if hit:
                    out.setdefault(t, {}).setdefault(key, 0)
                    out[t][key] += n
                    break                               # count each point once
    return out


def report_hidden_points(c):
    hid = hidden_points(c)
    if not hid:
        return
    disp = getattr(c.args, "_display", {}) or {}
    lines, star = [], False
    for g in c.groups:
        parts = []
        for key, n in hid.get(g, {}).items():
            what = f"{n} localit{'y' if n == 1 else 'ies'}" if not parts else str(n)
            if key == "star":
                star = True
                parts.append(f"{what} under a type-locality star")
            else:
                parts.append(f"{what} under a symbol of {disp.get(key, key)}")
        if parts:
            line = f"{disp.get(g, g)}: " + ", ".join(parts)
            lines.append(line if line.endswith(".") else line + ".")
    print("WARNING: " + HIDDEN_POINTS_NOTICE.format(
        lines=" ".join(lines), advice=HIDDEN_STAR_ADVICE if star else ""))


# ------------------------------------------------------------------ main
_DRAWING = threading.Lock()
_LAST_PRUNE = 0.0


def render(args):
    """Draw one map. Maps are drawn one after the other (fonts and a few
    matplotlib settings are shared by the whole program).
    The drawing works on its own copy of the options (it scales sizes for
    narrow figures and fills in automatic values), so the options passed in
    are never changed and can be drawn again with the same result."""
    import copy
    args = copy.copy(args)
    with _DRAWING:
        started = time.time() - 1
        info = _render(args)
    # keep the relief cache under its limit, never removing this map's tiles
    global _LAST_PRUNE
    try:
        from .storage import RELIEF_CACHE_LIMIT, prune_relief_cache
        # checking the cache means looking at every tile: at most every 5 min
        if time.time() - _LAST_PRUNE < 300:
            return info
        _LAST_PRUNE = time.time()
        freed = prune_relief_cache(args.cache, RELIEF_CACHE_LIMIT, keep_after=started)
        if freed:
            print(f"Relief cache: {freed / 1e6:.0f} MB of tiles unused for the "
                  f"longest time removed (limit 1 GB)")
    except Exception as exc:  # noqa: BLE001 - tidying never stops a map
        from .diagnostic import note
        note("cache_not_tidied", exc)
    return info


def _layer_artists(c):
    out = list(c.fig.get_children())
    for ax in c.fig.axes:
        out += ax.get_children()
    return out


def _named(c, name, fn, *args):
    """Run one drawing step and name what it added, so each part of the map
    is a named group in an SVG (rivers, legend...). Names change nothing in
    the drawing. Artists that a step named itself (points of each taxon) keep
    their names."""
    from matplotlib.axes import Axes
    from matplotlib.legend import Legend
    before = {id(a) for a in _layer_artists(c)}
    result = fn(*args)
    new = [a for a in _layer_artists(c) if id(a) not in before and not a.get_gid()]
    named = {}
    for a in new:
        n = ("legend" if isinstance(a, Legend) else
             "locator-map" if isinstance(a, Axes) else name)
        if name == "corner-elements" and n == name:
            n = "scale-bar-and-north-arrow"
        named[n] = named.get(n, 0) + 1
        a.set_gid(n if named[n] == 1 else f"{n}-{named[n]}")
    return result


def _render(args):
    scale_elements(args)
    set_fonts(args)
    pts, groups = load_points(args)
    c = MapContext(args=args, pts=pts, groups=groups)
    choose_extent(c)
    aspect = make_figure(c)
    _named(c, "relief-or-land", draw_background, c, aspect)
    _named(c, "rivers-and-lakes", draw_water, c)
    _named(c, "coast-and-borders", draw_boundaries, c)
    _named(c, "basin-emphasis", draw_basin_emphasis, c)
    _named(c, "grid-lines", draw_frame, c)
    draw_points(c)                     # names its own groups, one per taxon
    _named(c, "point-names", draw_point_names, c)
    _named(c, "corner-elements", draw_corner_elements, c)
    fit_final_width(c)
    report_hidden_points(c)            # at the final size, as printed
    _named(c, "river-names", draw_river_names, c)   # letters in points: final size
    draw_signature(c)
    box = final_box(c)
    save_figure(c.fig, args.output, args.dpi, box)
    print(f"Saved {args.output}")
    return {"extent": tuple(c.extent), "inside": len(c.inside),
            "outside": len(c.pts) - len(c.inside), "used": c.used,
            "relief_failed": c.relief_failed, "figure": saved_size(c, box)}
