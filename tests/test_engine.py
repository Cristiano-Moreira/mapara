"""Tests of the map engine (no interface)."""
import io
import contextlib


import numpy as np
import pytest
import rasterio
from PIL import Image

import relief_map as rm
from conftest import FIX


def run_cli(*args):
    with contextlib.redirect_stdout(io.StringIO()) as out:
        rm.main([str(a) for a in args])
    return out.getvalue()


# ---------------------------------------------------------------- reading
@pytest.mark.parametrize("text,value", [
    ("-47.58", -47.58), ("-47,58", -47.58), ("47°34'48\"W", -47.58),
    ("47 34 48 W", -47.58), ("47°34.8'W", -47.58), ("7°26'S", -7.4333),
    ("7 26 O", -7.4333), ("12.5", 12.5)])
def test_parse_coord(text, value):
    axis = "y" if text.rstrip().upper().endswith(("S", "N")) else "x"
    assert rm.parse_coord(text, axis) == pytest.approx(value, abs=1e-4)


@pytest.mark.parametrize("text,is_type", [
    ("Holotype", True), ("holótipo", True), ("loc tipo", True),
    ("localidade-tipo", True), ("type locality", True), ("Lectotype", True),
    ("tipo", True), ("parátipo", False), ("paratype", False),
    ("topótipo", False), ("Rio Tipoia", False)])
def test_type_locality(text, is_type):
    assert rm.is_type_locality(text, []) is is_type


def test_read_beetles_columns():
    cols, rows, kind = rm.read_table(FIX / "south_america_beetles.csv")
    assert kind == "csv" and len(rows) == 50
    g = rm.guess_columns(cols, rows, kind)
    assert g == {"lon": "Longitude", "lat": "Latitude", "genus": "Genus",
                 "species": "Species", "species_is": "epithet"}


def test_read_kml():
    cols, rows, kind = rm.read_table(FIX / "your_species.kml")
    assert kind == "kml" and len(rows) == 33
    assert sum(r["_type"] for r in rows) == 1
    assert rm.guess_columns(cols, rows, kind)["label"] == "[placemark name]"


def test_darwin_core(tmp_path):
    f = tmp_path / "dc.csv"
    f.write_text("scientificName;decimalLongitude;decimalLatitude;typeStatus;"
                 "catalogNumber\nEleusis andina;-50,5;-8,2;holotype;MNRJ 1\n",
                 encoding="utf-8")
    cols, rows, kind = rm.read_table(f)
    g = rm.guess_columns(cols, rows, kind)
    assert g["species"] == "scientificName" and g["species_is"] == "full"
    assert g["type"] == "typeStatus" and g["label"] == "catalogNumber"


def test_ansi_csv(tmp_path):
    f = tmp_path / "ansi.csv"
    f.write_bytes("especie;longitude;latitude\nHyphessobrycon sp. n.;-50,5;-8\n"
                  .encode("cp1252"))
    cols, rows, kind = rm.read_table(f)
    assert rows[0]["especie"].startswith("Hyphessobrycon")


def test_taxon_label():
    assert rm.taxon_label("Eleusis andina") == r"$\mathit{Eleusis}$ $\mathit{andina}$"
    assert "sp." in rm.taxon_label("Eleusis sp.")
    assert rm.taxon_label("(no species name)") == "(no species name)"


def test_nice_interval():
    assert rm.nice_interval(48, 17) == 10
    assert rm.nice_interval(48, 8) == 20
    assert rm.nice_interval(8, 17) == 2


# ---------------------------------------------------------------- elevation
def test_copernicus_tiles_match_direct_read(tmp_path):
    ext = (-49.8, -47.2, -11.7, -9.3)
    res = 12 / 3600
    g = rm.copernicus_grid(ext, res, tmp_path, str(FIX / "cop" / "{name}.tif"))
    ref = rm.Grid(*ext, res)
    for f in (FIX / "cop").glob("*.tif"):
        with rasterio.open(f) as s:
            ref.paste(s)
    assert np.array_equal(np.isnan(g.data), np.isnan(ref.data))
    assert np.nanmean(np.abs(g.data - ref.data)) < 0.5      # int16 rounding
    # the sea tile is remembered as missing
    assert any((tmp_path / "copernicus" / "missing").iterdir())


def test_etopo_local(tmp_path, monkeypatch):
    import mapara.elevation as elev
    monkeypatch.setattr(elev, "ETOPO_BASE", (FIX / 'etopo_src').as_uri() + "/")
    g = rm.etopo_grid((-58, -38, -25, -3), 60 / 3600, tmp_path)
    assert np.nanmin(g.data) < 0 < np.nanmax(g.data)


def test_elevation_source_rule():
    assert rm.elevation_source((-50, -38, -20, -8), "auto", 10.0) == "copernicus"
    assert rm.elevation_source((-60, -40, -20, -8), "auto", 16.0) == "etopo"


# ---------------------------------------------------------------- water
def test_rivers_index_matches_direct_read(tmp_path):
    import pyogrio.raw
    lines, _ = rm.load_rivers(FIX, (-50, -44, -15, -8), 2000, tmp_path)
    res = pyogrio.raw.read(str(FIX / "HydroRIVERS_v10_test.shp"),
                           columns=["UPLAND_SKM"], bbox=(-50, -15, -44, -8),
                           where="UPLAND_SKM >= 2000")
    assert len(lines) == len(res[-2])


def test_lakes_index(tmp_path):
    import pyogrio.raw
    g = rm.load_lakes(str(FIX / "lakes"), (-50, -46, -10, -4), 20,
                      str(FIX / "natural_earth"), tmp_path)
    res = pyogrio.raw.read(str(FIX / "lakes" / "HydroLAKES_polys_v10.shp"),
                           columns=["Lake_area"], bbox=(-50, -10, -46, -4),
                           where="Lake_area >= 20")
    assert len(g) == len(res[-2])


def test_basins_for_points():
    g = rm.basins_for_points(FIX / "basins", 3, [(-49, -8, "", False, "a")])
    assert g is not None


# ---------------------------------------------------------------- whole maps
BASE = ["--no-relief", "--kml", FIX / "your_species.kml", "--extent", "-57", "-41",
        "-19", "-1", "--data-dir", FIX / "natural_earth", "--dpi", "100"]


@pytest.mark.parametrize("width", [8, 12, 17])
def test_final_width_is_the_chosen_width(tmp_path, width):
    out = tmp_path / "w.png"
    run_cli(*BASE, "--width-cm", width, "--cache", tmp_path, "-o", out)
    assert Image.open(out).width / 100 * 2.54 == pytest.approx(width, abs=0.05)


def test_full_map_with_everything(tmp_path):
    out = tmp_path / "full.png"
    log = run_cli("--dem", FIX / "cris.tif", "--kml", FIX / "your_species.kml",
                  FIX / "sp2.kml", "--rivers", FIX, "--lakes", FIX / "lakes",
                  "--borders", "both", "--inset", "auto", "--basins", FIX / "basins",
                  "--basin-shade", "0.3", "--basin-outline", "--scalebar",
                  "--north-arrow", "--point-names", "all", "--gridlines",
                  "--data-dir", FIX / "natural_earth", "--cache", tmp_path,
                  "--dpi", "80", "-o", out)
    assert out.exists()
    for word in ("Inset placed", "Legend placed", "Scale bar placed", "Basins"):
        assert word in log


def test_citation_metadata(tmp_path):
    for ext in ("png", "pdf", "svg", "tif"):
        out = tmp_path / f"m.{ext}"
        run_cli(*BASE, "--cache", tmp_path, "-o", out)
    assert "Moreira" in Image.open(tmp_path / "m.png").text["Description"]
    assert "Moreira" in Image.open(tmp_path / "m.tif").tag_v2.get(270)
    assert "Moreira" in (tmp_path / "m.svg").read_text()
    from pypdf import PdfReader
    assert "Moreira" in PdfReader(tmp_path / "m.pdf").metadata["/Subject"]


def test_empty_legend_names_do_not_merge_groups(tmp_path):
    out = tmp_path / "e.png"
    base = [a for a in BASE]
    base[base.index("--kml") + 1:base.index("--kml") + 2] = [FIX / "your_species.kml",
                                                             FIX / "sp2.kml"]
    log = run_cli(*base, "--labels", " ", " ",
                  "--legend", "always", "--cache", tmp_path, "-o", out)
    assert log.count("Group '") == 2


def test_narrow_figure_scales_elements(tmp_path):
    log = run_cli(*BASE, "--width-cm", "8", "--cache", tmp_path,
                  "-o", tmp_path / "n.png")
    assert "Narrow figure" in log


def test_style_file_round_trip(tmp_path):
    style = tmp_path / "s.json"
    run_cli(*BASE, "--borders", "states", "--interval", "2", "--cache", tmp_path,
            "--save-style", style, "-o", tmp_path / "a.png")
    log = run_cli("--style", style, "--kml", FIX / "your_species.kml",
                  "--cache", tmp_path, "-o", tmp_path / "b.png")
    assert "Loaded style" in log


def test_basins_with_unreadable_sbn_index(tmp_path):
    """HydroBASINS copies with an ESRI .sbn index GDAL cannot read still work."""
    import shutil
    d = tmp_path / "basins"
    shutil.copytree(FIX / "basins", d)
    (d / "hybas_sa_lev03_v1c.sbn").write_bytes(b"\x00\x00\x27\x0a" + b"\x07" * 400)
    (d / "hybas_sa_lev03_v1c.sbx").write_bytes(b"\x00\x00\x27\x0a" + b"\x07" * 200)
    pts = [(-49, -8, "", False, "a")]
    assert rm.basins_for_points(d, 3, pts) is not None


def test_two_maps_drawn_at_the_same_time(tmp_path):
    """Two maps drawn in parallel (e.g. two browser tabs) must not interfere:
    this is what caused "'FigureCanvasBase' object has no attribute
    'get_renderer'"."""
    import threading
    errors = []

    def one(i):
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                rm.main([*[str(a) for a in BASE], "--width-cm", str(8 + i),
                         "--cache", str(tmp_path), "-o", str(tmp_path / f"t{i}.png")])
        except Exception as exc:  # noqa: BLE001
            errors.append(repr(exc))
    threads = [threading.Thread(target=one, args=(i,)) for i in range(4)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert not errors
    assert all((tmp_path / f"t{i}.png").exists() for i in range(4))


def test_north_arrow_styles(tmp_path):
    for style in ("fish", "classic"):
        out = tmp_path / f"{style}.png"
        run_cli(*BASE, "--north-arrow", "--north-style", style, "--cache", tmp_path,
                "-o", out)
        assert out.exists()
    a = Image.open(tmp_path / "fish.png")
    b = Image.open(tmp_path / "classic.png")
    assert a.tobytes() != b.tobytes()


# ------------------------------------------------------------------ v0.17 fixes
@pytest.mark.parametrize("text,axis", [
    ("−47.5", "x"),            # Unicode minus is a minus
])
def test_unicode_minus(text, axis):
    assert rm.parse_coord(text, axis) == -47.5


@pytest.mark.parametrize("text,axis,why", [
    ("47 90 W", "x", "60 or more"), ("47 W", "y", "longitude letter"),
    ("-47 E", "x", "contradicts"), ("47 30 00 15 W", "x", "cannot read"),
    ("nan", "x", "cannot read"), ("inf", "y", "cannot read"),
    ("95", "y", "outside"), ("47.5 30 W", "x", "decimal degrees followed"),
    ("S 7 N", "y", "two hemisphere")])
def test_doubtful_coordinates_are_refused(text, axis, why):
    with pytest.raises(ValueError, match=why):
        rm.parse_coord(text, axis)


@pytest.mark.parametrize("text,value", [
    ("S 7 26", -7.4333), ("7 26 L", 7.4333), ("47°34′48″W", -47.58), ("W47.5", -47.5)])
def test_more_valid_coordinates(text, value):
    axis = "y" if "S" in text else "x"
    assert rm.parse_coord(text, axis) == pytest.approx(value, abs=1e-4)


@pytest.mark.parametrize("text,is_type", [
    ("paralectotype", False), ("not holotype", False), ("não holótipo", False),
    ("syntype", True), ("síntipo", True), ("neótipo", True), ("topotypes", False)])
def test_type_status_words(text, is_type):
    assert rm.is_type_locality(text, []) is is_type


def test_malformed_csv_row_does_not_crash(tmp_path):
    f = tmp_path / "bad.csv"
    f.write_text("species,longitude,latitude\nA b,-50,-10\nA b,-51,-11,extra\n")
    cols, rows, kind = rm.read_table(f)
    assert "_problem" in rows[1] and "_problem" not in rows[0]


def test_fractional_ticks_have_distinct_labels():
    from mapara.layout import dms_formatter
    f = dms_formatter("x", "deg")
    labels = [f(v, None) for v in (-47.25, -47.5, -47.75, -48.0)]
    assert len(set(labels)) == 4 and labels[-1] == "48°W"


def test_single_point_gets_a_map_area(tmp_path):
    out = tmp_path / "one.png"
    f = tmp_path / "one.csv"
    f.write_text("species,longitude,latitude\nA b,-47,-7\n")
    run_cli("--no-relief", "--csv", f, "--margin", "0", "--data-dir",
            FIX / "natural_earth", "--cache", tmp_path, "--dpi", "60", "-o", out)
    assert out.exists()


def test_inverted_area_is_refused(tmp_path):
    with pytest.raises(ValueError, match="empty or inverted"):
        run_cli("--no-relief", "--extent", "-40", "-50", "-10", "-5", "--data-dir",
                FIX / "natural_earth", "--cache", tmp_path, "-o", tmp_path / "x.png")


def test_elevation_file_in_utm_is_reprojected(tmp_path):
    import rasterio
    from rasterio.transform import from_origin
    from mapara.elevation import build_dem
    f = tmp_path / "utm.tif"
    with rasterio.open(f, "w", driver="GTiff", height=200, width=200, count=1,
                       dtype="float32", crs="EPSG:32722",
                       transform=from_origin(450000, 8950000, 500, 500)) as d:
        d.write(np.full((200, 200), 300, "float32"), 1)
    g = build_dem((-51.6, -50.5, -9.9, -9.1), 0.005, [str(f)], cache_dir=tmp_path,
                  source="auto", pixel_arcsec=10)
    assert np.isfinite(g.data).sum() > 1000 and np.nanmean(g.data) == pytest.approx(300)
    nocrs = tmp_path / "nocrs.tif"
    with rasterio.open(nocrs, "w", driver="GTiff", height=10, width=10, count=1,
                       dtype="float32", transform=from_origin(-51, -9, 0.1, 0.1)) as d:
        d.write(np.ones((10, 10), "float32"), 1)
    with pytest.raises(ValueError, match="no coordinate system"):
        build_dem((-51, -50, -10, -9), 0.01, [str(nocrs)], cache_dir=tmp_path,
                  source="auto", pixel_arcsec=10)


def test_region_of_the_map_is_used(tmp_path):
    """With South America and Africa installed, each map uses its own region."""
    import shutil
    import struct
    from mapara import water
    for reg in ("af", "sa"):
        for ext in ("shp", "shx", "dbf", "prj"):
            shutil.copy(FIX / f"HydroRIVERS_v10_test.{ext}",
                        tmp_path / f"HydroRIVERS_v10_{reg}.{ext}")
    f = tmp_path / "HydroRIVERS_v10_af.shp"
    b = bytearray(f.read_bytes())
    x0, y0, x1, y1 = struct.unpack("<4d", b[36:68])
    b[36:68] = struct.pack("<4d", x0 + 100, y0, x1 + 100, y1)
    f.write_bytes(bytes(b))
    assert [p.name for p in water.rivers_files(tmp_path, (-50, -44, -15, -8))] == \
        ["HydroRIVERS_v10_sa.shp"]


def test_merged_relief_sea_floor_is_sea():
    from mapara.geo import Grid
    from mapara.relief import shaded_relief
    colours = []
    for src in ("etopo", "merged"):
        g = Grid(-40, -39, -10, -9, 0.01)
        g.data[:] = -100
        g.source = src
        colours.append(shaded_relief(g, "regional", 2.0, 1.0)[50, 50])
    assert np.allclose(colours[0], colours[1])


def test_open_water_keeps_narrow_permanent_channel(tmp_path):
    """Threshold applied at the original resolution: a permanent channel one
    pixel wide survives, a seasonal floodplain does not at 50%."""
    import rasterio
    from rasterio.transform import from_origin
    from mapara import openwater as ow
    a = np.zeros((400, 400), "uint8")
    a[:, 101] = 100          # one pixel wide, always water
    a[:, 200:240] = 30       # seasonal
    tif = tmp_path / "t.tif"
    with rasterio.open(tif, "w", driver="GTiff", height=400, width=400, count=1,
                       dtype="uint8", crs="EPSG:4326",
                       transform=from_origin(-60, 0, 0.00025, 0.00025)) as d:
        d.write(a, 1)
    out = ow.reduce_tile(tif, tmp_path / "t.npz")
    z = np.load(out)
    assert z["p50"][:, 25].max() > 0          # channel kept as a share of its cell
    assert z["p50"][:, 50:60].max() == 0      # seasonal water excluded at 50 %
    assert z["p25"][:, 50:60].max() == 255    # ... and included at 25 %


def test_plain_map_is_fast(tmp_path):
    """Large outlines (land, lakes, basins) must not slow the map down."""
    import time
    args = [*BASE, "--cache", tmp_path, "-o", tmp_path / "f.png"]
    run_cli(*args)
    t = time.time()
    run_cli(*args)
    # generous since 1.0.0rc11 (audit): a slow shared test machine, mostly on
    # Windows, must not fail it. The slow drawing it guards against took far longer.
    assert time.time() - t < 8
