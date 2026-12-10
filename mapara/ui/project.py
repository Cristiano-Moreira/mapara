"""Project files (.mapara): everything needed to reopen a figure exactly.

A project is a zip file with
  project.json   settings, taxon looks, river labels, map area, column choices
                 and the edits made in the points table
  files/...      the point files themselves (so the project does not depend on
                 files elsewhere on the computer)
Paths of the computer (data folder, own elevation file) are not stored, so a
project also opens on a colleague's computer.
"""
import copy
import io
import math
import json
import re
import time
import zipfile
from pathlib import Path

import streamlit as st

from mapara import engine as rm
from mapara.layout import LOCATOR_REGIONS

from .config import UPLOAD_DIR, WIDGETS
from .data import EDIT_COLS
from .state import REMEMBER_PREFIXES
from .texts import T

FORMAT = 1
EXTRA_KEYS = ("show_genera", "show_species", "prev_files", "auto_extent", "ext_w",
              "ext_e", "ext_s", "ext_n", "taxa_show_all", "export_fmt",
              "export_dpi", "max_quality", "proj_name")
# kept when a project is opened: they belong to this computer / this user
MACHINE_KEYS = ("data_folder", "advanced", "recent_colours", "zoom", "hs_region",
                "live_preview")
EXTRA_PREFIXES = ("map::", "rl_text::", "rl_pos::", "rl_side::", "rl_def::")
NOT_SAVED = ("data_folder", "dem_file", "dem_pick", "advanced", "recent_colours",
             "zoom", "hs_region", "live_preview", "dem_required")   # this computer only
SAFE_NAME = re.compile(r"^[^/\\:*?\"<>|\x00-\x1f]{1,200}\.(csv|kml|kmz)$", re.I)


def _savable(k):
    return isinstance(k, str) and k not in NOT_SAVED and (
        k in WIDGETS or k in EXTRA_KEYS or k.startswith(REMEMBER_PREFIXES)
        or k.startswith(EXTRA_PREFIXES))


def make_project(settings, paths, points_df, dem_files=(), dem_required=None):
    """Bytes of a .mapara file from settings, point files and the table.
    An own elevation file is not copied (it can be large) but identified by
    name and SHA-256, so the project can ask for exactly that file."""
    edits = {}
    if points_df is not None and len(points_df):
        for i, row in points_df[EDIT_COLS].iterrows():
            edits[i] = [bool(row["Include"]), bool(row["Type locality"]),
                        str(row["Name"])]
    from .config import LOOK_RULE
    meta = {"format": FORMAT, "mapara": rm.VERSION, "look_rule": LOOK_RULE,
            "saved": time.strftime("%Y-%m-%d %H:%M"),
            "files": [p.name for p in paths],
            "dem": list(dem_required) if dem_required else
                   [{"name": Path(f).name, "sha256": _sha(f)} for f in dem_files
                    if Path(f).is_file()]}
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("project.json", json.dumps(
            {"meta": meta, "settings": settings, "edits": edits},
            ensure_ascii=False, indent=1))
        for p in paths:
            z.write(p, f"files/{p.name}")
    return buf.getvalue()


def _sha(path, fresh=False):
    """SHA-256 of an elevation file. Between redraws it is computed once per
    version of the file. fresh=True reads the file again (opening a project,
    where the right file must be found for certain)."""
    from mapara.geo import file_sha256, verified_sha256
    return verified_sha256(path)[0] if fresh else file_sha256(path)


class ProjectError(ValueError):
    pass


# ------------------------------------------------------------------ schema
# What each saved setting may contain: the values its control can produce.
def _num(lo, hi):
    return lambda v: isinstance(v, (int, float)) and not isinstance(v, bool) \
        and math.isfinite(v) and lo <= v <= hi


def _auto_or(lo, hi):
    return lambda v: v == "auto" or _num(lo, hi)(v)


def _one_of(*opts):
    return lambda v: v in opts


def _is_bool(v):
    return isinstance(v, bool)


def _is_str(v):
    return isinstance(v, str) and len(v) <= 1000


def _is_colour(v):
    return isinstance(v, str) and re.fullmatch(r"#[0-9a-fA-F]{6}", v) is not None


def _str_list(v):
    return isinstance(v, list) and all(_is_str(x) for x in v)


def _schema():
    from mapara import engine as rm
    from .config import CORNER_OPTS, MARKERS, WIDGETS, WIDTH_PRESETS
    styles = tuple(rm.LINE_STYLES)
    rules = {
        "legend": _one_of("auto", "always", "none"),
        "preset": _one_of(*rm.PRESETS),
        "elevation": _one_of("auto", "copernicus", "etopo", "merged"),
        "water_mode": _one_of("none", "naturalearth", "hydrolakes", "openwater"),
        "borders": _one_of("none", "states", "countries", "both"),
        "country_style": _one_of(*styles), "state_style": _one_of(*styles),
        "grid_style": _one_of(*styles),
        "furniture": _one_of(*CORNER_OPTS), "inset_pos": _one_of(*CORNER_OPTS),
        "inset_region": _one_of("auto", *LOCATOR_REGIONS),
        "legend_pos": _one_of(*CORNER_OPTS),
        "grid_format": _one_of("dm", "deg"),
        "font": _one_of("Arial", "Helvetica", "Times New Roman"),
        "point_names": _one_of("none", "all", "type"),
        "width_preset": _one_of(*WIDTH_PRESETS),
        "group_mode": _one_of("file", "genus", "species"),
        "legend_fmt": _one_of("full", "abbrev", "sections"),
        "point_palette": _one_of("colour", "grey"),
        "north_style": _one_of("fish", "classic"),
        "rl_prefix": _one_of("Rio", "R.", "none"),
        "coast_source": _one_of("ne", "relief"),
        "export_fmt": _one_of("png", "tif", "pdf", "svg"),
        "export_dpi": _one_of(300, 600, 1200, 2400),
        "water_permanence": _one_of(25, 50, 75),
        "basin_level": lambda v: isinstance(v, int) and not isinstance(v, bool)
        and 1 <= v <= 12,
        # 'auto' or a number chosen on the control
        "river_min_area": _auto_or(1, 1e6), "lake_min_area": _auto_or(0.01, 1e5),
        "interval": _auto_or(0.01, 90),
        # numbers with their ranges
        "margin": _num(0, 30), "ext_w": _num(-180, 180), "ext_e": _num(-180, 180),
        "ext_s": _num(-90, 90), "ext_n": _num(-90, 90), "green": _num(0, 5),
        "exaggeration": _num(0, 20), "star_scale": _num(0.5, 5),
        "river_w_min": _num(0, 10), "river_w_max": _num(0, 10),
        "river_alpha": _num(0, 1), "country_width": _num(0, 10),
        "state_width": _num(0, 10), "coast_width": _num(0, 10),
        "grid_width": _num(0, 10), "grid_alpha": _num(0, 1),
        "inset_size": _num(0.05, 0.8), "basin_shade": _num(0, 1),
        "fontsize": _num(3, 30), "legend_fontsize": _num(3, 30),
        "scalebar_fontsize": _num(3, 30), "name_fontsize": _num(3, 30),
        "width_cm": _num(2, 60), "zoom": _num(10, 500), "rl_size": _num(3, 30),
        "rl_spacing": _num(0, 5), "rl_word_spacing": _num(0, 5),
        "label_sides": lambda v: isinstance(v, list) and set(v) <= {
            "top", "bottom", "left", "right"},
        "legend_title": _is_str, "type_label": _is_str, "proj_name": _is_str,
        "rl_rivers": _str_list, "state_countries": _str_list,
        "show_genera": _str_list, "show_species": _str_list, "prev_files": _str_list,
    }
    for k, d in WIDGETS.items():                 # the rest follow their default
        if k in rules:
            continue
        if isinstance(d, bool):
            rules[k] = _is_bool
        elif isinstance(d, str) and d.startswith("#"):
            rules[k] = _is_colour
        elif isinstance(d, str):
            rules[k] = _is_str
    prefixes = {
        "color::": _is_colour, "gcolor::": _is_colour,
        "marker::": _one_of(*MARKERS), "tlmarker::": _one_of(*MARKERS),
        "size::": _num(1, 40), "label::": _is_str, "lbldef::": _is_str,
        "rl_text::": _is_str, "rl_def::": _is_str,
        "rl_pos::": lambda v: v == "auto" or (_num(0, 100)(v)),
        "rl_side::": _one_of("above", "below"), "map::": _is_str,
    }
    return rules, prefixes


def _validate(proj):
    """Check everything in project.json before any file or setting changes.
    Each known setting must hold a value its control can produce (a choice
    from its list, 'auto' or a number in range, a colour...). Settings this
    version does not know are ignored. Point edits must be
    [include, star, name]; an elevation-file requirement a name and SHA-256."""
    rules, prefixes = _schema()
    settings, edits = proj.get("settings", {}), proj.get("edits", {})
    if not isinstance(settings, dict) or not isinstance(edits, dict):
        raise ProjectError("the settings in the project are damaged")
    for k in list(settings):
        v = settings[k]
        rule = rules.get(k) if isinstance(k, str) else None
        if rule is None and isinstance(k, str):
            rule = next((r for pre, r in prefixes.items() if k.startswith(pre)), None)
        if rule is None:
            del settings[k]                     # unknown to this version: ignored
            continue
        if not rule(v):
            raise ProjectError(f"the setting {k!r} has a value this version cannot "
                               f"use ({v!r})")
    for k, v in edits.items():
        if not (isinstance(k, str) and isinstance(v, list) and len(v) == 3
                and isinstance(v[0], bool) and isinstance(v[1], bool)
                and isinstance(v[2], str)):
            raise ProjectError(f"the point edit {k!r} is damaged")
    for d in proj.get("meta", {}).get("dem", []) or []:
        if not (isinstance(d, dict) and isinstance(d.get("name"), str)
                and re.fullmatch(r"[0-9a-f]{64}", str(d.get("sha256", "")))):
            raise ProjectError("the elevation-file information is damaged")


def read_project(data, upload_dir):
    """Unpack a .mapara file: write its point files into upload_dir (renaming
    one if a different file of the same name is there) and return
    (settings, file names, edits, meta) with names already adjusted."""
    # 1. check everything before writing anything
    try:
        z = zipfile.ZipFile(io.BytesIO(data))
        proj = json.loads(z.read("project.json").decode("utf-8"))
    except Exception as exc:  # noqa: BLE001
        raise ProjectError(f"this is not a Mapará project file ({exc})") from exc
    meta = proj.get("meta") or {}
    if meta.get("format") != FORMAT:
        raise ProjectError(f"project format {meta.get('format')!r} is not supported "
                           f"by this version (expects {FORMAT})")
    names = meta.get("files") or []
    if not isinstance(names, list) or not all(isinstance(n, str) for n in names):
        raise ProjectError("the list of point files is damaged")
    base = upload_dir.resolve()
    contents = {}
    for n in names:
        if not SAFE_NAME.match(n) or n in (".", "..") or Path(n).name != n:
            raise ProjectError(f"unsafe point-file name {n!r}")
        try:
            contents[n] = z.read(f"files/{n}")
        except KeyError as exc:
            raise ProjectError(f"the point file {n!r} is missing from the project") \
                from exc
    _validate(proj)
    # 2. choose destinations: never overwrite a different file
    upload_dir.mkdir(exist_ok=True)
    renamed, plan, taken = {}, [], set()
    for n in names:
        stem, _, ext = n.rpartition(".")
        dest, i = upload_dir / n, 1
        while (dest.exists() and dest.read_bytes() != contents[n]) or dest.name in taken:
            dest = upload_dir / (f"{stem} (project).{ext}" if i == 1 else
                                 f"{stem} (project {i}).{ext}")
            i += 1
        if base not in dest.resolve().parents:
            raise ProjectError(f"unsafe destination for {n!r}")
        taken.add(dest.name)
        renamed[n] = dest.name
        plan.append((dest, contents[n]))
    # 3. only now write the files (all checks passed); undo them all if one
    # cannot be written
    written, tmp = [], None
    try:
        for dest, raw in plan:
            if not dest.exists():
                tmp = dest.with_name(dest.name + ".tmp")
                tmp.write_bytes(raw)
                tmp.replace(dest)
                written.append(dest)
                tmp = None
    except OSError as exc:
        for f in written + ([tmp] if tmp is not None else []):
            f.unlink(missing_ok=True)
        raise ProjectError(f"the point files could not be written ({exc}); "
                           f"nothing was changed") from exc
    settings = {}
    for k, v in proj.get("settings", {}).items():
        if k.startswith("map::"):                 # column choices by file name
            name, _, rest = k[5:].partition("@")
            k = f"map::{renamed.get(name, name)}@{rest}"
        settings[k] = v
    settings["prev_files"] = [renamed[n] for n in names]
    edits = {}
    for i, vals in proj.get("edits", {}).items():
        fname, _, row = i.rpartition("#")
        edits[f"{renamed.get(fname, fname)}#{row}"] = vals
    return settings, [renamed[n] for n in names], edits, proj["meta"]


def current_settings():
    s = st.session_state
    out = {}
    for k in list(s.keys()):
        if _savable(k):
            try:
                json.dumps(s[k])
                out[k] = s[k]
            except TypeError:
                pass
    return out


# What the project file needs from the session besides the settings
# (1.0.0: the file is built when the button is clicked, outside the page run,
# where Streamlit gives an empty session; so these are taken while the page
# is drawn, with the settings).
DEM_STATE_KEYS = ("dem_required", "dem_pick", "dem_file")


def dem_state():
    """A copy of the session values that say which elevation files the map uses."""
    s = st.session_state
    return {k: copy.deepcopy(s.get(k)) for k in DEM_STATE_KEYS}


def project_bytes(model, settings=None, state=None):
    """The current map as a .mapara file (built only when downloaded).
    settings and state: snapshots taken while the page was drawn (the
    download runs outside the page, where the session is not available)."""
    settings = dict(settings if settings is not None else current_settings())
    settings["prev_files"] = [p.name for p in model.paths]
    s = st.session_state if state is None else state
    if dem_problem(state):
        # the elevation file this project needs is still missing here: keep
        # the requirement as it was, never replace it by what happens to exist
        return make_project(settings, model.paths, model.points_df,
                            dem_required=s.get("dem_required") or [])
    from .own_relief import check, wanted
    dem_files, _ = check(wanted() if state is None else wanted(state))
    return make_project(settings, model.paths, model.points_df, dem_files)


def apply_project(state, settings, edits, meta):
    """Replace the open map by the project: first forget everything
    project-specific of the map that was open (keeping only this computer's
    own preferences), then apply the project's settings."""
    from .config import WIDGETS
    previous_dem = str(state.get("dem_file", "") or "")   # before resetting
    previous_pick = list(state.get("dem_pick") or [])
    for k in list(state.keys()):
        if not isinstance(k, str) or k in MACHINE_KEYS or k.startswith("$$"):
            continue
        if k in WIDGETS:
            state[k] = WIDGETS[k]
        elif k in EXTRA_KEYS or k.startswith(REMEMBER_PREFIXES + EXTRA_PREFIXES):
            try:
                del state[k]
            except KeyError:                # a control's value: reset instead
                state[k] = [] if isinstance(state.get(k), list) else ""
    for k, v in settings.items():
        if k not in MACHINE_KEYS:
            state[k] = v
    # the elevation file: the project decides whether one is used. Files are
    # recognised by name and fingerprint (SHA-256): first among those already
    # chosen on this computer, then in the my_relief folder. Nothing else is
    # ever substituted.
    from .own_relief import MY_RELIEF
    need = meta.get("dem") or []
    typed = [Path(f.strip()).expanduser() for f in previous_dem.split(",") if f.strip()]
    candidates = typed + [MY_RELIEF / n for n in previous_pick] + \
        ([MY_RELIEF / f.name for f in MY_RELIEF.iterdir()] if MY_RELIEF.is_dir() else [])
    from mapara.geo import verified_sha256
    found = {}
    for d in need:
        for f in candidates:
            if not (f.is_file() and f.name == d["name"]):
                continue
            sha, changed = verified_sha256(f)     # read now, caches made to agree
            if changed:                           # redraw with the content found
                state["data_ver"] = state.get("data_ver", 0) + 1
            if sha == d["sha256"]:
                found[d["name"]] = f
                break
    picks = [n for n, f in found.items() if f.parent == MY_RELIEF]
    paths = [str(f) for n, f in found.items() if f.parent != MY_RELIEF]
    state["dem_pick"] = picks
    state["dem_file"] = ", ".join(paths)
    state["dem_required"] = need
    state["pending_edits"] = edits          # applied when the table is rebuilt


def legacy_merges(settings, names, edits, upload_dir, version):
    """For a project saved before 0.19.14: names that differ only by
    underscores ("Gobio_gobio", "Gobio gobio") were separate taxa then and are
    one now. Finds them in the project's own files, whatever the settings say,
    and, when the project showed only some species, marks the records of the
    merged name that were not shown as not included (in `edits`), so the map
    keeps exactly the records it had. Returns ([(old names, new name)],
    number of records marked)."""
    from mapara.points import taxon_words
    from .data import file_id
    from .state import older_than
    if not older_than(version):
        return [], 0
    shown = [x for x in (settings.get("show_species") or []) if isinstance(x, str)]
    shown_new = {taxon_words(x) for x in shown}
    groups, marked = {}, 0
    for n in names:
        p = Path(upload_dir) / n
        try:
            cols, rows, kind = rm.read_table(str(p))
        except Exception:  # noqa: BLE001 - the app reports unreadable files
            continue
        fid = file_id(n, cols)
        guess = rm.guess_columns(cols, rows, kind)

        def col(role):
            v = settings.get(f"map::{fid}::{role}", guess.get(role))
            return v if v in cols else None
        gcol, scol = col("genus"), col("species")
        sp_is = settings.get(f"map::{fid}::species_is")
        if sp_is is None and scol:      # 0.19.13's guess: words split by spaces
            vals = [r.get(scol, "") for r in rows[:200] if r.get(scol, "")]
            two = sum(len(v.split()) >= 2 and v[0].isupper() for v in vals)
            sp_is = "full" if vals and two / len(vals) >= 0.6 else "epithet"
        for i, r in enumerate(rows):
            genus = (r.get(gcol, "") if gcol else "").strip()
            sp = " ".join((r.get(scol, "") if scol else "").split())
            old = sp if (sp and sp_is == "full") else " ".join(x for x in (genus, sp) if x)
            if not old:
                continue
            new = taxon_words(old)
            groups.setdefault(new, set()).add(old)
            rid = f"{n}#{i}"
            if shown and old not in shown and new in shown_new and rid in edits:
                if edits[rid][0]:
                    edits[rid] = [False] + list(edits[rid][1:])
                    marked += 1
    merged = [(sorted(olds), new) for new, olds in groups.items() if len(olds) > 1]
    return merged, marked


def open_project():
    """Callback of the 'Open project' uploader: restore files and settings."""
    s = st.session_state
    up = s.get(s.get("proj_key", "proj_up_0"))
    if not up:
        return
    try:
        settings, names, edits, meta = read_project(up.getvalue(), UPLOAD_DIR)
    except Exception as exc:  # noqa: BLE001 - shown to the user; nothing written
        s["style_msg"] = f"Could not open the project: {exc}"
        return
    from .state import migrate_names
    merged, marked = legacy_merges(settings, names, edits, UPLOAD_DIR,
                                   meta.get("mapara", "0"))
    settings, clashes = migrate_names(settings, meta.get("mapara", "0"))
    apply_project(s, settings, edits, meta)
    if meta.get("look_rule", 1) == 1:       # saved before 1.0.0rc11
        s["rule1_look"] = True
    else:
        s.pop("rule1_look", None)
    s["upload_key"] = f"uploads_{int(time.time() * 1000)}"   # empty upload box
    for k in ("points_sig", "points_df", "export", "preview_sig"):
        s.pop(k, None)
    s["cp_ver"] = s.get("cp_ver", 0) + 1
    s["style_choice"] = "—"
    s["proj_key"] = f"proj_up_{int(time.time() * 1000)}"   # empty uploader next time
    s["style_msg"] = (f"Opened the project saved on {meta.get('saved', '?')} "
                      f"with Mapará {meta.get('mapara', '?')}.")
    pairs = [" and ".join(olds) for olds, _ in merged] or \
        [f"{a} and {b}" for a, b in clashes]
    if pairs:
        s["style_msg"] += " " + T["names_merged"].format(names="; ".join(pairs))
    if marked:
        s["style_msg"] += " " + T["names_merged_kept"].format(n=marked)


def dem_problem(state=None):
    """The name of the elevation file an opened project needs but that is not
    available on this computer (checked by name and SHA-256), or None."""
    from .own_relief import wanted
    s = st.session_state if state is None else state
    need = s.get("dem_required") or []
    if not need:
        return None
    have = {p.name: p for p in (wanted() if state is None else wanted(state))
            if p.is_file()}
    for d in need:
        f = have.get(d["name"])
        if f is None or _sha(f) != d["sha256"]:
            return d["name"]
    return None


def use_builtin_relief():
    st.session_state["dem_required"] = []
    st.session_state["dem_file"] = ""
    st.session_state["dem_pick"] = []
