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


SECRETS = ["Gobio gobio", "GOBIO GOBIO", "Gobio_gobio", "Ab", "X1",
           "MNRJ 0001", "S\u0131tio_Secreto.csv", "sítio_secreto.csv",
           "Si\u0301tio_Secreto.csv", "BACIA SÃO JOÃO", "Pasta Secreta KML",
           "-50.123456", "-10.654321", "-57", "-41", "-17",
           "C:\\Users\\cristiano", "c:/users/cristiano", "/dados/pesquisa/relevo_privado.tif",
           "Hyphessobrycon outro_projeto"]


def test_last_error_never_carries_the_message(monkeypatch):
    """Review of 1.0.0rc1: names in other cases, short names, coordinates,
    the map area, Windows paths and names from another project all survived
    the old cleaning. Now no part of the message is kept: only the type of
    the error and the places in Mapará's code."""
    from mapara import engine
    at = new_app(["your_species.kml"])
    msg = " ".join(SECRETS) + " point (-50.123456, -10.654321) extent=(-57, -41, -17, -1)"

    def boom(args):
        raise RuntimeError(msg)
    monkeypatch.setattr(engine, "render", boom)
    at.session_state["preview_sig"] = "x"        # force a new drawing
    at.button[0].click().run() if not at.session_state["live_preview"] else at.run()
    text = _diag(at)
    err = text.split("Last error: ", 1)[1].split("\n")[0]
    assert err.split(" ", 1)[1].startswith("RuntimeError in ")
    assert "main_area" in err or "args.run" in err
    for word in SECRETS + ["cannot", "point (", "extent="]:
        assert word not in text, word


def test_a_real_error_of_the_program_leaves_no_area(tmp_path):
    """Reviewer's case: an inverted map area makes the program's own
    ValueError, whose message holds the four limits."""
    at = new_app(["your_species.kml"], auto_extent=False, ext_w=-41.123456,
                 ext_e=-57.654321, ext_s=-19.123456, ext_n=-1.654321)
    text = _diag(at)
    assert "Last drawing: failed" in text
    for v in ("41.12", "57.65", "19.12", "1.654"):
        assert v not in text, v
    assert "Error in " in text


def test_error_summary_keeps_only_type_and_code_places():
    from mapara.diagnostic import error_summary
    try:
        raise KeyError("Gobio gobio at -50.1, -10.2 in /home/cris/secret.csv")
    except KeyError as exc:
        out = error_summary(exc)
    assert "KeyError" in out and "Gobio" not in out and "secret" not in out
    assert "-50.1" not in out


def test_notes_are_fixed_sentences():
    from mapara import diagnostic
    diagnostic.NOTES.clear()
    diagnostic.note("cache_not_tidied", OSError("/Users/cris/Gobio gobio/x.tif"))
    text = diagnostic.build("m", "d", "ok", None)
    assert "the relief cache could not be tidied (OSError)" in text
    assert "Gobio" not in text and "cris" not in text
    with pytest.raises(KeyError):
        diagnostic.note("free text Gobio gobio")


def test_scrub_rules():
    """scrub() is only an extra layer now (no free text reaches the box)."""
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
        diagnostic.note("settings_not_read", ValueError("x"))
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
    assert abs(w - width) < 0.001                  # 0.01 mm (rc1 was 0.04 mm wide)
    svg = tmp_path / "m.svg"
    run_cli(*args, "--dpi", str(dpi), "--width-cm", str(width), "--cache", tmp_path,
            "-o", svg)
    import re
    pt = float(re.search(r'<svg[^>]* width="([0-9.]+)pt"', svg.read_text()).group(1))
    assert abs(pt / 72 * 2.54 - width) < 0.001


def test_welcome_screen_links_the_feedback_form():
    from mapara.ui.config import FEEDBACK_FORM
    at = new_app()
    assert any(FEEDBACK_FORM in c.value for c in at.caption)
    readme = (Path(__file__).resolve().parents[1] / "README.md").read_text(encoding="utf-8")
    assert FEEDBACK_FORM in readme and "FORM_LINK" not in readme



def _margins_white(png):
    import numpy as np
    from PIL import Image
    a = np.asarray(Image.open(png).convert("L"))
    return a[:, :2].min() > 245 and a[:, -2:].min() > 245


def test_a_legend_wider_than_the_map_is_never_cut(tmp_path):
    """Review of 1.0.0rc1: at 8 cm a long legend name was cut off together
    with the right side of the frame. Now the figure is saved as wide as it
    needs, with a notice, and nothing touches the edges of the image."""
    from PIL import Image
    from test_engine import FIX, run_cli
    pts = tmp_path / "points.csv"
    pts.write_text("species,lon,lat\nGobio gobio,-50,-10\n", encoding="utf-8")
    out = tmp_path / "long.png"
    log = run_cli("--no-relief", "--csv", pts, "--extent", "-57", "-41", "-19", "-1",
                  "--data-dir", FIX / "natural_earth", "--width-cm", "8", "--dpi", "300",
                  "--fontsize", "14", "--legend-fontsize", "14", "--legend", "always",
                  "--labels", "Hyphessobrycon sp. nov. bacia do alto rio São Francisco",
                  "--cache", tmp_path, "-o", out)
    assert "does not fit in 8 cm" in log and "nothing is cut" in log
    assert Image.open(out).width > round(8 / 2.54 * 300)
    assert _margins_white(out)


def test_a_figure_that_fits_gets_no_notice(tmp_path):
    from test_engine import BASE, run_cli
    out = tmp_path / "ok.png"
    log = run_cli(*BASE, "--width-cm", "8", "--legend", "always", "--cache", tmp_path,
                  "-o", out)
    assert "does not fit" not in log and _margins_white(out)


def test_the_export_tab_shows_the_notice():
    """The notice reaches the person when exporting, not only in the preview."""
    at = new_app(["your_species.kml"], width_preset="8", legend_fontsize=14.0,
                 legend="always")
    at.session_state["label::banguela"] = ("Hyphessobrycon sp. nov. bacia do alto "
                                           "rio São Francisco e afluentes")
    at.run()
    btn = next(b for b in at.button if b.label == "Create file")
    btn.click().run()
    texts = " ".join(w.value for w in at.warning)
    assert "does not fit in 8 cm" in texts


def _export(at):
    next(b for b in at.button if b.label == "Create file").click().run()
    return at.session_state["export"]


def test_the_record_gives_the_size_of_the_file_saved():
    """Review of 1.0.0rc2: an enlarged figure (14.8 cm instead of 8) was
    recorded as "8 cm wide". The record now gives what was saved, read from
    the file, and says the figure was enlarged; a normal one stays at 8 cm."""
    from PIL import Image
    at = new_app(["your_species.kml"], width_preset="8", legend_fontsize=14.0,
                 legend="always", export_dpi=300)
    at.session_state["label::banguela"] = ("Hyphessobrycon sp. nov. bacia do alto "
                                           "rio São Francisco e afluentes")
    at.run()
    assert at.session_state["preview_widen"] > 1.3          # the estimate follows
    exp = _export(at)
    w, h = Image.open(exp["path"]).size
    rec = exp["record"]
    assert f"{w} × {h} px" in rec
    assert f"{w / 300 * 2.54:.2f} × {h / 300 * 2.54:.2f} cm" in rec
    assert "width chosen: 8 cm" in rec and "nothing was cut" in rec
    assert "8 cm wide" not in rec

    from conftest import session_file
    session_file().unlink(missing_ok=True)        # a fresh session, default legend
    at2 = new_app(["your_species.kml"], width_preset="8", export_dpi=300)
    exp2 = _export(at2)
    w2, _ = Image.open(exp2["path"]).size
    assert w2 == round(8 / 2.54 * 300)
    assert f"{w2 / 300 * 2.54:.2f} × " in exp2["record"] and "8.00 × " in exp2["record"]
    assert "width chosen" not in exp2["record"]
    assert at2.session_state["preview_widen"] == 1.0


def test_memory_widening_belongs_to_its_own_layout(monkeypatch):
    """Review of 1.0.0rc3: with Live preview off, the widening of an older
    preview was applied to a changed layout (and a new widening was missed).
    Now it counts only while the preview has this very layout. Simulated
    numbers: 1000 MB for the export, 1200 MB allowed (so that any widening of
    1.3 or more, whatever the fonts of the system, crosses the limit: on macOS
    and Windows this legend widens the figure about 1.67 times, on Linux 1.86)."""
    from mapara import memory
    monkeypatch.setattr(memory, "export_mb_for", lambda args: 1000.0)
    monkeypatch.setattr(memory, "safe_mb", lambda: 1200.0)
    long_ = "Hyphessobrycon sp. nov. bacia do alto rio São Francisco e afluentes"

    def warned(at):
        return any("GB of memory" in w.value or "memory" in w.value.lower()
                   for w in at.warning)
    at = new_app(["your_species.kml"], width_preset="8", legend_fontsize=14.0,
                 legend="always", export_dpi=300)
    assert not warned(at)                                    # short legend, fits
    at.toggle(key="live_preview").set_value(False).run()
    at.session_state["label::banguela"] = long_
    at.run()
    assert not warned(at)            # not drawn yet: no widening known for it
    next(b for b in at.button if b.label == "Redraw now").click().run()
    assert at.session_state["preview_widen"] > 1.3 and warned(at)
    at.session_state["label::banguela"] = "banguela"
    at.run()
    assert not warned(at)            # the old widening is not used any more
