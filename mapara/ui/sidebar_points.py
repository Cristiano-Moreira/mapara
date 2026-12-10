"""The sidebar: header, styles row and Advanced switch, then the 1 · Points
tab. The data are read first (no controls), then the controls are drawn in
collapsible sections whose titles say what is in them."""
import streamlit as st

from mapara import engine as rm

from . import logo
from .config import BUILTIN_NOTES, PALETTES, UPLOAD_DIR
from .data import (ROLES, build_records, file_id, genus_colour, load_table, look,
                   position, saved_uploads, sync_label, tl_marker)
from .state import (BUILTIN_PREFIX, delete_style, keep_valid, load_style,
                    reset_style, style_options)
from .project import current_settings, dem_state, open_project, project_bytes
from .texts import T, UPLOAD_HELP
from .widgets import cpick, npick, spick, taxon_colour

TAXA_SHOWN = 6            # taxa listed before "Show all"


# ------------------------------------------------------------------ header
def project_row(model):
    """Save the whole map as a project, or open one saved before (drawn in
    the place kept for it under the styles row)."""
    s = st.session_state
    slot = s.pop("_project_slot", None) or st.sidebar
    c1, c2 = slot.columns(2, gap="small")
    with c1.popover(T["proj_save"], help=T["proj_save_help"], width="stretch"):
        name = st.text_input(T["proj_name"], key="proj_name",
                             placeholder=T["proj_name_ph"])
        fname = ("".join(ch if ch.isalnum() or ch in "-_ " else "_"
                         for ch in (name or "").strip()) or "mapara_project")
        # the settings are taken now (the controls' values are only available
        # while the page is drawn); the file is zipped when the button is clicked
        snap = current_settings()
        dem = dem_state()
        # a fixed identity (not tied to the file name) and no page redraw on
        # click: one click downloads
        st.download_button(T["proj_download"],
                           lambda m=model, snap=snap, dem=dem: project_bytes(m, snap, dem),
                           file_name=f"{fname}.mapara", mime="application/zip",
                           width="stretch", disabled=not model.paths,
                           key="proj_download", on_click="ignore")
    with c2.popover(T["proj_open"], help=T["proj_open_help"], width="stretch"):
        s.setdefault("proj_key", "proj_up_0")
        st.file_uploader(T["proj_file"], type=["mapara"], key=s.proj_key,
                         on_change=open_project)


def header_and_styles():
    """Compact header, styles row and the Advanced switch.
    Returns (save_clicked, name)."""
    sb = st.sidebar
    theme = None
    try:
        theme = st.context.theme.type          # "dark" or "light"
    except Exception:  # noqa: BLE001 - older Streamlit: no theme, nothing to report
        pass
    b64 = logo.LOGO_DARK_B64 if theme == "light" else logo.LOGO_LIGHT_B64
    sb.markdown(f'<div class="mapara-head"><img src="data:image/png;base64,{b64}">'
                f'<span>{T["title"]}</span></div>'
                f'<div class="mapara-sub">{T["subtitle"]}<br>'
                f'{T["version"].format(v=rm.VERSION)}</div>', unsafe_allow_html=True)

    def style_label(v):
        if v == "—":
            return T["style_none"]
        if v.startswith(BUILTIN_PREFIX):
            n = v[len(BUILTIN_PREFIX):]
            return f"{n}  ({T['style_ready']}: {BUILTIN_NOTES.get(n, '')})"
        return v
    opts = style_options()
    keep_valid("style_choice", opts)
    sb.selectbox(T["style_pick"], opts, key="style_choice", on_change=load_style,
                 format_func=style_label)
    save_clicked, new_name = False, ""
    c1, c2, c3 = sb.columns(3, gap="small")
    with c1.popover(T["style_save"], help=T["style_save_help"], width="stretch"):
        new_name = st.text_input(T["style_name"], placeholder=T["style_name_ph"])
        save_clicked = st.button(T["style_save_btn"], disabled=not new_name.strip())
    c2.button(T["style_reset"], on_click=reset_style,
              help=T["style_reset_help"], width="stretch")
    choice = st.session_state.get("style_choice", "—")
    c3.button(T["style_delete"], on_click=delete_style,
              help=T["style_delete_help"], width="stretch",
              disabled=choice == "—" or choice.startswith(BUILTIN_PREFIX))
    st.session_state["_project_slot"] = sb.container()   # filled once data are read
    # always one element here, empty or not: an element that comes and goes
    # above the tabs makes the browser rebuild them, and the sidebar jumps back
    # to 1 · Points (seen after opening a project, at the next change)
    msg_slot = sb.empty()
    if st.session_state.get("style_msg"):
        msg_slot.caption(st.session_state.pop("style_msg"))
    sb.toggle(T["advanced"], key="advanced", help=T["advanced_help"])
    return save_clicked, new_name


# ------------------------------------------------------------------ data first
def gather_files(model):
    """Read the chosen files and what each column holds - no controls here,
    so the section titles can already say how many files and points."""
    s = st.session_state
    paths = saved_uploads(s.get(s.get("upload_key", "uploads")) or [])
    earlier = sorted(p.name for p in UPLOAD_DIR.iterdir()
                     if p.suffix.lower() in (".kml", ".kmz", ".csv"))
    s.setdefault("prev_files", [])
    keep_valid("prev_files", earlier)
    have = {p.name for p in paths}
    paths += [UPLOAD_DIR / n for n in s.prev_files if n not in have]
    tables, guesses = {}, {}
    for p in paths:
        try:
            tables[p] = load_table(str(p), p.stat().st_mtime, p.stat().st_size)
        except Exception as exc:  # noqa: BLE001
            model.notices.append(T["could_not_read"].format(f=p.name, err=exc))
    for p, (cols, rows, kind) in tables.items():
        twice = sorted({c for c in cols if c and cols.count(c) > 1})
        if twice:          # csv keeps only the last one: say so (1.0.0rc11)
            model.notices.append(T["repeated_columns"].format(
                f=p.name, cols=", ".join(f"'{c}'" for c in twice)))
        guess = rm.guess_columns(cols, rows, kind)
        fid = file_id(p.name, cols)
        opts = ["—"] + cols
        for role in ROLES:
            if kind == "kml" and role in ("lon", "lat"):
                continue
            k = f"map::{fid}::{role}"
            s.setdefault(k, guess.get(role, "—"))
            if s[k] not in opts:              # stale choice: guess again
                s[k] = guess.get(role, "—")
        s.setdefault(f"map::{fid}::species_is", guess.get("species_is", "full"))
        guesses[p] = (fid, opts, kind)
    records, skipped, star_problems = build_records(tables)
    for fname, rows in star_problems.items():
        model.notices.append(T["star_bad"].format(f=fname, n=len(rows),
                                                  ex="; ".join(rows[:3])))
    for fname, n in skipped.items():
        ex = "; ".join(f"{w}: {why}" for w, why in n[:3]) + ("…" if len(n) > 3 else "")
        model.notices.append(T["rows_skipped"].format(n=len(n), f=fname, ex=ex))
    model.paths, model.tables, model.earlier = paths, tables, earlier
    model.records, model.skipped, model.columns = records, skipped, guesses


def _file_summary(model, p):
    rs = [r for r in model.records if r["File"] == p.name]
    gen = sorted({r["Genus"] for r in rs if r["Genus"]})
    spp = sorted({r["Species"] for r in rs if r["Epithet"]})
    n_type = sum(r["Type"] for r in rs)
    bits = [T["n_points"].format(n=len(rs))]
    if n_type:
        bits.append(T["n_types"].format(n=n_type))
    if spp:
        bits.append(T["n_gen_sp"].format(g=len(gen), s=len(spp)))
    elif gen:
        bits.append(T["n_gen"].format(g=len(gen)))
        model.notices.append(T["read_genus_only"].format(f=p.name, g=len(gen)))
    elif rs:
        bits.append(T["no_names_read"])
    return " · ".join(bits)


# ------------------------------------------------------------------ sections
def files_section(model):
    n_pts = len(model.records)
    title = T["files"] + " · " + (T["files_state"].format(f=len(model.paths), n=n_pts)
                                  if model.paths else T["files_none"])
    with st.expander(title, key="exp_files", expanded=not model.paths):
        st.file_uploader(T["upload"], type=["kml", "kmz", "csv"],
                         key=st.session_state.get("upload_key", "uploads"),
                         accept_multiple_files=True, help=UPLOAD_HELP)
        if model.earlier:
            st.multiselect(T["reuse"], model.earlier, key="prev_files",
                           help=T["reuse_help"])
        for p in model.tables:
            fid, opts, kind = model.columns[p]
            st.markdown(f'<div class="mapara-file">{p.name}</div>'
                        f"<small>{_file_summary(model, p)}</small>",
                        unsafe_allow_html=True)
            with st.popover(T["columns_btn"], width="content"):
                st.markdown(f"**{T['columns_of'].format(f=p.name)}**")
                st.caption(T["columns_help"])
                for role in ROLES:
                    if kind == "kml" and role in ("lon", "lat"):
                        continue
                    # the menu shows the column in use: its own key follows the
                    # stored choice, and a change is copied back to that choice
                    store = f"map::{fid}::{role}"
                    cur = st.session_state.get(store, "—")
                    st.selectbox(T[f"role_{role}"], opts,
                                 index=opts.index(cur) if cur in opts else 0,
                                 key=f"col::{fid}::{role}::{cur}",
                                 on_change=_set_column, args=(store, f"col::{fid}::{role}::{cur}"))
                    if role == "species" and \
                            st.session_state[f"map::{fid}::species"] != "—":
                        # like the menus above: the choice is kept in its own
                        # key, never in the widget's, so a redraw in which the
                        # radio is not drawn cannot drop it (1.0.0rc8)
                        store = f"map::{fid}::species_is"
                        cur = st.session_state.get(store, "full")
                        cur = cur if cur in ("full", "epithet") else "full"
                        wkey = f"holds::{fid}::{cur}"
                        st.radio(T["species_holds"], ["full", "epithet"],
                                 index=["full", "epithet"].index(cur), key=wkey,
                                 horizontal=True, on_change=_set_column,
                                 args=(store, wkey),
                                 format_func=T["species_holds_opts"].get)


def _set_column(store, widget):
    st.session_state[store] = st.session_state[widget]


def grouping_section(model):
    s = st.session_state
    keep_valid("show_genera", model.genera_all)
    sp_opts = [x for x in model.species_all
               if not s.get("show_genera") or x.split(" ")[0] in s.show_genera]
    keep_valid("show_species", sp_opts)
    state = T["group_opts"][s.group_mode]
    if s.get("show_genera") or s.get("show_species"):
        state += ", " + T["filtered"]
    with st.expander(f"{T['grouping']} · {T['by']} {state}", key="exp_grouping"):
        st.radio(T["group_by"], ["file", "genus", "species"], key="group_mode",
                 horizontal=True, format_func=T["group_opts"].get,
                 help=T["group_help"])
        if model.genera_all:
            st.multiselect(T["show_genera"], model.genera_all, key="show_genera",
                           placeholder=T["all_placeholder"])
        if sp_opts:
            st.multiselect(T["show_species"], sp_opts, key="show_species",
                           placeholder=T["all_placeholder"])
        if s.group_mode == "species":
            st.checkbox(T["two_level"], key="two_level", help=T["two_level_help"])


def _clear_colours():
    for k in list(st.session_state.keys()):
        if isinstance(k, str) and k.startswith(("color::", "gcolor::")):
            del st.session_state[k]
    st.session_state.cp_ver = st.session_state.get("cp_ver", 0) + 1


def taxa_section(model):
    s = st.session_state
    if not model.taxa:
        return
    two = s.group_mode == "species" and s.two_level
    with st.expander(f"{T['taxa']} · {len(model.taxa)}", key="exp_taxa",
                     expanded=True):
        if two and model.genera_shown:
            st.caption(T["genus_colours"])
            cols = st.columns(min(4, len(model.genera_shown)))
            for j, gname in enumerate(model.genera_shown):
                cpick(cols[j % len(cols)], gname, f"gcolor::{gname}",
                      genus_colour(gname, model))
        shown = model.taxa if s.taxa_show_all else model.taxa[:TAXA_SHOWN]
        for g in shown:
            sync_label(g, model)
            colour, marker, size = look(g, model)
            name = (s.get(f"label::{g}") or g).strip() or g
            with st.popover(name, width="stretch", help=T["taxon_name_help"]):
                st.text_input(T["taxon_name"].format(t=g), key=f"label::{g}")
            if two:
                c2, c3 = st.columns([3, 2], vertical_alignment="center")
                spick(c2, T["symbol"], f"tlmarker::{g}", tl_marker(g, model), "collapsed")
            else:
                c1, c2, c3 = st.columns([0.9, 3, 2], vertical_alignment="center")
                taxon_colour(c1, position(g, model), f"color::{g}", colour,
                             PALETTES[s.point_palette])
                spick(c2, T["symbol"], f"marker::{g}", marker, "collapsed")
            npick(c3, T["size"], f"size::{g}", size, "collapsed")
        if model.taxa:
            sizes_row(model)
        if len(model.taxa) > TAXA_SHOWN:
            st.checkbox(T["show_all_taxa"].format(n=len(model.taxa)),
                        key="taxa_show_all")
        # default colours: colour-blind safe or greys, and a way back to them
        st.radio(T["palette_now"], list(PALETTES), key="point_palette", horizontal=True,
                 format_func=T["palette_opts"].get)
        picked = any(isinstance(k, str) and k.startswith(("color::", "gcolor::"))
                     for k in st.session_state.keys())
        st.button(T["palette_apply"], on_click=_clear_colours,
                  help=T["palette_apply_help"], width="stretch",
                  disabled=not picked)


SIZE_STEP, SIZE_MIN, SIZE_MAX = 0.5, 3.0, 20.0     # the bounds of each size box


def _shift_sizes(taxa, delta):
    """Every taxon's size moved by the same amount (the buttons are disabled
    before any size would leave the size boxes' bounds)."""
    for t in taxa:
        st.session_state[f"size::{t}"] = float(st.session_state.get(f"size::{t}")
                                               or 7.0) + delta


def sizes_row(model):
    """Smaller / Larger: all the sizes at once, keeping their differences."""
    sizes = [look(t, model)[2] for t in model.taxa]
    c1, c2, c3 = st.columns([2, 1.6, 1.6], vertical_alignment="center")
    c1.markdown(T["size_all"], help=T["size_all_help"])
    c2.button(T["size_smaller"], key="sizes_smaller", width="stretch",
              on_click=_shift_sizes, args=(list(model.taxa), -SIZE_STEP),
              disabled=min(sizes) - SIZE_STEP < SIZE_MIN)
    c3.button(T["size_larger"], key="sizes_larger", width="stretch",
              on_click=_shift_sizes, args=(list(model.taxa), SIZE_STEP),
              disabled=max(sizes) + SIZE_STEP > SIZE_MAX)


def star_section():
    s = st.session_state
    with st.expander(f"{T['star']} · {s.star_scale:.1f}×", key="exp_star"):
        st.text_input(T["star_text"], key="type_label", help=T["star_help"])
        st.slider(T["star_size"], 1.0, 3.5, key="star_scale", step=0.1,
                  help=T["star_size_help"])
        st.checkbox(T["star_over"], key="points_over_stars", help=T["star_over_help"])


def names_section():
    s = st.session_state
    state = {"none": T["off"], "all": T["names_all"], "type": T["names_type"]}
    with st.expander(f"{T['names']} · {state[s.point_names]}", key="exp_names"):
        st.selectbox(T["names_show"], ["none", "all", "type"], key="point_names",
                     format_func=T["names_opts"].get, help=T["names_help"])
        if s.point_names != "none":
            st.slider(T["text_size"], 4.0, 14.0, key="name_fontsize", step=0.5)
            st.checkbox(T["names_spread"], key="spread_names")
