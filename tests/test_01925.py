"""Tests for 1.0.0rc7: black symbol edges and the All sizes buttons."""
from types import SimpleNamespace

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from conftest import ROOT, new_app, session_file  # noqa: E402

CSV = ("Species,Lat,Long\n"
       "Aus bus,-10.1,-50.2\n"
       "Aus cus,-11.3,-49.1\n"
       "Dus eus,-12.4,-48.7\n")
TAXA = ["Aus bus", "Aus cus", "Dus eus"]


def _app(**state):
    (ROOT / ".uploads" / "sizes_rc7.csv").write_text(CSV, encoding="utf-8")
    return new_app(["sizes_rc7.csv"], group_mode="species", **state)


def _sizes(at):
    return [float(at.session_state[f"size::{t}"]) if f"size::{t}" in at.session_state
            else 7.0 for t in TAXA]


def test_all_sizes_move_together_and_keep_their_differences():
    at = _app(**{"size::Aus cus": 9.0})
    assert _sizes(at) == [7.0, 9.0, 7.0]
    at.button(key="sizes_larger").click().run()
    assert _sizes(at) == [7.5, 9.5, 7.5]
    at.button(key="sizes_smaller").click().run()
    at.button(key="sizes_smaller").click().run()
    assert _sizes(at) == [6.5, 8.5, 6.5]
    assert not at.exception


def test_the_buttons_stop_at_the_bounds_of_the_size_boxes():
    at = _app(**{"size::Aus bus": 3.0, "size::Dus eus": 20.0})
    assert at.button(key="sizes_smaller").disabled
    assert at.button(key="sizes_larger").disabled
    session_file().unlink(missing_ok=True)             # a fresh session
    at = _app(**{"size::Aus bus": 3.5, "size::Aus cus": 3.5, "size::Dus eus": 19.5})
    assert not at.button(key="sizes_smaller").disabled
    at.button(key="sizes_smaller").click().run()
    assert _sizes(at) == [3.0, 3.0, 19.0]
    assert at.button(key="sizes_smaller").disabled


def test_the_size_boxes_show_the_new_sizes():
    at = _app()
    at.button(key="sizes_larger").click().run()
    shown = [n.value for n in at.number_input if str(n.key).startswith("w::size::")]
    assert shown and all(v == 7.5 for v in shown)


def _drawn(over):
    from mapara import render
    fig, ax = plt.subplots()
    a = SimpleNamespace(colors=None, markers=None, sizes=None, point_size=7.0,
                        star_scale=2.2, points_over_stars=over, _display={},
                        legend_italic=True, legend_sections=None,
                        type_label="Type locality")
    pts = [(1, 1, "a", False, "Aus bus"), (2, 2, "b", True, "Aus bus"),
           (3, 3, "c", False, "Dus eus")]
    c = SimpleNamespace(args=a, groups=["Aus bus", "Dus eus"], pts=pts,
                        inside=list(pts), ax=ax, handles=[])
    render.draw_points(c)
    lines = list(ax.lines) + list(c.handles)
    plt.close(fig)
    return lines


def test_points_stars_and_legend_have_black_edges():
    for over in (False, True):
        lines = _drawn(over)
        assert len(lines) >= 5
        for ln in lines:
            if ln.get_marker() in (None, "None", ""):
                continue
            assert matplotlib.colors.to_hex(ln.get_markeredgecolor()) == "#000000"
            assert 0.4 <= ln.get_markeredgewidth() <= 0.7
