"""Tests for 1.0.0rc11: one default palette, colours and symbols that do not
change with filters, and projects saved before rc11 that keep their look."""
import io
import json
import zipfile

import pandas as pd

from conftest import ROOT, new_app
from mapara import points as pts
from mapara.ui import config, data, project

CSV = ("Species,Lat,Long\n"
       "Aus bus,-10.1,-50.2\nAus cus,-11.3,-49.1\nAus dus,-12.4,-48.7\n"
       "Eus fus,-13.0,-47.9\nEus gus,-13.5,-47.5\n")
TAXA = ["Aus bus", "Aus cus", "Aus dus", "Eus fus", "Eus gus"]


class _State(dict):
    """A stand in for st.session_state outside a running app."""
    __getattr__ = dict.get

    def __setattr__(self, k, v):
        self[k] = v


def _model(monkeypatch, **state):
    s = _State(group_mode="species", point_palette="colour", **state)
    monkeypatch.setattr(data, "st", type("St", (), {"session_state": s}))
    rows = [dict(Genus=t.split()[0], Species=t, Epithet=t.split()[1], FileLabel="f",
                 Include=True) for t in TAXA]
    model = data.Model(points_df=pd.DataFrame(rows))
    data.derive(model)
    data.derive_view(model)
    return model, s


def test_one_palette_in_the_approved_order():
    order = ["#b3262d", "#56b4e9", "#e69f00", "#009e73", "#cc79a7",
             "#0072b2", "#d55e00", "#000000"]
    assert pts.DEFAULT_COLORS == order
    assert config.PALETTES["colour"] == order        # app and command line agree


def test_a_filter_never_changes_the_look_of_the_others(monkeypatch):
    model, _ = _model(monkeypatch)
    before = {t: data.look(t, model)[:2] for t in TAXA}
    assert before["Aus cus"] == ("#56b4e9", "square")
    model, _ = _model(monkeypatch, show_species=["Aus dus", "Eus gus"])
    assert model.taxa == ["Aus dus", "Eus gus"]
    assert {t: data.look(t, model)[:2] for t in model.taxa} == \
        {t: before[t] for t in model.taxa}


def test_genus_mode_follows_all_genera_and_species(monkeypatch):
    model, _ = _model(monkeypatch)
    before = (data.genus_colour("Eus", model), data.tl_marker("Eus gus", model))
    model, _ = _model(monkeypatch, show_genera=["Eus"], show_species=["Eus gus"])
    assert (data.genus_colour("Eus", model), data.tl_marker("Eus gus", model)) == before
    assert before == ("#56b4e9", "square")


def test_a_rule1_project_keeps_its_colours_and_symbols(monkeypatch):
    """Saved in rc10 with a filter: the 2nd taxon on that map was dark blue
    with a square, and stays so. A colour chosen by hand is kept."""
    model, s = _model(monkeypatch, rule1_look=True,
                      show_species=["Aus cus", "Aus dus", "Eus fus"],
                      **{"color::Eus fus": "#123456"})
    assert "rule1_look" not in s
    looks = {t: data.look(t, model)[:2] for t in model.taxa}
    assert looks == {"Aus cus": ("#b3262d", "circle"),
                     "Aus dus": ("#0072b2", "square"),
                     "Eus fus": ("#123456", "triangle")}
    assert s["gcolor::Aus"] == "#b3262d" and s["gcolor::Eus"] == "#0072b2"
    assert s["tlmarker::Aus dus"] == "square" and s["tlmarker::Eus fus"] == "circle"


def test_rule1_waits_for_the_points(monkeypatch):
    s = _State(group_mode="species", rule1_look=True)
    monkeypatch.setattr(data, "st", type("St", (), {"session_state": s}))
    model = data.Model(points_df=pd.DataFrame(
        columns=["Genus", "Species", "Epithet", "FileLabel", "Include"]))
    data.derive_view(model)
    assert s.get("rule1_look")


def test_projects_record_the_rule_and_old_ones_are_marked(tmp_path, monkeypatch):
    src = tmp_path / "a.csv"
    src.write_text(CSV, encoding="utf-8")
    new = project.make_project({"group_mode": "species"}, [src], None)
    meta = json.loads(zipfile.ZipFile(io.BytesIO(new)).read("project.json"))["meta"]
    assert meta["look_rule"] == config.LOOK_RULE == 2
    old = io.BytesIO()
    with zipfile.ZipFile(old, "w") as z:
        meta.pop("look_rule")
        meta["mapara"] = "1.0.0rc10"
        z.writestr("project.json", json.dumps(
            {"meta": meta, "settings": {"group_mode": "species"}, "edits": {}}))
        z.write(src, "files/a.csv")

    class _Up:
        def __init__(self, b):
            self.b = b

        def getvalue(self):
            return self.b
    for blob, flagged in ((old.getvalue(), True), (new, False)):
        s = _State(proj_key="p", p=_Up(blob), rule1_look=True)
        monkeypatch.setattr(project, "st", type("St", (), {"session_state": s}))
        monkeypatch.setattr(project, "UPLOAD_DIR", tmp_path / "up")
        project.open_project()
        assert bool(s.get("rule1_look")) is flagged, s.get("style_msg")


def test_in_the_app_a_rule1_project_draws_the_old_colours():
    (ROOT / ".uploads" / "look_rc11.csv").write_text(CSV, encoding="utf-8")
    at = new_app(["look_rc11.csv"], group_mode="species", rule1_look=True)
    assert not at.exception
    assert at.session_state["color::Aus cus"] == "#0072b2"
    assert at.session_state["color::Aus dus"] == "#e69f00"
    assert "rule1_look" not in at.session_state
