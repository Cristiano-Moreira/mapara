"""Tests for 1.0.0rc8 to rc10: the choice 'This column holds' is never dropped,
the preview zoom in steps, and the launchers' check of the address."""
from pathlib import Path

from conftest import ROOT, new_app

CSV = ("Genus,Species,Longitude,Latitude\n"
       "Aus,bus,-60.1,-3.2\n"
       "Aus,cus,-61.3,-4.1\n"
       "Dus,eus,-62.4,-5.7\n")
NAME = "holds_rc8.csv"


def _store(at):
    return next(k for k in at.session_state
                if str(k).startswith(f"map::{NAME}") and str(k).endswith("::species_is"))


def _holds_radio(at):
    return next(r for r in at.radio if str(r.key).startswith("holds::"))


def _species(at):
    return sorted(set(at.session_state["points_df"]["Species"]))


def test_epithet_columns_give_full_names():
    (ROOT / ".uploads" / NAME).write_text(CSV, encoding="utf-8")
    at = new_app([NAME], group_mode="species")
    assert at.session_state[_store(at)] == "epithet"            # the guess
    assert _species(at) == ["Aus bus", "Aus cus", "Dus eus"]


def test_the_choice_survives_a_redraw_without_the_file():
    """Before rc8 the choice lived in the radio's own key. Streamlit drops such
    a key after any redraw in which the radio is not drawn, and the program
    then guessed again. A choice that differed from the guess was lost (seen
    as every species turning into 'Genus sp.' or back)."""
    (ROOT / ".uploads" / NAME).write_text(CSV, encoding="utf-8")
    at = new_app([NAME], group_mode="species")
    store = _store(at)
    _holds_radio(at).set_value("full").run()
    assert at.session_state[store] == "full"
    assert _species(at) == ["Aus sp.", "Dus sp."]
    at.multiselect(key="prev_files").set_value([]).run()        # radio not drawn
    at.run()
    at.multiselect(key="prev_files").set_value([NAME]).run()
    assert at.session_state[store] == "full"                    # kept
    _holds_radio(at).set_value("epithet").run()
    assert at.session_state[store] == "epithet"
    assert _species(at) == ["Aus bus", "Aus cus", "Dus eus"]
    assert not at.exception


def test_zoom_redraws_only_when_it_passes_into_another_step():
    """Cris's case: 80% to 110% redrew a South America map (6.6 s). Now the
    resolution comes in steps, and moves inside a step only resize the image."""
    from mapara.ui.main_area import PREVIEW_DPI_STEPS, preview_dpi
    assert preview_dpi(80) == preview_dpi(30) == 130
    assert preview_dpi(100) == 160
    assert preview_dpi(110) == preview_dpi(130) == 220
    assert all(preview_dpi(z) >= 160 * z / 100 or preview_dpi(z) == 450
               for z in range(30, 401, 10))
    assert len({preview_dpi(z) for z in range(30, 401, 10)}) == len(PREVIEW_DPI_STEPS)
    at = new_app(["your_species.kml"])
    at.slider(key="zoom").set_value(110).run()
    sig, png = at.session_state["preview_sig"], at.session_state["preview_png"]
    at.slider(key="zoom").set_value(130).run()                 # same step
    assert at.session_state["preview_sig"] == sig
    assert at.session_state["preview_png"] is png              # not redrawn
    at.slider(key="zoom").set_value(140).run()                 # next step
    assert at.session_state["preview_sig"] != sig
    assert at.session_state["preview_dpi"] == 300


# ------------------------------------------------- address already in use
import socket  # noqa: E402
import subprocess  # noqa: E402
import sys  # noqa: E402
import time  # noqa: E402

import pytest  # noqa: E402


@pytest.fixture()
def port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


def _listener(p):
    code = ("import socket,sys,time;s=socket.socket();"
            "s.bind(('127.0.0.1',int(sys.argv[1])));s.listen();time.sleep(60)")
    proc = subprocess.Popen([sys.executable, "-c", code, str(p)])
    from mapara import launch
    for _ in range(100):
        if launch.port_in_use(p):
            break
        time.sleep(0.05)
    return proc


def _run(p, answer=""):
    from mapara import launch
    said, asked, shown = [], [], []

    def ask(q=""):
        asked.append(q)
        if answer is None:
            raise EOFError
        return answer
    ok = launch.check(port=p, ask=ask, say=said.append, show=shown.append)
    return ok, " ".join(said), asked, shown


def test_a_free_address_starts_at_once(port):
    assert _run(port) == (True, "", [], [])


def test_an_address_in_use_is_explained_and_nothing_is_closed(port):
    """Cris's case: an rc6 left open in the background was shown instead of the
    rc7 just unzipped. Since rc10 the launcher says so and never closes
    anything (rc8 and rc9 could close the wrong program)."""
    proc = _listener(port)
    try:
        ok, said, asked, shown = _run(port)
        assert not ok
        assert said.startswith("Mapara, or another program, is already using the "
                               f"address Mapara needs (port {port}).")
        assert "Press Enter to show it in your browser." in said
        assert "restart the computer" in said and "start Mapara again." in said
        assert len(asked) == 1
        # rc11: Enter shows the address in the browser
        assert shown == [f"http://127.0.0.1:{port}"]
        time.sleep(0.5)
        assert proc.poll() is None                     # never closed
    finally:
        proc.kill()


def test_without_an_answer_nothing_is_opened(port):
    proc = _listener(port)
    try:
        ok, _, _, shown = _run(port, answer=None)      # end of input
        assert not ok and shown == []
        assert proc.poll() is None
    finally:
        proc.kill()


def test_a_missing_browser_does_not_stop_the_launcher(port):
    from mapara import launch
    proc = _listener(port)

    def no_browser(url):
        raise RuntimeError("no browser")
    try:
        assert launch.check(port=port, ask=lambda q="": "", say=lambda t: None,
                            show=no_browser) is False
    finally:
        proc.kill()


def test_the_launcher_never_closes_anything():
    """Since rc11 it may open the browser, after Enter, but it still never
    closes a program and never starts one."""
    import ast
    from mapara import launch
    tree = ast.parse((ROOT / "mapara" / "launch.py").read_text(encoding="utf-8"))
    tree.body = [n for n in tree.body                  # the docstring left out
                 if not (isinstance(n, ast.Expr) and isinstance(n.value, ast.Constant))]
    code = ast.unparse(tree)
    for word in ("kill", "signal", "terminate", "subprocess", "os.system", "Popen"):
        assert word not in code, word
    assert launch.DONT_START == 3


def test_the_launchers_check_first():
    for name, test in (("Mapara.command", "[ $? -eq 3 ] && exit 0"),
                       ("Mapara.bat", "if errorlevel 3 if not errorlevel 4 goto :eof")):
        text = (ROOT / name).read_text(encoding="utf-8")
        assert text.index("-m mapara.launch") < text.index(test) \
            < text.index("-m streamlit run")


def test_the_check_command_exits_with_0_or_3(port):
    """The command itself, with the port free and then taken."""
    from mapara import launch
    run = [sys.executable, "-c",                      # no real browser in a test
           "import sys, webbrowser; webbrowser.open = lambda u: print('SHOWN', u); "
           f"from mapara import launch; sys.exit(0 if launch.check({port}) "
           "else launch.DONT_START)"]
    r = subprocess.run(run, cwd=ROOT, input="\n", capture_output=True, text=True,
                       timeout=60)
    assert r.returncode == 0 and r.stdout == ""
    proc = _listener(port)
    try:
        r = subprocess.run(run, cwd=ROOT, input="\n", capture_output=True, text=True,
                           timeout=60)
        assert r.returncode == launch.DONT_START and "already using" in r.stdout
        assert f"SHOWN http://127.0.0.1:{port}" in r.stdout
        r = subprocess.run(run, cwd=ROOT, input="", capture_output=True, text=True,
                           timeout=60)                  # no answer at all
        assert r.returncode == launch.DONT_START and "SHOWN" not in r.stdout
        assert proc.poll() is None
    finally:
        proc.kill()
