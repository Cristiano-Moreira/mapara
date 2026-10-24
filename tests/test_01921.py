"""Tests for 0.19.21: the Diagnostic box in Details (versions, system, data,
kind of map, last error), which never carries records or private names."""
from pathlib import Path

import pytest

from conftest import new_app


def _diag(at):
    hit = [c.value for c in at.code if c.value.startswith("Mapará ")]
    assert hit, "no Diagnostic box"
    return hit[-1]


def test_diagnostic_lists_versions_and_never_private_data():
    from mapara.meta import VERSION
    at = new_app(["your_species.kml"])
    text = _diag(at)
    assert text.splitlines()[0] == f"Mapará {VERSION}"
    for word in ("System:", "Python", "streamlit", "certifi", "Data:", "Map:",
                 "points", "Last drawing: ok", "Last error: (none)"):
        assert word in text, word
    df = at.session_state["points_df"]
    private = set(df["FileLabel"]) | set(df["Name"]) | set(df["Genus"]) | \
        set(df["Species"]) | {"your_species.kml", "your_species"}
    for word in private:
        if len(str(word)) >= 3:
            assert str(word) not in text, word
    for lon in df["Longitude"]:                 # no coordinates
        assert f"{lon:.3f}" not in text and str(lon) not in text
    assert str(Path.home()) not in text


def test_last_error_is_kept_and_cleaned(monkeypatch):
    """A failed drawing: the error is in the box, with taxon names, point-file
    names and the home folder replaced."""
    from mapara import engine
    at = new_app(["your_species.kml"])
    taxon = sorted(set(at.session_state["points_df"]["FileLabel"]))[0]

    def boom(args):
        raise RuntimeError(f"cannot draw {taxon} from "
                           f"{Path.home() / 'Desktop' / 'your_species.kml'}")
    monkeypatch.setattr(engine, "render", boom)
    at.session_state["preview_sig"] = "x"        # force a new drawing
    at.button[0].click().run() if not at.session_state["live_preview"] else at.run()
    text = _diag(at)
    assert "Last drawing: failed" in text
    assert "RuntimeError: cannot draw <taxon> from ~" in text
    assert "<points file>" in text and taxon not in text


def test_scrub_rules():
    from mapara.diagnostic import scrub
    home = str(Path.home())
    t = scrub(f"{home}/x/Gobio gobio.csv Gobio gobio Gobio sp Ab Gobiofoo",
              [("Gobio gobio", "<taxon>"), ("Gobio", "<taxon>"), ("Ab", "<taxon>"),
               ("Gobio gobio.csv", "<points file>")])
    assert t == "~/x/<points file> <taxon> <taxon> sp Ab Gobiofoo"


@pytest.mark.parametrize("where", ["save", "read"])
def test_quiet_problems_leave_a_note(tmp_path, monkeypatch, where):
    from mapara import diagnostic
    from mapara.ui import state
    diagnostic.NOTES.clear()
    if where == "save":
        bad = tmp_path / "is_a_folder"
        bad.mkdir()
        monkeypatch.setattr(state, "last_session_file", lambda: bad)
        from types import SimpleNamespace
        monkeypatch.setattr(state, "st", SimpleNamespace(session_state={"a": 1}))
        state.save_memory()
        assert "could not save the appearance settings" in " ".join(diagnostic.NOTES)
    else:
        diagnostic.note("the remembered settings could not be read, defaults used "
                        "(JSONDecodeError)")
        assert len(diagnostic.NOTES) == 1
    text = diagnostic.build("m", "d", "ok", None)
    assert "Notes: " in text and "(none)" not in text.split("Notes: ")[1]


def test_a_damaged_remembered_session_leaves_a_note():
    from mapara import diagnostic
    from conftest import session_file
    diagnostic.NOTES.clear()
    f = session_file()
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text("{damaged", encoding="utf-8")
    try:
        at = new_app()
        assert any("remembered settings could not be read" in n
                   for n in diagnostic.NOTES), list(diagnostic.NOTES)
        assert not at.exception
    finally:
        f.unlink(missing_ok=True)




def test_line_endings_are_fixed_for_git():
    """Found by the first run of the tests on GitHub (0.19.22): a repository
    committed from a Mac stored Mapara.bat with LF. .gitattributes keeps CRLF
    for the Windows scripts and LF for the Mac ones on every checkout."""
    from conftest import ROOT
    rules = (ROOT / ".gitattributes").read_text(encoding="utf-8")
    assert "*.bat              text eol=crlf" in rules
    assert "tools/LEIA-ME.txt  text eol=crlf" in rules
    assert "*.command          text eol=lf" in rules


@pytest.mark.parametrize("width,dpi", [(8, 300), (12, 600), (17, 160)])
def test_figures_have_exactly_the_chosen_width(tmp_path, width, dpi):
    """Found by the first run of the tests on macOS: an 8 cm figure came out
    7.9 cm, because the saved area was measured again with the text of the
    export resolution. Now the width is the chosen one to the pixel, and the
    PDF to a hundredth of a millimetre."""
    from PIL import Image
    from pypdf import PdfReader
    from test_engine import BASE, run_cli
    png = tmp_path / "m.png"
    args = [a for a in BASE if a not in ("--dpi", "100")]
    run_cli(*args, "--dpi", str(dpi), "--width-cm", str(width), "--legend", "always",
            "--cache", tmp_path, "-o", png)
    assert Image.open(png).width == round(width / 2.54 * dpi)
    pdf = tmp_path / "m.pdf"
    run_cli(*args, "--dpi", str(dpi), "--width-cm", str(width), "--cache", tmp_path,
            "-o", pdf)
    w = float(PdfReader(pdf).pages[0].mediabox.width) / 72 * 2.54
    assert abs(w - width) < 0.01
