"""Tests for 0.19.16 (review of 0.19.15)."""
import io
import json
import zipfile
from pathlib import Path

from conftest import ROOT, log_groups, new_app, session_file

CSV = ("Ind,Species,Site,Lat,Long\n"
       "a1,Gobio_gobio,Glane,46.78,7.11\n"
       "a2,Gobio_gobio,Sihl,47.33,8.51\n"
       "a3,Gobio gobio,Thur,47.30,9.18\n"
       "a4,Gobio gobio,Emme,47.15,7.53\n"
       "a5,Gobio gobio,Aare,46.95,7.45\n"
       "a6,Cottus_gobio,Doubs,47.35,7.17\n")
NAME = "merge.csv"


def _old_project(settings):
    """A .mapara as 0.19.13 saved it: every row with its edit."""
    from mapara.ui.project import make_project
    (ROOT / ".uploads" / NAME).write_text(CSV, encoding="utf-8")
    at = new_app([NAME], group_mode="species")
    df = at.session_state["points_df"]
    data = make_project(settings, [ROOT / ".uploads" / NAME], df)
    zin, buf = zipfile.ZipFile(io.BytesIO(data)), io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zout:
        for n in zin.namelist():
            b = zin.read(n)
            if n == "project.json":
                j = json.loads(b)
                j["meta"]["mapara"] = "0.19.13"
                b = json.dumps(j).encode("utf-8")
            zout.writestr(n, b)
    return buf.getvalue()


def test_merged_names_keep_the_old_selection_with_automatic_colours():
    """Reviewer's case: in 0.19.13 'Gobio_gobio' and 'Gobio gobio' were two
    groups and only the first was shown, with automatic colours. Opened now,
    they are one taxon, the map keeps exactly the two records it had, and the
    merge is reported."""
    from mapara.ui.project import legacy_merges, read_project
    from mapara.ui.state import migrate_names
    data = _old_project({"group_mode": "species", "show_species": ["Gobio_gobio"],
                         "prev_files": [NAME]})
    s, names, edits, meta = read_project(data, ROOT / ".uploads")
    merged, marked = legacy_merges(s, names, edits, ROOT / ".uploads", meta["mapara"])
    assert merged == [(["Gobio gobio", "Gobio_gobio"], "Gobio gobio")] and marked == 3
    s, _ = migrate_names(s, meta["mapara"])
    session_file().unlink(missing_ok=True)
    at = new_app(**s, pending_edits=edits)
    df = at.session_state["points_df"]
    assert len(log_groups(at)) == 1
    assert int(df[df["Species"] == "Gobio gobio"]["Include"].sum()) == 2
    from mapara.ui.texts import T
    assert "{n}" in T["names_merged_kept"]


def test_merges_are_found_even_without_a_selection():
    from mapara.ui.project import legacy_merges, read_project
    data = _old_project({"group_mode": "species", "prev_files": [NAME]})
    s, names, edits, meta = read_project(data, ROOT / ".uploads")
    merged, marked = legacy_merges(s, names, edits, ROOT / ".uploads", meta["mapara"])
    assert merged and marked == 0


def test_recent_projects_are_not_touched():
    from mapara.ui.project import legacy_merges
    assert legacy_merges({}, [NAME], {}, ROOT / ".uploads", "0.19.14") == ([], 0)


def test_a_star_switched_off_stays_off_after_csv_round_trip():
    """Holotype with the star switched off: the exported CSV says 'no', and
    reading that CSV again draws no star (before, the column was empty and the
    status brought the star back)."""
    src = ROOT / ".uploads" / "holo.csv"
    src.write_text("longitude,latitude,species,type\n-50,-10,Aus bus,holotype\n"
                   "-49,-9,Aus bus,\n", encoding="utf-8")
    at = new_app(["holo.csv"])
    df = at.session_state["points_df"]
    assert bool(df["Type locality"].iloc[0])
    df.loc[df.index[0], "Type locality"] = False
    at.session_state["points_df"] = df
    at.run()
    from mapara.ui.main_area import points_csv
    out = ROOT / ".uploads" / "holo_out.csv"
    out.write_bytes(points_csv(at.session_state["points_df"]))     # the real producer
    first = out.read_text(encoding="utf-8-sig").splitlines()[1].split(",")
    assert first[-1] == "no" and first[-2] == "holotype"      # status kept, star off
    at2 = new_app(["holo_out.csv"])
    assert not bool(at2.session_state["points_df"]["Type locality"].iloc[0])


def test_certifi_is_the_corrected_release():
    req = (ROOT / "requirements.txt").read_text(encoding="utf-8")
    flex = (ROOT / "requirements-flexible.txt").read_text(encoding="utf-8")
    pin = next(l for l in req.splitlines() if l.startswith("certifi=="))
    assert tuple(map(int, pin.split("==")[1].split("."))) >= (2026, 10, 19)
    assert "certifi>=2026.10.19" in flex


def teardown_module(module):
    for n in (NAME, "holo.csv", "holo_out.csv"):
        Path(ROOT / ".uploads" / n).unlink(missing_ok=True)
