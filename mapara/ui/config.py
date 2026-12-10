"""Folders, default settings and the fixed lists of choices of the interface."""
from pathlib import Path

from mapara import engine as rm

APP_DIR = Path(__file__).resolve().parents[2]   # the program folder
STYLE_DIR = APP_DIR / "styles"
UPLOAD_DIR = APP_DIR / ".uploads"
FEEDBACK_FORM = "https://docs.google.com/forms/d/e/1FAIpQLSdiU-e2cgxVm_1iTe2ZkcsXJf0rKohBW4nqGCV5tCCOidsSDA/viewform"
EXPORT_DIR = APP_DIR / "exports"
MY_RELIEF_DIR = APP_DIR / "my_relief"      # created here, not shipped in the packages


def ensure_folders():
    """Called on every redraw, so a deleted folder is simply recreated."""
    for d in (STYLE_DIR, UPLOAD_DIR, EXPORT_DIR, MY_RELIEF_DIR):
        d.mkdir(exist_ok=True)


ensure_folders()


DEFAULTS = vars(rm.build_parser().parse_args([]))
PREVIEW_DPI = 130
RIVER_STEPS = ["auto", 20, 50, 100, 200, 500, 1000, 2000, 5000, 10000, 20000, 50000]
LAKE_STEPS = ["auto", 1, 2, 5, 10, 20, 50, 100, 200, 500, 1000]
MARKERS = {"circle": "o", "square": "s", "triangle": "^", "diamond": "D",
           "inverted triangle": "v", "pentagon": "p", "hexagon": "h"}
MARKER_NAMES = {v: k for k, v in MARKERS.items()}
LAKE_MODES = {"none": "None",
              "naturalearth": "Large lakes only (Natural Earth)",
              "hydrolakes": "Detailed (HydroLAKES)"}
CORNER_OPTS = ("auto",) + rm.CORNERS

# Widget key -> default value. Keys match relief_map options where possible.

WIDGETS = dict(
    legend="auto", legend_italic=True,
    auto_extent=True, margin=1.0, ext_w=-50.0, ext_e=-44.0, ext_s=-18.0, ext_n=-8.0,
    preset="regional", green=1.0, exaggeration=2.0, dem_file="", dem_pick=[], elevation="auto",
    relief=True, land_color="#f1eee4", sea_color="#d6e4ec", star_scale=2.2,
    show_rivers=True, river_min_area="auto", river_w_min=0.25, river_w_max=1.6,
    river_color="#1d3a57", river_alpha=1.0,
    water_mode="none", lake_min_area="auto", lake_color="#1d3a57",
    borders="none",
    country_color="#3d3d3d", country_width=0.8, country_style="solid",
    state_color="#5a5a5a", state_width=0.5, state_style="dashed",
    legend_title="", type_label="Type locality",
    coastline=True, coast_color="#4a4a4a", coast_width=0.5,
    inset_size=0.30, show_basin=False, basin_level=3, points_over_stars=False,
    basin_color="#3f7896", basin_shade=0.0, basin_outline=False,
    spread_names=True,
    scalebar=False, north_arrow=False, furniture="auto",
    interval="auto", grid_format="dm", label_sides=["top", "bottom", "left", "right"],
    rotate_lat=True, gridlines=False, grid_color="#ffffff", grid_width=0.6,
    grid_alpha=0.8, grid_style="solid",
    font="Arial", fontsize=8.0, width_cm=17.0,
    legend_fontsize=8.0, scalebar_fontsize=7.0, name_fontsize=6.0,
    point_names="none", zoom=100,
    show_inset=False, inset_pos="auto", inset_region="auto", legend_pos="auto",
    side_top=True, side_bottom=True, side_left=True, side_right=True,
    width_preset="17",
    group_mode="file", legend_fmt="full", two_level=False,
    advanced=False, point_palette="colour", taxa_show_all=False,
    water_permanence=50, north_style="fish",
    rl_rivers=[], rl_prefix="Rio", rl_size=7.0, rl_color="#1d3a57", rl_italic=True,
    rl_spacing=0.0, rl_word_spacing=0.0, state_countries=[], coast_source="ne", export_fmt="png", export_dpi=600,
    max_quality=False,
    data_folder=str(APP_DIR),
)
INTERVALS = ["auto", 0.1, 0.25, 0.5, 1.0, 2.0, 5.0, 10.0, 15.0, 20.0, 30.0]
WIDTH_PRESETS = {"8": "8 cm · 1 column", "12": "12 cm · 1.5 columns",
                 "17": "17 cm · 2 columns", "custom": "custom"}
CORNER_ICONS = {"auto": "auto", "upper-left": "↖", "upper-right": "↗",
                "lower-left": "↙", "lower-right": "↘"}
BASIN_LEVELS = {1: "Continental (level 1)", 2: "Very large (level 2)",
                3: "Large - e.g. whole Amazon or Tocantins-Araguaia (level 3)",
                4: "Large sub-basins - e.g. whole Tapajós or Xingu (level 4)", 5: "Medium (level 5)",
                6: "Medium-small (level 6)", 7: "Small (level 7)",
                8: "Small (level 8)", 9: "Very small (level 9)",
                10: "Very small (level 10)", 11: "Tiny (level 11)",
                12: "Tiny (level 12)"}

# Compact colour squares, always the same size (cosmetic; relies on
# Streamlit's page structure).


EXAMPLE_FILE = APP_DIR / "mapara" / "examples" / "Thayeria_tapajonica.csv"
# the user packages have the manuals next to app.py; the source archive in docs/
def _manual(name):
    return next((p for p in (APP_DIR / name, APP_DIR / "docs" / name) if p.exists()),
                APP_DIR / name)


MANUAL_FILE = _manual("MANUAL_Mapara.pdf")            # Portuguese
MANUAL_FILE_EN = _manual("MANUAL_Mapara_EN.pdf")      # English

# Default colours for taxa (the first taxon gets the first colour, ...).
PALETTES = {
    "colour": list(rm.DEFAULT_COLORS),                    # colour-blind safe
    "grey": ["#111111", "#5a5a5a", "#9a9a9a", "#d0d0d0"],  # for black-and-white print
}
# How default colours and symbols are given. Rule 1 (up to 1.0.0rc10): the
# palette below, by the taxon's position among the taxa left after the
# filters. Rule 2 (from 1.0.0rc11): the new palette, by the position among all
# taxa of the open files. A project saved under rule 1 keeps its look: when
# opened, its defaults are worked out by rule 1 and kept as chosen.
LOOK_RULE = 2
RULE1_COLOUR = ["#b3262d", "#0072b2", "#e69f00", "#009e73", "#cc79a7",
                "#56b4e9", "#d55e00", "#f0e442"]
MARKER_SHAPES = {"circle": "●", "square": "■", "triangle": "▲", "diamond": "◆",
                 "inverted triangle": "▼", "pentagon": "⬟", "hexagon": "⬢"}

# Ready-made styles: session settings applied directly.
BUILTIN_STYLES = {
    "Colour relief": dict(
        relief=True, preset="regional", green=1.0, exaggeration=2.0,
        show_rivers=True, river_color="#1d3a57", water_mode="naturalearth",
        lake_color="#1d3a57", coastline=True, coast_color="#4a4a4a",
        borders="countries", country_color="#3d3d3d", point_palette="colour",
        gridlines=False),
    "Plain map": dict(
        relief=False, land_color="#f1eee4", sea_color="#d6e4ec",
        show_rivers=True, river_color="#4a7fa8", water_mode="naturalearth",
        lake_color="#4a7fa8", coastline=True, coast_color="#4a4a4a",
        borders="countries", country_color="#6a6a6a", point_palette="colour",
        gridlines=False),
    "Greyscale for print": dict(
        relief=True, preset="grey", green=1.0, exaggeration=2.0,
        show_rivers=True, river_color="#6b6b6b", water_mode="naturalearth",
        lake_color="#8a8a8a", coastline=True, coast_color="#333333",
        borders="countries", country_color="#555555", state_color="#777777",
        basin_color="#777777", point_palette="grey", gridlines=False),
}
BUILTIN_NOTES = {"Colour relief": "green lowlands, rivers, coastline",
                 "Plain map": "flat land and sea, no relief",
                 "Greyscale for print": "grey relief, black and grey symbols"}
