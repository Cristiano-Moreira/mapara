"""1.0.0: rivers end at the coast the map draws, and with Copernicus relief
wide rivers at sea level (the lower Xingu) are no longer taken for sea."""
import contextlib
import io
from types import SimpleNamespace

import numpy as np

from conftest import FIX
from mapara import render
from mapara.geo import Grid
from mapara.render import MapContext, _copernicus_land, _map_land
from mapara.water import clip_rivers_to_land


def _land_with_sea_band():
    # 1 x 1 degree, 100 x 100 cells, sea between lon 0.4 and 0.6
    land = np.ones((100, 100), bool)
    land[:, 40:60] = False
    return land, (0.0, 1.0, 0.0, 1.0)


def test_a_reach_crossing_the_sea_is_cut_into_its_land_pieces():
    line = np.array([[0.05, 0.5], [0.95, 0.5]])       # one long straight segment
    lines, area = clip_rivers_to_land([line], np.array([5000.0]), _land_with_sea_band())
    assert len(lines) == 2 and list(area) == [5000.0, 5000.0]
    west, east = sorted(lines, key=lambda l: l[0, 0])
    assert west[0, 0] == 0.05 and 0.39 <= west[-1, 0] < 0.40
    assert 0.60 <= east[0, 0] <= 0.61 and east[-1, 0] == 0.95
    # only the reach's own vertices plus the cut points are kept
    assert len(west) == 2 and len(east) == 2


def test_reaches_on_land_are_left_exactly_as_they_were():
    line = np.array([[0.05, 0.1], [0.2, 0.3], [0.3, 0.9]])
    lines, area = clip_rivers_to_land([line], np.array([10.0]), _land_with_sea_band())
    assert len(lines) == 1 and np.array_equal(lines[0], line)
    same, _ = clip_rivers_to_land([line], np.array([10.0]), None)
    assert same[0] is line


def test_a_reach_wholly_at_sea_is_dropped():
    line = np.array([[0.45, 0.2], [0.55, 0.8]])
    lines, area = clip_rivers_to_land([line], np.array([10.0]), _land_with_sea_band())
    assert lines == [] and len(area) == 0


def _copernicus_ria(monkeypatch, ne_sea_cols, coast_from_relief=False):
    # 0.5 degree wide grid: a "ria" of missing values far inland (cols 10-14,
    # rows 0-39) and missing values along the east edge (the sea)
    g = Grid(-52.5, -52.0, -3.0, -2.5, 0.005)
    g.data[:] = 20.0
    g.data[:40, 10:15] = np.nan
    g.data[:, 95:] = np.nan
    g.source = "copernicus"
    ne = np.ones(g.data.shape, bool)
    ne[:, ne_sea_cols:] = False
    monkeypatch.setattr(render, "_ne_land", lambda grid, d: ne)
    c = MapContext(args=SimpleNamespace(data_dir="x", coast_from_relief=coast_from_relief),
                   pts=[], groups=[])
    c.grid = g
    return c


def test_copernicus_missing_values_far_from_the_sea_are_a_river_not_sea(monkeypatch):
    land, _ = _copernicus_land(_copernicus_ria(monkeypatch, 95))
    assert land[:40, 10:15].all()            # the ria: land, so open water stays
    assert not land[:, 95:].any()            # the real sea is still sea


def test_copernicus_sea_reaches_a_little_past_the_natural_earth_outline(monkeypatch):
    # Natural Earth puts the coast 2 cells (about 1 km) seaward of the relief
    land, _ = _copernicus_land(_copernicus_ria(monkeypatch, 97))
    assert not land[:, 95:].any()


def test_copernicus_without_outlines_keeps_the_elevation_rule(monkeypatch):
    def fail(grid, d):
        raise OSError("no file")
    c = _copernicus_ria(monkeypatch, 95)
    monkeypatch.setattr(render, "_ne_land", fail)
    with contextlib.redirect_stdout(io.StringIO()):
        land, _ = _copernicus_land(c)
    assert not land[:40, 10:15].any() and not land[:, 95:].any()


def test_plain_map_cuts_rivers_with_its_natural_earth_land():
    c = MapContext(args=SimpleNamespace(data_dir=str(FIX / "natural_earth")),
                   pts=[], groups=[])
    c.extent, c.res = (-44.0, -42.0, -24.0, -22.0), 0.01
    land, box = _map_land(c)
    assert land.any() and not land.all()     # Rio de Janeiro coast: both


def test_own_elevation_files_are_not_cut():
    c = MapContext(args=None, pts=[], groups=[])
    c.grid = Grid(-44, -43, -23, -22, 0.01)
    c.grid.source = "files"
    assert _map_land(c) is None


def test_rivers_stop_at_the_coast_when_the_map_draws_its_rivers(monkeypatch, tmp_path):
    # a straight "reach" from inland Rio de Janeiro out into the Atlantic
    line = np.array([[-43.4, -22.6], [-43.4, -23.6]])
    drawn = {}
    monkeypatch.setattr(render, "load_rivers",
                        lambda *a, **k: ([line], np.array([500.0])))
    monkeypatch.setattr(render, "draw_rivers",
                        lambda ax, l, ar, *a: drawn.update(lines=l, area=ar))

    class C:                                        # just what the step reads
        args = SimpleNamespace(rivers="x", river_min_area=100, output="m.png",
                               max_quality=False, cache=tmp_path, river_width=(0.2, 1),
                               river_color="#123456", river_alpha=1.0, open_water=False,
                               lakes=None, data_dir=str(FIX / "natural_earth"))
        extent, res, ax, grid = (-44.0, -42.0, -24.0, -22.0), 0.005, None, None
    C.use = lambda *a, **k: None
    with contextlib.redirect_stdout(io.StringIO()):
        render.draw_water(C)
    (piece,) = drawn["lines"]
    assert piece[0, 1] == -22.6 and -23.2 < piece[-1, 1] < -22.9   # ends at the coast


# ------------------- the project file is built outside the page run (1.0.0)
def test_a_project_saved_by_the_button_keeps_its_own_elevation_file(tmp_path):
    """The Save project button builds the file when clicked, in a thread of
    the server where Streamlit gives an empty session (and logs "missing
    ScriptRunContext"). What the file needs is therefore taken while the page
    is drawn, so the own elevation file is not lost."""
    import json
    import threading
    import zipfile
    from mapara.ui.project import project_bytes
    src = tmp_path / "Aus.csv"
    src.write_text("lon,lat\n-43,-22\n", encoding="utf-8")
    model = SimpleNamespace(paths=[src], points_df=None)
    dem = {"dem_required": [], "dem_pick": [], "dem_file": str(FIX / "cris.tif")}
    out = {}

    def click():                                    # like the server's thread
        out["data"] = project_bytes(model, {"relief": True}, dem)
    t = threading.Thread(target=click, name="asyncio_0")
    with contextlib.redirect_stderr(io.StringIO()):
        t.start()
        t.join()
    meta = json.loads(zipfile.ZipFile(io.BytesIO(out["data"])).read("project.json"))["meta"]
    assert [d["name"] for d in meta["dem"]] == ["cris.tif"]


def test_the_save_button_passes_a_snapshot_of_the_elevation_choice():
    import inspect
    from mapara.ui import sidebar_points
    src = inspect.getsource(sidebar_points)
    assert "dem = dem_state()" in src and "project_bytes(m, snap, dem)" in src


def test_copernicus_gaps_inside_a_channel_do_not_break_the_river(monkeypatch):
    """With the coastline traced from the relief, only open sea reaching the
    edge of the map cuts the rivers: scattered cells without values inside a
    wide channel would turn it into dashes."""
    c = _copernicus_ria(monkeypatch, 60, coast_from_relief=True)
    c.grid.data[:, 80:] = np.nan               # open sea of about 600 km2
    c.grid.data[50:53, 70:73] = np.nan         # a small gap inside that "sea"
    land, _ = _map_land(c)
    assert land[50:53, 70:73].all()            # does not cut
    assert not land[:, 80:].any()              # the open sea at the edge does


def test_copernicus_with_the_natural_earth_coast_has_the_natural_earth_sea(monkeypatch):
    """When the map draws the Natural Earth coastline, its whole sea is sea
    with Copernicus too (the Amazon channel has elevations above 0 m), as with
    ETOPO: the sea, the coastline and the rivers agree."""
    c = _copernicus_ria(monkeypatch, 60)
    land, _ = _map_land(c)
    assert not land[:, 60:].any()              # Natural Earth sea, even at 20 m
    assert land[:40, 10:15].all()              # the ria far inland stays a river
    c2 = _copernicus_ria(monkeypatch, 60, coast_from_relief=True)
    land2, _ = _copernicus_land(c2)
    assert land2[:, 60:95].all()               # traced coast: the relief decides


def test_copernicus_relief_paints_the_given_sea():
    from mapara.relief import _relief_values
    g = Grid(-52.5, -52.0, -3.0, -2.5, 0.005)
    g.data[:] = 20.0
    g.source = "copernicus"
    sea = np.zeros(g.data.shape, bool)
    sea[:, 60:] = True
    z = _relief_values(g, "regional", sea)
    assert np.isnan(z[:, 60:]).all() and np.isfinite(z[:, :60]).all()
    assert np.isfinite(_relief_values(g, "regional", None)).all()   # as before


def test_a_little_open_sea_in_the_frame_still_cuts_with_both_coasts(monkeypatch):
    """The result must not depend on how much sea the frame shows: a strip of
    open sea of about 150 km2 at the edge cuts the rivers with the Natural
    Earth coast and with the coast traced from the relief."""
    for traced in (False, True):
        c = _copernicus_ria(monkeypatch, 95, coast_from_relief=traced)
        land, _ = _map_land(c)
        assert not land[:, 95:].any(), traced
        assert land[:40, 10:15].all(), traced      # the ria is still a river


def test_the_reach_near_the_sea_is_about_3_km():
    from mapara.render import _near_sea
    g = Grid(-52.5, -52.0, -3.0, -2.5, 0.0005)    # fine grid, 1000 x 1000
    ne = np.ones(g.data.shape, bool)
    ne[:, 900:] = False                           # sea from col 900
    near = _near_sea(ne, g, 3.0)
    km = (900 - np.flatnonzero(near[500])[0]) * g.res * 111.2
    assert 2.5 < km < 4.5


def test_the_sea_and_river_cut_stay_light_on_a_large_grid(monkeypatch):
    """1.0.0 review: a distance transform over the whole grid cost about
    300 MiB on 9 million cells. The reach is now worked out on coarse blocks
    and the patches are counted in strips."""
    import tracemalloc
    g = Grid(-50.0, -47.5, -2.5, 0.0, 2.5 / 3000)          # 3000 x 3000
    g.source = "copernicus"
    z = np.full(g.data.shape, 20.0, "float32")
    z[:, 1500:] = np.nan
    z[100:400, 300:330] = np.nan
    g.data = z
    ne = np.ones(z.shape, bool)
    ne[:, 1520:] = False
    monkeypatch.setattr(render, "_ne_land", lambda grid, d: ne)
    import scipy.ndimage  # noqa: F401 - imports are not part of the cost
    for traced in (False, True):
        c = MapContext(args=SimpleNamespace(data_dir="x", coast_from_relief=traced),
                       pts=[], groups=[])
        c.grid = g
        tracemalloc.start()
        _map_land(c)
        peak = tracemalloc.get_traced_memory()[1] / 2 ** 20
        tracemalloc.stop()
        assert peak < 100, (traced, peak)


def test_the_memory_estimate_counts_the_outlines_of_a_relief_map():
    from mapara import memory
    assert memory.export_mb(17, 13, 600) - memory.export_mb(17, 13, 600, relief=False) \
        > memory.RELIEF_EXTRA_MB
