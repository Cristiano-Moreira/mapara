"""Tests for 1.0.0rc12, from the review of rc11: ambiguous seconds in any
letter case, a plus sign against S or W, empty KML coordinates, saving a
project right after opening an old one, and large PNG and TIFF exports."""
import contextlib
import io

import pytest
from PIL import Image

import relief_map as rm
from conftest import FIX, ROOT, new_app
from mapara import memory
from mapara.points import parse_coord, read_kml, read_table
from mapara.ui import sidebar_points


@pytest.mark.parametrize("text", ["22d45m30s", "22d45M30s", "22D45M30s", "22D45M30S"])
def test_ambiguous_seconds_are_rejected_in_any_unit_case(text):
    with pytest.raises(ValueError, match="unclear hemisphere"):
        parse_coord(text, "y")


@pytest.mark.parametrize("text,value", [
    ("22d45m30sS", -22.758333), ("22d45m30S", -22.758333), ("22D45'30S", -22.758333),
    ("22 45 30 S", -22.758333), ("47d34m48sW", -47.58), ("+22N", 22.0), ("+22", 22.0),
])
def test_unambiguous_forms_still_read(text, value):
    axis = "x" if text.endswith("W") else "y"
    assert parse_coord(text, axis) == pytest.approx(value, abs=1e-6)


@pytest.mark.parametrize("text,axis", [("+22S", "y"), ("+47W", "x"), ("+47 O", "x")])
def test_a_plus_sign_against_s_or_w_is_refused(text, axis):
    with pytest.raises(ValueError, match="plus sign contradicts"):
        parse_coord(text, axis)


def test_empty_kml_coordinates_leave_out_only_their_placemark(tmp_path):
    p = tmp_path / "points.kml"
    p.write_text("<kml><Document>"
                 "<Placemark><name>good</name><Point>"
                 "<coordinates>-47,-3,0</coordinates></Point></Placemark>"
                 "<Placemark><name>blank</name><Point>"
                 "<coordinates>   </coordinates></Point></Placemark>"
                 "<Placemark><name>tabs</name><Point>"
                 "<coordinates>\t\n </coordinates></Point></Placemark>"
                 "<Placemark><name>none</name><Point><coordinates/></Point></Placemark>"
                 "</Document></kml>", encoding="utf-8")
    _, rows, _ = read_table(p)
    assert len(rows) == 4 and rows[0]["_lon"] == -47
    assert [r.get("_problem") for r in rows[1:]] == ["empty coordinates"] * 3
    with contextlib.redirect_stdout(io.StringIO()) as out:
        assert len(read_kml(p)) == 1
    assert out.getvalue().count("empty coordinates") == 3


CSV = ("Species,Lat,Long\nAus bus,-10.1,-50.2\nAus cus,-11.3,-49.1\n"
       "Aus dus,-12.4,-48.7\n")


def test_saving_right_after_opening_an_old_project_keeps_its_look(monkeypatch):
    """The Save button takes the settings on the same run in which an old
    project gets its old look (the rc11 review: it took them before)."""
    taken = []
    real = sidebar_points.current_settings

    def spy():
        snap = real()
        taken.append(snap)
        return snap
    monkeypatch.setattr(sidebar_points, "current_settings", spy)
    (ROOT / ".uploads" / "look_rc12.csv").write_text(CSV, encoding="utf-8")
    at = new_app(["look_rc12.csv"], group_mode="species", rule1_look=True)
    assert not at.exception
    assert at.session_state["color::Aus cus"] == "#0072b2"     # old 2nd colour
    # the settings the Save button holds after the run that read the points
    # and gave the old look (in rc11 they lacked the colours on that run)
    snap = taken[-1]
    assert snap["color::Aus bus"] == "#b3262d" and snap["color::Aus cus"] == "#0072b2"
    assert snap["marker::Aus cus"] == "square" and snap["color::Aus dus"] == "#e69f00"


def test_a_png_above_pillows_limit_is_saved(tmp_path, monkeypatch):
    """Pillow's limit lowered for the test: the figure Mapara has just drawn
    is still saved, in RGB with the citation, and the limit comes back."""
    monkeypatch.setattr(Image, "MAX_IMAGE_PIXELS", 1000)
    base = ["--no-relief", "--kml", FIX / "your_species.kml", "--extent", "-57",
            "-41", "-19", "-1", "--data-dir", FIX / "natural_earth", "--dpi", "100",
            "--cache", tmp_path]
    for ext in ("png", "tif"):
        with contextlib.redirect_stdout(io.StringIO()):
            rm.main([str(a) for a in base + ["-o", tmp_path / f"m.{ext}"]])
        assert Image.MAX_IMAGE_PIXELS == 1000
    Image.MAX_IMAGE_PIXELS = None                      # only to read them back
    png, tif = Image.open(tmp_path / "m.png"), Image.open(tmp_path / "m.tif")
    assert png.size[0] * png.size[1] > 1000
    assert png.mode == tif.mode == "RGB" and "Moreira" in png.text["Description"]


def test_png_and_tiff_estimates_count_the_rgb_step():
    plain = memory.export_mb(17, 12, 1200)
    assert memory.export_mb(17, 12, 1200, rgb=True) - plain == pytest.approx(
        (17 / 2.54 * 1200) * (12 / 2.54 * 1200) * memory.RGB_PIXEL / 1e6)
    assert memory.relief_cell_limit() > 0              # unchanged rule

    class A:
        extent, relief, max_quality = (-50, -40, -25, -15), False, False
        width_cm, dpi = 17, 600
    a = A()
    a.output = "x.pdf"
    pdf = memory.export_mb_for(a)
    a.output = "x.tif"
    assert memory.export_mb_for(a) > pdf


def test_pillows_limit_comes_back_after_an_error(monkeypatch):
    """Suggested in the rc12 review: the finally clause restores the limit
    even when Pillow fails while opening the image."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from mapara import render

    def broken(*a, **k):
        raise OSError("simulated")
    monkeypatch.setattr(Image, "MAX_IMAGE_PIXELS", 100)
    monkeypatch.setattr(Image, "open", broken)
    fig = plt.figure(figsize=(1, 1), dpi=50)
    try:
        with pytest.raises(OSError, match="simulated"):
            render.save_figure(fig, ROOT / ".uploads" / "never.png", 50, None)
    finally:
        plt.close(fig)
    assert Image.MAX_IMAGE_PIXELS == 100


def test_an_old_project_saved_at_once_reopens_with_its_look(monkeypatch, tmp_path):
    """Suggested in the rc12 review: open an old project, save it on the
    first run, and open the saved file again: the old look survives the file."""
    import json
    import zipfile
    from mapara.ui import project
    taken = []
    real = sidebar_points.current_settings
    monkeypatch.setattr(sidebar_points, "current_settings",
                        lambda: taken.append(real()) or taken[-1])
    src = ROOT / ".uploads" / "cycle_rc12.csv"
    src.write_text(CSV, encoding="utf-8")
    at = new_app(["cycle_rc12.csv"], group_mode="species", rule1_look=True)
    assert not at.exception
    blob = project.make_project(taken[-1], [src], None)
    meta = json.loads(zipfile.ZipFile(io.BytesIO(blob)).read("project.json"))["meta"]
    assert meta["look_rule"] == 2

    class _Up:
        def getvalue(self):
            return blob

    class _State(dict):
        __getattr__ = dict.get
    s = _State(proj_key="p", p=_Up())
    monkeypatch.setattr(project, "st", type("St", (), {"session_state": s}))
    monkeypatch.setattr(project, "UPLOAD_DIR", tmp_path / "up")
    project.open_project()
    assert "rule1_look" not in s, s.get("style_msg")
    assert s["color::Aus cus"] == "#0072b2" and s["marker::Aus cus"] == "square"


def test_basin_size_labels_and_manual_explain_whole_tributaries():
    """Approved for the 1.0 final (Dec 2026): at level 4 each large Amazon
    tributary is one whole HydroBASINS unit."""
    from mapara.ui.config import BASIN_LEVELS
    assert BASIN_LEVELS[3] == "Large - e.g. whole Amazon or Tocantins-Araguaia (level 3)"
    assert BASIN_LEVELS[4] == "Large sub-basins - e.g. whole Tapajós or Xingu (level 4)"
    pt = (ROOT / "docs/source/manual/build_rev.py").read_text(encoding="utf-8")
    en = (ROOT / "docs/source/manual/en_content2.py").read_text(encoding="utf-8")
    assert "no nível 4 o Tapajós e o Xingu aparecem cada um inteiro" in pt
    assert "at level 4 the Tapajós and the Xingu each appear whole" in en
