"""The main area: Preview, Points table and Export tabs, and saving styles."""
import base64
import hashlib
import io
import json
import os
import re
import threading
import time
from pathlib import Path

import streamlit as st
from PIL import Image

from mapara import engine as rm

from .args import build_args, run
from .config import (APP_DIR, EXAMPLE_FILE, FEEDBACK_FORM, EXPORT_DIR, MANUAL_FILE, MANUAL_FILE_EN, PREVIEW_DPI,
                     STYLE_DIR, UPLOAD_DIR, WIDTH_PRESETS)
from .data import EDIT_COLS, points_for_map, point_checks, reset_edits, set_taxon, to_kml
from .state import TAXON_STYLE_PREFIXES, UI_ONLY, keep_valid
from .texts import T


def save_style(new_name, model):
    """Write the current appearance (and each taxon's chosen look) as a style."""
    a = build_args(model, [], model.taxa, "unused.png", 600)
    style = {k: v for k, v in vars(a).items()
             if k not in rm.NOT_STYLE | {"cache", "data_dir", "dpi"}}
    style["_ui"] = {k: st.session_state.get(k) for k in UI_ONLY}
    looks = {}
    for k, v in st.session_state.items():
        if isinstance(k, str) and "::" in k and k.split("::")[0] in TAXON_STYLE_PREFIXES:
            pre, name = k.split("::", 1)
            looks.setdefault(name, {})[pre] = v
    style["_ui"]["taxa"] = looks
    name = "".join(c for c in new_name.strip() if c.isalnum() or c in "-_ ").strip()
    (STYLE_DIR / f"{name}.json").write_text(
        json.dumps(style, indent=2, ensure_ascii=False, default=str), encoding="utf-8")
    st.toast(f"Style '{name}' saved")


def points_table_tab(model):
    """The editable table of points (never changes the files)."""
    if not len(model.points_df):
        st.info(T['no_points_table'])
        return
    st.info(T["table_note"])
    n_inc = int(model.view_df["Include"].sum()) if len(model.view_df) else 0
    st.markdown(f"**{T['points_included'].format(n=n_inc)}**")
    hidden = len(model.points_df) - len(model.view_df)
    if hidden:
        st.caption(T["hidden_by_filter"].format(n=hidden))
    c1, c2, c3, c4 = st.columns([3, 2, 2, 2], vertical_alignment="bottom")
    search = c1.text_input(T["search"], key="point_search",
                           placeholder=T["search_ph"])
    c2.selectbox(T["taxon"], [T["all_taxa"]] + model.taxa, key="bulk_taxon")
    c3.button(T["include_all"], on_click=set_taxon, args=(model, True), width="stretch")
    c4.button(T["exclude_all"], on_click=set_taxon, args=(model, False), width="stretch")
    view = model.view_df.copy()
    view["Check"] = point_checks(model.view_df)
    if search.strip():
        q = search.strip().lower()
        hit = (view["Name"].astype(str).str.lower().str.contains(q, regex=False)
               | view["Species"].astype(str).str.lower().str.contains(q, regex=False)
               | view["Taxon"].astype(str).str.lower().str.contains(q, regex=False))
        view = view[hit]
    show = view[["Include", "Type locality", "Status", "Taxon", "Genus", "Epithet", "Name",
                 "Longitude", "Latitude", "File", "Check"]].rename(
        columns={"Epithet": "Species", "Status": "Type status"})
    edited = st.data_editor(
        show, key=f"points_editor_{st.session_state.editor_v}_{search}",
        hide_index=True, width="stretch", height=min(460, 38 + 35 * len(show)),
        disabled=["Type status", "Taxon", "Genus", "Species", "Longitude", "Latitude",
                  "File", "Check"],
        column_config={
            "Include": st.column_config.CheckboxColumn(width="small"),
            "Type locality": st.column_config.CheckboxColumn(
                "Type locality", width="small",
                help="Drawn as a star. Pre-ticked where the file marks a "
                     "holotype/type locality."),
            "Name": st.column_config.TextColumn(
                help="Text shown next to the point when point names are on. "
                     "You can edit it here."),
            "Longitude": st.column_config.NumberColumn(format="%.5f"),
            "Latitude": st.column_config.NumberColumn(format="%.5f"),
        })
    model.points_df.loc[edited.index, EDIT_COLS] = edited[EDIT_COLS].values
    model.view_df.loc[edited.index, EDIT_COLS] = edited[EDIT_COLS].values
    st.session_state.points_df = model.points_df
    st.button(T["reset_edits"], on_click=reset_edits, help=T["reset_edits_help"])
    inc = model.view_df[model.view_df["Include"]]
    multi = inc[inc["Type locality"]].groupby("Taxon").size()
    for sp, n in multi[multi > 1].items():
        st.warning(T["multi_type"].format(t=sp, n=n))
        model.notices.append(T["multi_type"].format(t=sp, n=n))
    flagged = (view["Check"] != "").sum()
    if flagged:
        st.caption(T["flagged"].format(n=flagged))
    st.markdown(T["save_copy"])
    e1, e2 = st.columns(2)
    # prepared only when clicked (keeps every redraw fast)
    e1.download_button("CSV", lambda: points_csv(inc, model.tables), "points_used.csv",
                       "text/csv",
                       width="stretch")
    e2.download_button("KML", lambda: to_kml(inc).encode("utf-8"), "points_used.kml",
                       "application/vnd.google-earth.kml+xml", width="stretch")


def points_csv(inc, tables=None):
    """The points used, as CSV bytes. The type status exactly as in the file,
    and the star as a separate yes/no column (a drawing choice, not a specimen
    status). "no" is written too, so a star switched off stays off when the
    CSV is read again, even where the type status alone would draw one.
    Then every column of the original files (institution, catalogue number,
    collector...), as text exactly as written (leading zeros kept), named
    "<column> (original)" so that reading this CSV again uses Mapará's own
    columns, never a second latitude."""
    import pandas as pd
    out = inc[["Genus", "Epithet", "Species", "Name", "Longitude", "Latitude",
               "Status"]].rename(columns={
        "Epithet": "Species", "Species": "Scientific name",
        "Status": "Type status"}).assign(
        **{"Type locality (star)": inc["Type locality"].map({True: "yes",
                                                            False: "no"})})
    if tables:
        from .data import original_rows
        rows, order = original_rows(tables)
        if order:
            orig = pd.DataFrame([rows.get(i, {}) for i in inc.index], index=inc.index,
                                columns=order, dtype=object).fillna("")
            orig.columns = [f"{c} (original)" for c in order]
            out = pd.concat([out, orig], axis=1)
    return out.to_csv(index=False).encode("utf-8-sig")


def _load_example(path=None):
    """Copy an example file into the files list and open it."""
    import shutil
    src = Path(path) if path else EXAMPLE_FILE
    dest = UPLOAD_DIR / src.name
    shutil.copy(src, dest)
    s = st.session_state
    s.prev_files = sorted(set(s.get("prev_files", [])) | {dest.name})
    s.group_mode = "species"


def welcome():
    """First screen: three steps and a button that loads example records."""
    with st.container(border=True):
        st.markdown(f"## {T['welcome_title']}")
        st.caption(T["welcome_sub"])
        cols = st.columns(3)
        for i, c in enumerate(cols, start=1):
            c.markdown(f"**{i} · {T[f'step{i}_t']}**")
            c.markdown(f"<small>{T[f'step{i}_d']}</small>", unsafe_allow_html=True)
        c1, c2, c3 = st.columns(3)
        c1.button(T["try_example"], type="primary", on_click=_load_example,
                  disabled=not EXAMPLE_FILE.exists(), width="stretch")
        example2 = EXAMPLE_FILE.with_name("Scleromystax_RJ.kml")
        c2.button(T["try_example2"], on_click=_load_example, args=(str(example2),),
                  disabled=not example2.exists(), width="stretch")
        for label, f in ((T["manual_btn_pt"], MANUAL_FILE),
                         (T["manual_btn_en"], MANUAL_FILE_EN)):
            if not f.exists():
                continue
            # the manual already sits in the Mapará folder of this very
            # computer: it is opened there, in the usual PDF reader
            c3.button(label, on_click=_open_manual, args=(str(f),), width="stretch",
                      key=f"open_manual_{f.stem}")
            if st.session_state.get("manual_not_opened") == str(f):
                c3.caption(T["manual_not_opened"])     # then offered as a download
                c3.download_button(label, lambda p=f: p.read_bytes(),
                                   file_name=f.name, mime="application/pdf",
                                   width="stretch", on_click="ignore",
                                   key=f"dl_manual_{f.stem}")
        st.caption(T["example_note"])
        st.caption(T["feedback_note"].format(url=FEEDBACK_FORM))


def open_file(path):
    """Ask the computer's own system to open a file (the Mapará server runs on
    the same computer as the browser, accepting only local connections)."""
    import subprocess
    import sys
    if sys.platform.startswith("win"):
        os.startfile(path)                              # noqa: S606
    elif sys.platform == "darwin":
        subprocess.run(["open", path], check=True, timeout=20)
    else:
        subprocess.run(["xdg-open", path], check=True, timeout=20)


def _open_manual(path):
    """Open one of Mapará's own manuals; if the system cannot, offer it as a
    download instead."""
    st.session_state.pop("manual_not_opened", None)
    if Path(path) not in (MANUAL_FILE, MANUAL_FILE_EN):
        return                                           # only our own manuals
    try:
        open_file(path)
    except Exception:  # noqa: BLE001 - no PDF reader, no desktop: download it
        st.session_state["manual_not_opened"] = path


def show_notices(model):
    """Everything worth a look, gathered in one place under the map."""
    notes = list(dict.fromkeys(n for n in model.notices if n))
    if notes:
        with st.expander(T["notices"].format(n=len(notes)), key="exp_notices"):
            for n in notes:
                st.markdown(f"- {n}")


def _private_path(name):
    """A new file for one export, in this session's own folder. Folders of
    sessions untouched for a week (closed long ago) are tidied away; nothing
    an open tab still uses is removed."""
    import shutil
    import uuid
    s = st.session_state
    s.setdefault("session_tag", uuid.uuid4().hex[:12])
    root = EXPORT_DIR / ".downloads"
    mine = root / s.session_tag
    mine.mkdir(parents=True, exist_ok=True)
    os.utime(mine, None)                       # this session is alive
    now = time.time()
    for d in root.iterdir():
        try:
            if d.is_dir() and d != mine and now - d.stat().st_mtime > 7 * 86400:
                shutil.rmtree(d, ignore_errors=True)
        except OSError:
            pass
    return mine / f"{uuid.uuid4().hex[:8]}_{name}"


def _touch_session():
    """Mark this session's download folder as in use. Called whenever the Export
    tab is drawn, so the tidy-up of old folders never removes one that an open
    tab still uses."""
    tag = st.session_state.get("session_tag")
    if tag:
        try:
            os.utime(EXPORT_DIR / ".downloads" / tag, None)
        except OSError:
            pass


_PUBLISH_LOCK = threading.Lock()


def record_path(out):
    """The record of an exported figure: map.png -> map_png_record.txt. The
    format is part of the name, so a PNG and a PDF of the same map each keep
    their own record."""
    return out.with_name(f"{out.stem}_{out.suffix.lstrip('.').lower()}_record.txt")


_NOT_LAYOUT = ("output", "dpi", "auto_dpi", "max_quality")


# The preview's resolution comes in a few steps: most zoom changes only show
# the same image larger or smaller, and the map is redrawn only when the zoom
# passes into the next step (1.0.0rc8). Before, every step above about 80%
# redrew the whole map, which takes seconds on a continental map.
PREVIEW_DPI_STEPS = (130, 160, 220, 300, 375, 450)


def preview_dpi(zoom):
    """Resolution of the preview for a zoom (100% = the window width): the
    first step at least as sharp as 160 dpi at 100%."""
    need = 160 * zoom / 100
    return next((d for d in PREVIEW_DPI_STEPS if d >= need), PREVIEW_DPI_STEPS[-1])


def _layout_sig(args):
    """What decides the figure's layout (text, sizes, area, width...), not the
    resolution or the file name: a preview and an export with the same layout
    have the same proportions."""
    return hashlib.md5(json.dumps({k: v for k, v in vars(args).items()
                                   if k not in _NOT_LAYOUT},
                                  sort_keys=True, default=str).encode()).hexdigest()


def _widen_for(args):
    """How much wider than chosen the last preview had to be, if that preview
    has exactly this layout. Otherwise unknown: 1 (no enlargement assumed)."""
    s = st.session_state
    if s.get("preview_layout") and s.get("preview_layout") == _layout_sig(args):
        return float(s.get("preview_widen", 1.0))
    return 1.0


def _dem_stamp(args):
    """Own elevation files as they are now (path, size, date): a file replaced
    at the same path redraws the preview and marks a created file as old."""
    from mapara.geo import file_id
    return json.dumps([file_id(f) for f in getattr(args, "dem", None) or []])


def _sha256(path):
    from mapara.geo import sha256_of
    return sha256_of(path)


class PublishError(OSError):
    """The pair could not be saved in exports/. restored tells whether the
    folder is back exactly as it was before. When it is not, left lists the
    files that are there now, including earlier copies kept under hidden
    .old names."""
    def __init__(self, err, restored, left):
        super().__init__(str(err))
        self.restored, self.left = restored, left


def _publish(private, out, record, rec_file):
    """The friendly copies in exports/ (map.png and its record), saved as a
    pair. Both are first written completely under temporary names that belong
    to this export alone, then put in place one export at a time. If putting
    either one in place fails, the new files are taken away and the previous
    figure and record are put back, so the folder never holds the figure of one
    export next to the record of another. If even that recovery fails, the
    error says so (PublishError.restored is False) and names what is left.
    Returns the earlier copies that could not be deleted after a successful
    save (normally none). Raises PublishError when the pair was not saved."""
    import shutil
    import uuid
    tag = uuid.uuid4().hex[:8]
    tmp = out.with_name(f".{tag}_{out.name}.tmp")
    rtmp = rec_file.with_name(f".{tag}_{rec_file.name}.tmp")
    try:
        try:
            shutil.copy2(private, tmp)
            rtmp.write_text(record, encoding="utf-8")
        except OSError as err:
            raise PublishError(err, True, []) from err   # nothing was touched
        with _PUBLISH_LOCK:
            kept, placed = [], []           # (backup, original) / new files in place
            try:
                for f in (out, rec_file):
                    if f.exists():
                        b = f.with_name(f".{tag}_{f.name}.old")
                        os.replace(f, b)
                        kept.append((b, f))
                os.replace(tmp, out)
                placed.append(out)
                os.replace(rtmp, rec_file)
                placed.append(rec_file)
            except OSError as err:
                restored = True
                backed = {f for _, f in kept}
                for f in placed:
                    if f not in backed:     # nothing to put back: remove the new file
                        try:
                            f.unlink()
                        except OSError:
                            restored = False
                for b, f in kept:
                    try:
                        os.replace(b, f)    # the earlier copy over the new one
                    except OSError:
                        restored = False
                left = [] if restored else sorted(
                    p.name for p in [out, rec_file] + [b for b, _ in kept] if p.exists())
                raise PublishError(err, restored, left) from err
        leftover = []                       # the new pair is saved: only tidying now
        for b, _ in kept:
            try:
                b.unlink(missing_ok=True)
            except OSError:
                leftover.append(b.name)
        return leftover
    finally:
        for t in (tmp, rtmp):
            try:
                t.unlink(missing_ok=True)
            except OSError:
                pass


def _size_lines(out, fmt, dpi, fig):
    """The figure's size as saved (from the drawing itself, never the setting
    alone): a figure enlarged so that nothing is cut says so."""
    if not fig:
        return [f"  file: {out.name} ({fmt.upper()}, {dpi} dpi, "
                f"{st.session_state.width_cm:g} cm wide)"]
    px = f", {fig['px'][0]} × {fig['px'][1]} px" if fig.get("px") else ""
    lines = [f"  file: {out.name} ({fmt.upper()}, {dpi} dpi, "
             f"{fig['width_cm']:.2f} × {fig['height_cm']:.2f} cm{px})"]
    if fig.get("enlarged"):
        lines.append(f"  width chosen: {fig['chosen_cm']:g} cm. The legend or the "
                     f"coordinate labels did not fit, so the figure was saved wider "
                     f"and nothing was cut.")
    return lines


def export_record(model, args, info, out, fmt, dpi, sha256=None):
    """A plain-text record kept next to the exported figure. Every category of
    points and every data source comes from the completed drawing (info),
    not from the settings."""
    pv = rm.provenance
    info = info or {}
    srcs, miss = pv.sources(info), pv.missing(info)
    w, e, s, n = info.get("extent") or (0, 0, 0, 0)
    alld = model.points_df
    view = model.view_df
    shown = view[view["Include"]] if len(view) else view
    inside_m = ((shown["Longitude"] >= w) & (shown["Longitude"] <= e) &
                (shown["Latitude"] >= s) & (shown["Latitude"] <= n)) if len(shown) \
        else shown.index == shown.index
    drawn, outside = shown[inside_m], shown[~inside_m]
    excluded = alld[~alld["Include"]] if len(alld) else alld
    filtered = alld[alld["Include"] & ~alld.index.isin(view.index)] if len(alld) \
        else alld
    rejected = [(f, where, why) for f, rows in (model.skipped or {}).items()
                for where, why in rows]
    lines = [f"MAPARÁ - record of {out.name}",
             f"Created {time.strftime('%Y-%m-%d %H:%M')} with {pv.app_line()}", "",
             "FIGURE",
             *_size_lines(out, fmt, dpi, info.get("figure")),
             *([f"  SHA-256 of the figure file: {sha256}"] if sha256 else []),
             f"  map area: {w:g} to {e:g} longitude, {s:g} to {n:g} latitude",
             "  taxa: " + ("; ".join(f"{t} ({int((drawn['Taxon'] == t).sum())} points)"
                                     for t in dict.fromkeys(drawn["Taxon"]))
                           if len(drawn) else "-"),
             "", "POINTS",
             f"  drawn (inside the map frame): {len(drawn)}",
             f"  included but outside the map frame: {len(outside)}",
             f"  hidden by the 'show only' filters: {len(filtered)}",
             f"  excluded by hand in the points table: {len(excluded)}",
             f"  refused on reading (coordinates not readable safely): {len(rejected)}",
             "  ('drawn' means inside the geographic frame; where symbols overlap, "
             "some may not be individually visible)", "",
             "DATA LAYERS USED"]
    for sr in srcs:
        extra = f" - files: {', '.join(sr['files'])}" if sr.get("files") else ""
        lines.append(f"  {sr['what']}: {sr['dataset']} ({sr['version']}){extra}")
    if miss:
        lines += ["", "SWITCHED ON BUT NOT AVAILABLE (not in the figure)"] + \
            [f"  {m_['what']}: {m_['dataset']}" for m_ in miss]
    cr = pv.credits(srcs)
    if cr:
        lines += ["", "CREDITS REQUIRED WITH THE FIGURE"] + [f"  {c}" for c in cr]
    if info.get("extent"):
        lines += ["", "PROJECTION", "  " + pv.projection_text(info["extent"])]
    lines += ["", "METHODS TEXT (to adapt)",
              "  " + pv.methods_text(srcs, info.get("extent")), "",
              "REFERENCES"] + [f"  {r}" for r in pv.references(srcs)]
    cols = ["Taxon", "Genus", "Epithet", "Status", "Type locality", "Name",
            "Longitude", "Latitude", "File"]
    ren = {"Epithet": "Species", "Status": "Type status", "Type locality": "Star"}

    def block(title, df):
        c_ = [c for c in cols if c in df.columns]
        return ["", title, df[c_].rename(columns=ren).to_csv(index=False)]
    lines += block("POINTS DRAWN (CSV)", drawn)
    if len(outside):
        lines += block("POINTS OUTSIDE THE MAP FRAME (CSV)", outside)
    if len(filtered):
        lines += block("POINTS HIDDEN BY FILTERS (CSV)", filtered)
    if len(excluded):
        lines += block("POINTS EXCLUDED BY HAND (CSV)", excluded)
    if rejected:
        lines += ["", "ROWS REFUSED ON READING", "file,row,reason"] + \
            [f'"{f}","{where}","{why}"' for f, where, why in rejected]
    return "\n".join(lines)


def preview_tab(model, pts, order, n_inc):
    """Live preview with zoom, status line, warnings and details."""
    c1, c2, c3, c4 = st.columns([2, 2, 4, 1.2], vertical_alignment="bottom")
    st.session_state.setdefault("live_preview", True)
    live = c1.toggle(T["live"], key="live_preview", help=T["live_help"])
    redraw = c2.button(T["redraw"], disabled=live, width="stretch")
    c3.slider(T["zoom"], 30, 400, key="zoom", step=10, help=T["zoom_help"])
    c4.button(T["fit"], on_click=lambda: st.session_state.update(zoom=100),
              width="stretch", help=T["zoom_help"])
    if not pts and st.session_state.auto_extent:
        if len(model.points_df):
            st.info(T["all_excluded"])
        else:
            welcome()
    else:
        preview = EXPORT_DIR / "_preview.png"
        zoom = st.session_state.zoom
        prev_dpi = preview_dpi(zoom)
        args = build_args(model, pts, order, preview, prev_dpi)
        # data_ver changes when data files are downloaded, forcing a redraw
        sig = hashlib.md5((json.dumps(vars(args), sort_keys=True, default=str)
                           + str(st.session_state.get("data_ver", 0))
                           + _dem_stamp(args)).encode()
                          ).hexdigest()
        if (live or redraw) and sig != st.session_state.get("preview_sig") \
                or redraw:
            t0 = time.time()
            with st.spinner(T["drawing"]):
                ok, log = run(args)
            st.session_state.preview_time = time.time() - t0
            st.session_state.preview_sig = sig
            st.session_state.preview_ok = ok
            st.session_state.preview_log = log
            st.session_state.preview_png = preview.read_bytes() if ok else None
            # a figure the drawing had to make wider (nothing cut) also needs
            # more memory when exported: the export estimate uses this ratio
            fig = (st.session_state.get("last_render") or {}).get("figure") if ok else None
            st.session_state.preview_widen = (
                fig["width_cm"] / fig["chosen_cm"] if fig and fig["enlarged"] else 1.0)
            # the layout it belongs to: used only while nothing that moves the
            # layout has changed (resolution and file name do not)
            st.session_state.preview_layout = _layout_sig(args) if ok else None
            st.session_state.preview_dpi = prev_dpi
        if st.session_state.get("preview_sig") not in (None, sig):
            st.caption(T["stale"])
        log = st.session_state.get("preview_log", "")
        if st.session_state.get("preview_png"):
            png = st.session_state.preview_png
            b64 = base64.b64encode(png).decode()
            st.markdown(
                f'<div style="overflow:auto;max-height:85vh;border:1px solid '
                f'rgba(128,128,128,.3);border-radius:4px">'
                f'<img src="data:image/png;base64,{b64}" '
                f'style="width:{st.session_state.zoom}%;max-width:none;'
                f'display:block;margin:0 auto"></div>', unsafe_allow_html=True)
            src = next((ln.split(":", 1)[1].strip() for ln in log.splitlines()
                        if ln.startswith("Elevation source:")), "?")
            src = {"copernicus": "Copernicus", "etopo": "ETOPO 2022",
                   "merged": "Copernicus + ETOPO", "files": "own-file",
                   "none": "No", "failed": "No"}.get(src, src)
            relief_txt = (T["no_relief_failed"] if src == "No" and "Elevation source: "
                          "failed" in log else f"{src} relief")
            n_tax = len(order)
            st.caption(f"{relief_txt} · {n_inc} points · {n_tax} "
                       f"tax{'a' if n_tax != 1 else 'on'} · drawn in "
                       f"{st.session_state.get('preview_time', 0):.1f} s")
        if st.session_state.get("preview_ok") is False:
            st.error(T["failed"])
        for ln in log.splitlines():
            if "WARNING" in ln or "STOPPED" in ln:
                model.notices.append(ln.replace("WARNING: ", "").strip())
        show_notices(model)
        if log:
            with st.expander(T["details"],
                             expanded=st.session_state.get("preview_ok") is False):
                st.code(log, language=None)
                st.markdown(f"**{T['diag_title']}**")
                st.caption(T["diag_help"])
                st.code(diagnostic_text(model, n_inc, order, log), language=None)


def _private_words(model, order=()):
    """Words that must never leave in a diagnostic: taxon names (as read, as
    grouped and as written in the legend), point names and the names of the
    point files and of their folders, each with its marker."""
    s = st.session_state
    out = [(g, "<taxon>") for g in order or ()]
    out += [(v, "<taxon>") for k, v in s.items()
            if isinstance(k, str) and k.startswith("label::") and isinstance(v, str)]
    df = getattr(model, "points_df", None)
    if df is not None and len(df):
        for col, marker in (("Species", "<taxon>"), ("Genus", "<taxon>"),
                            ("Epithet", "<taxon>"), ("FileLabel", "<taxon>"),
                            ("Name", "<point name>"), ("File", "<points file>")):
            if col in df:
                out += [(v, marker) for v in df[col].astype(str).unique()]
    for p in getattr(model, "paths", None) or []:
        out += [(Path(p).name, "<points file>"), (Path(p).stem, "<points file>")]
    return out


def _data_line():
    """Data layers installed and space, without paths."""
    import shutil
    from mapara import storage
    s = st.session_state
    folder = Path(s.get("data_folder") or APP_DIR).expanduser()
    parts = []
    try:
        for kind, label in (("rivers", "HydroRIVERS"), ("lakes", "HydroLAKES")):
            regions = sorted({str(i.get("region", "?")) for _, i in storage.prepared(folder, kind)
                              if re.fullmatch(r"[a-z]{2}", str(i.get("region", "")))})
            full = storage.find_data(folder, f"{label}*.shp")
            if regions or full:
                parts.append(f"{label} ({', '.join(regions + ['full file'] * bool(full))})")
        levels = sorted({m.group(1) for f in storage.find_data(folder, "hybas*lev*.shp")
                         for m in [re.search(r"lev(\d\d)", f.name.lower())] if m})
        if levels:
            parts.append(f"HydroBASINS levels {', '.join(levels)}")
        cache = APP_DIR / ".relief_cache"
        mb = sum(f.stat().st_size for f in cache.rglob("*") if f.is_file()) / 1e6 \
            if cache.is_dir() else 0
        parts.append(f"cache {mb:.0f} MB")
        parts.append(f"free disk {shutil.disk_usage(folder if folder.exists() else APP_DIR).free / 1e9:.0f} GB")
    except Exception as exc:  # noqa: BLE001 - the diagnostic itself never fails
        parts.append(f"(not read: {type(exc).__name__})")
    return " · ".join(parts) or "(none)"


def _map_line(model, n_inc, order, log):
    s = st.session_state
    # only words from fixed lists (never anything typed or read from a file)
    src = next((ln.split(":", 1)[1].strip() for ln in log.splitlines()
                if ln.startswith("Elevation source:")), "none")
    if src not in ("copernicus", "etopo", "merged", "files", "none", "failed"):
        src = "other"
    water = s.get("water_mode") if s.get("water_mode") in T["water_opts"] else "other"
    borders = s.get("borders") if s.get("borders") in T["borders_opts"] else "other"
    layers = [name for name, on in (
        ("rivers", s.get("show_rivers")),
        (str(water), water not in (None, "none")),
        (f"borders {borders}", borders not in (None, "none")),
        ("locator", s.get("show_inset")),
        ("basins", s.get("basin_shade", 0) > 0 or s.get("basin_outline")),
        ("grid lines", s.get("gridlines"))) if on]
    n_files = len(getattr(model, "paths", None) or [])
    fmt = s.get("export_fmt")
    return (f"{n_files} point file{'s' if n_files != 1 else ''}, {len(order)} "
            f"tax{'a' if len(order) != 1 else 'on'}, {n_inc} points · relief {src}"
            f" · {', '.join(layers) or 'no layers'} · {float(s.get('width_cm', 0)):g} cm, "
            f"{int(s.get('export_dpi', 0))} dpi, "
            f"{fmt.upper() if fmt in ('png', 'tif', 'pdf', 'svg') else 'other'}")


def diagnostic_text(model, n_inc, order, log):
    """The Diagnostic box: versions, system, data, kind of map, last error.
    Never records, coordinates, map area, taxon or point-file names."""
    from mapara import diagnostic
    s = st.session_state
    ok = s.get("preview_ok")
    drawing = ("ok" if ok else "failed" if ok is False else "not yet") + \
        (f" ({s.get('preview_time', 0):.1f} s)" if ok is not None else "")
    return diagnostic.build(_map_line(model, n_inc, order, log), _data_line(),
                            drawing, s.get("last_error"), _private_words(model, order))


def export_tab(model, pts, order):
    """Figure width, format, resolution, citation and the file itself."""
    _touch_session()
    st.radio(T["fig_width"], list(WIDTH_PRESETS), key="width_preset",
             horizontal=True, format_func=WIDTH_PRESETS.get)
    if st.session_state.width_preset == "custom":
        st.number_input(T["width_custom"], 5.0, 40.0, step=0.5, key="width_cm")
    c1, c2, c3 = st.columns([3, 2, 2])
    fname = c1.text_input(T["file_name"], value="map")
    fmt = c2.selectbox(T["fmt"], ["png", "tif", "pdf", "svg"], key="export_fmt")
    # hiding Advanced hides the control; it never changes the saved setting
    maxq = bool(st.session_state.get("max_quality", False))
    dpi_opts = [300, 600, 1200] + ([2400] if maxq else [])
    keep_valid("export_dpi", dpi_opts)
    st.session_state.setdefault("export_dpi", 600)
    dpi = c3.selectbox(T["dpi"], dpi_opts, key="export_dpi", help=T["dpi_help"])
    if st.session_state.advanced:
        st.checkbox(T["maxq"], key="max_quality", help=T["maxq_help"])
        if maxq:
            st.warning(T["maxq_warn"])
    png = st.session_state.get("preview_png")
    if png:
        im = Image.open(io.BytesIO(png))
        used = st.session_state.get("preview_dpi", PREVIEW_DPI)
        w_cm, h_cm = im.width / used * 2.54, im.height / used * 2.54
        pw, ph = int(w_cm / 2.54 * dpi), int(h_cm / 2.54 * dpi)
        st.caption(T["size_info"].format(w=w_cm, h=h_cm, pw=pw, ph=ph, dpi=dpi))
        st.caption(T["size_vector"] if fmt in ("pdf", "svg")
                   else T["size_raster"].format(mb=pw * ph * 3 / 1e6))
    else:
        st.caption(T["export_first"])
    st.markdown(f"**{T['cite_title']}**", help=T["cite_help"])
    st.code(rm.CITATION, language=None, wrap_lines=True)
    st.code(rm.CITATION_EN, language=None, wrap_lines=True)
    # from what the last drawing of this map actually used
    last = st.session_state.get("last_render") or {}
    srcs = rm.provenance.sources(last)
    with st.expander(T["methods_title"], key="exp_methods"):
        st.caption(T["methods_help"])
        st.code(rm.provenance.methods_text(srcs, last.get("extent")), language=None,
                wrap_lines=True)
        st.markdown(f"**{T['references']}**")
        for ref in rm.provenance.references(srcs):
            st.markdown(f"- {ref}")
    if st.session_state.get("water_mode") == "openwater":
        st.info(T["ow_credit"])
    if st.session_state.get("rl_rivers"):
        from mapara import rivernames as _rn
        from .river_names import CACHE, _extent
        ext = _extent()
        if ext and _rn.osm_cached(tuple(ext), CACHE):
            st.info(T["osm_credit"])
    # what the file would contain now: data and settings, not the file name
    now = build_args(model, pts, order, EXPORT_DIR / f"x.{fmt}", dpi, max_quality=maxq)
    now_sig = hashlib.md5((json.dumps({**{k: v for k, v in vars(now).items()
                                          if k != "output"}, "format": fmt},
                                      sort_keys=True, default=str)
                           + str(st.session_state.get("data_ver", 0))
                           + _dem_stamp(now)).encode()
                          ).hexdigest()
    # before creating: will it fit in this computer's memory? Estimated from
    # the current settings (area, points, margins). Only the image part grows
    # when the last preview, if it has this very layout, had to be wider than
    # chosen (a long legend); a preview of another layout is never used
    from mapara import memory
    need = memory.export_mb_for(now)
    need = memory.BASE_MB + (need - memory.BASE_MB) * _widen_for(now)
    safe = memory.safe_mb()
    too_big = safe is not None and need > safe and fmt in ("png", "tif")
    if too_big:
        st.warning(T["mem_warning"].format(need=need / 1000, have=safe / 0.4 / 1000))
        st.checkbox(T["mem_anyway"], key="mem_anyway")
    if st.button(T["create"], type="primary",
                 disabled=not (pts or not st.session_state.auto_extent)
                 or (too_big and not st.session_state.get("mem_anyway"))):
        out = EXPORT_DIR / f"{fname or 'map'}.{fmt}"
        # drawn directly into this export's own file (never into a file
        # another tab could write at the same moment); the copy named
        # map.png in exports/ is made afterwards
        previous = (st.session_state.get("export") or {}).get("path")
        st.session_state.pop("export", None)          # never offer an old file
        private = _private_path(out.name)
        with st.spinner(T["drawing"]):
            ok, log = run(build_args(model, pts, order, private, dpi,
                                     max_quality=maxq))
        if ok:
            used = build_args(model, pts, order, private, dpi, max_quality=maxq)
            record = export_record(model, used, st.session_state.get("last_render"),
                                   out, fmt, dpi, sha256=_sha256(private))
            rec_file = record_path(out)
            # the download is set up first: a problem saving the copy in
            # exports/ must never take away the file just created
            st.session_state.export = dict(
                name=out.name, path=str(private), sig=now_sig,
                record=record, record_name=rec_file.name,
                # e.g. a figure saved wider than chosen so that nothing is cut
                notes=[ln.replace("WARNING: ", "").strip() for ln in log.splitlines()
                       if ln.startswith("WARNING: The figure does not fit")],
                summary=T["export_summary"].format(
                    n=len(pts), dpi=dpi, fmt=fmt.upper(),
                    taxa=f"{len(order)} taxon" if len(order) == 1 else f"{len(order)} taxa",
                    time=time.strftime("%H:%M")))
            if previous and previous != str(private):
                Path(previous).unlink(missing_ok=True)   # this session's old copy
            try:
                st.session_state.export["leftover"] = _publish(private, out, record,
                                                               rec_file)
                st.session_state.export["published"] = True
            except OSError as err:          # PublishError, or anything unforeseen
                st.session_state.export["published"] = False
                st.session_state.export["publish_error"] = str(err)
                # unknown outcome: never claim the earlier copy is intact
                st.session_state.export["restored"] = getattr(err, "restored", False)
                st.session_state.export["left"] = getattr(err, "left", [])
        else:
            st.error(T["failed"])
            st.code(log, language=None)
    exp = st.session_state.get("export")
    if isinstance(exp, dict):
        if exp["sig"] != now_sig:
            st.warning(T["export_stale"])
        elif not Path(exp["path"]).exists():
            st.session_state.pop("export", None)       # the file was tidied away
            st.warning(T["export_expired"])
        else:
            for n in exp.get("notes", []):
                st.warning(n)
            mime = {"png": "image/png", "tif": "image/tiff", "pdf": "application/pdf",
                    "svg": "image/svg+xml"}[exp["name"].rsplit(".", 1)[-1]]
            # read from the file only when downloaded (never kept in memory)
            st.download_button(T["download"].format(name=exp["name"]),
                               lambda p=exp["path"]: open(p, "rb").read(),
                               file_name=exp["name"], mime=mime, type="primary",
                               on_click="ignore", key="dl_export")
            if exp.get("record"):
                st.download_button(T["record_download"], exp["record"].encode("utf-8"),
                                   file_name=exp["record_name"], mime="text/plain",
                                   help=T["record_help"])
            st.caption(exp["summary"])
            if exp.get("published"):
                st.caption(T["saved_copy"].format(folder=EXPORT_DIR,
                                                  name=exp["name"],
                                                  record=exp["record_name"]))
                if exp.get("leftover"):
                    st.caption(T["publish_leftover"].format(
                        folder=EXPORT_DIR, files=", ".join(exp["leftover"])))
            elif exp.get("restored", True):
                st.warning(T["publish_failed"].format(
                    folder=EXPORT_DIR, err=exp.get("publish_error", "")))
            else:
                st.error(T["publish_unrestored"].format(
                    folder=EXPORT_DIR, files=", ".join(exp.get("left", [])),
                    err=exp.get("publish_error", "")))


def main_area(model):
    """The three tabs of the main area."""
    n_inc = int(model.view_df["Include"].sum()) if len(model.view_df) else 0
    # fixed titles: a title that changes (e.g. a count) makes Streamlit jump
    # back to the first tab after every edit in the points table
    t_prev, t_pts, t_exp = st.tabs([T["main_preview"], T["main_points_title"],
                                    T["main_export"]])
    with t_pts:
        points_table_tab(model)
    pts, order = points_for_map(model)     # after the table's edits
    with t_prev:
        preview_tab(model, pts, order, n_inc)
    with t_exp:
        export_tab(model, pts, order)
