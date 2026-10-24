"""Tests for the changes in 0.19.13."""
import contextlib
import io
import types
import zipfile
from pathlib import Path

import matplotlib
import numpy as np
import pytest

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import shapely  # noqa: E402

import relief_map as rm  # noqa: E402
from conftest import FIX  # noqa: E402
from mapara import hydrosheds as hs  # noqa: E402
from mapara import render, storage  # noqa: E402
from mapara.layout import LOCATOR_REGIONS, locator_area  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]


# ------------------------------------------------------------- locator map region
@pytest.mark.parametrize("extent, name", [
    ((-60, -50, -10, 0), "South America"),          # Amazon
    ((5, 15, 45, 52), "Europe"),                    # Rhine, Danube
    ((-20, -10, 10, 20), "Africa"),
    ((140, 155, -40, -25), "Oceania"),
    ((-100, -90, 15, 25), "North and Central America"),
    ((-80, -77, 7, 10), "North and Central America"),   # Panama
    ((-6.5, -5, 35, 36.5), "Africa"),                   # Tangier
    ((-62, -58, 6, 11), "South America"),               # Orinoco delta
    ((-68, -65, 10, 11), "South America"),              # Venezuelan coast
    ((-62, -60, 14, 16), "North and Central America"),  # Lesser Antilles
])
def test_auto_locator_is_the_continent_of_the_map(extent, name):
    assert locator_area(extent, "auto")[0] == name


def test_auto_locator_between_continents_holds_the_whole_map():
    name, (w, e, s, n) = locator_area((-10, 15, 30, 42), "auto")   # Gibraltar
    assert "Europe" in name and "Africa" in name
    assert w <= -10 and e >= 15 and s <= 30 and n >= 42


def test_a_chosen_locator_region_is_used_as_it_is():
    assert locator_area((5, 15, 45, 52), "sa") == LOCATOR_REGIONS["sa"]
    assert locator_area((5, 15, 45, 52), "world")[0] == "World"


def test_south_american_maps_keep_the_old_locator_area():
    """Maps made before 0.19.13 (always South America) look the same."""
    assert locator_area((-57, -41, -19, -1), "auto")[1] == (-82.0, -34.0, -56.0, 13.0)


def test_european_map_draws_its_box_inside_the_locator(tmp_path):
    out = tmp_path / "eu.png"
    log = io.StringIO()
    with contextlib.redirect_stdout(log):
        rm.main([str(a) for a in [
            "--no-relief", "--csv", _csv(tmp_path, [(8, 48, "A", ""), (12, 47, "A", "")]),
            "--extent", "5", "15", "44", "52", "--inset", "auto",
            "--inset-region", "auto", "--data-dir", FIX / "natural_earth",
            "--dpi", "60", "--cache", tmp_path, "-o", out]])
    assert "Locator map: Europe (auto)" in log.getvalue()
    assert out.exists()


def _csv(tmp_path, rows):
    p = tmp_path / "pts.csv"
    p.write_text("lon,lat,species,type\n" + "".join(
        f"{x},{y},{sp},{t}\n" for x, y, sp, t in rows), encoding="utf-8")
    return p


# ------------------------------------------------------------- hidden points
def _run(tmp_path, rows, *extra):
    log = io.StringIO()
    with contextlib.redirect_stdout(log):
        rm.main([str(a) for a in [
            "--no-relief", "--csv", _csv(tmp_path, rows), "--extent", "-60", "-40",
            "-25", "-5", "--data-dir", FIX / "natural_earth", "--dpi", "60",
            "--width-cm", "12", "--cache", tmp_path, "-o", tmp_path / "m.png", *extra]])
    return log.getvalue()


BRITSKII = [(-50.00, -15.00, "Odontostilbe britskii", "holotype"),
            (-50.03, -15.02, "Odontostilbe britskii", ""),
            (-49.98, -15.01, "Odontostilbe britskii", "")]


def test_points_under_a_star_are_reported(tmp_path):
    log = _run(tmp_path, BRITSKII)
    assert "Points possibly hidden under other symbols" in log
    assert "Odontostilbe britskii: 2 localities under a type-locality star." in log
    assert "Draw points over the stars" in log


def test_drawing_points_over_the_stars_shows_both(tmp_path):
    log = _run(tmp_path, BRITSKII, "--points-over-stars")
    assert "hidden under other symbols" not in log


def test_a_point_under_another_taxon_is_reported(tmp_path):
    log = _run(tmp_path, [(-45.00, -10.00, "Aus bus", ""),
                          (-45.01, -10.00, "Cus dus sp.", "")])
    assert "Aus bus: 1 locality under a symbol of Cus dus sp. No point" in log
    assert "Draw points over the stars" not in log      # nothing to tick for that


def test_points_apart_are_not_reported(tmp_path):
    log = _run(tmp_path, [(-50, -15, "A", "holotype"), (-48, -13, "A", ""),
                          (-45, -10, "B", "")])
    assert "hidden under other symbols" not in log


def test_the_same_taxon_on_the_same_spot_is_not_hidden(tmp_path):
    """Two records of one taxon at one place look the same either way."""
    log = _run(tmp_path, [(-45, -10, "A", ""), (-45.001, -10, "A", "")])
    assert "hidden under other symbols" not in log


# ------------------------------------------------------------- basin emphasis
def _ctx(extent, grid=None, sea=None):
    fig, ax = plt.subplots()
    w, e, s, n = extent
    ax.set_xlim(w, e)
    ax.set_ylim(s, n)
    a = types.SimpleNamespace(data_dir=str(FIX / "natural_earth"), preset="regional")
    c = render.MapContext(args=a, pts=[], groups=[], extent=extent, fig=fig, ax=ax)
    c.grid, c.relief_sea = grid, sea
    return c


def test_basin_emphasis_does_not_darken_the_sea_on_a_plain_map():
    extent = (-52, -32, -14, -2)
    c = _ctx(extent)
    basin = shapely.box(-50.5, -20, -47, 0)
    outside = shapely.difference(shapely.box(-53, -15, -31, -1), basin)
    render._darken_land(c, outside, 0.5)
    patch = c.ax.patches[-1]
    path = patch.get_path()
    assert path.contains_point((-40, -8))           # land outside the basin
    assert not path.contains_point((-33, -12))      # the Atlantic
    assert not path.contains_point((-49, -8))       # the basin itself
    plt.close(c.fig)


def test_basin_emphasis_follows_the_relief_sea():
    from mapara.geo import Grid
    g = Grid(-40.0, -30.0, -10.0, 0.0, 0.1)
    g.data[:] = 100.0
    g.data[:, 60:] = np.nan                          # sea east of -34
    c = _ctx((-40, -30, -10, 0), grid=g)
    outside = shapely.difference(shapely.box(-41, -11, -29, 1),
                                 shapely.box(-40, -10, -37, 0))
    render._darken_land(c, outside, 0.5)
    im = c.ax.images[-1]
    arr = im.get_array()
    assert arr.mask[:, 60:].all() and not arr.mask[:, :60].any()   # land only
    assert im.get_clip_path() is not None                       # basin cut out
    assert c.ax.get_xlim() == (-40, -30)                         # frame kept
    plt.close(c.fig)


def test_basin_emphasis_without_sea_darkens_everything_outside():
    from mapara.geo import Grid
    g = Grid(-50.0, -45.0, -10.0, -5.0, 0.1)
    g.data[:] = 300.0
    c = _ctx((-50, -45, -10, -5), grid=g)
    render._darken_land(c, shapely.box(-51, -11, -48, -4), 0.4)
    assert not c.ax.images and c.ax.patches
    plt.close(c.fig)


# ------------------------------------------------------------- Windows installs
def test_replace_waits_while_the_system_refuses(tmp_path, monkeypatch):
    src, dst = tmp_path / "a.partial", tmp_path / "a"
    src.mkdir()
    real, calls = Path.replace, []

    def flaky(self, target):
        calls.append(1)
        if len(calls) < 3:
            raise PermissionError(5, "Acesso negado")
        return real(self, target)
    monkeypatch.setattr(Path, "replace", flaky)
    monkeypatch.setattr(storage.time, "sleep", lambda s: None)
    storage.replace_path(src, dst, wait=5)
    assert dst.is_dir() and len(calls) == 3


def test_replace_gives_up_with_a_clear_error(tmp_path, monkeypatch):
    src = tmp_path / "a.partial"
    src.mkdir()

    def never(self, target):
        raise PermissionError(5, "Acesso negado")
    monkeypatch.setattr(Path, "replace", never)
    with pytest.raises(storage.InstallBlocked):
        storage.replace_path(src, tmp_path / "a", wait=0.05)
    assert src.is_dir()


def _basins_zip(folder):
    z = folder / "hybas_sa_lev01-12_v1c.zip"
    with zipfile.ZipFile(z, "w") as zf:
        for f in (FIX / "basins").iterdir():
            zf.write(f, f.name)
    return z


def test_blocked_install_keeps_the_zip_and_names_it(tmp_path, monkeypatch):
    """The case of WinError 5 after a complete download: the job says which
    zip to install later, the zip stays and no temporary folder is left."""
    d = tmp_path / "hydrosheds"
    d.mkdir()
    z = _basins_zip(d)

    def never(src, dst, wait=None):
        raise storage.InstallBlocked("[WinError 5] Acesso negado")
    monkeypatch.setattr(hs, "replace_path", never)
    job = hs.Job("basins", "sa")
    hs._run(job, tmp_path, None, zip_path=z)
    assert job.stage == "failed" and job.blocked == z.name
    assert z.exists()
    assert not [p for p in d.iterdir() if p.name.endswith(".partial")]
    # once the system lets go, the same zip installs with no new download
    monkeypatch.undo()
    job = hs.Job("basins", "sa")
    hs._run(job, tmp_path, None, zip_path=z)
    assert job.stage == "done"


def test_blocked_message_points_to_the_zip_not_the_internet():
    from mapara.ui.texts import T
    msg = T["hs_blocked"].format(f="HydroLAKES_polys_v10_shp.zip", err="x")
    assert "Install HydroLAKES_polys_v10_shp.zip" in msg and "4 · Data" in msg
    assert "internet" not in msg.lower()


def test_installer_silences_the_path_warnings():
    bat = (ROOT / "Instalar.bat").read_text(encoding="utf-8")
    pip = [ln for ln in bat.splitlines() if "-m pip install" in ln]
    assert len(pip) == 3 and all("--no-warn-script-location" in ln for ln in pip)


# ------------------------------------------------------------- interface
def test_data_has_its_own_tab():
    from conftest import new_app
    at = new_app([])
    labels = [t.label for t in at.sidebar.tabs]
    assert labels == ["1 · Points", "2 · Map", "3 · Layout", "4 · Data"]
    assert not any(e.label.startswith("Data folder") for e in at.sidebar.expander)


def test_new_settings_are_kept_in_projects():
    from mapara.ui.project import _schema
    rules, _ = _schema()
    assert rules["inset_region"]("eu") and not rules["inset_region"]("mars")
    assert rules["points_over_stars"](True) and not rules["points_over_stars"]("yes")


def test_sidebar_sections_are_drawn_as_cards():
    src = (ROOT / "mapara" / "ui" / "widgets.py").read_text(encoding="utf-8")
    assert "[data-testid=stSidebar] [data-testid=stExpander] summary" in src


# ------------------------------------------------------------- after the review
def test_points_over_stars_never_cover_the_star(tmp_path, monkeypatch):
    """Reviewer's case: one taxon, a type and a plain record at the same spot,
    Star size 1.0. With the points over the stars, the star's outline is
    still drawn above the point."""
    import matplotlib.axes
    drawn = []
    real = matplotlib.axes.Axes.plot

    def spy(self, *a, **k):
        drawn.append(k)
        return real(self, *a, **k)
    monkeypatch.setattr(matplotlib.axes.Axes, "plot", spy)
    _run(tmp_path, [(-50, -15, "A", "holotype"), (-50, -15, "A", "")],
         "--points-over-stars", "--star-scale", "1.0")
    pts = [k for k in drawn if k.get("marker") == "o"]
    outline = [k for k in drawn if k.get("marker") == "*" and k.get("mfc") == "none"]
    assert pts and outline
    assert outline[0]["zorder"] > pts[0]["zorder"]


def test_a_finished_download_that_cannot_be_renamed(tmp_path, monkeypatch):
    """Blocked while renaming .part to .zip: the job says to click the same
    button again (not 'Install ?'), and the .part is kept whole."""
    d = tmp_path / "hydrosheds"
    d.mkdir()
    src = tmp_path / "src.zip"
    _basins_zip(tmp_path).rename(src)
    monkeypatch.setattr(hs, "url", lambda p, r: src.as_uri())
    monkeypatch.setattr(hs, "remote_size", lambda p, r: src.stat().st_size / 1e6)

    def never(a, b, wait=None):
        raise storage.InstallBlocked("[WinError 5] Acesso negado")
    monkeypatch.setattr(hs, "replace_path", never)
    job = hs.Job("basins", "sa")
    hs._run(job, tmp_path, None)
    assert job.stage == "failed" and job.blocked_part and not job.blocked
    part = d / (Path(src.as_uri()).name.replace(".zip", ".part"))
    assert part.exists() and part.stat().st_size == src.stat().st_size
    from mapara.ui.texts import T
    assert "same download" in T["hs_blocked_part"]


class _Opener:
    """A server for _fetch: answers 416 with the given Content-Range while the
    request asks for a range, then sends `body` whole."""
    def __init__(self, rng, body=b""):
        self.rng, self.body, self.calls = rng, body, 0

    def open(self, req, timeout=0):
        import email.message
        import urllib.error
        self.calls += 1
        if req.get_header("Range"):
            h = email.message.Message()
            h["Content-Range"] = self.rng
            raise urllib.error.HTTPError(req.full_url, 416, "Range Not Satisfiable",
                                         h, None)
        body = self.body

        class R(io.BytesIO):
            status = 200
            headers = {"Content-Length": str(len(body))}
        return R(body)


def test_a_complete_part_is_not_downloaded_again(tmp_path, monkeypatch):
    """416 with the server's size equal to what we have: complete."""
    part = tmp_path / "x.part"
    part.write_bytes(b"0123456789")
    srv = _Opener("bytes */10")
    monkeypatch.setattr(hs, "_opener", lambda: srv)
    assert hs._fetch("https://example.org/x.zip", part, lambda d, t: None) == 10
    assert srv.calls == 1


def test_a_part_of_another_size_is_downloaded_again(tmp_path, monkeypatch):
    """Reviewer's case: 20 bytes here, the server says 10. Not accepted: the
    file is fetched again from the start."""
    part = tmp_path / "x.part"
    part.write_bytes(b"x" * 20)
    srv = _Opener("bytes */10", body=b"0123456789")
    monkeypatch.setattr(hs, "_opener", lambda: srv)
    assert hs._fetch("https://example.org/x.zip", part, lambda d, t: None) == 10
    assert part.read_bytes() == b"0123456789"


def test_a_finished_part_is_renamed_without_a_new_transfer(tmp_path, monkeypatch):
    """After a refused rename the .part is complete: the next click checks its
    exact size and only renames and installs it."""
    d = tmp_path / "hydrosheds"
    d.mkdir()
    z = _basins_zip(tmp_path)
    part = d / "hybas_sa_lev01-12_v1c.part"
    part.write_bytes(z.read_bytes())
    monkeypatch.setattr(hs, "url", lambda p, r: "https://example.org/" + z.name)
    monkeypatch.setattr(hs, "remote_bytes", lambda p, r: z.stat().st_size)
    monkeypatch.setattr(hs, "remote_size", lambda p, r: z.stat().st_size / 1e6)

    def no_transfer(*a, **k):
        raise AssertionError("downloaded again")
    monkeypatch.setattr(hs, "_fetch", no_transfer)
    job = hs.Job("basins", "sa")
    hs._run(job, tmp_path, None)
    assert job.stage == "done", job.error
    assert not part.exists()


def test_darkening_follows_land_below_sea_level_in_an_own_file():
    """Own elevation file with land at -5 m and +5 m: the relief shows both as
    land, so both are darkened outside the basin."""
    from mapara.geo import Grid
    from mapara.relief import relief_land
    g = Grid(-50.0, -49.0, -10.0, -9.0, 0.1)
    g.data[:, :5] = -5.0
    g.data[:, 5:] = 5.0
    g.source = "own"
    assert relief_land(g, "regional").all()
    c = _ctx((-50, -49, -10, -9), grid=g)
    c.args.preset = "regional"
    render._darken_land(c, shapely.box(-51, -11, -49.5, -8), 0.5)
    assert not c.ax.images      # no sea at all: drawn as one plain shape
    plt.close(c.fig)
