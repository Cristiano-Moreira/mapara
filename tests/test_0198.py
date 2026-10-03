"""0.19.8: the four findings of the 0.19.7 review, and the locator lines."""
import contextlib
import io

import numpy as np
import pytest
import rasterio
from rasterio.transform import from_origin

import relief_map as rm
from conftest import FIX, ROOT, new_app
from mapara import elevation as elev


def _tif(path, arr, dtype, west=-49.8, north=-9.3, res=0.01):
    with rasterio.open(path, "w", driver="GTiff", height=arr.shape[0],
                       width=arr.shape[1], count=1, dtype=dtype, crs="EPSG:4326",
                       transform=from_origin(west, north, res, res)) as d:
        d.write(arr.astype(dtype), 1)
    return path


# ---------------------------------------------------------------- 1. downloads
@pytest.mark.usefixtures("clean_app")
def test_each_session_downloads_its_own_figure():
    a = new_app(["your_species.kml"], export_dpi=300)
    [b for b in a.button if b.label == "Create file"][0].click().run()
    a_path = a.session_state["export"]["path"]
    a_bytes = open(a_path, "rb").read()
    (ROOT / ".last_session.json").unlink(missing_ok=True)
    b = new_app(["south_america_beetles.csv"], export_dpi=300)      # another tab
    [x for x in b.button if x.label == "Create file"][0].click().run()
    assert b.session_state["export"]["path"] != a_path
    assert open(a_path, "rb").read() == a_bytes        # A still gets A's figure
    assert a.session_state["export"]["name"] == b.session_state["export"]["name"]


# ---------------------------------------------------------------- 2. memory
@pytest.mark.usefixtures("clean_app")
def test_memory_estimate_follows_the_current_settings(monkeypatch):
    """Live preview off; the area changes to a tall, narrow one: the warning
    must reflect the new area, not the last drawn map."""
    from mapara import memory
    monkeypatch.setattr(memory, "safe_mb", lambda: 8000 * 0.4)     # an 8 GB computer
    at = new_app(["your_species.kml"], relief=True, export_dpi=1200)
    assert not any("GB of memory" in w.value for w in at.warning)
    at.toggle(key="live_preview").set_value(False).run()
    for k, v in (("auto_extent", False), ("ext_w", -50.0), ("ext_e", -49.0),
                 ("ext_s", -30.0), ("ext_n", 5.0)):
        at.session_state[k] = v
    at.run()
    assert any("GB of memory" in w.value for w in at.warning)
    assert [b for b in at.button if b.label == "Create file"][0].disabled


# ---------------------------------------------------------------- 3. validation
@pytest.mark.parametrize("arr,dtype", [
    (np.arange(400).reshape(20, 20) % 20, "int16"),     # 0-19 m coastal terrain
    (np.arange(400).reshape(20, 20) % 100, "uint8")])   # 0-99 m as 8-bit values
def test_low_coastal_elevations_are_used(tmp_path, arr, dtype):
    p = _tif(tmp_path / "coast.tif", arr, dtype)
    status, _ = elev.looks_like_elevation(p)
    assert status in ("ok", "warn")
    from mapara.ui.own_relief import check
    usable, _ = check([p])
    assert usable == [str(p)]


# ---------------------------------------------------------------- 4. fill failure
def test_own_relief_kept_when_the_fill_cannot_be_obtained(tmp_path):
    own = _tif(tmp_path / "own.tif", np.random.default_rng(1).random((120, 260)) * 400,
               "float32")
    with contextlib.redirect_stdout(io.StringIO()) as log:
        info = rm.render(rm.build_parser().parse_args(
            ["--dem", str(own), "--kml", str(FIX / "your_species.kml"), "--extent",
             "-49.8", "-47.2", "-11.7", "-9.3", "--data-dir",
             str(FIX / "natural_earth"), "--cache", str(tmp_path / "c"), "--dpi", "60",
             "-o", str(tmp_path / "m.png")]))
    # the test set-up makes Copernicus tiles outside the fixtures unobtainable?
    text = log.getvalue()
    from mapara import provenance as pv
    used = {s["dataset"] for s in pv.sources(info)}
    assert "own elevation file(s)" in used and not info["relief_failed"]
    if "could not be obtained" in text:                     # fill failed
        assert "Copernicus DEM GLO-90" in {s["dataset"] for s in pv.missing(info)}


def test_fill_failure_keeps_own_data(tmp_path, monkeypatch):
    own = _tif(tmp_path / "own.tif", np.random.default_rng(1).random((120, 120)) * 400,
               "float32")

    def broken(*a, **k):
        raise elev.ReliefUnavailable("no connection")
    monkeypatch.setattr(elev, "copernicus_grid", broken)
    with contextlib.redirect_stdout(io.StringIO()) as log:
        g = elev.build_dem((-49.8, -47.2, -11.7, -9.3), 0.01, [str(own)],
                           cache_dir=tmp_path / "c")
    assert g.fill_failed == "copernicus" and np.isfinite(g.data).any()
    assert "your file's relief is kept" in log.getvalue()


# ---------------------------------------------------------------- locator
def test_locator_country_lines_are_thin_black(tmp_path, monkeypatch):
    from mapara import layout
    seen = []
    orig = layout.draw_lines

    def spy(ax, geoms, color, lw, *a, **k):
        seen.append((color, lw))
        return orig(ax, geoms, color, lw, *a, **k)
    monkeypatch.setattr(layout, "draw_lines", spy)
    with contextlib.redirect_stdout(io.StringIO()):
        rm.main(["--no-relief", "--kml", str(FIX / "your_species.kml"), "--inset",
                 "auto", "--data-dir", str(FIX / "natural_earth"), "--cache",
                 str(tmp_path), "--dpi", "50", "-o", str(tmp_path / "m.png")])
    assert ("black", 0.3) in seen and ("white", 0.4) not in seen
