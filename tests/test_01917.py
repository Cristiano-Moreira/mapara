"""Tests for the changes in 0.19.17: the exported CSV keeps every original
column, and SVG/PDF files are easy to edit (named groups, real text)."""
import csv
import io
from pathlib import Path

from conftest import ROOT, new_app
from test_engine import BASE, FIX, run_cli

NAME = "museum.csv"
CSV = ("Institution,Catalog,Collector,Species,Lat,Long\n"
       "MZUSP,000123,J. Silva,Aus bus,-10.5,-50.2\n"
       "INPA,0045,A. Souza,Aus cus,-11.0,-51.0\n")


def _export():
    (ROOT / ".uploads" / NAME).write_text(CSV, encoding="utf-8")
    at = new_app([NAME])
    from mapara.ui.data import load_table
    from mapara.ui.main_area import points_csv
    p = ROOT / ".uploads" / NAME
    tables = {p: load_table(str(p), p.stat().st_mtime, p.stat().st_size)}
    return at, points_csv(at.session_state["points_df"], tables)


def test_csv_keeps_every_original_column_as_written():
    _, data = _export()
    rows = list(csv.DictReader(io.StringIO(data.decode("utf-8-sig"))))
    assert rows[0]["Catalog (original)"] == "000123"          # leading zeros kept
    assert rows[1]["Catalog (original)"] == "0045"
    assert rows[0]["Institution (original)"] == "MZUSP"
    assert rows[1]["Collector (original)"] == "A. Souza"
    assert rows[0]["Lat (original)"] == "-10.5"
    assert "Scientific name" in rows[0] and "Type locality (star)" in rows[0]


def test_exported_csv_reads_back_with_the_same_points():
    at, data = _export()
    (ROOT / ".uploads" / "museum_out.csv").write_bytes(data)
    at2 = new_app(["museum_out.csv"])
    a = at.session_state["points_df"]
    b = at2.session_state["points_df"]
    assert len(b) == len(a) == 2
    assert sorted(b["Latitude"].round(4)) == sorted(a["Latitude"].round(4))
    assert sorted(b["Species"]) == sorted(a["Species"])


def test_csv_without_tables_is_unchanged():
    at, _ = _export()
    from mapara.ui.main_area import points_csv
    head = points_csv(at.session_state["points_df"]).decode("utf-8-sig").splitlines()[0]
    assert "(original)" not in head


def test_svg_has_named_groups_and_real_text(tmp_path):
    out = tmp_path / "m.svg"
    run_cli(*BASE, "--rivers", FIX, "--inset", "auto", "--scalebar", "--north-arrow",
            "--legend", "always", "--cache", tmp_path, "-o", out)
    svg = out.read_text(encoding="utf-8")
    for gid in ("relief-or-land", "rivers-and-lakes", "coast-and-borders", "legend",
                "locator-map", "scale-bar-and-north-arrow", 'id="points-'):
        assert gid in svg, gid
    assert "locator-map-2" not in svg            # the scale bar is not misnamed
    assert "<text" in svg                        # text, not outlines


def test_pdf_embeds_truetype_fonts(tmp_path):
    out = tmp_path / "m.pdf"
    run_cli(*BASE, "--legend", "always", "--cache", tmp_path, "-o", out)
    from pypdf import PdfReader
    kinds = set()
    for page in PdfReader(out).pages:
        for f in (page["/Resources"].get("/Font") or {}).values():
            f = f.get_object()
            kinds.add(f["/Subtype"])
            for d in f.get("/DescendantFonts", []):
                kinds.add(d.get_object()["/Subtype"])
    assert "/Type3" not in kinds and kinds & {"/TrueType", "/CIDFontType2"}, kinds


def teardown_module(module):
    for n in (NAME, "museum_out.csv"):
        Path(ROOT / ".uploads" / n).unlink(missing_ok=True)
