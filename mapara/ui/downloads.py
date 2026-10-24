"""HydroSHEDS status and downloads (in the 4 · Data tab).

Downloads run in the background (mapara.hydrosheds.start), so using the app
cannot interrupt them; a small part of the panel refreshes itself every second
to show progress, speed and time left."""
import os

import streamlit as st

from mapara import hydrosheds as hs
from mapara import openwater as ow

from .config import APP_DIR
from .data import data_status
from .texts import T

CACHE = APP_DIR / ".relief_cache"
NAMES = {"rivers": "HydroRIVERS", "basins": "HydroBASINS", "lakes": "HydroLAKES",
         "openwater": "Open water (JRC)", "tidy": "River and lake data (compact copy)"}
HYDRO = ("rivers", "basins", "lakes")


@st.cache_data(ttl=3600, show_spinner=False)
def _size(product, region, base):
    return hs.remote_size(product, region)


def _extent():
    s = st.session_state
    if s.get("auto_extent", True):
        return s.get("auto_ext")
    return (s.ext_w, s.ext_e, s.ext_s, s.ext_n)


def _duration(sec):
    if sec is None:
        return "?"
    if sec < 90:
        return f"{sec:.0f} s"
    if sec < 5400:
        return f"{sec / 60:.0f} min"
    return f"{sec / 3600:.1f} h"


def _speed(mb_s):
    return f"{mb_s * 1000:.0f} kB/s" if mb_s < 1 else f"{mb_s:.1f} MB/s"


def job_text(job):
    what = NAMES[job.product]
    if job.stage == "download":
        txt = T["hs_stage_download"].format(what=what, done=job.done,
                                            total=job.total or 0)
        if job.speed:
            txt += T["hs_speed"].format(speed=_speed(job.speed),
                                        eta=_duration(job.eta))
        return txt
    if job.stage == "prepare":
        return T["hs_stage_prepare"].format(what=what, done=int(job.done),
                                            total=int(job.total))
    if job.stage == "unzip":
        return T["hs_stage_unzip"].format(what=what)
    return T["hs_stage_starting"]


@st.fragment(run_every=1.0)
def _progress(keys=HYDRO):
    """Refreshes itself every second while a download is running."""
    running = [j for k, j in hs.JOBS.items() if j.active and k in keys]
    for job in running:
        frac = min(1.0, job.done / job.total) if job.total else 0.0
        st.progress(frac, text=job_text(job))
    if running:
        st.caption(T["hs_background"])
    elif any(j.stage in ("done", "failed") for k, j in hs.JOBS.items()
             if k in keys) and \
            st.session_state.get("hs_watching"):
        st.session_state.hs_watching = False
        st.rerun()                     # a job just ended: redraw everything


def _finished_jobs(keys=HYDRO):
    """Report jobs that ended since the last redraw (once each)."""
    for product, job in list(hs.JOBS.items()):
        if product not in keys:
            continue
        if job.stage == "done":
            from mapara.storage import forget_scan
            # layers read from the data or cache folders are read again
            forget_scan(st.session_state.data_folder, CACHE)
            data_status.clear()
            st.session_state["data_ver"] = st.session_state.get("data_ver", 0) + 1
            st.success(T["hs_done"].format(
                what=hs.PRODUCTS.get(product, {}).get("name", NAMES[product])))
            hs.forget(product)
        elif job.stage == "failed":
            if job.no_space:
                st.error(T["hs_nospace"].format(err=job.error))
            elif job.blocked_part:
                st.error(T["hs_blocked_part"].format(err=job.error))
            elif job.blocked:
                st.error(T["hs_blocked"].format(f=job.blocked, err=job.error))
            else:
                st.error(T["hs_failed"].format(err=job.error))
            hs.forget(product)


def _start(product, region, folder, zip_path=None):
    hs.start(product, region, folder, cache_dir=CACHE, zip_path=zip_path)
    st.session_state.hs_watching = True


def missing_here(product, label):
    """If this layer's data for the map's region are not on the computer:
    say so right where the layer is switched on, with a download button.
    Returns True when the data are missing."""
    s = st.session_state
    _finished_jobs((product,))
    folder = s.data_folder
    region = hs.region_for(_extent())
    info = hs.PRODUCTS[product]
    if hs.installed(product, folder, region if (info["regional"] or product == "lakes") else None):
        return False
    job = hs.JOBS.get(product)
    if job and job.active:
        _progress((product,))
        return True
    zips = [z for z in hs.local_zips(folder) if z[0] == product
            and (not info["regional"] or z[1] in (None, region))]
    if zips:                       # downloaded before: install, no new download
        zp, zr, zpath = zips[0]
        st.warning(T["inline_zip"].format(what=label, f=zpath.name))
        st.button(T["hs_zip_install"].format(f=zpath.name),
                  key=f"zip_inline_{product}", width="stretch",
                  on_click=_start, args=(product, zr or region, folder, zpath))
        return True
    size = _size(product, region, hs.base_url())
    st.warning(T["inline_missing"].format(what=label))
    st.button(T["hs_download"].format(
        what=info["name"],
        region=hs.REGIONS[region][0] if info["regional"] else
        T["hs_world_kept"].format(r=hs.REGIONS[region][0]),
        size=f"{size:,.0f} MB" if size else T["hs_size_unknown"]),
        key=f"dl_inline_{product}", width="stretch",
        on_click=_start, args=(product, region, folder))
    return True


def hydro_panel(model):
    s = st.session_state
    folder = s.data_folder
    _finished_jobs()
    st.caption(T["hs_licence"].format(url=hs.LICENCE_URL))
    s.setdefault("hs_region", hs.region_for(_extent()))
    region = st.selectbox(T["hs_region"], list(hs.REGIONS), key="hs_region",
                          format_func=lambda r: hs.REGIONS[r][0])
    zips = hs.local_zips(folder)
    products = [("rivers", T["hs_rivers"]), ("basins", T["hs_basins"])]
    if s.get("water_mode") == "hydrolakes":       # only when detailed lakes are chosen
        products.append(("lakes", T["hs_lakes"]))
    for product, what in products:
        info = hs.PRODUCTS[product]
        job = hs.JOBS.get(product)
        here = hs.installed(product, folder,
                            region if (info["regional"] or product == "lakes") else None)
        if here:
            st.markdown(f"**{what}** - {T['hs_found']} {here[0].name}")
            continue
        other = hs.installed(product, folder)
        note = T["hs_other_region"].format(f=other[0].name) if other else T["hs_missing"]
        st.markdown(f"**{what}** - {note}")
        if job and job.active:
            continue                   # its progress is shown below
        for zp, zr, zpath in zips:
            if zp == product:
                st.caption(T["hs_zip_found"].format(f=zpath.name))
                st.button(T["hs_zip_install"].format(f=zpath.name),
                          key=f"zip_{product}_{zpath.name}", width="stretch",
                          on_click=_start, args=(product, zr or region, folder, zpath))
        size = _size(product, region, hs.base_url())
        label = T["hs_download"].format(
            what=info["name"],
            region=hs.REGIONS[region][0] if info["regional"] else T["hs_world"],
            size=f"{size:,.0f} MB" if size else T["hs_size_unknown"])
        st.button(label, key=f"dl_{product}", width="stretch",
                  on_click=_start, args=(product, region, folder))
    if any(j.active for k, j in hs.JOBS.items() if k in HYDRO):
        _progress(HYDRO)


# ------------------------------------------------------------------ open water
@st.cache_data(ttl=3600, show_spinner=False)
def _ow_sizes(names, base):
    return {n: ow.tile_size_mb(n) for n in names}


def open_water_panel(model):
    """Status of the open-water blocks this map needs, and their download."""
    _finished_jobs(("openwater",))
    ext = _extent()
    if not ext:
        st.caption(T["ow_no_area"])
        return
    need = ow.tiles_for(ext)
    miss = [n for n, _ in ow.missing(ext, CACHE)]
    job = hs.JOBS.get("openwater")
    if job and job.active:
        _progress(("openwater",))
        return
    if not miss:
        st.caption(T["ow_ready"].format(n=len(need)))
        return
    model.notices.append(T["ow_missing_notice"])
    if any(ow.reduced_path(CACHE, n).exists() for n in miss):
        st.caption(T["ow_old_blocks"])
    sizes = _ow_sizes(tuple(miss), ow.base_url())
    known = [v for v in sizes.values() if v]
    size = (f"{sum(known):,.0f} MB" if len(known) == len(miss)
            else T["hs_size_unknown"])
    st.caption(T["ow_licence"])
    st.button(T["ow_download"].format(n=len(miss), size=size), key="dl_openwater",
              width="stretch", on_click=_start_ow, args=(tuple(miss),))


def _start_ow(names):
    hs.start_task("openwater", lambda report: ow.download_tiles(names, CACHE, report),
                  label="world")
    st.session_state.hs_watching = True


# ------------------------------------------------------------------ space used
def _tidy_start(folder):
    from mapara import render, storage
    hs.start_task("tidy", lambda report: storage.tidy(folder, CACHE, report,
                                                       lock=render._DRAWING),
                  label="tidy")
    st.session_state.hs_watching = True


def _remove(key, paths):
    """Delete exactly the files Mapará owns for this item (never a folder
    found by name, never files the user placed there)."""
    from mapara import render, storage
    with render._DRAWING:                       # never while a map is drawn
        storage.remove_files(paths, st.session_state.data_folder, CACHE, APP_DIR)
    data_status.clear()
    _usage.clear()
    st.session_state["data_ver"] = st.session_state.get("data_ver", 0) + 1


@st.cache_data(ttl=60, show_spinner=False)
def _usage(folder, data_ver):
    """Sizes are measured at most once a minute (walking large folders on
    every redraw would slow the whole program down)."""
    from mapara import storage
    return [(k, size, [str(p) for p in owned], ext)
            for k, size, owned, ext in storage.usage(folder, CACHE, APP_DIR)]


def space_panel():
    """What Mapará stores on this computer, with a Remove button for each part
    it owns."""
    from mapara import storage
    s = st.session_state
    folder = s.data_folder
    _finished_jobs(("tidy",))
    job = hs.JOBS.get("tidy")
    if job and job.active:
        st.caption(T["tidy_running"])
        _progress(("tidy",))
    elif storage.needs_tidy(folder) and not os.environ.get("MAPARA_NO_AUTO_TIDY"):
        _tidy_start(folder)                   # once, automatically
        st.caption(T["tidy_running"])
    items = _usage(str(folder), s.get("data_ver", 0))
    total = sum(b + ext for _, b, _, ext in items)
    st.markdown(f"**{T['space_title']}** · {total / 1e9:.2f} GB")
    for key, size, owned, ext in items:
        if size <= 0 and ext <= 0:
            continue
        # one line for name and size, the explanation small, the button below
        # (side-by-side columns are too narrow in the sidebar)
        st.markdown(f"{T['space_items'][key]} · **{_mb(size + ext)}**", unsafe_allow_html=True)
        # files of the user's own, when they amount to something worth saying
        extra = f" {T['space_yours'].format(size=_mb(ext))}" if ext >= 0.5e6 else ""
        st.caption(T["space_after"][key] + extra)
        if size > 0:
            with st.popover(T["space_remove"], width="stretch"):
                st.caption(T["space_confirm"].format(what=T["space_items"][key],
                                                     size=_mb(size)))
                st.button(T["space_remove_yes"], key=f"rm_{key}", on_click=_remove,
                          args=(key, owned), width="stretch")
    st.caption(T["space_limit"])


def _mb(b):
    return f"{b / 1e9:.2f} GB" if b >= 1e9 else f"{b / 1e6:.0f} MB"
