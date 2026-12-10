"""Tests for 1.0.0rc11, texts approved after the November 2026 audit: the
Copernicus notice, the launcher, the projection in Methods and in the record,
and the manual, README and guide changes."""
import re

from conftest import ROOT
from mapara import launch, provenance, render


def test_the_copernicus_notice_for_adapted_data():
    want = ("produced using Copernicus WorldDEM-90 © DLR e.V. 2010-2014 and © Airbus "
            "Defence and Space GmbH 2014-2018 provided under COPERNICUS by the European "
            "Union and ESA; all rights reserved")
    assert render.COPERNICUS_CREDIT == want
    src = (ROOT / "mapara" / "render.py").read_text(encoding="utf-8")
    assert src.count("COPERNICUS_CREDIT)") == 2         # relief and coastline
    for f in ("README.md", "docs/source/manual/build_rev.py",
              "docs/source/manual/en_content3.py"):
        assert want in (ROOT / f).read_text(encoding="utf-8"), f


def test_the_launcher_names_the_window_to_close():
    text = launch.TEXTS["in_use"].format(port=8501)
    assert "(close the window that says Starting Mapara, or restart the computer " \
           "if you cannot find it) and start Mapara again." in text
    for f in ("Mapara.bat", "Mapara.command"):
        assert "Starting Mapara at" in (ROOT / f).read_text()


def test_methods_and_record_say_how_the_map_was_projected():
    text = provenance.methods_text([], (-50, -40, -25, -15))
    assert text.endswith("Coordinates are in WGS 84 and were drawn in an "
                         "equirectangular projection with the standard parallel at "
                         "the mean latitude of the map (20.0° S).")
    assert provenance.projection_text((0, 1, 10, 12)).endswith("(11.0° N).")
    assert provenance.projection_text((0, 1, -1, 1)).endswith("(0.0°).")
    assert "Coordinates" not in provenance.methods_text([])     # no extent known
    main = (ROOT / "mapara" / "ui" / "main_area.py").read_text(encoding="utf-8")
    assert '"PROJECTION"' in main and 'methods_text(srcs, info.get("extent"))' in main


def test_manual_guides_and_readme_carry_the_approved_texts():
    pt = (ROOT / "docs/source/manual/build_rev.py").read_text(encoding="utf-8")
    en = (ROOT / "docs/source/manual/en_content1.py").read_text(encoding="utf-8")
    for t in ("Filtrar ou desmarcar registros não muda a aparência dos demais.",
              "Projetos salvos em versões anteriores abrem com as cores",
              "O é sempre oeste, mesmo em arquivos em alemão",
              "segundos sem minutos, como 22°30\"S",
              "apague o conteúdo de .uploads e o arquivo .last_session.json"):
        assert t in pt, t
    for t in ("Filtering or unticking records does not change the look of the others.",
              "Projects saved with earlier versions open with the colours",
              "O always means west, even in German files",
              "seconds without minutes, as in 22°30\"S",
              "delete the contents of .uploads and the file .last_session.json"):
        assert t in en, t
    assert "filtra os dados" not in pt and "when you filter the data" not in en
    guides = (ROOT / "docs/source/guides/build_guides.py").read_text(encoding="utf-8")
    assert "Se o OneDrive" in guides and "If OneDrive backs up" in guides
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    dev = (ROOT / "DEVELOPER.md").read_text(encoding="utf-8")
    ai = "Mapará was written with the help of an AI assistant (Claude, by Anthropic)."
    assert ai in readme and ai in dev


def test_jose_pombal_is_thanked_everywhere():
    for f in ("README.md", "docs/source/manual/build_rev.py",
              "docs/source/manual/en_content3.py"):
        text = (ROOT / f).read_text(encoding="utf-8")
        assert re.search(r"Lucas Medeiros (and|e) José Pombal Jr\.", text), f
