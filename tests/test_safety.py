"""0.19.1: data preservation, lakes after compaction, project dependencies,
hidden settings, validation and truthful provenance (review of 0.19)."""
import contextlib
import io
import json
import shutil
import zipfile

import numpy as np
import pytest

import relief_map as rm
from conftest import FIX, new_app
from mapara import hydrosheds as hs
from mapara import provenance as pv
from mapara import storage, water
from mapara.ui.project import ProjectError, make_project, read_project


def _managed_install(d):
    r = d / "hydrosheds" / "HydroRIVERS_v10_sa_shp"
    r.mkdir(parents=True)
    for e in ("shp", "shx", "dbf", "prj"):
        shutil.copy(FIX / f"HydroRIVERS_v10_test.{e}", r / f"HydroRIVERS_v10_sa.{e}")
    shutil.copytree(FIX / "lakes", d / "hydrosheds" / "HydroLAKES_polys_v10_shp")


# ---------------------------------------------------------------- 1. Remove
def test_remove_never_touches_unrelated_files(tmp_path):
    d = tmp_path / "data"
    d.mkdir()
    for f in (FIX / "basins").iterdir():                 # a layer at the root
        shutil.copy(f, d / f.name)
    (d / "research.csv").write_text("keep me")          # unrelated material
    mixed = d / "mixed"
    mixed.mkdir()
    for e in ("shp", "shx", "dbf", "prj"):
        shutil.copy(FIX / f"HydroRIVERS_v10_test.{e}", mixed / f"HydroRIVERS_v10_sa.{e}")
    (mixed / "notes.txt").write_text("keep me too")
    cache = tmp_path / "cache"
    for key, size, owned, ext in storage.usage(d, cache, tmp_path / "app"):
        storage.remove_files(owned, d, cache, tmp_path / "app")
    assert (d / "research.csv").read_text() == "keep me"
    assert (mixed / "notes.txt").exists()
    assert list(d.glob("hybas_*"))                       # user-placed layers kept
    assert (mixed / "HydroRIVERS_v10_sa.shp").exists()


def test_remove_deletes_only_owned_files(tmp_path):
    d = tmp_path / "data"
    _managed_install(d)
    (d / "hydrosheds" / "HydroRIVERS_v10_sa_shp" / "my_notes.txt").write_text("x")
    items = {k: owned for k, _, owned, _ in storage.usage(d, tmp_path / "c", tmp_path)}
    storage.remove_files(items["rivers"], d, tmp_path / "c", tmp_path)
    assert not list(d.rglob("HydroRIVERS*.shp"))
    assert (d / "hydrosheds" / "HydroRIVERS_v10_sa_shp" / "my_notes.txt").exists()
    assert d.exists() and (d / "hydrosheds").exists()


# ---------------------------------------------------------------- 2. lakes
def _two_lakes(tmp_path):
    """A world lakes file with one lake of 0.2 km2 and one of 5 km2."""
    import pyogrio.raw
    import shapely
    d = tmp_path / "data" / "hydrosheds" / "HydroLAKES_polys_v10_shp"
    d.mkdir(parents=True)
    g = [shapely.box(-50, -10, -49.995, -9.995), shapely.box(-48, -12, -47.97, -11.97)]
    pyogrio.raw.write(str(d / "HydroLAKES_polys_v10.shp"),
                      np.array(shapely.to_wkb(g), dtype=object),
                      [np.array([0.2, 5.0])], ["Lake_area"], crs="EPSG:4326",
                      geometry_type="Polygon", driver="ESRI Shapefile")
    return tmp_path / "data"


@pytest.mark.parametrize("min_area,expected", [(0.1, 2), (0.03, 2), (1.0, 1)])
def test_small_lakes_survive_compaction(tmp_path, min_area, expected):
    d = _two_lakes(tmp_path)
    with contextlib.redirect_stdout(io.StringIO()):
        storage.tidy(d, cache_dir=tmp_path / "c")
        g, got = water.load_lakes_used(str(d), (-51, -46, -13, -9), min_area,
                                       str(FIX / "natural_earth"), tmp_path / "c")
    assert got["loaded"] and len(g) == expected


# ---------------------------------------------------------------- 3. migration
def test_damaged_prepared_copy_never_destroys_a_source(tmp_path):
    d = tmp_path / "data"
    _managed_install(d)
    fake = storage.prepared_root(d) / "HydroRIVERS_v10_sa"
    fake.mkdir(parents=True)
    (fake / "done").touch()                                # marker only
    with contextlib.redirect_stdout(io.StringIO()):
        storage.tidy(d, cache_dir=tmp_path / "c")
    assert storage.valid_prepared(fake)                    # rebuilt properly
    with contextlib.redirect_stdout(io.StringIO()):
        lines, _ = water.load_rivers(d, (-50, -44, -15, -8), 100, tmp_path / "c")
    assert len(lines) > 0


def test_same_name_notes_and_user_placed_files_survive_tidy(tmp_path):
    d = tmp_path / "data"
    _managed_install(d)
    (d / "hydrosheds" / "HydroRIVERS_v10_sa_shp" / "HydroRIVERS_v10_sa.notes").write_text("x")
    mine = d / "my_layers"
    mine.mkdir()
    for e in ("shp", "shx", "dbf", "prj"):
        shutil.copy(FIX / f"HydroRIVERS_v10_test.{e}", mine / f"HydroRIVERS_v10_af.{e}")
    with contextlib.redirect_stdout(io.StringIO()):
        storage.tidy(d, cache_dir=tmp_path / "c")
    assert (d / "hydrosheds" / "HydroRIVERS_v10_sa_shp" / "HydroRIVERS_v10_sa.notes").exists()
    assert (mine / "HydroRIVERS_v10_af.shp").exists()        # never tidied


def test_automatic_migration_in_an_isolated_folder(tmp_path, monkeypatch):
    """The default (app tests switch it off): an old installation is tidied."""
    d = tmp_path / "data"
    _managed_install(d)
    assert storage.needs_tidy(d)
    with contextlib.redirect_stdout(io.StringIO()):
        storage.tidy(d, cache_dir=tmp_path / "c")
    assert not storage.needs_tidy(d)
    assert hs.installed("rivers", d, "sa") and hs.installed("lakes", d, "sa")


# ---------------------------------------------------------------- 4. DEM
def _proj(tmp_path, name, dem=None, **settings):
    f = tmp_path / f"{name}.csv"
    f.write_text("species,longitude,latitude\nAus bus,-50,-10\n")
    return make_project({"prev_files": [f.name], **settings}, [f], None,
                        dem_files=[dem] if dem else ())


def test_project_switching_never_changes_the_relief_source(tmp_path):
    from mapara.ui.project import apply_project
    from mapara.ui.config import WIDGETS
    dem = tmp_path / "mydem.tif"
    dem.write_bytes((FIX / "cris.tif").read_bytes())
    state = {**WIDGETS, "dem_file": str(dem)}
    a = _proj(tmp_path, "A", dem=dem, relief=True)
    b = _proj(tmp_path, "B", relief=True)                     # built-in relief
    up = tmp_path / "up"
    for data, expect in ((a, str(dem)), (b, ""), (a, "")):
        s, n, e, m = read_project(data, up)
        apply_project(state, s, e, m)
        assert state["dem_file"] == expect
    # B cleared the path; reopening A now reports the file as missing (not substituted)
    assert state["dem_required"][0]["name"] == "mydem.tif"


def test_unresolved_dependency_survives_saving(tmp_path):
    need = [{"name": "mydem.tif", "sha256": "a" * 64}]
    data = make_project({"relief": True}, [], None, dem_required=need)
    s, n, e, meta = read_project(data, tmp_path / "up")
    assert meta["dem"] == need


# ---------------------------------------------------------------- 5. hidden
@pytest.mark.usefixtures("clean_app")
def test_hidden_advanced_keeps_export_quality():
    at = new_app(["your_species.kml"], max_quality=True, export_dpi=2400, advanced=False,
                 width_preset="custom", width_cm=3.0)      # small: 2400 dpi is heavy
    assert at.session_state["export_dpi"] == 2400                  # not reset
    [b for b in at.button if b.label == "Create file"][0].click().run()
    assert "2400 dpi" in at.session_state["export"]["summary"]


# ---------------------------------------------------------------- 6. validation
@pytest.mark.parametrize("settings,edits", [
    ({"width_cm": [1, 2]}, {}), ({"export_dpi": "high"}, {}),
    ({}, {"a.csv#0": [True]}), ({"relief": "yes"}, {})])
def test_malformed_projects_write_nothing(tmp_path, settings, edits):
    f = tmp_path / "a.csv"
    f.write_text("species,longitude,latitude\nA b,-50,-10\n")
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("project.json", json.dumps({"meta": {"format": 1, "files": ["a.csv"]},
                                               "settings": settings, "edits": edits}))
        z.write(f, "files/a.csv")
    up = tmp_path / "up"
    with pytest.raises(ProjectError):
        read_project(buf.getvalue(), up)
    assert not up.exists() or not any(up.iterdir())


# ---------------------------------------------------------------- 7. provenance
def test_lakes_record_matches_the_loader(tmp_path):
    d = _two_lakes(tmp_path)
    with contextlib.redirect_stdout(io.StringIO()):
        storage.tidy(d, cache_dir=tmp_path / "c")
    for extent, used in (((-51, -46, -13, -9), True), ((10, 12, 40, 42), False)):
        args = rm.build_parser().parse_args(
            ["--no-relief", "--extent", *map(str, extent), "--lakes", str(d),
             "--lake-min-area", "0.05", "--data-dir", str(FIX / "natural_earth"),
             "--cache", str(tmp_path / "c"), "-o", str(tmp_path / "m.png"),
             "--dpi", "50"])
        with contextlib.redirect_stdout(io.StringIO()):
            info = rm.render(args)
        assert ("HydroLAKES" in {s["dataset"] for s in pv.sources(info)}) is used


# ---------------------------------------------------------------- UI fixes
@pytest.mark.usefixtures("clean_app")
def test_tab_titles_fixed_and_live_preview_remembered():
    at = new_app(["south_america_beetles.csv"])
    titles = [t.label for t in at.tabs][-3:]
    at.toggle(key="live_preview").set_value(False).run()
    df = at.session_state["points_df"]
    for i in range(3):                       # exclude several points
        df.iloc[i, df.columns.get_loc("Include")] = False
        at.run()
    assert [t.label for t in at.tabs][-3:] == titles        # no title change
    assert at.session_state["live_preview"] is False
