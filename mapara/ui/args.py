"""Turning the interface settings into engine options, and running the
engine with its messages captured for the Details box."""
import contextlib
import io
import traceback
from pathlib import Path
from types import SimpleNamespace

import streamlit as st

from mapara import engine as rm

from .config import APP_DIR, DEFAULTS, MARKERS
from .data import genus_colour, look, tl_marker

def build_args(model, points, order, output, dpi, max_quality=False):
    """The engine options for the current settings. `points` and `order` come
    from data.points_for_map: the points are handed over directly."""
    s = st.session_state
    a = SimpleNamespace(**DEFAULTS)
    folder = Path(s.data_folder).expanduser()
    a.points, a.points_order = points, list(order)
    a.kml = a.csv = None
    order = list(order)
    two = s.group_mode == "species" and s.get("two_level")
    a.labels = [(s.get(f"label::{t}") or "").strip() or t for t in order] or None
    if two:
        a.colors = [genus_colour(model.sp_meta.get(t, ("", ""))[0], model)
                    for t in order] or None
        a.markers = [MARKERS[tl_marker(t, model)] for t in order] or None
    else:
        a.colors = [look(t, model)[0] for t in order] or None
        a.markers = [MARKERS[look(t, model)[1]] for t in order] or None
    a.sizes = [look(t, model)[2] for t in order] or None
    a.legend_sections = None
    fmt = s.get("legend_fmt", "full")
    gens = [model.sp_meta.get(t, ("", ""))[0] for t in order]
    sec_title = ""
    if s.group_mode == "species" and fmt == "sections" and order:
        if len(set(gens)) > 1:
            a.legend_sections = gens
        elif gens and gens[0]:
            sec_title = rm.taxon_label(gens[0], s.legend_italic)
    n_present = len(order)
    pos = s.get("legend_pos") or "auto"
    if s.legend == "none" or (s.legend == "auto" and n_present <= 1):
        a.legend = "none"
    else:
        a.legend = pos if pos != "auto" else "always"
    a.legend_italic = s.legend_italic
    a.extent = None if s.auto_extent else [s.ext_w, s.ext_e, s.ext_s, s.ext_n]
    a.margin = s.margin
    from .own_relief import check, wanted
    usable, _ = check(wanted())
    a.dem = usable or None
    a.elevation = s.elevation
    a.preset, a.green, a.exaggeration = s.preset, s.green, s.exaggeration
    a.relief, a.land_color, a.sea_color = s.relief, s.land_color, s.sea_color
    from .project import dem_problem
    if a.relief and dem_problem():
        # an opened project needs its own elevation file, not found here: never
        # substitute another relief silently - draw without relief until the
        # file is located or the built-in relief is chosen
        a.relief = False
    a.open_water = s.water_mode == "openwater"
    a.water_permanence = int(s.water_permanence)
    a.north_style = s.north_style
    a.river_label_spacing = float(s.get("rl_spacing", 0.0))
    a.river_label_word_spacing = float(s.get("rl_word_spacing", 0.0))
    a.coast_from_relief = s.get("coast_source") == "relief"
    # greyscale maps (grey point palette): the locator box is grey too
    a.inset_box_color = "#404040" if s.get("point_palette") == "grey" else "#b3262d"
    a.state_countries = list(s.get("state_countries") or []) or None
    a.river_labels = [{"key": k, "text": (s.get(f"rl_text::{k}") or "").strip(),
                       "pos": None if s.get(f"rl_pos::{k}", "auto") == "auto"
                       else s[f"rl_pos::{k}"] / 100,
                       "side": -1 if s.get(f"rl_side::{k}") == "below" else 1}
                      for k in s.get("rl_rivers", [])] or None
    a.river_label_prefix = s.rl_prefix
    a.river_label_size, a.river_label_color = float(s.rl_size), s.rl_color
    a.river_label_italic = s.rl_italic
    a.osm_names = True
    a.star_scale = float(s.star_scale)
    a.rivers = str(folder) if s.show_rivers else None
    a.river_min_area = None if s.river_min_area == "auto" else float(s.river_min_area)
    a.river_width = (s.river_w_min, s.river_w_max)
    a.river_color, a.river_alpha = s.river_color, s.river_alpha
    # one water setting: large lakes, detailed lakes or open water (which
    # already contains the lakes, so no lakes layer is drawn under it)
    a.lakes = {"naturalearth": "naturalearth",
               "hydrolakes": str(folder)}.get(s.water_mode)
    a.lake_min_area = None if s.lake_min_area == "auto" else float(s.lake_min_area)
    a.lake_color = s.lake_color
    a.borders = s.borders
    a.country_color, a.country_width, a.country_style = (
        s.country_color, s.country_width, s.country_style)
    a.state_color, a.state_width, a.state_style = (
        s.state_color, s.state_width, s.state_style)
    a.legend_title = s.legend_title.strip() or sec_title
    a.type_label = s.type_label.strip() or "Type locality"
    a.coastline, a.coast_color, a.coast_width = (s.coastline, s.coast_color,
                                                 s.coast_width)
    a.inset = (s.get("inset_pos") or "auto") if s.show_inset else "none"
    a.inset_size = s.inset_size
    a.inset_region = s.get("inset_region") or "auto"
    a.points_over_stars = bool(s.get("points_over_stars"))
    use_basins = (s.show_basin and s.show_inset) or s.basin_shade > 0 \
        or s.basin_outline
    a.basins = str(folder) if use_basins else None
    a.basin_level, a.basin_color = int(s.basin_level), s.basin_color
    a.basin_shade, a.basin_outline = s.basin_shade, s.basin_outline
    a.spread_names = s.spread_names
    a.scalebar, a.north_arrow = s.scalebar, s.north_arrow
    a.furniture = s.get("furniture") or "auto"
    a.interval = "auto" if s.interval == "auto" else float(s.interval)
    a.grid_format = s.grid_format
    a.label_sides = [x for x in ("top", "bottom", "left", "right")
                     if s.get(f"side_{x}", True)] or ["bottom"]
    a.rotate_lat, a.gridlines = s.rotate_lat, s.gridlines
    a.grid_color, a.grid_width = s.grid_color, s.grid_width
    a.grid_alpha, a.grid_style = s.grid_alpha, s.grid_style
    a.font, a.fontsize = s.font, s.fontsize
    a.point_size = max(a.sizes) if a.sizes else 7.0
    a.legend_fontsize, a.scalebar_fontsize = s.legend_fontsize, s.scalebar_fontsize
    a.name_fontsize, a.point_names = s.name_fontsize, s.point_names
    a.width_cm = s.width_cm
    a.cache = str(APP_DIR / ".relief_cache")
    a.data_dir = str(APP_DIR / "natural_earth")
    a.dpi, a.output = dpi, str(output)
    # the relief source is chosen from the export settings, for preview too
    a.auto_dpi = int(st.session_state.get("export_dpi", 600))
    a.max_quality = max_quality
    return a


def run(args):
    """Render; return (ok, log text). What the drawing actually used is kept
    in st.session_state['last_render'] (for the figure record)."""
    buf = io.StringIO()
    ok = True
    with contextlib.redirect_stdout(buf):
        try:
            st.session_state["last_render"] = rm.render(args)
        except SystemExit as exc:
            ok = False
            print(f"\nSTOPPED: {exc}")
            # the Diagnostic keeps only the kind of stop and where (never the
            # message, which can name files or places)
            from mapara.diagnostic import error_summary
            st.session_state["last_error"] = error_summary(exc).replace(
                "SystemExit", "stopped", 1)
        except Exception as exc:  # noqa: BLE001
            ok = False
            print("\nERROR:\n" + traceback.format_exc())
            # the Diagnostic keeps only the type of the error and the places
            # in Mapará's code (never the message): see mapara/diagnostic.py
            from mapara.diagnostic import error_summary
            st.session_state["last_error"] = error_summary(exc)
    return ok, buf.getvalue()
