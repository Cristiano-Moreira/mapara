"""0.19.7: relief source and own elevation files, memory safety, Columns
panel, renamed controls, Natural Earth reference, second example."""
import contextlib
import io
import shutil

import numpy as np
import pytest
import rasterio
from rasterio.transform import from_origin

import relief_map as rm
from conftest import FIX, ROOT, new_app
from mapara import elevation as elev


def _tif(path, arr, west=-49.8, north=-9.3, res=0.01, dtype="float32", count=1):
    h, w = arr.shape[-2:]
    with rasterio.open(path, "w", driver="GTiff", height=h, width=w, count=count,
                       dtype=dtype, crs="EPSG:4326",
                       transform=from_origin(west, north, res, res)) as d:
        d.write(arr if count > 1 else arr, *(() if count > 1 else (1,)))
    return path


# ---------------------------------------------------------------- relief source
def test_auto_etopo_failure_names_etopo(tmp_path, monkeypatch):
    """The reviewer's case: Auto picks ETOPO for a large map, ETOPO fails."""
    monkeypatch.setattr(elev, "ETOPO_BASE", (tmp_path / "nowhere").as_uri() + "/")
    with contextlib.redirect_stdout(io.StringIO()) as log:
        info = rm.render(rm.build_parser().parse_args(
            ["--kml", str(FIX / "your_species.kml"), "--extent", "-75", "-35", "-35",
             "5", "--data-dir", str(FIX / "natural_earth"), "--cache", str(tmp_path),
             "--dpi", "40", "-o", str(tmp_path / "m.png")]))
    text = log.getvalue()
    assert info["relief_failed"] and "ETOPO 2022" in text and "Copernicus" not in text
    from mapara import provenance as pv
    assert pv.missing(info)[0]["dataset"] == "ETOPO 2022"


def test_own_file_has_priority_and_builtin_fills_the_rest(tmp_path):
    own = _tif(tmp_path / "own.tif", (np.random.default_rng(1).random((120, 120)) * 400)
               .astype("float32"))
    with contextlib.redirect_stdout(io.StringIO()) as log:
        g = elev.build_dem((-49.8, -47.2, -11.7, -9.3), 0.01, [str(own)],
                           url_template=str(FIX / "cop" / "{name}.tif"),
                           cache_dir=tmp_path / "c")
    assert 0.1 < g.coverage < 0.5 and g.fill == "copernicus"
    assert "cover" in log.getvalue() and "Copernicus" in log.getvalue()


@pytest.mark.parametrize("kind,expected", [("hillshade", "warn"), ("rgb", "refuse"),
                                           ("classes", "warn")])
def test_doubtful_files_warn_and_colour_images_are_refused(tmp_path, kind, expected):
    if kind == "hillshade":
        p = _tif(tmp_path / "viz.hillshade.tif", np.full((40, 40), 128, "uint8"),
                 dtype="uint8")
    elif kind == "rgb":
        p = _tif(tmp_path / "photo.tif", np.zeros((3, 40, 40), "uint8"), dtype="uint8",
                 count=3)
    else:
        p = _tif(tmp_path / "landcover.tif",
                 np.random.default_rng(0).integers(1, 9, (40, 40)).astype("int16"),
                 dtype="int16")
    status, why = elev.looks_like_elevation(p)
    assert status == expected and why


def test_real_elevation_passes_the_check():
    assert elev.looks_like_elevation(FIX / "cris.tif")[0] == "ok"


# ---------------------------------------------------------------- own files in the app
@pytest.fixture
def my_relief(tmp_path, monkeypatch):
    from mapara.ui import own_relief
    d = tmp_path / "my_relief"
    d.mkdir()
    monkeypatch.setattr(own_relief, "MY_RELIEF", d)
    return d


@pytest.mark.usefixtures("clean_app")
def test_my_relief_menu_and_visible_own_file(my_relief):
    shutil.copy(FIX / "cris.tif", my_relief / "cris.tif")
    at = new_app(["your_species.kml"], relief=True, advanced=True,
                 dem_pick=["cris.tif"])
    assert "cris.tif" in at.multiselect(key="dem_pick").options
    assert any("own file: cris.tif" in e.label for e in at.expander)
    assert "own-file relief" in at.session_state["preview_log"] or \
        "Elevation source: files" in at.session_state["preview_log"]


@pytest.mark.usefixtures("clean_app")
def test_missing_own_file_warns_and_offers_the_way_back(tmp_path):
    at = new_app(["your_species.kml"], relief=True, advanced=False,
                 dem_file=str(tmp_path / "gone.tif"))
    assert any("gone.tif" in w.value and "not found" in w.value for w in at.warning)
    [b for b in at.button if b.key == "own_builtin"][0].click().run()
    assert at.session_state["dem_file"] == ""


@pytest.mark.usefixtures("clean_app")
def test_reset_returns_to_builtin_relief():
    at = new_app(["your_species.kml"], dem_file=str(FIX / "cris.tif"),
                 dem_pick=["x.tif"])
    [b for b in at.button if b.label == "Reset"][0].click().run()
    assert at.session_state["dem_file"] == "" and at.session_state["dem_pick"] == []


# ---------------------------------------------------------------- memory
def test_relief_image_is_8bit_and_blocks_do_not_show():
    from mapara.geo import Grid
    from mapara.relief import _shaded_relief
    g = Grid(-54, -50, -12, -8, 0.02)
    with rasterio.open(FIX / "cris.tif") as s:
        g.paste(s)
    one = _shaded_relief(g, "regional", 2.0, 1.0, rows=10_000)
    many = _shaded_relief(g, "regional", 2.0, 1.0, rows=37)
    assert one.dtype == np.uint8 and np.array_equal(one, many)


def test_memory_estimate_matches_measurements():
    from mapara import memory
    assert 2400 < memory.export_mb(17, 31.9, 1200) < 3100      # measured 2745 MB
    assert 700 < memory.export_mb(17, 31.9, 600) < 1100        # measured 831 MB


@pytest.mark.usefixtures("clean_app")
def test_too_large_export_is_announced_first(monkeypatch):
    from mapara import memory
    monkeypatch.setattr(memory, "safe_mb", lambda: 100.0)
    at = new_app(["your_species.kml"], relief=True)
    assert any("GB of memory" in w.value for w in at.warning)
    assert [b for b in at.button if b.label == "Create file"][0].disabled
    at.checkbox(key="mem_anyway").check().run()
    assert not [b for b in at.button if b.label == "Create file"][0].disabled


@pytest.mark.usefixtures("clean_app")
def test_tiff_is_compressed_and_export_kept_on_disk_only():
    from PIL import Image
    at = new_app(["your_species.kml"], export_fmt="tif", export_dpi=300)
    [b for b in at.button if b.label == "Create file"][0].click().run()
    exp = at.session_state["export"]
    assert "data" not in exp and exp["path"].endswith(".tif")
    assert Image.open(exp["path"]).info.get("compression") == "tiff_lzw"


# ---------------------------------------------------------------- interface
@pytest.mark.usefixtures("clean_app")
def test_columns_panel_shows_the_columns_in_use():
    at = new_app(["south_america_beetles.csv"])
    shown = {s.key.split("::")[2]: s.value for s in at.selectbox
             if (s.key or "").startswith("col::")}
    assert shown["lon"] != "—" and shown["lat"] != "—" and shown["species"] != "—"


@pytest.mark.usefixtures("clean_app")
def test_clear_hand_picked_colours_only_when_needed():
    at = new_app(["south_america_beetles.csv"], group_mode="species")
    btn = [b for b in at.button if b.label == "Clear hand-picked colours"][0]
    assert btn.disabled
    at = new_app(["south_america_beetles.csv"], group_mode="species",
                 **{"color::Eleusis andina": "#123456"})
    assert not [b for b in at.button if b.label == "Clear hand-picked colours"][0].disabled


def test_greyscale_names():
    from mapara.ui.texts import T
    assert T["palette_opts"]["grey"] == "greyscale"
    assert T["preset_names"]["grey"] == "greyscale"


def test_natural_earth_dataset_reference():
    from mapara import provenance as pv
    ref = pv.references([dict(ref="naturalearth", version="release 5.1.2",
                              dataset="Natural Earth", what="Coastline")])[-1]
    assert ref.startswith("Natural Earth. Free vector and raster map data, version "
                          "5.1.2. https://www.naturalearthdata.com (accessed ")


@pytest.mark.usefixtures("clean_app")
def test_second_example_two_species():
    at = new_app()
    [b for b in at.button if b.label == "Try with two species (KML)"][0].click().run()
    assert sorted(at.session_state["points_df"]["Species"].unique()) == \
        ["Scleromystax barbatus", "Scleromystax prionotos"]
    assert (ROOT / "mapara" / "examples" / "Scleromystax_RJ.kml").exists()
