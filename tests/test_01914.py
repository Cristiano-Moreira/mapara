"""Tests for the changes in 0.19.14: names written with underscores."""
from pathlib import Path

from conftest import ROOT, log_groups, new_app, session_file
from mapara.points import guess_columns, taxon_label, taxon_words

CSV = ("Ind,Species,Site,Lat,Long\n"
       "a1,Gobio_gobio,Glane,46.78,7.11\n"
       "a2,Gobio_gobio,Sihl,47.33,8.51\n"
       "a3,Gobio_sp_nov,Lake_Thun,46.72,7.63\n"
       "a4,Gobio_sp,Doubs,47.35,7.17\n"
       "a5,Cottus_conf_ferrugineus,Brenno,46.44,8.94\n")


def _app(**state):
    (ROOT / ".uploads" / "underscores.csv").write_text(CSV, encoding="utf-8")
    return new_app(["underscores.csv"], **state)


def test_underscores_are_read_as_spaces():
    assert taxon_words("Gobio_sp_nov") == "Gobio sp nov"
    assert taxon_words(" Cottus__gobio ") == "Cottus gobio"
    assert taxon_words("Gobio gobio") == "Gobio gobio"       # nothing else changes


def test_species_column_with_underscores_holds_full_names():
    rows = [dict(Species=v) for v in ("Gobio_gobio", "Gobio_sp_nov", "Cottus_sp")]
    assert guess_columns(["Species", "Lat", "Long"], rows, "csv")["species_is"] == "full"


def test_qualifiers_without_a_dot_stay_upright():
    lab = taxon_label("Gobio sp nov")
    assert lab == r"$\mathit{Gobio}$ sp nov"
    lab = taxon_label("Cottus conf ferrugineus")
    assert lab == r"$\mathit{Cottus}$ conf $\mathit{ferrugineus}$"
    assert taxon_label("Aus cf bus") == r"$\mathit{Aus}$ cf $\mathit{bus}$"


def test_genera_and_species_are_recognised_in_the_app():
    """Before 0.19.14 such a file showed '0 genera' and every point lacked a
    genus; the names are kept as written, with no dots added."""
    at = _app(group_mode="species")
    text = " ".join(m.value for m in at.markdown)
    assert "2 genera, 4 species" in text
    groups = " ".join(log_groups(at))
    for name in ("Gobio gobio", "Gobio sp nov", "Gobio sp", "Cottus conf ferrugineus"):
        assert name in groups, groups
    assert "_" not in groups and "sp." not in groups


def test_grouping_by_genus_works_with_underscores():
    at = _app(group_mode="genus")
    groups = " ".join(log_groups(at))
    assert "Gobio" in groups and "Cottus" in groups and "no genus" not in groups.lower()


def teardown_module(module):
    p = Path(ROOT / ".uploads" / "underscores.csv")
    if p.exists():
        p.unlink()


# ------------------------------------------------- projects saved before 0.19.14
def _old_project(settings, df=None):
    """A .mapara as 0.19.13 would have saved it."""
    import io
    import json
    import zipfile
    from mapara.ui.project import make_project
    data = make_project(settings, [ROOT / ".uploads" / "underscores.csv"], df)
    zin = zipfile.ZipFile(io.BytesIO(data))
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zout:
        for n in zin.namelist():
            b = zin.read(n)
            if n == "project.json":
                j = json.loads(b)
                j["meta"]["mapara"] = "0.19.13"
                b = json.dumps(j).encode("utf-8")
            zout.writestr(n, b)
    return buf.getvalue()


def test_a_0_19_13_project_keeps_selection_look_and_legend():
    """Reviewer's case: a project saved with 0.19.13 showing only Gobio_gobio,
    with its own colour, symbol, size and legend text, and the species column
    read as epithets (0.19.13's guess for such names)."""
    from mapara.ui.project import read_project
    from mapara.ui.state import migrate_names
    at = _app(group_mode="species")
    fid_key = next(k for k in at.session_state if str(k).startswith("map::underscores")
                   and str(k).endswith("::species_is"))
    settings = {"group_mode": "species", fid_key: "epithet",
                "show_species": ["Gobio_gobio"],
                "label::Gobio_gobio": "Gobio gobio (Rhine)",
                "color::Gobio_gobio": "#123456", "marker::Gobio_gobio": "diamond",
                "size::Gobio_gobio": 9.0, "prev_files": ["underscores.csv"]}
    s, names, edits, meta = read_project(_old_project(settings), ROOT / ".uploads")
    s, clashes = migrate_names(s, meta["mapara"])
    assert not clashes and fid_key not in s           # the column is guessed again
    session_file().unlink(missing_ok=True)            # a fresh session, as on opening
    at2 = new_app(**s)
    groups = log_groups(at2)
    assert len(groups) == 1 and "Gobio gobio" in groups[0]           # still filtered
    assert at2.session_state["label::Gobio gobio"] == "Gobio gobio (Rhine)"
    assert at2.session_state["color::Gobio gobio"] == "#123456"
    assert at2.session_state["marker::Gobio gobio"] == "diamond"
    text = " ".join(m.value for m in at2.markdown)
    assert "2 genera" in text


def test_names_that_meet_are_reported_and_nothing_is_overwritten():
    from mapara.ui.state import migrate_names
    s, clashes = migrate_names({"color::Gobio_gobio": "#111111",
                                "color::Gobio gobio": "#222222"}, "0.19.13")
    assert s["color::Gobio gobio"] == "#222222"
    assert clashes == [("Gobio_gobio", "Gobio gobio")]
    from mapara.ui.texts import T
    assert "now one taxon" in T["names_merged"]


def test_new_projects_are_left_alone():
    from mapara.ui.state import migrate_names
    d = {"color::Cottus_Genomic_Samples": "#111111", "map::f@x::species_is": "epithet"}
    assert migrate_names(d, "0.19.14") == (d, [])


def test_file_labels_with_underscores_keep_their_settings():
    """Grouping by file uses the file name, which keeps its underscores: the old
    key stays, the new one is only added."""
    from mapara.ui.state import migrate_names
    s, _ = migrate_names({"color::Cottus_Genomic_Samples": "#111111"}, "0.19.13")
    assert s["color::Cottus_Genomic_Samples"] == "#111111"
