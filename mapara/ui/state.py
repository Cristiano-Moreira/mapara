"""Settings kept between redraws and sessions, and saved styles.

Rule for this whole interface: during a redraw, code never overwrites a value
that belongs to a widget, except through `keep_valid` (only when the stored
value is no longer possible) or inside a button/callback. Re-setting widget
values on every redraw is what caused the "vanishing selection" bugs.
"""
import json
import os
from pathlib import Path

import streamlit as st

from mapara import engine as rm

from .config import (APP_DIR, BUILTIN_STYLES, CORNER_OPTS, LAKE_STEPS,
                     RIVER_STEPS, STYLE_DIR, WIDGETS)

LAST_SESSION = APP_DIR / ".last_session.json"


def last_session_file():
    """Where the appearance settings are remembered between sessions. The
    tests give each test its own file (MAPARA_SESSION_FILE), so one test can
    never start with settings left by another."""
    return Path(os.environ.get("MAPARA_SESSION_FILE") or LAST_SESSION)
# interface-only settings stored in styles under "_ui"
UI_ONLY = ("legend", "legend_pos", "show_inset", "inset_pos", "inset_region",
           "points_over_stars", "width_preset",
           "group_mode", "legend_fmt", "two_level", "rl_prefix", "rl_size",
           "rl_color", "rl_italic", "rl_spacing", "rl_word_spacing", "coast_source", "point_palette", "north_style",
           "water_mode", "water_permanence", "relief", "land_color",
           "sea_color")
TAXON_STYLE_PREFIXES = ("color", "marker", "size", "gcolor", "tlmarker")
REMEMBER_PREFIXES = ("color::", "marker::", "size::", "label::", "lbldef::",
                     "gcolor::", "tlmarker::", "rl_text::", "rl_def::", "rl_pos::",
                     "rl_side::")
REMEMBER_KEYS = {"recent_colours"}
# keys that carry a taxon name after "::" (appearance and legend of a taxon)
TAXON_NAME_PREFIXES = ("color::", "marker::", "size::", "gcolor::", "tlmarker::",
                       "label::", "lbldef::")
UNDERSCORE_VERSION = "0.19.14"       # from here on, "Gobio_gobio" reads "Gobio gobio"


def older_than(version, than=UNDERSCORE_VERSION):
    import re
    def key(v):
        return tuple(int(x) for x in re.findall(r"\d+", str(v or "0"))[:3])
    return key(version) < key(than)


def migrate_names(d, version):
    """Settings saved before 0.19.14 (a project, the last session) name taxa
    as they were written, e.g. "Gobio_gobio". Since 0.19.14 that taxon is
    "Gobio gobio", so the same settings are also given under the new name:
    colour, symbol, size, legend text and the species/genus filters. Old keys
    are kept as well (a file label with underscores, used when grouping by
    file, keeps its own settings). A setting already present under the new
    name is never overwritten: those pairs are returned, to be reported.
    Column choices that read a species column as epithets with no genus
    column are dropped, so the column is guessed afresh. Returns (settings,
    [(old name, new name), ...] that met an existing name)."""
    from mapara.points import taxon_words
    if not older_than(version):
        return d, []
    out, clashes = dict(d), []
    for k, v in d.items():
        if not (isinstance(k, str) and k.startswith(TAXON_NAME_PREFIXES)):
            continue
        pre, name = k.split("::", 1)
        new = taxon_words(name)
        if new == name:
            continue
        nk = f"{pre}::{new}"
        if pre in ("lbldef", "label") and v == name:
            v = new                  # the automatic legend text follows the name
        if nk in out:                # already there (or from another old name)
            if pre == "color" and (name, new) not in clashes:
                clashes.append((name, new))
            continue
        out[nk] = v
    for lk in ("show_species", "show_genera"):
        if isinstance(out.get(lk), list):
            seen = []
            for x in out[lk]:
                y = taxon_words(x) if isinstance(x, str) else x
                if y not in seen:
                    seen.append(y)
            out[lk] = seen
    for k in [k for k in out if isinstance(k, str) and k.startswith("map::")
              and k.endswith("::species_is")]:
        fid = k[len("map::"):-len("::species_is")]
        if out[k] == "epithet" and out.get(f"map::{fid}::genus") in (None, "", "—"):
            del out[k]               # was read as epithets without a genus: guess again
    return out, clashes

# The app reopens with your appearance settings, but never with the previous
# points or map area: those must be chosen again each time.
NOT_RESTORED = {"auto_extent", "ext_w", "ext_e", "ext_s", "ext_n"}


def remembered(key):
    return key in WIDGETS or key in REMEMBER_KEYS or key.startswith(REMEMBER_PREFIXES)


# Reopen the app as it was left: restore the last settings once per session.


def restore_and_defaults():
    """Once per session: bring back the last appearance settings, then fill in
    defaults for anything not set. Points, map area and column choices are
    never restored."""
    if "restored" not in st.session_state:
        st.session_state.restored = True
        if last_session_file().exists():
            try:
                last = json.loads(last_session_file().read_text(encoding="utf-8"))
                # before 0.10.2 automatic colours were stored as if chosen: skip them
                old = last.get("_version", "0") < "0.10.2"
                looks = ("color::", "marker::", "size::", "gcolor::", "tlmarker::")
                if "water_mode" not in last:      # settings from before 0.15
                    if last.get("open_water"):
                        last["water_mode"] = "openwater"
                    elif last.get("lakes_mode") in ("naturalearth", "hydrolakes"):
                        last["water_mode"] = last["lakes_mode"]
                last, _ = migrate_names(last, last.get("_version", "0"))
                for k, v in last.items():
                    if (old and k.startswith(looks)) or k.startswith("map::"):
                        continue          # column choices are guessed afresh
                    if remembered(k) and k not in NOT_RESTORED:
                        st.session_state[k] = v
            except Exception as exc:  # noqa: BLE001 - a damaged file means defaults
                from mapara.diagnostic import note
                note(f"the remembered settings could not be read, defaults used "
                     f"({type(exc).__name__})")
    for k, v in WIDGETS.items():
        st.session_state.setdefault(k, v)
    if st.session_state.width_preset != "custom":
        st.session_state.width_cm = float(st.session_state.width_preset)



def save_memory():
    """Write the appearance settings, so the app reopens as it was left."""
    try:
        snapshot = {k: v for k, v in st.session_state.items()
                    if isinstance(k, str) and remembered(k)}
        snapshot["_version"] = rm.VERSION
        last_session_file().write_text(json.dumps(snapshot, indent=1, default=str,
                                           ensure_ascii=False), encoding="utf-8")
    except Exception as exc:  # noqa: BLE001 - never stops the app
        from mapara.diagnostic import note
        note(f"could not save the appearance settings ({type(exc).__name__})")


def persist_settings():
    """Settings whose control is hidden at the moment (Advanced off, a closed
    'show all', a layer switched off) keep their value. Without this Streamlit
    forgets the value of any control that is not shown in a redraw."""
    s = st.session_state
    for k in list(s.keys()):
        if isinstance(k, str) and (k in WIDGETS or k.startswith(("label::", "rl_text::", "rl_pos::", "rl_side::"))):
            s[k] = s[k]


def keep_valid(key, allowed):
    """Drop values that are no longer possible (e.g. a file that was deleted),
    without touching the widget when everything is still valid."""
    cur = st.session_state.get(key)
    if isinstance(cur, list):
        if any(v not in allowed for v in cur):
            st.session_state[key] = [v for v in cur if v in allowed]
    elif cur is not None and cur not in allowed:
        del st.session_state[key]


def nearest(steps, value):
    if value in (None, "auto", 0):
        return "auto"
    nums = [s for s in steps if s != "auto"]
    return min(nums, key=lambda s: abs(s - value))



# ---------------------------------------------------------------- styles
def style_to_state(d):
    """Saved style (relief_map option names) -> widget values."""
    out = {}
    direct = ["relief", "land_color", "sea_color", "star_scale", "elevation",
              "north_style", "water_permanence",
              "legend_italic", "margin", "preset", "green",
              "exaggeration", "river_color", "river_alpha", "lake_color",
              "borders", "border_width", "inset_size", "basin_level",
              "basin_color", "scalebar", "north_arrow", "furniture",
              "grid_format", "label_sides", "rotate_lat",
              "gridlines", "grid_color", "grid_width", "grid_alpha", "grid_style",
              "font", "fontsize", "width_cm",
              "legend_fontsize", "scalebar_fontsize", "name_fontsize",
              "point_names", "basin_shade", "basin_outline", "spread_names",
              "coastline", "coast_color", "coast_width",
              "country_color", "country_width", "country_style",
              "state_color", "state_width", "state_style",
              "legend_title", "type_label"]
    for k in direct:
        if k in d and d[k] is not None:
            out[k] = d[k]
    if "legend" in d:
        out["legend"] = d["legend"] if d["legend"] in ("auto", "none", "always") \
            else "always"
    if "inset" in d:
        out["show_inset"] = d["inset"] not in (None, "none")
        out["inset_pos"] = d["inset"] if d["inset"] in CORNER_OPTS else "auto"
    if d.get("legend") in rm.CORNERS:
        out["legend_pos"] = d["legend"]
    if d.get("label_sides"):
        for side in ("top", "bottom", "left", "right"):
            out[f"side_{side}"] = side in d["label_sides"]
    if d.get("width_cm") is not None:
        wc = float(d["width_cm"])
        out["width_preset"] = next((k for k in ("8", "12", "17")
                                    if abs(float(k) - wc) < 1e-6), "custom")
    for k, v in (d.get("_ui") or {}).items():
        if v is not None and k != "taxa":
            out[k] = v
    if "interval" in d:
        out["interval"] = "auto" if d["interval"] in (None, "auto") \
            else float(d["interval"])
    if "river_width" in d and d["river_width"]:
        out["river_w_min"], out["river_w_max"] = map(float, d["river_width"])
    if "rivers" in d:
        out["show_rivers"] = bool(d["rivers"])
    if "river_min_area" in d:
        out["river_min_area"] = nearest(RIVER_STEPS, d["river_min_area"])
    if "lakes" in d:
        out["water_mode"] = ("none" if not d["lakes"] else
                             "naturalearth" if d["lakes"] == "naturalearth"
                             else "hydrolakes")
    if d.get("open_water"):
        out["water_mode"] = "openwater"
    if "lake_min_area" in d:
        out["lake_min_area"] = nearest(LAKE_STEPS, d["lake_min_area"])
    if "basins" in d:
        out["show_basin"] = bool(d["basins"]) and d.get("inset", "none") != "none"
    from mapara.points import taxon_words
    taxa = (d.get("_ui") or {}).get("taxa") or {}
    for name, sty in taxa.items():
        for k, v in sty.items():
            out[f"{k}::{name}"] = float(v) if k == "size" else v
            new = taxon_words(name)          # styles saved before 0.19.14
            if new != name and new not in taxa:
                out[f"{k}::{new}"] = float(v) if k == "size" else v
    if d.get("country_width") is None and d.get("border_width") is not None:
        out["country_width"] = float(d["border_width"])
        out["state_width"] = round(float(d["border_width"]) * 0.6, 2)
    for k in ("star_scale", "country_width", "state_width", "coast_width", "grid_width", "grid_alpha", "basin_shade", "legend_fontsize", "scalebar_fontsize", "name_fontsize",
              "fontsize", "width_cm", "margin", "green",
              "exaggeration", "border_width", "inset_size",
              "river_alpha"):
        if k in out:
            out[k] = float(out[k])
    return out


# Settings that describe the data or the place, kept when resetting the look.
KEEP_ON_RESET = {"data_folder", "auto_extent", "margin", "ext_w", "ext_e",
                 "ext_s", "ext_n", "zoom",
                 "group_mode", "show_genera", "show_species"}


def reset_style():
    for k, v in WIDGETS.items():
        if k not in KEEP_ON_RESET:
            st.session_state[k] = list(v) if isinstance(v, list) else v
    for k in list(st.session_state.keys()):
        if isinstance(k, str) and "::" in k and (
                k.split("::")[0] in TAXON_STYLE_PREFIXES
                or k.startswith("order::")):
            del st.session_state[k]
    # Reset also returns to Mapará's own relief (no own elevation file)
    st.session_state["dem_pick"] = []
    st.session_state["dem_file"] = ""
    st.session_state["dem_required"] = []
    st.session_state.style_choice = "—"
    st.session_state.cp_ver = st.session_state.get("cp_ver", 0) + 1
    st.session_state["style_msg"] = ("Appearance reset to the defaults (files, "
                                     "names and map area were kept).")


BUILTIN_PREFIX = "builtin:"


def style_options():
    """Ready-made styles first, then the user's own."""
    own = sorted(p.stem for p in STYLE_DIR.glob("*.json"))
    return ["—"] + [BUILTIN_PREFIX + n for n in BUILTIN_STYLES] + own


def delete_style():
    name = st.session_state.get("style_choice")
    if name and name != "—" and not name.startswith(BUILTIN_PREFIX):
        (STYLE_DIR / f"{name}.json").unlink(missing_ok=True)
        st.session_state.style_choice = "—"
        st.session_state["style_msg"] = f"Deleted style '{name}'."


def load_style():
    name = st.session_state.get("style_choice")
    if not name or name == "—":
        return
    if name.startswith(BUILTIN_PREFIX):
        name = name[len(BUILTIN_PREFIX):]
        for k, v in BUILTIN_STYLES[name].items():
            st.session_state[k] = v
        # a ready-made style also gives every taxon the style's colours
        for k in list(st.session_state.keys()):
            if isinstance(k, str) and k.startswith(("color::", "gcolor::")):
                del st.session_state[k]
        st.session_state.cp_ver = st.session_state.get("cp_ver", 0) + 1
        st.session_state["style_msg"] = f"Loaded the ready-made style '{name}'."
        return
    d = json.loads((STYLE_DIR / f"{name}.json").read_text(encoding="utf-8"))
    for k, v in style_to_state(d).items():
        st.session_state[k] = v
    st.session_state.cp_ver = st.session_state.get("cp_ver", 0) + 1
    st.session_state["style_msg"] = f"Loaded style '{name}'."
