"""0.19: disk space (compact copies, lakes by region, relief-cache limit, space
panel) and the coast fixes for open water."""
import contextlib
import io
import os
import shutil
import time

import numpy as np
import pytest

import relief_map as rm
from conftest import FIX, ROOT, new_app
from mapara import hydrosheds as hs
from mapara import storage, water


def _install_full_files(d):
    """A data folder as left by 0.18: full rivers shapefile + world lakes."""
    r = d / "hydrosheds" / "HydroRIVERS_v10_sa_shp"
    r.mkdir(parents=True)
    for e in ("shp", "shx", "dbf", "prj"):
        shutil.copy(FIX / f"HydroRIVERS_v10_test.{e}", r / f"HydroRIVERS_v10_sa.{e}")
    shutil.copytree(FIX / "lakes", d / "hydrosheds" / "HydroLAKES_polys_v10_shp")


def test_tidy_keeps_one_compact_copy(tmp_path):
    d = tmp_path / "data"
    _install_full_files(d)
    before = storage.dir_size(d)
    assert storage.needs_tidy(d)
    with contextlib.redirect_stdout(io.StringIO()):
        storage.tidy(d, cache_dir=tmp_path / "cache")
    assert not storage.needs_tidy(d)
    assert not list(d.rglob("*.shp"))                       # full files gone
    assert storage.dir_size(d) < before
    with contextlib.redirect_stdout(io.StringIO()):
        lines, _ = water.load_rivers(d, (-50, -44, -15, -8), 100, tmp_path / "cache")
        lakes = water.load_lakes(str(d), (-50, -44, -15, -8), 1.0,
                                 str(FIX / "natural_earth"), tmp_path / "cache")
    assert len(lines) > 0 and len(lakes) > 0


def test_lakes_kept_by_region_and_other_regions_asked_for(tmp_path):
    d = tmp_path / "data"
    _install_full_files(d)
    with contextlib.redirect_stdout(io.StringIO()):
        storage.tidy(d, cache_dir=tmp_path / "cache")
    assert hs.installed("lakes", d, "sa")                     # South America: yes
    assert not hs.installed("lakes", d, "na")                 # Central America: ask


def test_relief_cache_limit_spares_the_current_map(tmp_path):
    t = tmp_path / "copernicus" / "L10"
    t.mkdir(parents=True)
    old = time.time() - 1000
    for i in range(10):
        f = t / f"t{i}.npy"
        f.write_bytes(b"x" * 1000)
        os.utime(f, (old + i, old + i))
    now = time.time()
    for i in (7, 8, 9):                                       # used by this map
        os.utime(t / f"t{i}.npy", None)
    storage.prune_relief_cache(tmp_path, limit=2500, keep_after=now - 1)
    assert sorted(p.name for p in t.iterdir()) == ["t7.npy", "t8.npy", "t9.npy"]


def _share_with_coastal_sea():
    share = np.zeros((100, 100), "float32")
    share[:, 60:] = 1.0            # the sea (JRC also has it)
    share[40:50, 20:30] = 1.0      # an inland lagoon
    return share


def test_open_water_uses_the_copernicus_coast():
    from mapara.openwater import _without_sea
    land = np.ones((100, 100), bool)
    land[:, 60:] = False                                      # real coast at col 60
    out = _without_sea(_share_with_coastal_sea(), (0, 1, 0, 1), None,
                       (land, (0, 1, 0, 1)))
    assert out[:, 60:].max() == 0 and out[45, 25] == 1.0     # sea gone, lagoon kept


def test_open_water_unchanged_without_sea():
    from mapara.openwater import _without_sea
    share = _share_with_coastal_sea()
    land = np.ones((100, 100), bool)
    out = _without_sea(share.copy(), (0, 1, 0, 1), None, (land, (0, 1, 0, 1)))
    assert np.array_equal(out, share)


def test_sea_connected_water_near_the_coast_is_removed(monkeypatch):
    """ETOPO / plain maps: where the Natural Earth outline lies off the real
    coast, sea water inside it is removed; an inland lagoon stays."""
    from mapara import openwater as ow
    land = np.ones((100, 100), "float32")
    land[:, 65:] = 0                         # outline 5 px out into the sea
    monkeypatch.setattr(ow, "_land_mask", lambda shape, box, d: land)
    out = ow._without_sea(_share_with_coastal_sea(), (0, 0.1, 0, 0.1), "x", None)
    assert out[:, 60:65].max() == 0 and out[45, 25] == 1.0


def test_coastline_traced_from_relief():
    from mapara.render import MapContext, _copernicus_land
    from mapara.geo import Grid
    g = Grid(-44, -43, -23, -22, 0.01)
    g.data[:] = 50.0
    g.data[:, 60:] = np.nan
    g.source = "copernicus"
    c = MapContext(args=None, pts=[], groups=[])
    c.grid = g
    land, box = _copernicus_land(c)
    assert land[:, :60].all() and not land[:, 60:].any()


def test_word_spacing(tmp_path):
    base = ["--no-relief", "--csv", str(ROOT / "mapara/examples/Thayeria_tapajonica.csv"),
            "--extent", "-59.5", "-49.5", "-9.8", "-0.8", "--river-labels", "Tapajós",
            "--data-dir", str(FIX / "natural_earth"), "--cache", str(tmp_path),
            "--dpi", "60"]
    with contextlib.redirect_stdout(io.StringIO()) as log:
        rm.main([*base, "--river-label-word-spacing", "2", "-o", str(tmp_path / "w.png")])
    assert "River label 'Rio Tapajós'" in log.getvalue()


@pytest.mark.usefixtures("clean_app")
def test_space_panel_and_remove(tmp_path):
    d = tmp_path / "data"
    _install_full_files(d)
    with contextlib.redirect_stdout(io.StringIO()):
        storage.tidy(d, cache_dir=tmp_path / "cache")
    at = new_app(["your_species.kml"], data_folder=str(d))
    assert any("Space used by Mapará" in m.value for m in at.markdown)
    assert any(b.key == "rm_lakes" for b in at.button)
    [b for b in at.button if b.key == "rm_lakes"][0].click().run()
    assert not hs.installed("lakes", d, "sa")
