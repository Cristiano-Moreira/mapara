"""0.18: project files, export record, methods text, pinned data versions."""
import contextlib
import io
import json
import zipfile

import pandas as pd

import relief_map as rm
from conftest import FIX, ROOT, log_groups, new_app, session_file
from mapara import provenance as pv
from mapara.ui.project import make_project, read_project


def test_project_round_trip_files_settings_edits(tmp_path):
    src = tmp_path / "Aus.csv"
    src.write_text("species,longitude,latitude\nA b,-50,-10\nA b,-51,-11\n")
    df = pd.DataFrame({"Include": [True, False], "Type locality": [True, False],
                       "Name": ["MNRJ 1", "MNRJ 2 (edited)"]},
                      index=["Aus.csv#0", "Aus.csv#1"])
    settings = {"group_mode": "species", "rl_rivers": ["tapajos"],
                "rl_text::tapajos": "R. Tapajós", "color::A b": "#123456",
                "map::Aus.csv@abc123::lon": "longitude"}
    data = make_project(settings, [src], df)
    up = tmp_path / "uploads"
    s, names, edits, meta = read_project(data, up)
    assert names == ["Aus.csv"] and (up / "Aus.csv").read_bytes() == src.read_bytes()
    assert s["rl_text::tapajos"] == "R. Tapajós" and s["color::A b"] == "#123456"
    assert edits["Aus.csv#1"] == [False, False, "MNRJ 2 (edited)"]
    assert meta["mapara"] == rm.VERSION
    # no computer-specific paths travel with a project
    assert "data_folder" not in json.loads(
        zipfile.ZipFile(io.BytesIO(data)).read("project.json"))["settings"]


def test_project_never_overwrites_a_different_file(tmp_path):
    src = tmp_path / "Aus.csv"
    src.write_text("species,longitude,latitude\nA b,-50,-10\n")
    data = make_project({"map::Aus.csv@x::lon": "longitude"}, [src], None)
    up = tmp_path / "uploads"
    up.mkdir()
    (up / "Aus.csv").write_text("something else")
    s, names, edits, meta = read_project(data, up)
    assert names == ["Aus (project).csv"]
    assert (up / "Aus.csv").read_text() == "something else"          # untouched
    assert "map::Aus (project).csv@x::lon" in s                        # follows


def test_opened_project_gives_the_same_map(clean_app):
    """Open a project in a fresh session: same points, same exclusions, same
    legend names."""
    at = new_app(["south_america_beetles.csv"], group_mode="species")
    df = at.session_state["points_df"].copy()
    df.iloc[0, df.columns.get_loc("Include")] = False           # an exclusion
    settings = {"group_mode": "species", "label::Eleusis andina": "E. andina (sp. A)",
                "show_genera": ["Eleusis"]}
    data = make_project(settings, [ROOT / ".uploads" / "south_america_beetles.csv"], df)
    s, names, edits, meta = read_project(data, ROOT / ".uploads")
    session_file().unlink(missing_ok=True)
    # like 'Open project': files and settings arrive together
    at2 = new_app(**s, pending_edits=edits)
    assert len(log_groups(at2)) == 3                                  # Eleusis only
    assert at2.session_state["label::Eleusis andina"] == "E. andina (sp. A)"
    assert int(at2.session_state["points_df"]["Include"].sum()) == 49


def test_methods_text_names_only_the_data_used(tmp_path):
    args = rm.build_parser().parse_args(
        ["--no-relief", "--kml", str(FIX / "your_species.kml"), "--borders", "states",
         "--data-dir", str(FIX / "natural_earth"), "--cache", str(tmp_path),
         "-o", str(tmp_path / "m.png"), "--dpi", "60"])
    with contextlib.redirect_stdout(io.StringIO()):
        info = rm.render(args)
    srcs = pv.sources(info)
    text = pv.methods_text(srcs)
    assert text.startswith(f"Distribution maps were prepared with Mapará version {rm.VERSION}")
    assert "Natural Earth" in text and "HydroRIVERS" not in text and "Copernicus" not in text
    assert pv.references(srcs)[0].startswith("Moreira, C. R. (2026)")


def test_export_record_file(clean_app):
    at = new_app(["your_species.kml"])
    [b for b in at.button if b.label == "Create file"][0].click().run()
    rec = (ROOT / "exports" / "map_png_record.txt").read_text(encoding="utf-8")
    for part in ("MAPARÁ - record of map.png", "DATA LAYERS", "METHODS TEXT",
                 "REFERENCES", "POINTS DRAWN (CSV)", "Moreira, C. R. (2026)"):
        assert part in rec
    assert any("Methods" in e.label for e in at.expander)


def test_natural_earth_release_is_pinned():
    from mapara.geo import NE_BASE, NE_VERSION
    assert f"/v{NE_VERSION}/" in NE_BASE and "master" not in NE_BASE


def test_signature_always_drawn():
    assert "--signature" not in rm.build_parser().format_help()
