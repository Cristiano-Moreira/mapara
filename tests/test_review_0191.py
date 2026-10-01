"""0.19.2: the counterexamples from the review of 0.19.1."""
import contextlib
import io
import json
import shutil
import zipfile
from pathlib import Path

import numpy as np
import pytest

from conftest import FIX, new_app
from mapara import hydrosheds as hs
from mapara import storage, water
from mapara.ui.config import INTERVALS, LAKE_STEPS, RIVER_STEPS
from mapara.ui.project import ProjectError, make_project, read_project


def _src(tmp_path):
    f = tmp_path / "a.csv"
    f.write_text("species,longitude,latitude\nA b,-50,-10\n")
    return f


# ---------------------------------------------------------------- 1. schema
@pytest.mark.parametrize("key,values", [("river_min_area", RIVER_STEPS),
                                        ("lake_min_area", LAKE_STEPS),
                                        ("interval", INTERVALS)])
def test_every_choice_of_mixed_controls_reopens(tmp_path, key, values):
    f = _src(tmp_path)
    for v in values:
        s, *_ = read_project(make_project({key: v}, [f], None), tmp_path / "up")
        assert s[key] == v


@pytest.mark.parametrize("bad", [{"width_cm": -17}, {"water_mode": "not-a-mode"},
                                 {"export_dpi": 250}, {"basin_level": 13},
                                 {"legend_pos": "middle"}, {"color::A b": "red"},
                                 {"rl_pos::tapajos": 140}, {"label_sides": ["up"]}])
def test_impossible_values_are_refused(tmp_path, bad):
    with pytest.raises(ProjectError):
        read_project(make_project(bad, [_src(tmp_path)], None), tmp_path / "up")
    assert not (tmp_path / "up").exists() or not any((tmp_path / "up").iterdir())


@pytest.mark.usefixtures("clean_app")
def test_a_whole_real_session_round_trips(tmp_path):
    """Every saved setting of a session with many non-default choices."""
    from mapara.ui.project import _savable
    at = new_app(["south_america_beetles.csv"], group_mode="species",
                 river_min_area=100, lake_min_area=1, interval=0.5,
                 water_mode="hydrolakes", borders="both", show_inset=True,
                 inset_pos="lower-left", legend="always", grid_format="deg",
                 export_fmt="pdf", export_dpi=1200, rl_spacing=0.6, width_preset="12")
    settings = {k: at.session_state[k] for k in at.session_state.keys()
                if isinstance(k, str) and not k.startswith("$$") and _savable(k)}
    s, *_ = read_project(make_project(settings, [], None), tmp_path / "up")
    for k in ("river_min_area", "lake_min_area", "interval", "export_dpi"):
        assert s[k] == settings[k]


def test_rollback_leaves_no_temporary_file(tmp_path, monkeypatch):
    data = make_project({}, [_src(tmp_path)], None)
    up = tmp_path / "up"

    def boom(self, target):
        raise OSError("disk full")
    monkeypatch.setattr(Path, "replace", boom)
    with pytest.raises(ProjectError):
        read_project(data, up)
    assert not list(up.glob("*"))


# ---------------------------------------------------------------- 2. verification
def _prepared_rivers(tmp_path):
    d = tmp_path / "data"
    r = d / "hydrosheds" / "HydroRIVERS_v10_sa_shp"
    r.mkdir(parents=True)
    for e in ("shp", "shx", "dbf", "prj"):
        shutil.copy(FIX / f"HydroRIVERS_v10_test.{e}", r / f"HydroRIVERS_v10_sa.{e}")
    with contextlib.redirect_stdout(io.StringIO()):
        storage.tidy(d, cache_dir=tmp_path / "c")
    return d, storage.prepared_root(d) / "HydroRIVERS_v10_sa"


def test_damaged_array_with_intact_names_is_not_trusted(tmp_path):
    d, prep = _prepared_rivers(tmp_path)
    assert storage.valid_prepared(prep)
    f = prep / "class_1.npz"
    with zipfile.ZipFile(f) as z:
        members = {n: z.read(n) for n in z.namelist()}
    members["area.npy"] = b"not an array at all"
    with zipfile.ZipFile(f, "w") as z:
        for n, b in members.items():
            z.writestr(n, b)
    assert not storage.valid_prepared(prep)
    # a fresh source arrives: it is prepared again, and only then deleted
    r = d / "hydrosheds" / "HydroRIVERS_v10_sa_shp"
    r.mkdir(parents=True)
    for e in ("shp", "shx", "dbf", "prj"):
        shutil.copy(FIX / f"HydroRIVERS_v10_test.{e}", r / f"HydroRIVERS_v10_sa.{e}")
    with contextlib.redirect_stdout(io.StringIO()):
        storage.tidy(d, cache_dir=tmp_path / "c")
    assert storage.valid_prepared(prep)
    with contextlib.redirect_stdout(io.StringIO()):
        lines, _ = water.load_rivers(d, (-50, -44, -15, -8), 100, tmp_path / "c")
    assert len(lines) > 0


def test_same_name_different_content_is_prepared_again(tmp_path):
    import pyogrio.raw
    d, prep = _prepared_rivers(tmp_path)
    before = json.loads((prep / "info.json").read_text())["source_sha256"]
    # a different source under the same name: only its first 50 reaches
    r = d / "hydrosheds" / "HydroRIVERS_v10_sa_shp"
    r.mkdir(parents=True)
    meta, _, geom, fields = pyogrio.raw.read(str(FIX / "HydroRIVERS_v10_test.shp"),
                                             max_features=50)
    pyogrio.raw.write(str(r / "HydroRIVERS_v10_sa.shp"), geom, fields, meta["fields"],
                      crs=meta["crs"], geometry_type=meta["geometry_type"],
                      driver="ESRI Shapefile")
    with contextlib.redirect_stdout(io.StringIO()):
        storage.tidy(d, cache_dir=tmp_path / "c")
    after = json.loads((prep / "info.json").read_text())["source_sha256"]
    assert after != before                       # rebuilt from the new source
    total = sum(len(np.load(prep / f"class_{k}.npz")["area"]) for k in range(4))
    assert total == 50


# ---------------------------------------------------------------- 3. removal
def test_notes_inside_a_prepared_folder_survive_remove(tmp_path):
    d, prep = _prepared_rivers(tmp_path)
    (prep / "my_research_notes.txt").write_text("keep")
    items = {k: owned for k, _, owned, _ in storage.usage(d, tmp_path / "c", tmp_path)}
    storage.remove_files(items["rivers"], d, tmp_path / "c", tmp_path)
    assert (prep / "my_research_notes.txt").read_text() == "keep"
    assert not (prep / "class_0.npz").exists()


# ---------------------------------------------------------------- lakes of 0.19
def test_lakes_compacted_by_0_19_are_recognised_as_outdated(tmp_path):
    d = tmp_path / "data"
    lk = storage.prepared_root(d) / "HydroLAKES_v10_sa"
    lk.mkdir(parents=True)
    with open(lk / "lakes.npz", "wb") as fh:
        np.savez_compressed(fh, wkb=np.zeros(0, object), bbox=np.zeros((0, 4), "f4"),
                            area=np.zeros(0, "f4"))
    (lk / "info.json").write_text(json.dumps({"dataset": "HydroLAKES", "format": 1,
                                              "region": "sa", "bounds": [-93, -56, -32, 15]}))
    (lk / "done").touch()
    assert not hs.installed("lakes", d, "sa")          # -> download button shown


def test_lakes_prepared_by_0_19_1_are_kept(tmp_path):
    """No mark, but lakes under 1 km2 present: complete (0.19.1); the mark is
    added and no new download is requested."""
    d = tmp_path / "data"
    lk = storage.prepared_root(d) / "HydroLAKES_v10_sa"
    lk.mkdir(parents=True)
    import shapely
    g = [shapely.box(-50, -10, -49.995, -9.995), shapely.box(-48, -12, -47.97, -11.97)]
    with open(lk / "lakes.npz", "wb") as fh:
        np.savez_compressed(fh, wkb=np.array(shapely.to_wkb(g), dtype=object),
                            bbox=np.array(shapely.bounds(g), "f4"),
                            area=np.array([0.2, 5.0], "f4"))
    (lk / "info.json").write_text(json.dumps({"dataset": "HydroLAKES", "format": 1,
                                              "region": "sa", "bounds": [-93, -56, -32, 15]}))
    (lk / "done").touch()
    assert hs.installed("lakes", d, "sa")
    assert json.loads((lk / "info.json").read_text())["all_lakes"] is True
