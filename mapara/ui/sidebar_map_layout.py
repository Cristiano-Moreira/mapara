"""The 2 · Map and 3 · Layout tabs of the sidebar."""
from pathlib import Path

import streamlit as st

from mapara import engine as rm
from mapara.layout import LOCATOR_REGIONS

from .config import (APP_DIR, BASIN_LEVELS, INTERVALS, LAKE_STEPS, RIVER_STEPS)
from .data import freeze_extent
from .downloads import _extent, hydro_panel, missing_here, open_water_panel, space_panel
from .own_relief import available as own_available, check as own_check
from .own_relief import use_builtin as own_use_builtin, wanted as own_wanted
from .project import dem_problem
from .state import keep_valid
from .river_names import river_names_section
from .texts import T
from .widgets import corner_picker, cpick, line_row, on


@st.cache_data(show_spinner=False)
def _state_countries(ext):
    return rm.countries_with_states(ext, str(APP_DIR / "natural_earth"))


def map_tab(model):
    """Area, relief, water, river names, boundaries and basin emphasis."""
    s = st.session_state
    def deg(v, pos, neg):
        return f"{abs(v):g}°{pos if v > 0 else neg if v < 0 else ''}"
    area_lbl = T["area_auto"] if s.auto_extent else (
        f"{deg(s.ext_w, 'E', 'W')} to {deg(s.ext_e, 'E', 'W')}, "
        f"{deg(s.ext_s, 'N', 'S')} to {deg(s.ext_n, 'N', 'S')}")
    with st.expander(f"{T['area']} · {area_lbl}", key="exp_area", expanded=True):
        st.checkbox(T["auto_frame"], key="auto_extent", on_change=freeze_extent,
                    help=T["auto_frame_help"])
        if s.auto_extent:
            st.slider(T["margin"], 0.0, 5.0, key="margin", step=0.25)
        else:
            c1, c2 = st.columns(2)
            c1.number_input(T["w_deg"], key="ext_w", step=0.5, format="%.2f")
            c2.number_input(T["e_deg"], key="ext_e", step=0.5, format="%.2f")
            c1.number_input(T["s_deg"], key="ext_s", step=0.5, format="%.2f")
            c2.number_input(T["n_deg"], key="ext_n", step=0.5, format="%.2f")
            st.caption(T["neg_note"])

    usable, problems = own_check(own_wanted())
    if not s.relief:
        relief_lbl = "off"
    elif usable:
        relief_lbl = T["own_title"].format(names=", ".join(Path(f).name for f in usable))
    else:
        relief_lbl = T["preset_names"].get(s.preset, s.preset)
    with st.expander(f"{T['relief']} · {relief_lbl}", key="exp_relief"):
        missing_dem = dem_problem()
        if missing_dem:
            st.warning(T["proj_incomplete"].format(name=missing_dem))
            model.notices.append(T["proj_incomplete"].format(name=missing_dem))
        # own files: always visible (also with Advanced off), with a way back
        for name, why, refused in problems:
            msg = T["own_problem" if refused else "own_caution"].format(name=name, why=why)
            st.warning(msg)
            model.notices.append(msg)
        if missing_dem or problems:
            st.button(T["proj_use_builtin"], on_click=own_use_builtin,
                      width="stretch", key="own_builtin")
        elif usable and s.relief:
            st.caption(T["own_active"].format(names=", ".join(Path(f).name
                                                             for f in usable)))
        st.checkbox(T["relief_show"], key="relief", help=T["relief_show_help"])
        if s.relief:
            st.selectbox(T["palette"], list(rm.PRESETS), key="preset",
                         format_func=lambda k: T["preset_names"].get(k, k))
            st.slider(T["green"], 0.4, 2.0, key="green", step=0.1,
                      help=T["green_help"])
            if s.advanced:
                st.slider(T["shading"], 0.5, 6.0, key="exaggeration", step=0.25)
                st.selectbox(T["elev"], ["auto", "copernicus", "etopo"],
                             key="elevation", format_func=T["elev_opts"].get,
                             help=T["elev_help"])
                files = own_available()
                keep_valid("dem_pick", files)
                st.multiselect(T["own_pick"], files, key="dem_pick",
                               placeholder=T["own_pick_none"] if files else
                               T["own_pick_empty"], help=T["own_pick_help"])
                st.text_input(T["dem_file"], key="dem_file", help=T["dem_help"])
            else:
                st.caption(T["advanced_hidden"])
        else:
            c1, c2, c3 = st.columns([1.2, 1.2, 5.2], vertical_alignment="bottom")
            cpick(c1, T["land"], "land_color")
            cpick(c2, T["sea"], "sea_color")

    water_lbl = T["water_state"][s.water_mode]
    with st.expander(f"{T['water']} · rivers {on(s.show_rivers)} · {water_lbl}",
                     key="exp_water"):
        st.checkbox(T["rivers"], key="show_rivers")
        if s.show_rivers and missing_here("rivers", T["hs_rivers"]):
            model.notices.append(T["no_rivers_data"])
        if s.show_rivers:
            st.select_slider(T["river_detail"], RIVER_STEPS, key="river_min_area",
                             format_func=lambda v: "auto" if v == "auto"
                             else f"≥ {v:,} km²", help=T["river_detail_help"])
            c1, c2 = st.columns([2, 5.6], vertical_alignment="bottom")
            cpick(c1, T["colour"], "river_color")
            if s.advanced:
                c2.slider(T["opacity"], 0.1, 1.0, key="river_alpha", step=0.05)
            c1, c2 = st.columns(2)
            c1.slider(T["thinnest"], 0.05, 1.5, key="river_w_min", step=0.05)
            c2.slider(T["thickest"], 0.3, 6.0, key="river_w_max", step=0.1)
        st.selectbox(T["water_mode"], list(T["water_opts"]), key="water_mode",
                     format_func=T["water_opts"].get, help=T["water_help"])
        if s.water_mode in ("naturalearth", "hydrolakes"):
            c1, c2 = st.columns([2, 5.6], vertical_alignment="bottom")
            cpick(c1, T["colour"], "lake_color")
            if s.water_mode == "hydrolakes":
                c2.select_slider(T["lake_min"], LAKE_STEPS, key="lake_min_area")
                missing_here("lakes", T["hs_lakes"])
        elif s.water_mode == "openwater":
            st.radio(T["permanence"], [25, 50, 75], key="water_permanence",
                     horizontal=True, format_func=lambda v: f"{v}%",
                     help=T["permanence_help"])
            open_water_panel(model)

    river_names_section(model)

    b_lbl = ", ".join([x for x, v in (("coastline", s.coastline),
                                      ("states", s.borders in ("states", "both")),
                                      ("countries", s.borders in ("countries", "both")))
                       if v]) or "none"
    with st.expander(f"{T['bounds']} · {b_lbl}", key="exp_bounds"):
        st.checkbox(T["coastline"], key="coastline")
        if s.coastline:
            line_row("coast_color", "coast_width", wmax=6.0, wstep=0.05)
            st.radio(T["coast_source"], ["ne", "relief"], key="coast_source",
                     horizontal=True, format_func=T["coast_source_opts"].get,
                     help=T["coast_source_help"])
        st.selectbox(T["borders"], list(T["borders_opts"]), key="borders",
                     format_func=T["borders_opts"].get)
        if s.borders in ("countries", "both"):
            st.caption(T["countries"])
            line_row("country_color", "country_width", "country_style")
        if s.borders in ("states", "both"):
            st.caption(T["states"])
            line_row("state_color", "state_width", "state_style")
            ext = _extent()
            if ext:
                opts = _state_countries(tuple(round(v, 1) for v in ext))
                keep_valid("state_countries", opts)
                st.multiselect(T["state_countries"], opts, key="state_countries",
                               placeholder=T["state_countries_all"],
                               help=T["state_countries_help"])

    basin_on = s.basin_shade > 0 or s.basin_outline or s.show_basin
    with st.expander(f"{T['basin']} · {on(basin_on)}", key="exp_basin"):
        st.caption(T["basin_note"])
        st.selectbox(T["basin_size"], list(BASIN_LEVELS), key="basin_level",
                     format_func=BASIN_LEVELS.get)
        st.slider(T["basin_darken"], 0.0, 0.7, key="basin_shade", step=0.05,
                  help=T["basin_darken_help"])
        st.checkbox(T["basin_outline"], key="basin_outline")
        if basin_on and missing_here("basins", T["hs_basins"]):
            model.notices.append(T["basin_missing"].format(lv=int(s.basin_level)))


def data_tab(model):
    """4 · Data: the hydrological downloads, what is on disk and where."""
    s = st.session_state
    st.caption(T["data_intro"])
    if s.advanced:
        st.text_input(T["data_path"], key="data_folder")
    if model.status is None:
        st.error("This folder does not exist.")
        return
    hydro_panel(model)
    space_panel()
    ne = APP_DIR / "natural_earth"
    n_ne = len(list(ne.glob("*.shp"))) if ne.exists() else 0
    st.markdown(f"**Borders, inset, large lakes** - Natural Earth "
                f"({n_ne} layer(s) downloaded; others download when first used)")
    cache = APP_DIR / ".relief_cache"
    n_cop = len(list((cache / "copernicus").glob("L*/*.npy"))) \
        if (cache / "copernicus").exists() else 0
    n_eto = len(list((cache / "etopo").glob("*.tif"))) \
        if (cache / "etopo").exists() else 0
    st.markdown(f"**Elevation** - downloaded as needed and kept "
                f"({n_cop} Copernicus tile(s), {n_eto} ETOPO block(s) on disk)")


def layout_tab():
    """Frame, grid lines, legend, locator map, scale bar / north arrow, font."""
    s = st.session_state
    for side in ("top", "bottom", "left", "right"):
        s.setdefault(f"side_{side}", side in s.label_sides)
    iv = "auto" if s.interval == "auto" else f"{float(s.interval):g}°"
    with st.expander(f"{T['frame']} · {iv}", key="exp_frame",
                     expanded=True):
        st.select_slider(T["interval"], INTERVALS, key="interval",
                         format_func=lambda v: "auto" if v == "auto"
                         else f"{float(v):g}°", help=T["interval_help"])
        st.radio(T["coord_format"], ["dm", "deg"], key="grid_format",
                 horizontal=True,
                 format_func=lambda v: "48°00′W" if v == "dm" else "48°W")
        st.caption(T["label_sides"])
        c1, c2, c3 = st.columns(3)
        c2.checkbox(T["top"], key="side_top")
        c1, c2, c3 = st.columns(3)
        c1.checkbox(T["left"], key="side_left")
        c3.checkbox(T["right"], key="side_right")
        c1, c2, c3 = st.columns(3)
        c2.checkbox(T["bottom"], key="side_bottom")
        st.checkbox(T["vertical"], key="rotate_lat")
        st.slider(T["text_size"], 4.0, 14.0, key="fontsize", step=0.5)

    with st.expander(f"{T['grid']} · {on(s.gridlines)}", key="exp_grid"):
        st.checkbox(T["grid_on"], key="gridlines")
        if s.gridlines:
            c1, c2, c3 = st.columns([2, 2.8, 3.2], vertical_alignment="bottom")
            cpick(c1, T["colour"], "grid_color")
            c2.selectbox(T["line"], ["solid", "dashed", "dotted"], key="grid_style")
            c3.slider(T["width"], 0.1, 3.0, key="grid_width", step=0.05)
            if s.advanced:
                st.slider(T["opacity"], 0.1, 1.0, key="grid_alpha", step=0.05)

    with st.expander(f"{T['legend']} · {T['legend_opts'][s.legend]}",
                     key="exp_legend"):
        st.selectbox(T["legend_show"], list(T["legend_opts"]), key="legend",
                     format_func=T["legend_opts"].get)
        if s.group_mode == "species":
            st.selectbox(T["legend_fmt"], list(T["legend_fmt_opts"]),
                         key="legend_fmt", format_func=T["legend_fmt_opts"].get)
        corner_picker("legend_pos")
        st.checkbox(T["italic"], key="legend_italic", help=T["italic_help"])
        st.text_input(T["legend_title"], key="legend_title")
        st.slider(T["text_size"], 4.0, 14.0, key="legend_fontsize", step=0.5)

    with st.expander(f"{T['inset']} · {on(s.show_inset)}", key="exp_inset"):
        st.checkbox(T["inset_show"], key="show_inset")
        if s.show_inset:
            corner_picker("inset_pos")
            st.selectbox(T["inset_region"], ["auto", *LOCATOR_REGIONS],
                         key="inset_region", help=T["inset_region_help"],
                         format_func=lambda k: T["inset_auto"] if k == "auto"
                         else LOCATOR_REGIONS[k][0])
            st.slider(T["inset_size"], 0.15, 0.5, key="inset_size", step=0.01)
            c1, c2 = st.columns([5, 1.2], vertical_alignment="bottom")
            c1.checkbox(T["inset_basin"], key="show_basin")
            cpick(c2, T["colour"], "basin_color")

    sc_lbl = ", ".join([x for x, v in (("scale", s.scalebar),
                                       ("north", s.north_arrow)) if v]) or "off"
    with st.expander(f"{T['scale']} · {sc_lbl}", key="exp_scale"):
        c1, c2 = st.columns(2)
        c1.checkbox(T["scalebar"], key="scalebar")
        c2.checkbox(T["north"], key="north_arrow")
        if s.north_arrow:
            st.radio(T["north_style"], ["fish", "classic"], key="north_style",
                     horizontal=True, format_func=T["north_style_opts"].get)
        if s.scalebar or s.north_arrow:
            corner_picker("furniture")
            st.slider(T["text_size"], 4.0, 14.0, key="scalebar_fontsize", step=0.5)

    with st.expander(f"{T['font']} · {s.font}", key="exp_font"):
        st.selectbox(T["font"], ["Arial", "Helvetica", "Times New Roman"],
                     key="font")
