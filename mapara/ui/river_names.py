"""The 'River names' section of 2 · Map: choose rivers, edit their names,
place them, and optionally fetch more names from OpenStreetMap."""
import streamlit as st

from mapara import hydrosheds as hs
from mapara import rivernames as rn

from .config import APP_DIR
from .texts import T
from .widgets import cpick

CACHE = APP_DIR / ".relief_cache"
POSITIONS = ["auto"] + list(range(5, 100, 5))


def _extent():
    s = st.session_state
    if s.get("auto_extent", True):
        return s.get("auto_ext")
    return (s.ext_w, s.ext_e, s.ext_s, s.ext_n)


def _start_osm(ext):
    hs.start_task("osmnames", lambda report: rn.fetch_osm(ext, CACHE, report),
                  label="osm")
    st.session_state.hs_watching = True


@st.fragment(run_every=1.0)
def _osm_progress():
    job = hs.JOBS.get("osmnames")
    if job and job.active:
        st.caption(T["rn_osm_asking"])
    elif job:
        st.rerun()


def _sync_text(key, name):
    """The label follows the prefix choice until you type your own text."""
    s = st.session_state
    d = rn.label_text(name, s.rl_prefix)
    if s.get(f"rl_text::{key}") in (None, s.get(f"rl_def::{key}")) and \
            s.get(f"rl_text::{key}") != d:
        s[f"rl_text::{key}"] = d
    s[f"rl_def::{key}"] = d


def river_names_section(model):
    s = st.session_state
    chosen = s.get("rl_rivers", [])
    with st.expander(f"{T['rn_title']} · {len(chosen) or T['off']}", key="exp_rivnames"):
        ext = _extent()
        if not ext:
            st.caption(T["ow_no_area"])
            return
        try:
            rivers = rn.rivers_in(tuple(ext), str(APP_DIR / "natural_earth"), CACHE,
                                  use_osm=True)
        except Exception as exc:  # noqa: BLE001
            st.caption(T["rn_unavailable"].format(err=exc))
            return
        by_key = {r["key"]: r for r in rivers}
        opts = [r["key"] for r in rivers]
        cur = [k for k in chosen if k in opts]
        if cur != chosen:
            s.rl_rivers = cur
        st.multiselect(T["rn_choose"], opts, key="rl_rivers",
                       format_func=lambda k: by_key[k]["name"] +
                       (" (OSM)" if by_key[k]["source"] == "OpenStreetMap" else ""),
                       help=T["rn_choose_help"], placeholder=T["rn_placeholder"])
        st.radio(T["rn_prefix"], ["Rio", "R.", "none"], key="rl_prefix",
                 horizontal=True, format_func=T["rn_prefix_opts"].get)
        for k in s.rl_rivers:
            _sync_text(k, by_key[k]["name"])
            st.text_input(T["rn_text"].format(n=by_key[k]["name"]), key=f"rl_text::{k}")
            c1, c2 = st.columns([3, 2], vertical_alignment="bottom")
            s.setdefault(f"rl_pos::{k}", "auto")
            s.setdefault(f"rl_side::{k}", "above")
            c1.select_slider(T["rn_pos"], POSITIONS, key=f"rl_pos::{k}",
                             format_func=lambda v: T["rn_auto"] if v == "auto" else f"{v}%",
                             help=T["rn_pos_help"])
            c2.radio(T["rn_side"], ["above", "below"], key=f"rl_side::{k}",
                     format_func=T["rn_side_opts"].get, horizontal=True)
        c1, c2, c3 = st.columns([1.2, 3.4, 3], vertical_alignment="bottom")
        cpick(c1, T["colour"], "rl_color")
        c2.slider(T["text_size"], 4.0, 14.0, key="rl_size", step=0.5)
        c3.checkbox(T["italic_short"], key="rl_italic")
        c1, c2 = st.columns(2)
        c1.slider(T["rl_spacing"], 0.0, 2.0, key="rl_spacing", step=0.1,
                  help=T["rl_spacing_help"])
        c2.slider(T["rl_word_spacing"], 0.0, 3.0, key="rl_word_spacing", step=0.1,
                  help=T["rl_word_spacing_help"])
        # more names from OpenStreetMap
        job = hs.JOBS.get("osmnames")
        if job and job.stage == "failed":
            st.error(T["rn_osm_failed"].format(err=job.error))
            hs.forget("osmnames")
        elif job and job.stage == "done":
            hs.forget("osmnames")
        if rn.osm_cached(tuple(ext), CACHE):
            n_osm = sum(r["source"] == "OpenStreetMap" for r in rivers)
            st.caption(T["rn_osm_ready"].format(n=n_osm))
        elif job and job.active:
            _osm_progress()
        else:
            st.button(T["rn_osm_btn"], key="rn_osm", width="stretch",
                      on_click=_start_osm, args=(tuple(ext),), help=T["rn_osm_help"])
