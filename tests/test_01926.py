"""Tests for 1.0.0rc8: the choice 'This column holds' is never dropped."""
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


# ------------------------------------------------- another copy already open
import json  # noqa: E402
import socket  # noqa: E402
import subprocess  # noqa: E402
import sys  # noqa: E402
import time  # noqa: E402

import pytest  # noqa: E402


@pytest.fixture()
def port(tmp_path, monkeypatch):
    monkeypatch.setenv("MAPARA_RUNNING_FILE", str(tmp_path / "running.json"))
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


def _listener(p, tmp_path=None, streamlit=True):
    """A program listening at the port. With streamlit=True it stands in for
    a Mapara: its command line holds 'streamlit', as a real one does."""
    import tempfile
    code = ("import socket,sys,time;s=socket.socket();"
            "s.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1);"
            "s.bind(('127.0.0.1',int(sys.argv[1])));s.listen();time.sleep(60)\n")
    d = Path(tempfile.mkdtemp())
    script = d / ("streamlit_standin.py" if streamlit else "other_server.py")
    script.write_text(code, encoding="utf-8")
    proc = subprocess.Popen([sys.executable, str(script), str(p)])
    from mapara import launch
    for _ in range(100):
        if launch.port_in_use(p):
            break
        time.sleep(0.05)
    return proc


def _write(p, **rec):
    from mapara import launch
    launch.record_file(p).write_text(json.dumps({"port": p, **rec}), encoding="utf-8")


def _run(p, answers=("",)):
    from mapara import launch
    said, asked, shown = [], [], []
    ok = launch.check(port=p, ask=lambda q="": asked.append(q) or answers[0],
                      say=said.append, show=shown.append)
    return ok, " ".join(said), asked, shown


def test_a_free_address_starts_at_once(port):
    assert _run(port) == (True, "", [], [])


def test_an_unknown_program_is_reported_and_left_alone(port):
    proc = _listener(port)
    try:
        ok, said, asked, _ = _run(port)
        assert not ok and "Another program is using the address" in said
        assert asked == ["Press Enter to close this window."]
        assert proc.poll() is None                         # not closed
        _write(port, version="1.0.0rc8", folder="/x", pid=999999999)   # dead pid
        ok, said, _, _ = _run(port)
        assert not ok and "Another program" in said
    finally:
        proc.kill()


def test_the_same_mapara_is_shown_in_the_browser(port):
    from mapara import launch
    from mapara.meta import VERSION
    proc = _listener(port)
    try:
        _write(port, version=VERSION, folder=str(launch.HERE), pid=proc.pid)
        ok, said, asked, shown = _run(port)
        assert not ok and said == "Mapara is already open. Showing it in your browser."
        assert shown == [f"http://127.0.0.1:{port}"] and asked == []
        assert proc.poll() is None
    finally:
        proc.kill()


def test_another_version_is_named_and_closed_on_enter(port, tmp_path):
    """Cris's case: the 1.0.0rc6 left open in the background was shown in the
    browser instead of the 1.0.0rc7 just unzipped."""
    from mapara.meta import VERSION
    proc = _listener(port)
    try:
        _write(port, version="1.0.0rc6", folder=str(tmp_path / "old"), pid=proc.pid)
        ok, said, asked, _ = _run(port)
        assert "version 1.0.0rc6, from the folder" in said and str(tmp_path / "old") in said
        assert f"start this one (version {VERSION})" in said
        assert ok and asked == [""]
        proc.wait(timeout=10)                              # closed
    finally:
        proc.kill()


def test_the_app_leaves_its_record_and_launchers_check_first(tmp_path, monkeypatch):
    from mapara import launch
    from mapara.meta import VERSION
    f = tmp_path / "rec.json"
    monkeypatch.setenv("MAPARA_RUNNING_FILE", str(f))
    monkeypatch.setattr(launch, "_noted", False)
    new_app()
    rec = json.loads(f.read_text(encoding="utf-8"))
    assert rec["version"] == VERSION and rec["port"] == 8501
    assert launch.same_folder(rec["folder"], ROOT)
    for name, test in (("Mapara.command", "[ $? -eq 3 ] && exit 0"),
                       ("Mapara.bat", "if errorlevel 3 if not errorlevel 4 goto :eof")):
        text = (ROOT / name).read_text(encoding="utf-8")
        assert text.index("-m mapara.launch") < text.index(test) \
            < text.index("-m streamlit run")


def test_the_check_command_exits_with_0_or_3(port):
    env = {**__import__("os").environ}
    r = subprocess.run([sys.executable, "-m", "mapara.launch"], cwd=ROOT, env=env,
                       capture_output=True, text=True, timeout=60)
    from mapara import launch
    assert r.returncode in (0, launch.DONT_START)


def test_a_record_naming_another_process_is_never_trusted(port, tmp_path):
    """The reviewer's case (rc8): server A holds the port, but the record names
    process B, as a record left by an earlier run could once the number is
    reused. rc8 said 'already open' for A, and on Enter closed B."""
    from mapara import launch
    from mapara.meta import VERSION
    a = _listener(port)
    b = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"])
    try:
        for version, folder in ((VERSION, str(launch.HERE)), ("1.0.0rc7", str(tmp_path))):
            _write(port, version=version, folder=folder, pid=b.pid)
            ok, said, asked, shown = _run(port)
            assert not ok and shown == []
            assert "Another program is using the address" in said
            assert "already open" not in said
            assert asked == ["Press Enter to close this window."]
            assert b.poll() is None and a.poll() is None       # nothing closed
    finally:
        a.kill()
        b.kill()


def test_a_program_that_is_not_streamlit_is_never_closed(port, tmp_path):
    """The record names the very process at the port, but it is not Mapara."""
    a = _listener(port, streamlit=False)
    try:
        _write(port, version="1.0.0rc7", folder=str(tmp_path), pid=a.pid)
        ok, said, _, _ = _run(port)
        assert not ok and "Another program" in said and a.poll() is None
    finally:
        a.kill()


def test_the_record_is_checked_again_just_before_closing(port, tmp_path, monkeypatch):
    """Between the question and Enter the copy may have been closed and the
    address taken by something else: nothing is closed then."""
    from mapara import launch
    a = _listener(port)
    try:
        _write(port, version="1.0.0rc7", folder=str(tmp_path), pid=a.pid)
        calls = []
        real = launch.running

        def once_then_gone(p=launch.PORT):
            calls.append(p)
            return real(p) if len(calls) == 1 else None
        monkeypatch.setattr(launch, "running", once_then_gone)
        ok, said, _, _ = _run(port)
        assert not ok and len(calls) == 2 and a.poll() is None
    finally:
        a.kill()


def test_the_port_owner_is_asked_of_the_system(port):
    from mapara import launch
    assert launch.port_owner(port) is None
    a = _listener(port)
    try:
        assert launch.port_owner(port) == a.pid
        assert "streamlit" in (launch.command_line(a.pid) or "").lower()
    finally:
        a.kill()
