"""0.18.1: the reviewer's acceptance checks and the author's requests."""
import contextlib
import io
import json
import re
import zipfile

import pytest

import relief_map as rm
from conftest import FIX, ROOT, new_app, table, session_file
from mapara import provenance as pv
from mapara.ui.project import ProjectError, make_project, read_project

pytestmark = pytest.mark.usefixtures("clean_app")


def _project(tmp_path, name="fish.csv", text="species,longitude,latitude\nA b,-50,-10\n",
             **meta):
    src = tmp_path / name
    src.write_text(text)
    data = make_project({"group_mode": "species"}, [src], None)
    if meta:                                  # tamper with the metadata
        z = zipfile.ZipFile(io.BytesIO(data))
        proj = json.loads(z.read("project.json"))
        proj["meta"].update(meta)
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as out:
            out.writestr("project.json", json.dumps(proj))
            for item in z.namelist():
                if item.startswith("files/"):
                    out.writestr(item, z.read(item))
            for n in meta.get("files", []):
                out.writestr(f"files/{n}", "x")
        data = buf.getvalue()
    return data


# ---------------------------------------------------------------- import
@pytest.mark.parametrize("bad", [
    {"files": ["../escape.csv"]}, {"files": ["/tmp/abs.csv"]},
    {"files": ["sub/dir.csv"]}, {"files": ["evil.exe"]}, {"format": 99}])
def test_invalid_projects_create_no_files(tmp_path, bad):
    data = _project(tmp_path, **bad)
    up = tmp_path / "uploads"
    with pytest.raises(ProjectError):
        read_project(data, up)
    assert not up.exists() or not any(up.iterdir())
    assert not (tmp_path / "escape.csv").exists()


def test_repeated_collisions_overwrite_nothing(tmp_path):
    data = _project(tmp_path)
    up = tmp_path / "uploads"
    up.mkdir()
    (up / "fish.csv").write_text("mine 1")
    (up / "fish (project).csv").write_text("mine 2")
    _, names, _, _ = read_project(data, up)
    assert names == ["fish (project 2).csv"]
    assert (up / "fish.csv").read_text() == "mine 1"
    assert (up / "fish (project).csv").read_text() == "mine 2"
    assert not list(up.glob("*.tmp"))


# ---------------------------------------------------------------- reopening
def test_project_a_b_a_without_inherited_state(tmp_path):
    """Opening project B after A leaves nothing of A; opening A again restores
    it; this computer's own preferences are kept throughout."""
    from mapara.ui.config import WIDGETS
    from mapara.ui.project import apply_project
    fa = tmp_path / "A.csv"
    fa.write_text("species,longitude,latitude\nAus bus,-50,-10\n")
    fb = tmp_path / "B.csv"
    fb.write_text("species,longitude,latitude\nAus bus,-40,-20\n")
    sa = {"prev_files": ["A.csv"], "group_mode": "species",
          "color::Aus bus": "#123456", "label::Aus bus": "A label",
          "show_inset": True, "basin_shade": 0.3, "borders": "both",
          "export_dpi": 300, "export_fmt": "pdf", "rl_rivers": ["tapajos"],
          "rl_text::tapajos": "R. Tapajós"}
    sb = {"prev_files": ["B.csv"], "group_mode": "species"}
    up = tmp_path / "uploads"
    state = {**WIDGETS, "data_folder": "/my/data", "advanced": True,
             "recent_colours": ["#abcdef"]}
    for data in (make_project(sa, [fa], None), make_project(sb, [fb], None),
                 make_project(sa, [fa], None)):
        s, names, edits, meta = read_project(data, up)
        apply_project(state, s, edits, meta)
        if names == ["B.csv"]:
            assert state["prev_files"] == ["B.csv"]
            for k in ("color::Aus bus", "label::Aus bus", "rl_text::tapajos"):
                assert k not in state
            assert state["show_inset"] == WIDGETS["show_inset"]
            assert state["borders"] == WIDGETS["borders"]
            assert state["rl_rivers"] == WIDGETS["rl_rivers"]
    assert state["color::Aus bus"] == "#123456" and state["basin_shade"] == 0.3
    assert state["export_fmt"] == "pdf" and state["export_dpi"] == 300
    assert state["data_folder"] == "/my/data" and state["advanced"] is True
    assert state["recent_colours"] == ["#abcdef"]


def test_missing_elevation_file_is_never_silently_replaced(tmp_path):
    dem = tmp_path / "mydem.tif"
    dem.write_bytes((FIX / "cris.tif").read_bytes())
    f = tmp_path / "A.csv"
    f.write_text("species,longitude,latitude\nAus bus,-50,-10\n")
    data = make_project({"prev_files": ["A.csv"], "relief": True}, [f], None,
                        dem_files=[dem])
    s, names, edits, meta = read_project(data, ROOT / ".uploads")
    assert meta["dem"][0]["name"] == "mydem.tif" and len(meta["dem"][0]["sha256"]) == 64
    at = new_app(**s, dem_required=meta["dem"], dem_file="")
    assert any("mydem.tif" in w.value for w in at.warning)       # incomplete project
    assert "Elevation source: none" in at.session_state["preview_log"]   # no relief
    # the right file (same name and content) completes the project
    session_file().unlink(missing_ok=True)   # a fresh start
    at2 = new_app(**s, dem_required=meta["dem"], dem_file=str(dem))
    assert not any("mydem.tif" in w.value for w in at2.warning)


# ---------------------------------------------------------------- exports
def test_changing_format_invalidates_the_download():
    at = new_app(["your_species.kml"])
    [b for b in at.button if b.label == "Create file"][0].click().run()
    assert at.session_state["export"]["name"] == "map.png"
    at.selectbox(key="export_fmt").set_value("pdf").run()
    assert any("has changed since the file was created" in w.value for w in at.warning)
    assert not any("map.png" in b.label for b in at.get("download_button"))


# ---------------------------------------------------------------- figure record
def test_record_categories_and_sources_follow_the_drawing(tmp_path):
    f = ROOT / ".uploads" / "two.csv"
    f.write_text("species,longitude,latitude\nAus bus,-50,-10\nAus bus,-40,-20\n")
    at = new_app(["two.csv"], auto_extent=False, ext_w=-51.0, ext_e=-49.0,
                 ext_s=-11.0, ext_n=-9.0, water_mode="hydrolakes",
                 data_folder=str(tmp_path))
    [b for b in at.button if b.label == "Create file"][0].click().run()
    rec = (ROOT / "exports" / "map_png_record.txt").read_text(encoding="utf-8")
    assert "drawn (inside the map frame): 1" in rec
    assert "included but outside the map frame: 1" in rec
    assert "SWITCHED ON BUT NOT AVAILABLE" in rec and "HydroLAKES" in rec
    assert "lakes from HydroLAKES" not in rec                   # not claimed


def test_provenance_is_what_was_drawn(tmp_path):
    args = rm.build_parser().parse_args(
        ["--no-relief", "--kml", str(FIX / "your_species.kml"), "--lakes",
         str(tmp_path), "--data-dir", str(FIX / "natural_earth"), "--cache",
         str(tmp_path), "-o", str(tmp_path / "m.png"), "--dpi", "60"])
    with contextlib.redirect_stdout(io.StringIO()):
        info = rm.render(args)
    assert "HydroLAKES" not in {s["dataset"] for s in pv.sources(info)}
    assert "HydroLAKES" in {s["dataset"] for s in pv.missing(info)}
    assert "HydroLAKES" not in pv.methods_text(pv.sources(info))


# ---------------------------------------------------------------- CSV round trip
def test_csv_star_and_status_round_trip():
    f = ROOT / ".uploads" / "rt.csv"
    f.write_text("species,longitude,latitude,Type status,Type locality (star)\n"
                 "A b,-50,-10,lectotype,\n"          # blank: status decides -> star
                 "A b,-51,-11,lectotype,no\n"        # explicit no stays no
                 "A b,-52,-12,,yes\n"                # explicit yes stays yes
                 "A b,-53,-13,paratype,maybe\n",     # invalid: reported, status
                 encoding="utf-8")
    at = new_app(["rt.csv"])
    t = table(at)
    assert list(t["Type locality"]) == [True, False, True, False]
    assert list(t["Type status"]) == ["lectotype", "lectotype", "", "paratype"]
    notes = " ".join(m.value for e in at.expander if "notice" in e.label
                     for m in e.markdown)
    assert "not yes/no" in notes and "maybe" in notes


# ---------------------------------------------------------------- author requests
def test_every_interface_text_exists():
    """No KeyError like 'ow_old_blocks': every T[...] used in the code exists."""
    from mapara.ui.texts import T
    used = set()
    for f in (ROOT / "mapara" / "ui").glob("*.py"):
        used |= set(re.findall(r'T\["([a-z0-9_]+)"\]', f.read_text(encoding="utf-8")))
    missing = sorted(k for k in used if k not in T and not k.startswith("step"))
    assert not missing, missing


def test_rivers_missing_warning_with_download_button(tmp_path):
    at = new_app(["your_species.kml"], data_folder=str(tmp_path))
    assert any("not on this computer" in w.value for w in at.warning)
    assert any(b.key == "dl_inline_rivers" for b in at.button)


def test_open_water_is_clipped_to_land(tmp_path):
    import numpy as np
    from mapara.openwater import _land_mask
    m = _land_mask((100, 100), (-45.0, -40.0, -25.0, -20.0), str(FIX / "natural_earth"))
    assert 0 < m.mean() < 1                     # some land, some sea in this box
    assert np.isin(np.unique(m), [0, 1]).all()


def test_state_borders_for_chosen_countries(tmp_path):
    from mapara.layout import countries_with_states
    names = countries_with_states((-75, -35, -35, 5), str(FIX / "natural_earth"))
    assert "Brazil" in names
    out = tmp_path / "s.png"
    with contextlib.redirect_stdout(io.StringIO()):
        rm.main(["--no-relief", "--kml", str(FIX / "your_species.kml"), "--borders",
                 "both", "--state-countries", "Brazil", "--data-dir",
                 str(FIX / "natural_earth"), "--cache", str(tmp_path), "--dpi", "60",
                 "-o", str(out)])
    assert out.exists()


def test_river_name_letter_spacing(tmp_path):
    base = ["--no-relief", "--csv", str(ROOT / "mapara/examples/Thayeria_tapajonica.csv"),
            "--extent", "-59.5", "-49.5", "-9.8", "-0.8", "--river-labels", "Tapajós",
            "--data-dir", str(FIX / "natural_earth"), "--cache", str(tmp_path),
            "--dpi", "60"]
    for sp in ("0", "1.5"):
        with contextlib.redirect_stdout(io.StringIO()) as log:
            rm.main([*base, "--river-label-spacing", sp, "-o", str(tmp_path / f"{sp}.png")])
        assert "River label 'Rio Tapajós'" in log.getvalue()
