"""Tests for the corrections in 0.19.11."""
import contextlib
import io

import matplotlib.axes
import pytest

import relief_map as rm
from conftest import FIX


def _legend_labels(monkeypatch, tmp_path, kmls, legend):
    seen = []
    real = matplotlib.axes.Axes.legend

    def spy(self, *a, **k):
        seen.append([h.get_label() for h in k.get("handles", [])])
        return real(self, *a, **k)
    monkeypatch.setattr(matplotlib.axes.Axes, "legend", spy)
    args = ["--no-relief", "--kml", *kmls, "--extent", "-57", "-41", "-19", "-1",
            "--data-dir", FIX / "natural_earth", "--dpi", "80", "--legend", legend,
            "--type-label", "Holotype", "--cache", tmp_path, "-o", tmp_path / "m.png"]
    with contextlib.redirect_stdout(io.StringIO()):
        rm.main([str(a) for a in args])
    return seen[0] if seen else []


def test_star_in_the_legend_with_a_single_taxon(monkeypatch, tmp_path):
    """A one-species map with its holotype marked: with Legend > always the
    legend shows the star too (before 0.19.11 only with two or more taxa)."""
    labels = _legend_labels(monkeypatch, tmp_path, [FIX / "sp2.kml"], "always")
    assert "Holotype" in labels


def test_star_in_the_legend_with_several_taxa(monkeypatch, tmp_path):
    labels = _legend_labels(monkeypatch, tmp_path,
                            [FIX / "your_species.kml", FIX / "sp2.kml"], "auto")
    assert "Holotype" in labels


def test_no_star_entry_without_stars(monkeypatch, tmp_path):
    kml = tmp_path / "plain.kml"
    kml.write_text('<kml><Document><name>Plain</name><Placemark><name>a</name><Point>'
                   '<coordinates>-50,-10</coordinates></Point></Placemark>'
                   '</Document></kml>', encoding="utf-8")
    labels = _legend_labels(monkeypatch, tmp_path, [kml], "always")
    assert labels and "Holotype" not in labels


def test_a_single_taxon_with_auto_legend_still_has_no_legend(monkeypatch, tmp_path):
    assert _legend_labels(monkeypatch, tmp_path, [FIX / "sp2.kml"], "auto") == []


# ------------------------------------- small rivers across wide rivers and lakes
def _grid_with_lake():
    """A 0.5° × 0.5° Copernicus-like grid (6" cells): hilly land with a flat
    'ria' 4 m high in the middle columns, as Copernicus has on the lower Tapajós."""
    import numpy as np
    from mapara.geo import Grid
    g = Grid(-55.5, -55.0, -3.0, -2.5, 6 / 3600)
    rng = np.random.default_rng(1)
    g.data[:] = 20 + rng.random(g.data.shape) * 15            # land, never flat
    cols = (np.arange(g.ncols) * g.res) + g.west
    lake = (cols > -55.3) & (cols < -55.15)
    g.data[:, lake] = 4.0                                     # flat water
    g.source = "copernicus"
    return g


def test_flat_water_is_found_and_land_is_not():
    from mapara.water import flat_water_mask
    g = _grid_with_lake()
    m = flat_water_mask(g)
    lon = lambda x: int((x - g.west) / g.res)                  # noqa: E731
    assert m[:, lon(-55.22)].all()                             # the lake
    assert not m[:, lon(-55.4)].any() and not m[:, lon(-55.05)].any()


def test_small_flat_patches_on_land_are_not_water():
    """A few cells with the same height (rounding on very flat land) are not a
    lake: only patches of at least FLAT_WATER_MIN_KM2 count."""
    from mapara.water import flat_water_mask
    g = _grid_with_lake()
    g.data[:] = 30 + __import__("numpy").random.default_rng(2).random(g.data.shape) * 9
    g.data[10:14, 10:14] = 25.0                                # about 0.5 km2
    assert flat_water_mask(g) is None


def _lines():
    import numpy as np
    cross = [np.array([[-55.12, -2.6 - k * 0.05], [-55.28, -2.6 - k * 0.05]])
             for k in range(4)]                                # the artefact
    land = np.array([[-55.48, -2.9], [-55.45, -2.85], [-55.43, -2.88],
                     [-55.40, -2.82], [-55.38, -2.86]])       # a real stream
    main = np.array([[-55.28, -2.99], [-55.25, -2.75], [-55.27, -2.51]])
    return cross + [land, main], np.array([150.0] * 4 + [150.0, 490000.0])


def test_straight_tributaries_across_the_lake_are_counted():
    from mapara.water import straight_lines_over_water
    lines, area = _lines()
    assert straight_lines_over_water(lines, area, _grid_with_lake()) == 4


def test_a_winding_stream_and_the_main_channel_are_not_counted():
    from mapara.water import straight_lines_over_water
    lines, area = _lines()
    assert straight_lines_over_water(lines[4:], area[4:], _grid_with_lake()) == 0


def test_reaches_leaving_the_map_do_not_borrow_water_from_its_edge():
    """Reviewer's case: reaches that cross the map only over land and go on
    beyond its southern edge, where the edge cells are water. Before the fix
    the points outside were moved onto those edge cells and counted."""
    import numpy as np
    from mapara.water import straight_lines_over_water
    g = _grid_with_lake()
    g.data[-5:, :] = 4.0                      # a flat water strip along the south edge
    lines = [np.array([[-55.45 + k * 0.02, -2.90], [-55.45 + k * 0.02, -3.40]])
             for k in range(3)]               # straight, dry inside, mostly outside
    assert straight_lines_over_water(lines, np.array([100.0] * 3), g) == 0


def test_nothing_is_counted_without_copernicus_relief():
    from mapara.water import straight_lines_over_water
    lines, area = _lines()
    assert straight_lines_over_water(lines, area, None) == 0


def test_the_lines_are_drawn_unchanged_and_the_map_gets_the_notice(monkeypatch, tmp_path):
    """Variant B (Cris's choice): HydroRIVERS is drawn exactly as it is, and the
    notice explains the lines and points to the open water layer."""
    import numpy as np
    from mapara import render
    lines, area = _lines()
    drawn = {}
    monkeypatch.setattr(render, "load_rivers", lambda *a, **k: (lines, area))
    monkeypatch.setattr(render, "draw_rivers",
                        lambda ax, l, ar, *a: drawn.update(lines=l, area=ar))
    grid = _grid_with_lake()

    class C:                                        # just what the step reads
        args = type("A", (), dict(rivers="x", river_min_area=70, output="m.png",
                                  max_quality=False, cache=tmp_path, river_width=(0.2, 1),
                                  river_color="#123456", river_alpha=1.0,
                                  open_water=False, lakes=None))()
        extent, res, ax = (-55.5, -55.0, -3.0, -2.5), 0.001, None
    C.grid = grid
    C.use = lambda *a, **k: None
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        render.draw_water(C)
    assert drawn["lines"] is lines and np.array_equal(drawn["area"], area)
    assert "Possible straight lines across wide rivers or lakes" in out.getvalue()
    assert "They are not real channels" not in out.getvalue()
    assert "open water: rivers and lakes (JRC)" in out.getvalue()


def test_no_notice_when_open_water_is_on():
    import inspect
    from mapara import render
    src = inspect.getsource(render)
    assert 'not getattr(a, "open_water", False)' in src


# ------------------------------------- the sidebar stays on the tab in use
def _before_tabs(at):
    kinds = []
    for el in at.sidebar.children.values():
        if type(el).__name__ == "Tabs":
            break
        kinds.append(type(el).__name__)
    return kinds


@pytest.mark.usefixtures("clean_app")
def test_a_one_time_message_does_not_move_the_sidebar_tabs():
    """After opening a project (or loading, resetting or deleting a style) a
    message shows once above the tabs. If it simply disappeared at the next
    change, the tabs would move down one place and the browser would rebuild
    them, sending the sidebar back to 1 · Points (Cris, 0.19.11: changing
    'Margin around points' in 2 · Map right after opening a project)."""
    from conftest import new_app
    at = new_app(["your_species.kml"])
    at.session_state["style_msg"] = "Opened the project"
    at.run()
    with_msg = _before_tabs(at)
    at.slider(key="margin").set_value(0.25).run()          # the message is gone
    assert len(_before_tabs(at)) == len(with_msg)          # tabs in the same place
