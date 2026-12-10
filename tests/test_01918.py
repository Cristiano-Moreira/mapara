"""Tests for 0.19.18 (internal corrections from the code review of 0.19.15).
Tests named after a defect reproduce it and failed with 0.19.17. The
comparisons with 0.19.17's own code (hidden points, open water) check that
a faster or lighter version gives exactly the same results."""
import os
from pathlib import Path

import numpy as np
import pytest


# ------------------------------------------------ own relief replaced in place
def _tif(path, value, size=40, extent=(-50.0, -49.0, -11.0, -10.0)):
    import rasterio
    from rasterio.transform import from_bounds
    w, e, s, n = extent
    data = np.full((size, size), value, dtype="float32")
    with rasterio.open(path, "w", driver="GTiff", width=size, height=size, count=1,
                       dtype="float32", crs="EPSG:4326",
                       transform=from_bounds(w, s, e, n, size, size)) as dst:
        dst.write(data, 1)


EXT = (-49.9, -49.1, -10.9, -10.1)


def test_replaced_elevation_file_is_read_again(tmp_path):
    """Reviewer's case: 100 m file, replaced by a 900 m file at the same path.
    Before, the second call returned the cached 100 m grid."""
    from mapara.elevation import build_dem
    f = tmp_path / "own.tif"
    _tif(f, 100)
    g1 = build_dem(EXT, 0.02, [str(f)], cache_dir=tmp_path)
    assert np.nanmean(g1.data) == pytest.approx(100)
    _tif(f, 900)
    st = f.stat()
    os.utime(f, ns=(st.st_atime_ns, st.st_mtime_ns + 5_000_000))   # coarse clocks
    g2 = build_dem(EXT, 0.02, [str(f)], cache_dir=tmp_path)
    assert np.nanmean(g2.data) == pytest.approx(900)


def test_the_grid_names_the_file_it_was_read_from(tmp_path):
    """The record must describe the relief drawn: the grid keeps the SHA-256
    of the content it was built from, and a new file gives a new grid."""
    from mapara.elevation import build_dem
    from mapara.geo import sha256_of
    f = tmp_path / "own.tif"
    _tif(f, 100)
    g1 = build_dem(EXT, 0.02, [str(f)], cache_dir=tmp_path)
    old = sha256_of(f)
    assert g1.files == [("own.tif", old)]
    _tif(f, 900)
    st = f.stat()
    os.utime(f, ns=(st.st_atime_ns, st.st_mtime_ns + 5_000_000))
    g2 = build_dem(EXT, 0.02, [str(f)], cache_dir=tmp_path)
    assert g2.files == [("own.tif", sha256_of(f))] and g2.files != g1.files
    assert np.nanmean(g2.data) == pytest.approx(900)


def test_record_uses_the_grid_hash_not_the_current_file(tmp_path):
    from types import SimpleNamespace
    from mapara.render import _record_relief
    used = []
    g = SimpleNamespace(files=[("own.tif", "a" * 64)], coverage=1.0, fill=None,
                        fill_failed=None)
    c = SimpleNamespace(args=SimpleNamespace(dem=[str(tmp_path / "gone.tif")]),
                        grid=g, use=lambda *a, **k: used.append(a))
    _record_relief(c, "files")                 # the file no longer exists
    assert "sha256 aaaaaaaaaaaa" in used[0][2]


def test_shaded_relief_is_never_reused_for_another_grid(monkeypatch):
    """Before, the relief cache used id(grid), which Python may give again to
    a new grid once the old one is gone. Here every object gets the same id,
    as after such a reuse: a new grid of another content, same size and
    place, must still get its own shading."""
    from mapara import relief
    from mapara.geo import Grid
    monkeypatch.setattr(relief, "id", lambda obj: 12345, raising=False)
    preset = next(iter(relief.PRESETS))
    rng = np.random.default_rng(1)

    def grid(level):
        g = Grid(-50, -49, -11, -10, 0.02)
        g.data[:] = (level + rng.uniform(0, 400, g.data.shape)).astype("float32")
        return g
    a, b = grid(100), grid(2000)
    first = np.array(relief.shaded_relief(a, preset, 1.0), copy=True)
    second = np.asarray(relief.shaded_relief(b, preset, 1.0))
    assert not np.array_equal(first, second)
    assert np.array_equal(second, np.asarray(relief.shaded_relief(b, preset, 1.0)))


def test_elevation_hash_is_computed_once_per_file_version(tmp_path, monkeypatch):
    from mapara import geo
    f = tmp_path / "own.tif"
    _tif(f, 100)
    calls = []
    real = geo.sha256_of
    monkeypatch.setattr(geo, "sha256_of", lambda p: calls.append(p) or real(p))
    h = [geo.file_sha256(f) for _ in range(3)]
    assert len(calls) == 1 and len(set(h)) == 1
    _tif(f, 900)
    st = f.stat()
    os.utime(f, ns=(st.st_atime_ns, st.st_mtime_ns + 5_000_000))
    assert geo.file_sha256(f) != h[0] and len(calls) == 2


def test_opening_a_project_reads_the_file_again(tmp_path, monkeypatch):
    """At the critical point (finding the file a project needs) the content is
    hashed afresh, never taken from the remembered value."""
    from mapara import geo
    from mapara.ui import project
    f = tmp_path / "own.tif"
    _tif(f, 100)
    project._sha(f)
    calls = []
    real = geo.sha256_of
    monkeypatch.setattr(geo, "sha256_of", lambda p: calls.append(p) or real(p))
    project._sha(f)
    assert calls == []
    project._sha(f, fresh=True)
    assert len(calls) == 1


def test_opening_a_project_after_a_same_size_same_date_swap(tmp_path, monkeypatch):
    """Review of 0.19.18, finding 2: the 100 m file is drawn, then replaced by
    a 900 m file of the same size with its date put back. Opening a project
    that needs the 900 m file finds it, then the pending-file check and the
    relief must agree with it (before, the check named the file as missing
    and the relief stayed at 100 m)."""
    from types import SimpleNamespace
    from mapara.elevation import build_dem
    from mapara.geo import file_id, sha256_of
    from mapara.ui import own_relief, project
    f = tmp_path / "own.tif"
    _tif(f, 100)
    assert np.nanmean(build_dem(EXT, 0.02, [str(f)], cache_dir=tmp_path).data) == \
        pytest.approx(100)
    project._sha(f)                                   # remembered, as on redraws
    st0 = f.stat()
    _tif(f, 900)
    if f.stat().st_size != st0.st_size:
        pytest.skip("the two test files differ in size here")
    os.utime(f, ns=(st0.st_atime_ns, st0.st_mtime_ns))
    ident = file_id(f)
    need = [{"name": "own.tif", "sha256": sha256_of(f)}]
    state = {"dem_file": str(f), "dem_pick": [], "data_ver": 3}
    project.apply_project(state, {}, {}, {"dem": need})
    assert state["dem_file"] == str(f)                # recognised
    assert state["data_ver"] == 4                     # the map is drawn again
    assert file_id(f) == ident                        # same size and date
    monkeypatch.setattr(project, "st", SimpleNamespace(
        session_state={"dem_required": need}))
    monkeypatch.setattr(own_relief, "wanted", lambda: [f])
    assert project.dem_problem() is None              # no contradiction
    g = build_dem(EXT, 0.02, [str(f)], cache_dir=tmp_path)
    assert np.nanmean(g.data) == pytest.approx(900)
    assert g.files == [("own.tif", need[0]["sha256"])]


# --------------------------------------------------- lakes removed and reinstalled
def _lakes(folder, x0):
    """A prepared HydroLAKES copy with one lake between longitudes x0 and x0+0.1."""
    import shapely
    from mapara import storage
    d = storage.prepared_root(folder) / "HydroLAKES_v10_sa"
    d.mkdir(parents=True, exist_ok=True)
    poly = shapely.box(x0, 0.1, x0 + 0.1, 0.2)
    np.savez_compressed(d / "lakes.npz", wkb=np.array([shapely.to_wkb(poly)], object),
                        bbox=np.array([[x0, 0.1, x0 + 0.1, 0.2]], "f4"),
                        area=np.array([100.0], "f4"))
    storage._write_info(d, dataset="HydroLAKES", version="v1.0", region="sa",
                        source="HydroLAKES_polys_v10.shp", source_sha256="x",
                        bounds=[-180, -60, 180, 15], lakes=1, all_lakes=True)
    return d


def _west(folder, tmp_path):
    import shapely
    from mapara.water import load_lakes_used
    g, info = load_lakes_used(str(folder), (0.0, 1.0, 0.0, 1.0), 0.0, None, tmp_path)
    assert info["loaded"] and len(g) == 1
    return round(float(shapely.bounds(g)[0][0]), 3)


def test_lakes_removed_and_reinstalled_are_read_again(tmp_path):
    """Reviewer's case: a lake at 0.1-0.2 removed by Mapará's own Remove and a
    new copy at 0.7-0.8 written in the same place. Before, the old lake came
    back from memory."""
    from mapara import storage
    folder = tmp_path / "data"
    d = _lakes(folder, 0.1)
    assert _west(folder, tmp_path) == 0.1
    storage.remove_files([d / "lakes.npz", d / "info.json", d / "done"], folder,
                         tmp_path / "cache", tmp_path)
    _lakes(folder, 0.7)
    assert _west(folder, tmp_path) == 0.7


def test_same_size_and_date_is_caught_by_mapara_invalidation(tmp_path):
    """A file replaced keeping its size and date escapes the identity check;
    when Mapará itself prepares or removes data, the cache is dropped anyway."""
    from mapara import storage
    folder = tmp_path / "data"
    d = _lakes(folder, 0.1)
    assert _west(folder, tmp_path) == 0.1
    st = (d / "lakes.npz").stat()
    _lakes(folder, 0.7)
    os.utime(d / "lakes.npz", ns=(st.st_atime_ns, st.st_mtime_ns))
    if (d / "lakes.npz").stat().st_size == st.st_size:
        assert _west(folder, tmp_path) == 0.1        # identity alone can't tell
    storage.forget_scan(d)                           # what install/prepare call
    assert _west(folder, tmp_path) == 0.7


def test_forget_drops_only_layers_from_that_folder(tmp_path):
    from mapara.geo import _MEM, file_id, forget, memo
    a, b = tmp_path / "a" / "x.npz", tmp_path / "b" / "y.npz"
    memo("t_forget", (file_id(a), 1), 4, lambda: 1)
    memo("t_forget", (file_id(b), 1), 4, lambda: 2)
    assert forget(tmp_path / "a") == 1
    assert list(_MEM["t_forget"]) == [(file_id(b), 1)]


# ------------------------------------------------------- symbols over other points
def _old_hidden(pts, xy, order, size, star_scale, over):
    """hidden_points exactly as in 0.19.17 (the reference: results must match)."""
    from scipy.spatial import cKDTree
    from mapara.render import STAR_CORE
    reach = max(max(size.values()) / 2,
                STAR_CORE * max(size.values()) * star_scale / 2)
    tree = cKDTree(xy)
    out = {}
    for i, p in enumerate(pts):
        if p[3]:
            continue
        rp = size[p[4]] / 2
        for j in sorted(tree.query_ball_point(xy[i], reach)):
            q = pts[j]
            if i == j:
                continue
            d = float(np.hypot(*(xy[i] - xy[j])))
            if q[3]:
                if over:
                    continue
                hit = d <= STAR_CORE * size[q[4]] * star_scale / 2
                key = "star"
            else:
                if q[4] == p[4] or order[q[4]] < order[p[4]]:
                    continue
                rq = size[q[4]] / 2
                hit = rq >= 0.8 * rp and d <= rq - 0.5 * rp
                key = q[4]
            if hit:
                out.setdefault(p[4], {}).setdefault(key, 0)
                out[p[4]][key] += 1
                break
    return out


def _case(rng, n, ntaxa, spread, star_share, sizes):
    taxa = [f"T{k}" for k in range(ntaxa)]
    # clustered positions: many records at exactly the same place, others near
    base = rng.uniform(0, spread, size=(max(1, n // 6), 2))
    pick = base[rng.integers(0, len(base), n)]
    jitter = rng.random(n) < 0.5
    pick[jitter] += rng.normal(0, 3.0, size=(jitter.sum(), 2))
    pts = [(float(x), float(y), "", bool(rng.random() < star_share),
            taxa[int(rng.integers(0, ntaxa))]) for x, y in pick]
    order = {t: i for i, t in enumerate(taxa)}
    size = {t: float(sizes[i % len(sizes)]) for i, t in enumerate(taxa)}
    return pts, np.array([(p[0], p[1]) for p in pts]), order, size


@pytest.mark.parametrize("seed", range(40))
def test_new_count_matches_the_old_one(seed):
    """Several taxa at the same coordinates, stars, different sizes, points near
    the covering limit, stars under or over: the same counts and the same
    covering symbol named as 0.19.17."""
    from mapara.render import _hidden
    rng = np.random.default_rng(seed)
    pts, xy, order, size = _case(rng, int(rng.integers(5, 300)),
                                 int(rng.integers(1, 5)), float(rng.uniform(5, 80)),
                                 float(rng.choice([0, 0.03, 0.2])),
                                 rng.choice([4, 6, 7, 9, 12], size=4))
    for over in (False, True):
        for scale in (1.0, 1.8):
            assert _hidden(pts, xy, order, size, scale, over) == \
                _old_hidden(pts, xy, order, size, scale, over)


def test_points_exactly_at_the_covering_limit():
    """rq - 0.5 rp exactly, and the star core radius exactly: the limit counts."""
    from mapara.render import STAR_CORE, _hidden
    order = {"A": 0, "B": 1, "S": 2}
    size = {"A": 6.0, "B": 10.0, "S": 8.0}
    lim = 10 / 2 - 0.5 * 6 / 2                     # B covers A up to here
    star = STAR_CORE * 8 * 1.0 / 2
    pts = [(0, 0, "", False, "A"), (lim, 0, "", False, "B"),
           (100, 0, "", False, "A"), (100 + star, 0, "", True, "S"),
           (200, 0, "", False, "A"), (200 + lim + 1e-6, 0, "", False, "B")]
    xy = np.array([(p[0], p[1]) for p in pts], float)
    got = _hidden(pts, xy, order, size, 1.0, False)
    assert got == _old_hidden(pts, xy, order, size, 1.0, False)
    assert got == {"A": {"B": 1, "star": 1}}


def test_the_first_covering_symbol_in_the_file_is_named():
    from mapara.render import _hidden
    order = {"A": 0, "B": 1, "C": 2}
    size = {"A": 6.0, "B": 10.0, "C": 10.0}
    pts = [(0, 0, "", False, "A"), (0, 0, "", False, "C"), (0, 0, "", False, "B")]
    xy = np.array([(p[0], p[1]) for p in pts], float)
    assert _hidden(pts, xy, order, size, 1.0, False) == {"A": {"C": 1}, "B": {"C": 1}}


def test_many_records_at_one_place_are_counted():
    """2,000 records per taxon at one coordinate: every record counted."""
    from mapara.render import _hidden
    order, size = {"A": 0, "B": 1}, {"A": 7.0, "B": 7.0}
    pts = [(1.0, 1.0, "", False, "A")] * 2000 + [(1.0, 1.0, "", False, "B")] * 2000 \
        + [(1.0, 1.0, "", True, "A")]
    xy = np.array([(p[0], p[1]) for p in pts], float)
    assert _hidden(pts, xy, order, size, 1.0, False) == \
        {"A": {"B": 2000}, "B": {"star": 2000}}         # B comes first in the file


def test_many_records_at_one_place_take_little_time():
    """Timing only (the result is checked above): about 8 s before 0.19.18.
    A generous limit, so a busy test machine does not fail it."""
    import time
    from mapara.render import _hidden
    order, size = {"A": 0, "B": 1}, {"A": 7.0, "B": 7.0}
    pts = [(1.0, 1.0, "", False, "A")] * 2000 + [(1.0, 1.0, "", False, "B")] * 2000 \
        + [(1.0, 1.0, "", True, "A")]
    xy = np.array([(p[0], p[1]) for p in pts], float)
    t = time.perf_counter()
    _hidden(pts, xy, order, size, 1.0, False)
    assert time.perf_counter() - t < 5.0       # was 2 s, loosened in 1.0.0rc11


# ------------------------------------------------- the drawing never changes options
def test_drawing_leaves_the_options_unchanged(tmp_path):
    """Reviewer's case: at 8 cm the point size went 7 -> 3.85 -> 2.1175 when the
    same options were drawn twice. Now the options stay as given and two
    drawings are the same."""
    import copy
    from PIL import Image
    from mapara.cli import build_parser
    from mapara.render import render
    from test_engine import BASE
    out = tmp_path / "m.png"
    a = build_parser().parse_args([str(x) for x in BASE] +
                                  ["--width-cm", "8", "--cache", str(tmp_path),
                                   "-o", str(out)])
    before = copy.deepcopy(vars(a))
    render(a)
    first = np.asarray(Image.open(out).convert("RGB"))
    assert vars(a) == before
    render(a)
    assert vars(a) == before
    assert np.array_equal(first, np.asarray(Image.open(out).convert("RGB")))


# ------------------------------------------------- command line: coordinate columns
def test_command_line_reads_darwin_core_coordinates(tmp_path):
    """Accepted by the app, refused by the command line before 0.19.18."""
    from mapara.points import read_csv
    f = tmp_path / "dwc.csv"
    f.write_text("scientificName,decimalLongitude,decimalLatitude,typeStatus\n"
                 "Aus bus,-50.5,-10.25,holotype\nAus bus,-49,-9,\n", encoding="utf-8")
    pts = read_csv(f)
    assert [(p[0], p[1]) for p in pts] == [(-50.5, -10.25), (-49.0, -9.0)]


def test_command_line_keeps_its_own_column_names(tmp_path):
    from mapara.points import read_csv
    f = tmp_path / "old.csv"
    f.write_text("species,lon,lat,type\nAus bus,-50,-10,holotype\n", encoding="utf-8")
    assert read_csv(f) == [(-50.0, -10.0, "", True, "Aus bus")]


# ----------------------------------------------------- open water: less memory
def _old_reduce(tif):
    """reduce_tile's arrays exactly as 0.19.17 computed them (float32 mask)."""
    import rasterio
    from rasterio.windows import Window
    from mapara.openwater import PERMANENCE, TARGET_RES
    with rasterio.open(tif) as src:
        res = abs(src.transform.a)
        k = max(1, round(TARGET_RES / res))
        h, w = src.height // k * k, src.width // k * k
        rows_per = max(k, (4000 // k) * k)
        parts = {t: [] for t in PERMANENCE}
        for r0 in range(0, h, rows_per):
            nr = min(rows_per, h - r0)
            a = src.read(1, window=Window(0, r0, w, nr))
            valid = a <= 100
            for t in PERMANENCE:
                wet = ((a >= t) & valid).astype("float32")
                share = wet.reshape(nr // k, k, w // k, k).mean(axis=(1, 3))
                parts[t].append(np.round(share * 255).astype("uint8"))
    return {f"p{t}": np.vstack(parts[t]) for t in PERMANENCE}


@pytest.mark.parametrize("k", [1, 3, 4])
def test_open_water_block_is_identical(tmp_path, k):
    """The whole prepared block, compared with 0.19.17's: cells with no valid
    observation (values above 100), all-water and all-dry cells, values at
    the thresholds, rows and columns that do not fill a last cell, and strips
    joined at their edges."""
    import rasterio
    from rasterio.transform import from_origin
    from mapara.openwater import TARGET_RES, reduce_tile
    rng = np.random.default_rng(k)
    h, w = (4000 // k) * k * 2 + 7, 403             # crosses strips, ragged edges
    a = rng.choice(np.array([0, 24, 25, 26, 49, 50, 51, 74, 75, 76, 100, 101, 255],
                            "uint8"), size=(h, w))
    a[:40, :] = 255                                 # no observation at all
    a[40:80, :] = 100                               # always water
    a[80:120, :] = 0                                # never water
    tif = tmp_path / "occ.tif"
    with rasterio.open(tif, "w", driver="GTiff", width=w, height=h, count=1,
                       dtype="uint8", crs="EPSG:4326",
                       transform=from_origin(-60, 0, TARGET_RES / k,
                                             TARGET_RES / k)) as dst:
        dst.write(a, 1)
    out = reduce_tile(tif, tmp_path / "occ.npz")
    old = _old_reduce(tif)
    with np.load(out) as z:
        for name, arr in old.items():
            assert z[name].dtype == arr.dtype and np.array_equal(z[name], arr), name


def test_river_names_with_osm_on_before_any_osm_answer(tmp_path):
    """Found while testing 0.19.18: with OpenStreetMap names switched on and
    none kept yet, the file identity of 'no file' must not stop the list."""
    from mapara import rivernames as rn
    from test_engine import FIX
    rivers = rn.rivers_in((-59.5, -49.5, -9.8, -0.8), str(FIX / "natural_earth"),
                          tmp_path, use_osm=True)
    assert isinstance(rivers, list)


# ============================================================ 0.19.19
# Indexes kept on disk for full shapefiles (review of 0.19.18, finding 1).
def _rivers(folder, x0, area=5000.0, when=None):
    import pyogrio.raw
    import shapely
    folder.mkdir(parents=True, exist_ok=True)
    shp = folder / "HydroRIVERS_v10_test.shp"
    line = shapely.LineString([(x0, 0.5), (x0 + 0.05, 0.55)])
    pyogrio.raw.write(str(shp), np.array([shapely.to_wkb(line)], dtype=object),
                      [np.array([area])], ["UPLAND_SKM"], geometry_type="LineString",
                      crs="EPSG:4326", driver="ESRI Shapefile")
    if when is not None:
        _stamp(shp, when)
    return shp


def _lakes_shp(folder, x0, area=50.0, when=None):
    import pyogrio.raw
    import shapely
    folder.mkdir(parents=True, exist_ok=True)
    shp = folder / "HydroLAKES_polys_v10.shp"
    poly = shapely.box(x0, 0.4, x0 + 0.05, 0.45)
    pyogrio.raw.write(str(shp), np.array([shapely.to_wkb(poly)], dtype=object),
                      [np.array([area])], ["Lake_area"], geometry_type="Polygon",
                      crs="EPSG:4326", driver="ESRI Shapefile")
    if when is not None:
        _stamp(shp, when)
    return shp


def _stamp(shp, ns, parts=(".shp", ".shx", ".dbf", ".prj", ".cpg")):
    for ext in parts:
        f = shp.with_suffix(ext)
        if f.exists():
            os.utime(f, ns=(ns, ns))


def _river_x(folder, cache, min_upland=1000):
    from mapara import engine as rm
    from mapara.geo import _MEM
    from mapara.storage import forget_scan
    _MEM.clear()                         # only what is kept on disk is left
    forget_scan()                        # (the file search is kept a few seconds)
    lines, _ = rm.load_rivers(folder, (0.0, 1.0, 0.0, 1.0), min_upland, cache)
    return [round(float(ln[0][0]), 3) for ln in lines]


def _lake_x(folder, cache, min_area=1.0):
    import shapely
    from mapara import engine as rm
    from mapara.geo import _MEM
    from mapara.storage import forget_scan
    _MEM.clear()
    forget_scan()
    g = rm.load_lakes(str(folder), (0.0, 1.0, 0.0, 1.0), min_area,
                      str(Path(__file__).parent / "fixtures" / "natural_earth"), cache)
    return [round(float(b[0]), 3) for b in shapely.bounds(g)]


T0 = 1_760_000_000 * 10 ** 9            # a whole second


def test_river_file_replaced_within_the_same_second(tmp_path):
    cache = tmp_path / "cache"
    _rivers(tmp_path / "d", 0.1, when=T0 + 100_000_000)
    assert _river_x(tmp_path / "d", cache) == [0.1]
    _rivers(tmp_path / "d", 0.7, when=T0 + 800_000_000)
    assert _river_x(tmp_path / "d", cache) == [0.7]


def test_lake_file_replaced_within_the_same_second(tmp_path):
    cache = tmp_path / "cache"
    _lakes_shp(tmp_path / "d", 0.1, when=T0 + 100_000_000)
    assert _lake_x(tmp_path / "d", cache) == [0.1]
    _lakes_shp(tmp_path / "d", 0.7, when=T0 + 800_000_000)
    assert _lake_x(tmp_path / "d", cache) == [0.7]


def test_files_of_the_same_name_in_two_folders(tmp_path):
    """Same name, same date, different content, one cache: each its own index."""
    cache = tmp_path / "cache"
    _rivers(tmp_path / "A", 0.1, when=T0)
    _rivers(tmp_path / "B", 0.7, when=T0)
    _lakes_shp(tmp_path / "A", 0.1, when=T0)
    _lakes_shp(tmp_path / "B", 0.7, when=T0)
    assert _river_x(tmp_path / "A", cache) == [0.1]
    assert _river_x(tmp_path / "B", cache) == [0.7]
    assert _lake_x(tmp_path / "A", cache) == [0.1]
    assert _lake_x(tmp_path / "B", cache) == [0.7]
    assert _river_x(tmp_path / "A", cache) == [0.1]      # A's index was kept


def test_a_change_in_the_attributes_only(tmp_path):
    """Same geometry, only UPLAND_SKM / Lake_area changed in the .dbf (the .shp
    keeps its date): the river or lake now falls below the minimum."""
    cache = tmp_path / "cache"
    shp = _rivers(tmp_path / "d", 0.1, area=5000.0, when=T0)
    assert _river_x(tmp_path / "d", cache) == [0.1]
    _rivers(tmp_path / "d", 0.1, area=10.0, when=T0)
    _stamp(shp, T0 + 500_000_000, parts=(".dbf",))
    assert _river_x(tmp_path / "d", cache) == []
    lk = _lakes_shp(tmp_path / "d", 0.1, area=50.0, when=T0)
    assert _lake_x(tmp_path / "d", cache, 10.0) == [0.1]
    _lakes_shp(tmp_path / "d", 0.1, area=2.0, when=T0)
    _stamp(lk, T0 + 500_000_000, parts=(".dbf",))
    assert _lake_x(tmp_path / "d", cache, 10.0) == []


def test_old_indexes_are_not_used_and_are_removed(tmp_path):
    """An index named the 0.19.18 way (name + whole second) holding another
    file's rivers is ignored, and removed once the right one exists."""
    import shutil
    cache = tmp_path / "cache"
    other = _rivers(tmp_path / "other", 0.9, when=T0)
    _river_x(tmp_path / "other", cache)
    made = next((cache / "rivers_index").iterdir())
    shp = _rivers(tmp_path / "d", 0.2, when=T0)
    old = cache / "rivers_index" / f"{shp.stem}_{T0 // 10 ** 9}"
    if not old.exists():                  # (with 0.19.18 it is the same index)
        shutil.copytree(made, old)
    (old / "source.json").unlink(missing_ok=True)
    assert _river_x(tmp_path / "d", cache) == [0.2]
    assert not old.exists()
    assert made.exists() and other.exists()               # another file's index stays


def test_preparing_rivers_never_copies_another_files_index(tmp_path):
    """The compact copy reuses only an index made from this very file."""
    import shutil
    from mapara import storage
    cache = tmp_path / "cache"
    _rivers(tmp_path / "other", 0.9, when=T0)
    _river_x(tmp_path / "other", cache)
    made = next((cache / "rivers_index").iterdir())
    data = tmp_path / "data"
    shp = _rivers(storage.managed_root(data) / "HydroRIVERS_v10_test_shp", 0.2,
                  when=T0)
    old = cache / "rivers_index" / f"{shp.stem}_{T0 // 10 ** 9}"
    if not old.exists():                  # (with 0.19.18 it is the same index)
        shutil.copytree(made, old)
    (old / "source.json").unlink(missing_ok=True)
    d = storage.prepare_rivers(shp, data, cache_dir=cache)
    with np.load(d / "class_2.npz") as z:
        assert round(float(z["xy"][0][0]), 3) == 0.2


def _evict_hash(tmp_path, ident):
    from mapara import geo
    for i in range(32):                       # the hash cache's normal limit
        other = tmp_path / f"hash_{i}.bin"
        other.write_bytes(str(i).encode())
        geo.file_sha256(other)
    assert ident not in geo._MEM["sha256"]


def test_project_open_after_the_old_hash_left_its_cache(tmp_path, monkeypatch):
    """Review of 0.19.19 (reviewer's test): the remembered hash was pushed out
    of its cache while the 100 m grid stayed. Opening the project must still
    end with the 900 m relief and no pending file."""
    from types import SimpleNamespace
    from mapara import geo
    from mapara.elevation import build_dem
    from mapara.ui import own_relief, project
    f = tmp_path / "own.tif"
    _tif(f, 100)
    first = build_dem(EXT, 0.02, [str(f)], cache_dir=tmp_path)
    assert np.nanmean(first.data) == pytest.approx(100)
    ident = geo.file_id(f)
    _evict_hash(tmp_path, ident)
    st0 = f.stat()
    _tif(f, 900)
    assert f.stat().st_size == st0.st_size
    os.utime(f, ns=(st0.st_atime_ns, st0.st_mtime_ns))
    assert geo.file_id(f) == ident
    need = [{"name": f.name, "sha256": geo.sha256_of(f)}]
    state = {"dem_file": str(f), "dem_pick": [], "data_ver": 3}
    project.apply_project(state, {}, {}, {"dem": need})
    assert state["data_ver"] == 4
    monkeypatch.setattr(project, "st", SimpleNamespace(session_state={"dem_required": need}))
    monkeypatch.setattr(own_relief, "wanted", lambda: [f])
    assert project.dem_problem() is None
    second = build_dem(EXT, 0.02, [str(f)], cache_dir=tmp_path)
    assert np.nanmean(second.data) == pytest.approx(900)
    assert second.files == [(f.name, need[0]["sha256"])]


def test_project_open_keeps_a_grid_that_is_still_right(tmp_path):
    """The same check, file unchanged: the kept grid is right, nothing is
    dropped and the map is not redrawn for nothing."""
    from mapara import geo
    from mapara.elevation import build_dem
    from mapara.ui import project
    f = tmp_path / "own.tif"
    _tif(f, 100)
    first = build_dem(EXT, 0.02, [str(f)], cache_dir=tmp_path)
    _evict_hash(tmp_path, geo.file_id(f))
    state = {"dem_file": str(f), "dem_pick": [], "data_ver": 3}
    project.apply_project(state, {}, {}, {"dem": [{"name": f.name,
                                                   "sha256": geo.sha256_of(f)}]})
    assert state["data_ver"] == 3
    assert build_dem(EXT, 0.02, [str(f)], cache_dir=tmp_path) is first
