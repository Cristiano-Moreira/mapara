"""Own elevation files: GeoTIFFs placed in the 'my_relief' folder (chosen in
a menu) or given by their full path. Each is checked once (does it exist, does
it look like elevation data?) and the result is remembered until the file
changes."""
from pathlib import Path

import streamlit as st

from mapara import engine as rm

from .config import APP_DIR

MY_RELIEF = APP_DIR / "my_relief"
_CHECKED = {}


def available():
    """GeoTIFF files in the my_relief folder (created if missing)."""
    try:
        MY_RELIEF.mkdir(exist_ok=True)
    except OSError:
        return []
    return sorted(p.name for p in MY_RELIEF.iterdir()
                  if p.is_file() and p.suffix.lower() in (".tif", ".tiff"))


def wanted(state=None):
    """The own files currently chosen (menu + typed paths), as paths."""
    s = st.session_state if state is None else state
    out = [MY_RELIEF / n for n in (s.get("dem_pick") or [])]
    out += [Path(f.strip()).expanduser() for f in str(s.get("dem_file") or "").split(",")
            if f.strip()]
    return out


def check(paths):
    """(usable paths, problems [(name, reason, refused?)]). Files that only
    look unusual are used, with a warning; refused files are not used."""
    ok, bad = [], []
    for p in paths:
        if not p.is_file():
            bad.append((p.name, "not found", True))
            continue
        key = (str(p), p.stat().st_mtime, p.stat().st_size)
        if key not in _CHECKED:
            _CHECKED[key] = rm.looks_like_elevation(p)
        status, why = _CHECKED[key]
        if status != "refuse":
            ok.append(str(p))
        if status != "ok":
            bad.append((p.name, why, status == "refuse"))
    return ok, bad


def use_builtin():
    """Back to Mapará's own relief (button next to the warnings)."""
    s = st.session_state
    s["dem_pick"] = []
    s["dem_file"] = ""
    s["dem_required"] = []
