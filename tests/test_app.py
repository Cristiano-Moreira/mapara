"""Tests of the interface, run through Streamlit's AppTest (no browser)."""
import json

import pytest

from conftest import ROOT, log_groups, new_app, points_tab, table, session_file

pytestmark = pytest.mark.usefixtures("clean_app")

def square_colours(at):
    """Colours of the taxon colour squares, in order (from their styling)."""
    import re
    css = " ".join(m.value for m in at.markdown if "st-key-cpop-" in m.value)
    found = dict(re.findall(r"st-key-cpop-(\d+) button\{background:(#[0-9a-fA-F]{6})", css))
    return [found[k] for k in sorted(found, key=int)]


def open_panel(at, i):
    """Open taxon i's colour panel (its buttons are built only when open)."""
    at.session_state[f"cpop-{i}"] = True
    at.run()



def test_empty_start():
    at = new_app()
    assert not at.exception
    assert any("MAPARÁ" in m.value for m in at.sidebar.markdown)
    assert points_tab(at) == "Points table (0)"
    assert any(b.label == "Try with example data" for b in at.button)


def test_reuse_file_and_group_modes():
    at = new_app(["south_america_beetles.csv"])
    assert points_tab(at) == "Points table (50)"
    assert len(log_groups(at)) == 1
    at.radio(key="group_mode").set_value("genus").run()
    assert len(log_groups(at)) == 3
    at.radio(key="group_mode").set_value("species").run()
    assert len(log_groups(at)) == 9
    at.multiselect(key="show_genera").set_value(["Eleusis"]).run()
    assert points_tab(at) == "Points table (18)"


def test_two_files_stay_separate():
    at = new_app(["south_america_beetles.csv", "your_species.kml"])
    assert points_tab(at) == "Points table (83)"
    assert len(log_groups(at)) == 2


def test_two_level_with_empty_legend_names():
    at = new_app(["south_america_beetles.csv"], group_mode="species")
    at.checkbox(key="two_level").check().run()
    for k in [k for k in at.session_state if isinstance(k, str)
              and k.startswith("label::")]:
        at.text_input(key=k).set_value("")
    at.run()
    assert at.session_state["preview_ok"]
    assert len(log_groups(at)) == 9


def test_legend_name_formats():
    at = new_app(["south_america_beetles.csv"], group_mode="species")
    at.multiselect(key="show_genera").set_value(["Eleusis"]).run()
    at.selectbox(key="legend_fmt").set_value("abbrev").run()
    labels = {k: at.session_state[k] for k in at.session_state
              if isinstance(k, str) and k.startswith("label::Eleusis")}
    assert labels["label::Eleusis andina"] == "E. andina"


def test_default_looks_follow_position():
    at = new_app(["your_species.kml", "south_america_beetles.csv"])
    assert square_colours(at)[:2] == ["#b3262d", "#56b4e9"]      # rc11 order


def test_table_columns_and_checks():
    at = new_app(["checks.csv"], group_mode="species")
    t = table(at)
    assert {"Taxon", "Genus", "Species", "Check"} <= set(t.columns)
    checks = " | ".join(t["Check"])
    for word in ("spelling", "no species name", "no genus", "at 0,0"):
        assert word in checks
    # the impossible coordinate (-120) is not in the table at all: it is
    # refused on reading, with its row number and reason in the notices
    assert len(t) == 6
    notes = " ".join(m.value for e in at.expander if "notice" in e.label
                     for m in e.markdown)
    assert "row 8" in notes and "outside -90..90" in notes


def test_style_save_reset_load():
    at = new_app(["south_america_beetles.csv"], group_mode="species")
    open_panel(at, 0)
    w = [c for c in at.color_picker if (c.key or "").startswith("w::color::Eleusis andina")][0]
    w.pick("#00aa00").run()
    [t for t in at.text_input if t.label == "Style name"][0].set_value("s").run()
    [b for b in at.button if b.label == "Save style"][0].click().run()
    assert json.loads((ROOT / "styles" / "s.json").read_text())["_ui"]["taxa"]
    [b for b in at.button if b.label == "Reset"][0].click().run()
    assert "color::Eleusis andina" not in at.session_state
    at.selectbox(key="style_choice").set_value("s").run()
    assert at.session_state["color::Eleusis andina"] == "#00aa00"


def test_export_and_citation():
    at = new_app(["your_species.kml"])
    assert any("Moreira, C. R." in c.value for c in at.code)
    [b for b in at.button if b.label == "Create file"][0].click().run()
    assert at.session_state["export"]["name"] == "map.png"


def test_width_presets_and_size_info():
    at = new_app(["your_species.kml"])
    at.radio(key="width_preset").set_value("8").run()
    assert any("Figure ≈ 8.0" in c.value for c in at.caption)


def test_stale_column_memory_is_ignored():
    session_file().write_text(json.dumps({
        "map::south_america_beetles.csv@273fbc::lon": "—",
        "map::south_america_beetles.csv@273fbc::lat": "—",
        "_version": "0.11.1"}))
    at = new_app(["south_america_beetles.csv"])
    assert points_tab(at) == "Points table (50)"


def test_old_automatic_colours_are_ignored():
    session_file().write_text(json.dumps({
        "color::banguela": "#cc79a7", "marker::banguela": "pentagon",
        "green": 1.3}))
    at = new_app(["your_species.kml"])
    assert square_colours(at)[0] == "#b3262d" and at.session_state["green"] == 1.3


def test_plain_map_colours_shown():
    at = new_app(["your_species.kml"])
    vals = {c.label: c.value for c in at.color_picker if c.label in ("Land", "Sea")}
    assert vals == {"Land": "#f1eee4", "Sea": "#d6e4ec"}


def test_relief_with_rivers_basin_inset():
    at = new_app(["your_species.kml"], relief=True,
                 dem_file=str(ROOT / "tests" / "fixtures" / "cris.tif"),
                 show_inset=True, show_basin=True, basin_shade=0.3,
                 scalebar=True, north_arrow=True, borders="both",
                 water_mode="hydrolakes", gridlines=True, point_names="all")
    assert at.session_state["preview_ok"], at.session_state["preview_log"][-800:]


def test_zoom_and_fit():
    at = new_app(["your_species.kml"])
    at.slider(key="zoom").set_value(250).run()
    assert at.session_state["preview_dpi"] == 450          # the step above 400 dpi
    [b for b in at.button if b.label == "Fit"][0].click().run()
    assert at.session_state["zoom"] == 100


def test_example_data_button():
    at = new_app()
    [b for b in at.button if b.label == "Try with example data"][0].click().run()
    assert points_tab(at) == "Points table (34)"
    assert at.session_state["preview_ok"]
    assert any("Thayeria tapajonica" in g for g in log_groups(at))


def test_advanced_settings_keep_their_values():
    at = new_app(["your_species.kml"], relief=True,
                 dem_file=str(ROOT / "tests" / "fixtures" / "cris.tif"))
    assert "exaggeration" not in [s.key for s in at.slider]       # hidden
    at.toggle(key="advanced").set_value(True).run()
    at.slider(key="exaggeration").set_value(4.0).run()
    at.toggle(key="advanced").set_value(False).run()
    at.run()
    assert at.session_state["exaggeration"] == 4.0                 # kept
    at.toggle(key="advanced").set_value(True).run()
    assert at.slider(key="exaggeration").value == 4.0


def test_ready_made_greyscale_style():
    at = new_app(["south_america_beetles.csv"], group_mode="species")
    at.selectbox(key="style_choice").set_value("builtin:Greyscale for print").run()
    assert at.session_state["preset"] == "grey"
    colours = square_colours(at)
    assert colours[0] == "#111111" and colours[1] == "#5a5a5a"
    assert [b for b in at.button if b.label == "Delete"][0].disabled


def test_show_all_taxa():
    at = new_app(["south_america_beetles.csv"], group_mode="species")
    assert len(square_colours(at)) == 6
    at.checkbox(key="taxa_show_all").check().run()
    assert len(square_colours(at)) == 9


def test_notices_are_gathered(tmp_path):
    """Problems are listed in one 'notices' box under the map, not as
    scattered warning boxes."""
    at = new_app(["your_species.kml"], data_folder=str(tmp_path))   # no rivers
    box = [e for e in at.expander if "notice" in e.label]
    # the only warning box is the one next to the Rivers checkbox (0.18.1)
    assert box and [w for w in at.warning if "not on this computer" not in w.value] == []
    text = " ".join(m.value for m in box[0].markdown)
    assert "HydroRIVERS" in text


def test_palette_and_recent_colours():
    at = new_app(["south_america_beetles.csv"], group_mode="species")
    first = "color::Eleusis andina"
    open_panel(at, 0)
    # a palette colour, one click
    [b for b in at.button if b.key == "sw-0-p3"][0].click().run()
    assert at.session_state[first] == "#009e73"
    assert not at.session_state["recent_colours"] if "recent_colours" in at.session_state else True
    # a custom colour joins the recently used list ...
    open_panel(at, 0)
    w = [c for c in at.color_picker if (c.key or "").startswith("w::color::Eleusis andina")][0]
    w.pick("#123456").run()
    assert at.session_state["recent_colours"][0] == "#123456"
    # ... and can be given to another taxon with one click
    open_panel(at, 1)
    [b for b in at.button if b.key == "sw-1-r0"][0].click().run()
    assert at.session_state["color::Eleusis chapadensis"] == "#123456"
    snap = json.loads(session_file().read_text())
    assert snap["recent_colours"][0] == "#123456"        # kept for next time


def test_one_water_menu_and_old_settings():
    session_file().write_text(json.dumps(
        {"lakes_mode": "naturalearth", "open_water": True, "_version": "0.14.2"}))
    at = new_app(["your_species.kml"])
    assert at.session_state["water_mode"] == "openwater"      # old settings carried over
    at.selectbox(key="water_mode").set_value("naturalearth").run()
    assert "Lakes: " in at.session_state["preview_log"]
    lakes_row = lambda: any("Lakes (detailed)" in m.value for m in at.markdown)  # noqa: E731
    assert not lakes_row()                                  # HydroLAKES not suggested
    at.selectbox(key="water_mode").set_value("hydrolakes").run()
    assert lakes_row()                                      # shown once chosen


def test_classic_north_arrow():
    at = new_app(["your_species.kml"], north_arrow=True)
    at.radio(key="north_style").set_value("classic").run()
    assert at.session_state["preview_ok"]


def test_export_never_outdated_and_type_status_kept(tmp_path):
    """A created file is not offered after the map changes, and the exported
    points keep the type status exactly as written in the file."""
    f = ROOT / ".uploads" / "types.csv"
    f.write_text("species,longitude,latitude,typeStatus\n"
                 "Aus bus,-50,-10,lectotype\nAus bus,-51,-11,paralectotype\n"
                 "Aus bus,-52,-12,\n", encoding="utf-8")
    at = new_app(["types.csv"])
    t = table(at)
    assert list(t["Type locality"]) == [True, False, False]
    assert list(t["Type status"]) == ["lectotype", "paralectotype", ""]
    [b for b in at.button if b.label == "Create file"][0].click().run()
    assert any(b.label.startswith("Download") for b in at.get("download_button")) or \
        at.session_state["export"]["name"] == "map.png"
    at.selectbox(key="point_names").set_value("all").run()      # change the map
    assert any("has changed since the file was created" in w.value for w in at.warning)


def test_style_round_trip_keeps_palette():
    at = new_app(["south_america_beetles.csv"], group_mode="species")
    at.selectbox(key="style_choice").set_value("builtin:Greyscale for print").run()
    [t for t in at.text_input if t.label == "Style name"][0].set_value("g").run()
    [b for b in at.button if b.label == "Save style"][0].click().run()
    [b for b in at.button if b.label == "Reset"][0].click().run()
    assert at.session_state["point_palette"] == "colour"
    at.selectbox(key="style_choice").set_value("g").run()
    assert at.session_state["point_palette"] == "grey"
    assert at.session_state["preset"] == "grey"


