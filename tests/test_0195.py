"""0.19.5: KML descriptions, grey locator box, faster data searches."""
import pytest

import relief_map as rm
from conftest import new_app
from mapara import storage


def _kml(tmp_path, desc, extended=""):
    f = tmp_path / "t.kml"
    f.write_text(f'''<?xml version="1.0" encoding="UTF-8"?>
<kml xmlns="http://www.opengis.net/kml/2.2"><Document><name>Portal search</name>
<Placemark><name>MNRJ 1</name><description>{desc}</description>{extended}
<Point><coordinates>-43,-22,0</coordinates></Point></Placemark></Document></kml>''',
                 encoding="utf-8")
    return f


def test_key_value_description_like_the_mnrj_portal(tmp_path):
    f = _kml(tmp_path, "Taxon: Awaous tajasica\nFamily: Gobiidae\nLocality: rio X\n"
                       "Type status: Holotype")
    cols, rows, kind = rm.read_table(f)
    g = rm.guess_columns(cols, rows, kind)
    assert g["species"] == "Taxon" and g["species_is"] == "full"
    assert g["type"] == "Type status" and g["label"] == "[placemark name]"
    assert rows[0]["Taxon"] == "Awaous tajasica"


def test_html_table_description(tmp_path):
    desc = ("&lt;table&gt;&lt;tr&gt;&lt;td&gt;Scientific name&lt;/td&gt;&lt;td&gt;"
            "&lt;i&gt;Aus bus&lt;/i&gt;&lt;/td&gt;&lt;/tr&gt;&lt;/table&gt;")
    cols, rows, _ = rm.read_table(_kml(tmp_path, desc))
    assert rows[0]["Scientific name"] == "Aus bus"


def test_sentences_and_links_are_not_fields(tmp_path):
    cols, rows, _ = rm.read_table(_kml(
        tmp_path, "Collected near the bridge, see http://example.org for details."))
    assert cols == ["[placemark name]", "[folder]", "[document]"]


def test_extended_data_wins_over_description(tmp_path):
    ext = '<ExtendedData><Data name="Taxon"><value>Cus dus</value></Data></ExtendedData>'
    cols, rows, _ = rm.read_table(_kml(tmp_path, "Taxon: Aus bus", ext))
    assert rows[0]["Taxon"] == "Cus dus"


@pytest.mark.usefixtures("clean_app")
def test_greyscale_style_has_a_grey_locator_box():
    at = new_app(["your_species.kml"], show_inset=True)
    at.selectbox(key="style_choice").set_value("builtin:Greyscale for print").run()
    assert at.session_state["point_palette"] == "grey"
    assert at.session_state["preview_ok"]


def test_grey_box_is_passed_to_the_drawing(tmp_path):
    from mapara import layout
    seen = {}
    orig = layout._fill_inset

    def spy(*a, **k):
        seen["colour"] = a[6] if len(a) > 6 else k.get("box_color")
        return orig(*a, **k)
    layout._fill_inset = spy
    try:
        import contextlib
        import io
        from conftest import FIX
        with contextlib.redirect_stdout(io.StringIO()):
            rm.main(["--no-relief", "--kml", str(FIX / "your_species.kml"), "--inset",
                     "auto", "--inset-box-color", "#404040", "--data-dir",
                     str(FIX / "natural_earth"), "--cache", str(tmp_path), "--dpi",
                     "50", "-o", str(tmp_path / "m.png")])
    finally:
        layout._fill_inset = orig
    assert seen["colour"] == "#404040"


def test_searches_skip_the_cache_and_are_remembered(tmp_path):
    (tmp_path / ".relief_cache" / "copernicus").mkdir(parents=True)
    for i in range(50):
        (tmp_path / ".relief_cache" / "copernicus" / f"HydroRIVERS_fake{i}.shp").touch()
    (tmp_path / "hydrosheds").mkdir()
    (tmp_path / "hydrosheds" / "hybas_sa_lev03_v1c.shp").touch()
    found = storage.find_data(tmp_path, "HydroRIVERS*.shp")
    assert found == []                                  # cache never searched
    assert storage.find_data(tmp_path, "hybas_*.shp")
    (tmp_path / "hydrosheds" / "hybas_sa_lev04_v1c.shp").touch()
    assert len(storage.find_data(tmp_path, "hybas_*.shp")) == 1   # remembered
    storage.forget_scan()
    assert len(storage.find_data(tmp_path, "hybas_*.shp")) == 2   # after changes


# ---------------------------------------------------------------- 0.19.6
def test_damaged_copernicus_cache_tile_is_rebuilt(tmp_path):
    """The reviewer's case: a corrupted cached .npy tile no longer stops the map."""
    from conftest import FIX
    from mapara import elevation as elev
    tpl = str(FIX / "cop" / "{name}.tif")
    ext, res = (-49.8, -47.2, -11.7, -9.3), 12 / 3600
    elev.copernicus_grid(ext, res, tmp_path, tpl)
    tiles = list((tmp_path / "copernicus").rglob("*.npy"))
    assert tiles
    for t in tiles:
        t.write_bytes(b"not a numpy array")
    from mapara.geo import _MEM
    _MEM.clear()
    g = elev.copernicus_grid(ext, res, tmp_path, tpl)
    import numpy as np
    assert np.isfinite(g.data).any()


def test_failed_own_elevation_file_is_named(tmp_path):
    import contextlib
    import io
    from conftest import FIX
    bad = tmp_path / "mydem.tif"
    bad.write_bytes(b"this is not a GeoTIFF")
    args = rm.build_parser().parse_args(
        ["--dem", str(bad), "--kml", str(FIX / "your_species.kml"), "--data-dir",
         str(FIX / "natural_earth"), "--cache", str(tmp_path), "--dpi", "50",
         "-o", str(tmp_path / "m.png")])
    with contextlib.redirect_stdout(io.StringIO()) as log:
        info = rm.render(args)
    text = log.getvalue()
    assert (tmp_path / "m.png").exists() and info["relief_failed"]
    assert "mydem.tif" in text and "internet" not in text
    from mapara import provenance as pv
    failed = pv.missing(info)
    assert failed and "mydem.tif" in failed[0]["dataset"]


def test_methods_text_uses_commas_only():
    from mapara import provenance as pv
    srcs = [dict(what="Relief", dataset="Copernicus DEM GLO-90", version="", ref="copernicus"),
            dict(what="Rivers", dataset="HydroRIVERS", version="", ref="hydrosheds"),
            dict(what="Coastline", dataset="Natural Earth", version="", ref="naturalearth",
                 items=["the coastline"]),
            dict(what="Locator map", dataset="Natural Earth", version="", ref="naturalearth")]
    text = pv.methods_text(srcs)
    assert ";" not in text
    assert "(Lehner & Grill, 2013), and the coastline and the locator map from " \
           "Natural Earth." in text


def test_portal_csv_type_category_is_recognised():
    g = rm.guess_columns(["species", "longitude", "latitude", "type_category"],
                         [{"species": "Aus bus", "type_category": "Holotype"}], "csv")
    assert g["type"] == "type_category"


# ---------------------------------------------------------------- 0.19.7
@pytest.mark.parametrize("text,axis,expected", [
    ("22 45 30 S", "y", -22.7583), ("22 45 30S", "y", -22.7583),
    ("22°45'30\"S", "y", -22.7583), ("S 22 45 30", "y", -22.7583),
    ("22d45m30sS", "y", -22.7583), ("22 45 S", "y", -22.75),
    ("47 34 48 W", "x", -47.58), ("47d34m48sW", "x", -47.58)])
def test_dms_with_final_hemisphere_letter(text, axis, expected):
    from mapara.points import parse_coord
    assert round(parse_coord(text, axis), 4) == expected


@pytest.mark.parametrize("text,axis", [("47 34 48 S", "x"), ("22d45m30s", "y")])
def test_wrong_or_unclear_hemisphere_is_refused(text, axis):
    from mapara.points import parse_coord
    with pytest.raises(ValueError):
        parse_coord(text, axis)
