"""0.19.9: the findings of the 0.19.8 review."""
import contextlib
import io
from pathlib import Path

import numpy as np
import pytest
import rasterio
from rasterio.transform import from_origin

import relief_map as rm
from conftest import FIX, ROOT, new_app
from mapara import elevation as elev
from mapara import provenance as pv


def _half_file(tmp_path):
    p = tmp_path / "own.tif"
    arr = (np.random.default_rng(1).random((120, 120)) * 400).astype("float32")
    with rasterio.open(p, "w", driver="GTiff", height=120, width=120, count=1,
                       dtype="float32", crs="EPSG:4326",
                       transform=from_origin(-49.8, -9.3, 0.01, 0.01)) as d:
        d.write(arr, 1)
    return p


def _render(own, tmp_path):
    args = rm.build_parser().parse_args(
        ["--dem", str(own), "--kml", str(FIX / "your_species.kml"), "--extent",
         "-49.8", "-47.2", "-11.7", "-9.3", "--data-dir", str(FIX / "natural_earth"),
         "--cache", str(tmp_path / "c"), "--dpi", "60", "--elevation", "copernicus",
         "-o", str(tmp_path / "m.png")])
    with contextlib.redirect_stdout(io.StringIO()) as log:
        info = rm.render(args)
    return info, log.getvalue()


# ---------------------------------------------------------------- 1. record
def test_partial_relief_is_recorded_with_the_failed_fill(tmp_path, monkeypatch):
    own = _half_file(tmp_path)
    real = elev.copernicus_grid

    def broken(*a, **k):
        raise elev.ReliefUnavailable("no connection")
    monkeypatch.setattr(elev, "copernicus_grid", broken)
    from mapara.geo import _MEM
    _MEM.clear()
    info, log = _render(own, tmp_path)
    assert "own elevation file(s)" in {s["dataset"] for s in pv.sources(info)}
    assert "Copernicus DEM GLO-90" in {s["dataset"] for s in pv.missing(info)}
    assert not info["relief_failed"]

    # ---------------------------------------------------------------- 2. retry
    calls = []

    def working(*a, **k):
        calls.append(1)
        return real(*a, **k)
    monkeypatch.setattr(elev, "copernicus_grid", working)
    info2, log2 = _render(own, tmp_path)
    assert calls, "the recovered service must be asked again"
    assert "could not be obtained" not in log2
    assert "Copernicus DEM GLO-90" in {s["dataset"] for s in pv.sources(info2)}


# ---------------------------------------------------------------- 3. exports
@pytest.mark.usefixtures("clean_app")
def test_export_is_drawn_into_its_own_file():
    at = new_app(["your_species.kml"], export_dpi=300)
    [b for b in at.button if b.label == "Create file"][0].click().run()
    exp = at.session_state["export"]
    private = Path(exp["path"])
    tag = at.session_state["session_tag"]
    assert private.parent == ROOT / "exports" / ".downloads" / tag
    assert private.read_bytes() == (ROOT / "exports" / "map.png").read_bytes()
    # the engine wrote straight into the private file (not via exports/map.png)
    assert private.name.endswith("_map.png") and private.name != "map.png"


@pytest.mark.usefixtures("clean_app")
def test_superseded_copies_of_a_session_are_removed():
    at = new_app(["your_species.kml"], export_dpi=300)
    [b for b in at.button if b.label == "Create file"][0].click().run()
    first = Path(at.session_state["export"]["path"])
    at.session_state["point_names"] = "all"
    at.run()
    [b for b in at.button if b.label == "Create file"][0].click().run()
    second = Path(at.session_state["export"]["path"])
    assert second.exists() and not first.exists()


@pytest.mark.usefixtures("clean_app")
def test_open_sessions_are_not_cleaned_by_age(monkeypatch):
    import os
    import time
    a = new_app(["your_species.kml"], export_dpi=300)
    [b for b in a.button if b.label == "Create file"][0].click().run()
    a_path = Path(a.session_state["export"]["path"])
    day_old = time.time() - 2 * 86400            # older than a day, not a week
    os.utime(a_path, (day_old, day_old))
    os.utime(a_path.parent, (day_old, day_old))
    (ROOT / ".last_session.json").unlink(missing_ok=True)
    b = new_app(["south_america_beetles.csv"], export_dpi=300)
    [x for x in b.button if x.label == "Create file"][0].click().run()
    assert a_path.exists()
