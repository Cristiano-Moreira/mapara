"""Tests for 1.0.0rc11, smaller findings of the November 2026 audit: old Mac
CSV files, KML placemarks read one by one, repeated column names, pinned
pandas and pillow, a fixed JRC release, no usage statistics, RGB images."""
import contextlib
import io
import tomllib

from PIL import Image

import relief_map as rm
from conftest import FIX, ROOT, new_app
from mapara import openwater
from mapara.points import read_csv, read_kml, read_table

KML = """<?xml version="1.0" encoding="UTF-8"?>
<kml xmlns="http://www.opengis.net/kml/2.2"><Document><name>k</name>
<Placemark><name>good</name><Point><coordinates>-47.5,-3.2,0</coordinates></Point></Placemark>
<Placemark><name>bad</name><Point><coordinates>-47.5;-3.2</coordinates></Point></Placemark>
<Placemark><name>equator</name><Point><coordinates>-50.1,0.00003</coordinates></Point></Placemark>
<Placemark><name>far</name><Point><coordinates>-200,10</coordinates></Point></Placemark>
</Document></kml>"""


def test_old_mac_line_endings_are_read(tmp_path):
    f = tmp_path / "mac.csv"
    f.write_bytes(b"species;lat;lon\rAus bus;-10,5;-50\rAus cus;-11;-51\r")
    cols, rows, _ = read_table(f)
    assert cols == ["species", "lat", "lon"] and len(rows) == 2
    with contextlib.redirect_stdout(io.StringIO()):
        assert len(read_csv(f)) == 2


def test_one_bad_placemark_leaves_out_only_itself(tmp_path):
    f = tmp_path / "k.kml"
    f.write_text(KML, encoding="utf-8")
    _, rows, _ = read_table(f)
    assert [r.get("_problem") is None for r in rows] == [True, False, True, False]
    assert "-47.5;-3.2" in rows[1]["_problem"] and "outside" in rows[3]["_problem"]
    with contextlib.redirect_stdout(io.StringIO()) as out:
        pts = read_kml(f)
    assert [p[2] for p in pts] == ["good", "equator"]
    assert out.getvalue().count("WARNING") == 2


def test_in_the_app_a_point_near_the_equator_is_kept():
    (ROOT / ".uploads" / "kml_rc11.kml").write_text(KML, encoding="utf-8")
    at = new_app(["kml_rc11.kml"])
    assert not at.exception
    names = list(at.session_state["points_df"]["Name"])
    assert names == ["good", "equator"]


def test_repeated_column_names_are_reported():
    (ROOT / ".uploads" / "twice_rc11.csv").write_text(
        "species,lat,lon,lat\nAus bus,-10,-50,-12\n", encoding="utf-8")
    at = new_app(["twice_rc11.csv"])
    text = " ".join(e.value for e in at.expander if hasattr(e, "value")) + \
        " ".join(m.value for m in at.markdown)
    assert "more than one column is called 'lat'" in text


def test_pandas_and_pillow_are_pinned_and_checked():
    pins = (ROOT / "requirements.txt").read_text()
    assert "\npandas==" in pins and "\npillow==" in pins
    flexible = (ROOT / "requirements-flexible.txt").read_text()
    assert "\npandas>=" in flexible and "\npillow>=" in flexible
    for f in ("Instalar.bat", "Instalar.command"):
        assert "numpy, pandas, PIL" in (ROOT / f).read_text()


def test_the_jrc_release_is_fixed():
    assert "/VER5-0/" in openwater.BASE and "LATEST" not in openwater.BASE


def test_no_usage_statistics_however_started():
    cfg = tomllib.loads((ROOT / ".streamlit" / "config.toml").read_text())
    assert cfg["browser"]["gatherUsageStats"] is False


def test_png_and_tiff_are_rgb_with_the_citation(tmp_path):
    base = ["--no-relief", "--kml", FIX / "your_species.kml", "--extent", "-57",
            "-41", "-19", "-1", "--data-dir", FIX / "natural_earth", "--dpi", "150",
            "--cache", tmp_path]
    for ext in ("png", "tif"):
        with contextlib.redirect_stdout(io.StringIO()):
            rm.main([str(a) for a in base + ["-o", tmp_path / f"m.{ext}"]])
    png, tif = Image.open(tmp_path / "m.png"), Image.open(tmp_path / "m.tif")
    assert png.mode == tif.mode == "RGB"
    assert round(png.info["dpi"][0]) == round(tif.info["dpi"][0]) == 150
    assert "Moreira" in png.text["Description"] and "Mapar" in png.text["Software"]
    assert "Moreira" in tif.tag_v2.get(270)
    assert tif.info.get("compression") == "tiff_lzw"
    assert png.size == tif.size and png.getpixel((0, 0)) == (255, 255, 255)
