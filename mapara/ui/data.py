"""The points data: reading the chosen files, the table of points (with
this session's edits), grouping into taxa, filters, taxon looks and legend
names, data checks, and the points handed to the map engine.

Everything the interface computes from the files is kept in one `Model`
object that is passed to the functions that need it."""
from __future__ import annotations

import hashlib
import json
import math
import re
from dataclasses import dataclass, field
from pathlib import Path

import streamlit as st

from mapara import engine as rm
from mapara.points import taxon_words

from .config import APP_DIR, MARKER_NAMES, PALETTES, RULE1_COLOUR, UPLOAD_DIR
from .texts import T


@dataclass
class Model:
    paths: list = field(default_factory=list)
    tables: dict = field(default_factory=dict)
    records: list = field(default_factory=list)
    skipped: dict = field(default_factory=dict)
    points_df: object = None
    view_df: object = None
    genera_all: list = field(default_factory=list)
    species_all: list = field(default_factory=list)
    genera_shown: list = field(default_factory=list)
    taxa: list = field(default_factory=list)
    sp_meta: dict = field(default_factory=dict)
    taxa_all: list = field(default_factory=list)  # all taxa, before filters
    sp_meta_all: dict = field(default_factory=dict)
    status: dict = None
    notices: list = field(default_factory=list)   # shown under the map
    earlier: list = field(default_factory=list)   # files added before
    columns: dict = field(default_factory=dict)   # file -> (id, options, kind)


# ---------------------------------------------------------------- files
def saved_uploads(files):
    """The uploaded files, saved in the uploads folder. Read from the session
    state before the uploader is drawn, the list can hold Streamlit's
    DeletedFile placeholders (a file whose upload is no longer stored, for
    example after the browser tab was reloaded or a file was removed while
    the page redrew). They have no name or content and are skipped (1.0.0rc11)."""
    paths = []
    for f in files or []:
        name = getattr(f, "name", None)
        if not name or not hasattr(f, "getvalue"):
            continue
        p = UPLOAD_DIR / Path(name).name
        try:
            data = f.getvalue()
        except Exception:  # noqa: BLE001 - upload no longer readable
            continue
        # write only when new or changed, never on every redraw
        if not p.exists() or p.stat().st_size != len(data) or p.read_bytes() != data:
            p.write_bytes(data)
        paths.append(p)
    return paths



def find_file(folder, pattern, depth=4):
    """First file under folder (max depth) whose name matches the regex."""
    rx = re.compile(pattern, re.IGNORECASE)
    for d in range(1, depth + 1):
        for f in folder.glob("/".join(["*"] * d)):
            if rx.search(f.name):
                return f
    return None


@st.cache_data(ttl=20, show_spinner=False)
def data_status(folder_str):
    folder = Path(folder_str).expanduser()
    if not folder.is_dir():
        return None
    levels = set()
    for d in range(1, 5):
        for f in folder.glob("/".join(["*"] * d)):
            m = re.search(r"hybas.*lev(\d\d).*\.shp$", f.name, re.IGNORECASE)
            if m:
                levels.add(int(m.group(1)))
    basin_zip = find_file(folder, r"hybas.*\.zip$")
    rivers = find_file(folder, r"^HydroRIVERS.*\.shp$")
    lakes = find_file(folder, r"^HydroLAKES.*\.shp$")
    from mapara.storage import prepared          # compact copies (0.19+)
    ready_r, ready_l = prepared(folder, "rivers"), prepared(folder, "lakes")
    return dict(
        rivers=(ready_r[0][0].name if ready_r else rivers.name if rivers else None),
        lakes=(ready_l[0][0].name if ready_l else lakes.name if lakes else None),
        basin_levels=sorted(levels),
        basin_zip=basin_zip.name if basin_zip else None,
    )



# ---------------------------------------------------------------- points
ROLES = ["lon", "lat", "genus", "species", "type", "label"]


@st.cache_data(show_spinner=False, max_entries=64)
def load_table(path, mtime, size):
    return rm.read_table(path)


def file_id(name, cols):
    """Column choices are remembered per file AND per set of columns, so an
    edited file with other columns is read afresh instead of with old choices."""
    return f"{name}@{hashlib.md5('|'.join(cols).encode()).hexdigest()[:6]}"


STAR_COLUMNS = ("type locality (star)", "star", "type_locality_star")
STAR_YES = ("yes", "sim", "true", "1", "y", "s")
STAR_NO = ("no", "não", "nao", "false", "0", "n")


def build_records(tables):
    """One record per point, with genus / species / full name, whatever the
    layout of the file (see the column choices of each file)."""
    s = st.session_state
    recs, skipped, labels = [], {}, {}
    star_problems = {}
    for p, (cols, rows, kind) in tables.items():
        fid = file_id(p.name, cols)
        guess = rm.guess_columns(cols, rows, kind)
        m = {r: s.get(f"map::{fid}::{r}", guess.get(r, "—")) for r in ROLES}
        m = {k: (v if v not in ("—", None) and v in cols else None)
             for k, v in m.items()}
        sp_is = s.get(f"map::{fid}::species_is", guess.get("species_is", "full"))
        if kind != "kml":
            # Coordinates must never be lost to a stale column choice: if the
            # chosen columns cannot be read at all, use the detected ones.
            def readable(lo, la):
                if not (lo and la):
                    return 0
                ok = 0
                for r in rows[:50]:
                    try:
                        rm.parse_coord(r.get(lo, ""), "x")
                        rm.parse_coord(r.get(la, ""), "y")
                        ok += 1
                    except (ValueError, TypeError):
                        pass
                return ok
            if readable(m["lon"], m["lat"]) == 0 and \
                    readable(guess.get("lon"), guess.get("lat")) > 0:
                m["lon"], m["lat"] = guess["lon"], guess["lat"]
        base = (rows[0].get("[document]") if (kind == "kml" and rows) else None) \
            or p.stem
        flabel = base if base not in labels.values() else f"{base} ({p.name})"
        labels[p.name] = flabel
        bad, star_bad = [], []
        star_col = next((c for c in cols if c.strip().lower() in STAR_COLUMNS), None) \
            if kind == "csv" else None
        for i, r in enumerate(rows):
            where = f"row {i + 2}" if kind == "csv" else f"placemark {i + 1}"
            try:
                if r.get("_problem"):
                    raise ValueError(r["_problem"])
                if kind == "kml":            # already checked as numbers
                    lon, lat = float(r["_lon"]), float(r["_lat"])
                else:
                    if not (m["lon"] and m["lat"]):
                        raise ValueError("no longitude/latitude columns chosen")
                    lon = rm.parse_coord(r.get(m["lon"], ""), "x")
                    lat = rm.parse_coord(r.get(m["lat"], ""), "y")
            except (ValueError, TypeError, KeyError) as exc:
                bad.append((where, str(exc)))
                continue
            # underscores read as spaces ("Gobio_gobio"), nothing else changed
            genus = taxon_words(r.get(m["genus"], "") if m["genus"] else "")
            sp = taxon_words(r.get(m["species"], "") if m["species"] else "")
            if sp and sp_is == "full":
                full = sp
                parts = sp.split()
                genus = genus or parts[0]
                epithet = " ".join(parts[1:])
            else:
                epithet = sp
                full = " ".join(x for x in (genus, epithet) if x)
            if genus and not epithet and s.group_mode == "species":
                full = f"{genus} sp."
            typ_txt = r.get(m["type"], "") if m["type"] else ""
            is_type = rm.is_type_locality(typ_txt, []) or bool(r.get("_type"))
            # an explicit star choice saved by Mapará (column present):
            # yes -> star, no -> no star, blank -> no choice (status decides),
            # anything else -> reported, status decides
            if star_col:
                v = str(r.get(star_col, "")).strip().lower()
                if v in STAR_YES:
                    is_type = True
                elif v in STAR_NO:
                    is_type = False
                elif v:
                    star_bad.append(f"row {i + 2}: '{r.get(star_col)}'")
            label = (r.get(m["label"], "") if m["label"] else "").strip()
            recs.append(dict(id=f"{p.name}#{i}", Include=abs(lat) <= 90
                             and abs(lon) <= 180, Type=is_type,
                             Status=str(typ_txt or "").strip(), Genus=genus,
                             Species=full, Epithet=epithet, Name=label,
                             Longitude=round(lon, 6), Latitude=round(lat, 6),
                             File=p.name, FileLabel=flabel))
        if bad:
            skipped[p.name] = bad            # [(row, reason)]
        if star_bad:
            star_problems[p.name] = star_bad
    return recs, skipped, star_problems


def original_rows(tables):
    """Each record's row exactly as in its file ({record id: {column: text}}),
    and the original columns in the order they first appear. Mapará's own
    helper fields (names starting with "_") are left out; the KML placemark
    name keeps its column name."""
    rows_by_id, order = {}, []
    for p, (cols, rows, kind) in tables.items():
        for c in cols:
            if not str(c).startswith("_") and c not in order:
                order.append(c)
        for i, r in enumerate(rows):
            rows_by_id[f"{p.name}#{i}"] = {k: v for k, v in r.items()
                                            if not str(k).startswith("_")}
    return rows_by_id, order


def points_table(recs):
    """Points as a table. Edits made in this session are kept while the same
    files are open; the files themselves never change."""
    import pandas as pd
    cols = ["Include", "Type locality", "Status", "Genus", "Species", "Epithet", "Name",
            "Longitude", "Latitude", "File", "FileLabel"]
    sig = hashlib.md5(json.dumps(recs, sort_keys=True, default=str).encode()
                      ).hexdigest()
    if st.session_state.get("points_sig") == sig:
        return st.session_state.points_df
    if recs:
        df = pd.DataFrame(recs).rename(columns={"Type": "Type locality"})
        df = df.set_index("id")[cols]
    else:
        df = pd.DataFrame(columns=cols)
    old = st.session_state.get("points_df")
    if old is not None and len(df) and len(old):
        common = df.index.intersection(old.index)
        same = common[(df.loc[common, ["Longitude", "Latitude"]].values
                       == old.loc[common, ["Longitude", "Latitude"]].values).all(axis=1)]
        df.loc[same, EDIT_COLS] = old.loc[same, EDIT_COLS]
    pending = st.session_state.pop("pending_edits", None)
    if pending and len(df):           # edits stored in an opened project
        for i in df.index.intersection(list(pending)):
            inc, star, name = pending[i]
            df.loc[i, EDIT_COLS] = [bool(inc), bool(star), name]
    st.session_state.points_df = df
    st.session_state.points_sig = sig
    st.session_state.editor_v = st.session_state.get("editor_v", 0) + 1
    return df


def with_taxon(df):
    """A copy of the table with the 'Taxon' of each point (file, genus or
    species), before any 'Show only' choice."""
    s = st.session_state
    d = df.copy()
    if not len(df):
        d["Taxon"] = []
        return d
    if s.group_mode == "genus":
        d["Taxon"] = d["Genus"].where(d["Genus"] != "", T["no_genus"])
    elif s.group_mode == "species":
        d["Taxon"] = d["Species"].where(d["Species"] != "", T["no_species"])
    else:
        d["Taxon"] = d["FileLabel"]
    return d


def filtered(df):
    """Adds the 'Taxon' of each point and applies the 'Show only' choices."""
    s = st.session_state
    d = with_taxon(df)
    if not len(d):
        return d
    if s.get("show_genera"):
        d = d[d["Genus"].isin(s.show_genera)]
    if s.get("show_species"):
        d = d[d["Species"].isin(s.show_species)]
    return d


def taxa_in(d):
    if not len(d):
        return []
    names = list(dict.fromkeys(d["Taxon"]))
    if st.session_state.group_mode == "file":
        return names
    unnamed = {T["no_genus"], T["no_species"]}
    return sorted(n for n in names if n not in unnamed) + \
        [n for n in names if n in unnamed]


def position(name, model):
    """The taxon's place among all taxa of the open files. Default colours and
    symbols follow it, so 'Show only' and unticked points never change the
    look of the others (1.0.0rc11)."""
    names = model.taxa_all or model.taxa
    return names.index(name) if name in names else 0


def look(name, model):
    """(colour, symbol, size) of a taxon: the choices you made for this name,
    otherwise defaults by its position among all taxa of the open files: the
    1st taxon is a red circle, the 2nd a light blue square, and so on."""
    s = st.session_state
    i = position(name, model)
    pal = PALETTES.get(s.get("point_palette", "colour"), PALETTES["colour"])
    color = s.get(f"color::{name}") or pal[i % len(pal)]
    marker = s.get(f"marker::{name}") or MARKER_NAMES.get(
        rm.DEFAULT_MARKERS[(i + i // 8) % 8], "circle")
    return color, marker, float(s.get(f"size::{name}") or 7.0)


def tl_marker(name, model):
    """Symbol in 'colour by genus, symbol by species' mode."""
    meta = model.sp_meta_all or model.sp_meta
    genus = meta.get(name, ("", ""))[0]
    same = [t for t in (model.taxa_all or model.taxa)
            if meta.get(t, ("", ""))[0] == genus]
    j = same.index(name) if name in same else 0
    return st.session_state.get(f"tlmarker::{name}") or MARKER_NAMES.get(
        rm.DEFAULT_MARKERS[j % 8], "circle")


def genus_colour(genus, model):
    if not genus:
        return "#777777"
    genera = model.genera_all or model.genera_shown
    i = genera.index(genus) if genus in genera else 0
    pal = PALETTES.get(st.session_state.get("point_palette", "colour"),
                       PALETTES["colour"])
    return st.session_state.get(f"gcolor::{genus}") or pal[i % len(pal)]


def keep_rule1_look(model):
    """A project saved before 1.0.0rc11 opens with the colours and symbols it
    had: once its points are read, the defaults of each taxon are worked out
    by the old rule (old palette, position among the taxa left after the
    filters) and kept as if chosen. Choices already in the project stay."""
    s = st.session_state
    if not s.get("rule1_look") or not len(model.points_df):
        return
    del s["rule1_look"]
    name = s.get("point_palette", "colour")
    pal = RULE1_COLOUR if name == "colour" else PALETTES.get(name, RULE1_COLOUR)
    for i, t in enumerate(model.taxa):
        s.setdefault(f"color::{t}", pal[i % len(pal)])
        s.setdefault(f"marker::{t}", MARKER_NAMES.get(
            rm.DEFAULT_MARKERS[(i + i // 8) % 8], "circle"))
        genus = model.sp_meta.get(t, ("", ""))[0]
        same = [u for u in model.taxa if model.sp_meta.get(u, ("", ""))[0] == genus]
        s.setdefault(f"tlmarker::{t}", MARKER_NAMES.get(
            rm.DEFAULT_MARKERS[same.index(t) % 8], "circle"))
    for i, g in enumerate(model.genera_shown):
        s.setdefault(f"gcolor::{g}", pal[i % len(pal)])


def default_label(name, model):
    s = st.session_state
    if s.group_mode != "species":
        return name
    genus, epithet = model.sp_meta.get(name, ("", ""))
    fmt = s.get("legend_fmt", "full")
    if fmt == "abbrev" and genus and epithet and len(model.genera_shown) == 1:
        return f"{genus[0]}. {epithet}"
    if fmt == "sections" and genus and epithet:
        return epithet
    return name


def sync_label(name, model):
    """The legend name follows the chosen format until you type your own."""
    s = st.session_state
    d = default_label(name, model)
    if s.get(f"label::{name}") in (None, s.get(f"lbldef::{name}")) and \
            s.get(f"label::{name}") != d:
        s[f"label::{name}"] = d
    s[f"lbldef::{name}"] = d



def current_points(model):
    v = model.view_df
    d = v[v["Include"]] if len(v) else v
    return [(r.Longitude, r.Latitude, r.Name, r._2, r.Taxon)
            for r in d.itertuples()]



def remember_auto_extent(model):
    """Keep the automatic view, so switching automatic framing off keeps it."""
    if st.session_state.auto_extent:
        _pts = current_points(model)
        if _pts:
            st.session_state.auto_ext = rm.auto_extent(
                _pts, st.session_state.margin,
                "auto" if st.session_state.interval == "auto"
                else float(st.session_state.interval), st.session_state.width_cm)


def freeze_extent():
    """When automatic framing is switched off, keep the current view."""
    if not st.session_state.auto_extent and st.session_state.get("auto_ext"):
        w, e, s, n = st.session_state.auto_ext
        st.session_state.ext_w, st.session_state.ext_e = float(w), float(e)
        st.session_state.ext_s, st.session_state.ext_n = float(s), float(n)



# ---------------------------------------------------------------- table helpers
EDIT_COLS = ["Include", "Type locality", "Name"]


def bump_editor():
    st.session_state.editor_v = st.session_state.get("editor_v", 0) + 1


def reset_edits():
    st.session_state.pop("points_sig", None)
    st.session_state.pop("points_df", None)
    bump_editor()


def set_taxon(model, include):
    """Include/exclude every point of one taxon (or of all) - a button action."""
    df = st.session_state.points_df
    sel = st.session_state.bulk_taxon
    view = model.view_df
    ids = view.index if sel == T["all_taxa"] else view.index[view["Taxon"] == sel]
    df.loc[ids, "Include"] = include
    bump_editor()


def _land(bbox):
    """Land polygons for the sea check (Natural Earth), or None if unavailable."""
    import shapely
    try:
        shp = rm.natural_earth("land10", str(APP_DIR / "natural_earth"))
        g = rm.read_geoms(shp, bbox)
        from mapara.geo import file_id
        return rm.memo("landunion", (file_id(shp), bbox), 2,
                       lambda: shapely.union_all(g)) if len(g) else None
    except Exception:  # noqa: BLE001 - no internet etc.: skip the check
        return None


def point_checks(df):
    """Flags for data entry problems - nothing is changed automatically."""
    import difflib
    import shapely
    s = st.session_state
    notes = {i: [] for i in df.index}
    if not len(df):
        return []
    lon, lat = df["Longitude"].astype(float), df["Latitude"].astype(float)
    for i in df.index[(lat.abs() > 90) | (lon.abs() > 180)]:
        notes[i].append(T["chk_invalid"])
    for i in df.index[(lat == 0) & (lon == 0)]:
        notes[i].append(T["chk_zero"])
    if s.group_mode in ("genus", "species"):
        for i in df.index[df["Genus"] == ""]:
            notes[i].append(T["chk_no_genus"])
    if s.group_mode == "species":
        for i in df.index[df["Epithet"] == ""]:
            notes[i].append(T["chk_no_species"])
    # likely spelling variants: epithets of the same genus that differ slightly
    for genus, grp in df[df["Epithet"] != ""].groupby("Genus"):
        eps = sorted(set(grp["Epithet"]))
        for a_i, a in enumerate(eps):
            for b in eps[a_i + 1:]:
                if difflib.SequenceMatcher(None, a.lower(), b.lower()).ratio() >= 0.85:
                    for ep, other in ((a, b), (b, a)):
                        for i in grp.index[grp["Epithet"] == ep]:
                            notes[i].append(T["chk_similar"].format(o=other))
    inc = df[df["Include"]]
    if not s.auto_extent:
        w, e, so, n = s.ext_w, s.ext_e, s.ext_s, s.ext_n
        out = inc[~inc["Longitude"].between(w, e) | ~inc["Latitude"].between(so, n)]
        for i in out.index:
            notes[i].append(T["chk_outside"])
    key = inc["Longitude"].round(5).astype(str) + "," + inc["Latitude"].round(5).astype(str)
    for i in key[key.duplicated(keep=False)].index:
        notes[i].append(T["chk_duplicate"])
    ok = inc[inc["Latitude"].abs().le(90) & inc["Longitude"].abs().le(180)]
    if len(ok):
        bbox = (math.floor(ok.Longitude.min()) - 1, math.floor(ok.Latitude.min()) - 1,
                math.ceil(ok.Longitude.max()) + 1, math.ceil(ok.Latitude.max()) + 1)
        land = _land(bbox)
        if land is not None:
            xs, ys = ok["Longitude"].values, ok["Latitude"].values
            inside = shapely.contains_xy(land, xs, ys)
            for i, x, y, isin in zip(ok.index, xs, ys, inside):
                if not isin and shapely.distance(land, shapely.Point(x, y)) > 0.05:
                    notes[i].append(T["chk_sea"])
    return [", ".join(dict.fromkeys(notes[i])) for i in df.index]


def points_for_map(model):
    """The included points, in legend order, as the engine takes them:
    (lon, lat, name, is_type, taxon). No temporary file is written."""
    v = model.view_df
    if not len(v):
        return [], []
    inc = v[v["Include"]]
    present = set(inc["Taxon"])
    order = [t for t in model.taxa if t in present]
    pts = [(r.Longitude, r.Latitude, r.Name, bool(r._2), r.Taxon)
           for t in order for r in inc[inc["Taxon"] == t].itertuples()]
    return pts, order


def to_kml(df):
    from xml.sax.saxutils import escape
    parts = ['<?xml version="1.0" encoding="UTF-8"?>',
             '<kml xmlns="http://www.opengis.net/kml/2.2"><Document>',
             "<name>Mapará - points used in the map</name>"]

    def pm(r):
        data = (f"<ExtendedData><Data name='Genus'><value>{escape(r.Genus)}</value>"
                f"</Data><Data name='Species'><value>{escape(r.Species)}</value>"
                f"</Data></ExtendedData>")
        return (f"<Placemark><name>{escape(str(r.Name))}</name>{data}<Point>"
                f"<coordinates>{r.Longitude},{r.Latitude},0</coordinates></Point>"
                f"</Placemark>")
    for sp in dict.fromkeys(df["Taxon"]):
        d = df[df["Taxon"] == sp]
        parts.append(f"<Folder><name>{escape(str(sp))}</name>")
        types = [pm(r) for r in d.itertuples() if r._2]
        if types:
            parts.append("<Folder><name>Type locality</name>" + "".join(types)
                         + "</Folder>")
        parts += [pm(r) for r in d.itertuples() if not r._2]
        parts.append("</Folder>")
    parts.append("</Document></kml>")
    return "\n".join(parts)


def derive(model):
    """Genera/species lists, the filtered view, its taxa and their genus."""
    df = model.points_df
    model.genera_all = sorted({g for g in df["Genus"] if g}) if len(df) else []
    model.species_all = sorted({s for s in df["Species"] if s}) if len(df) else []


def derive_view(model):
    full = with_taxon(model.points_df)
    model.taxa_all = taxa_in(full)
    model.sp_meta_all = {}
    for r in full.itertuples() if len(full) else []:
        model.sp_meta_all.setdefault(r.Taxon, (r.Genus, r.Epithet))
    v = model.view_df = filtered(model.points_df)
    model.taxa = taxa_in(v)
    model.genera_shown = sorted({g for g in v["Genus"] if g}) if len(v) else []
    model.sp_meta = {}
    for r in v.itertuples() if len(v) else []:
        model.sp_meta.setdefault(r.Taxon, (r.Genus, r.Epithet))
    keep_rule1_look(model)
