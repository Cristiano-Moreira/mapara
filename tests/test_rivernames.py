"""River names: sources, merging, drawing along the course, and the app."""
import contextlib
import io
import json
import time


import relief_map as rm
from conftest import FIX, ROOT, new_app
from mapara import hydrosheds as hs
from mapara import rivernames as rn

EXT = (-59.5, -49.5, -9.8, -0.8)


def test_name_keys_merge_variants():
    assert rn.key_of("Rio Teles Pires") == rn.key_of("Teles Pires")
    assert rn.key_of("Rio Tapajós") == rn.key_of("tapajos")
    assert rn.label_text("Rio Tapajós", "R.") == "R. Tapajós"
    assert rn.label_text("Tapajós", "Rio") == "Rio Tapajós"
    assert rn.label_text("Rio Xingu", "none") == "Xingu"


def test_natural_earth_names_for_tapajos_area(tmp_path):
    rivers = rn.rivers_in(EXT, str(FIX / "natural_earth"), tmp_path, use_osm=False)
    names = {r["name"] for r in rivers}
    assert {"Tapajós", "Amazonas", "Iriri", "Xingu"} <= names     # accents kept
    assert rivers[0]["km"] >= rivers[-1]["km"]                     # largest first


def test_labels_drawn_along_rivers(tmp_path):
    out = tmp_path / "m.png"
    with contextlib.redirect_stdout(io.StringIO()) as log:
        rm.main(["--no-relief", "--csv", str(ROOT / "mapara/examples/Thayeria_tapajonica.csv"),
                 "--extent", *map(str, EXT), "--river-labels", "Tapajós",
                 "Xingu@0.6:below", "Nowhere", "--data-dir", str(FIX / "natural_earth"),
                 "--cache", str(tmp_path), "--dpi", "80", "-o", str(out)])
    text = log.getvalue()
    assert out.exists()
    assert "River label 'Rio Tapajós'" in text
    assert "'Rio Xingu' at 60%" in text
    assert "no river of that name" in text                         # clear warning


def fake_overpass(tmp_path):
    """An Overpass answer: the Tapajós in two pieces (one without 'Rio') and
    a small river Natural Earth does not have."""
    els = [
        {"tags": {"name": "Rio Tapajós"},
         "geometry": [{"lon": -55.0, "lat": -2.5}, {"lon": -55.6, "lat": -4.0}]},
        {"tags": {"name": "Tapajós"},
         "geometry": [{"lon": -55.6, "lat": -4.0}, {"lon": -57.0, "lat": -5.5}]},
        {"tags": {"name": "Rio Arapiuns"},
         "geometry": [{"lon": -55.2, "lat": -2.6}, {"lon": -56.0, "lat": -2.7},
                      {"lon": -56.8, "lat": -2.9}, {"lon": -57.5, "lat": -3.0}]},
    ]
    f = tmp_path / "overpass.json"
    f.write_text(json.dumps({"elements": els}), encoding="utf-8")
    return f"file://{f}"


def test_osm_names_fetched_kept_and_merged(tmp_path, monkeypatch):
    monkeypatch.setenv("MAPARA_OVERPASS_URL", fake_overpass(tmp_path))
    assert not rn.osm_cached(EXT, tmp_path)
    rn.fetch_osm(EXT, tmp_path)
    assert rn.osm_cached(EXT, tmp_path)
    assert rn.osm_cached((-59.3, -49.7, -9.5, -1.0), tmp_path)    # nearby map: reused
    rivers = rn.rivers_in(EXT, str(FIX / "natural_earth"), tmp_path, use_osm=True)
    keys = [r["key"] for r in rivers]
    assert keys.count("tapajos") == 1                              # pieces merged
    assert "arapiuns" in keys


def test_river_names_in_the_app(clean_app, tmp_path, monkeypatch):
    monkeypatch.setenv("MAPARA_OVERPASS_URL", fake_overpass(tmp_path))
    at = new_app(["your_species.kml"], auto_extent=False, ext_w=EXT[0], ext_e=EXT[1],
                 ext_s=EXT[2], ext_n=EXT[3])
    at.multiselect(key="rl_rivers").set_value(["tapajos"]).run()
    assert at.session_state["rl_text::tapajos"] == "Rio Tapajós"
    assert "River label 'Rio Tapajós'" in at.session_state["preview_log"]
    at.radio(key="rl_prefix").set_value("R.").run()
    assert at.session_state["rl_text::tapajos"] == "R. Tapajós"   # follows prefix
    [b for b in at.button if b.key == "rn_osm"][0].click().run()
    for _ in range(100):
        if not any(j.active for j in hs.JOBS.values()):
            break
        time.sleep(0.05)
    at.run()
    assert any("Arapiuns (OSM)" in o for o in at.multiselect(key="rl_rivers").options)
    at.multiselect(key="rl_rivers").set_value(["tapajos", "arapiuns"]).run()
    assert "Arapiuns" in at.session_state["preview_log"]
    assert any("OpenStreetMap contributors" in i.value for i in at.info)
