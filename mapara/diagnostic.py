"""A short diagnostic text for reporting a problem: versions, system, data
layers, the kind of map and the last error. It never holds the records,
their coordinates, the map area, taxon names or the names of point files:
anything of that kind found inside an error message is replaced by a marker,
and the home folder is written as ~ (no user name)."""
from __future__ import annotations

import platform
import re
import sys
import time
from collections import deque
from pathlib import Path

from .meta import VERSION

# small problems that do not stop the program but leave a trace here
NOTES = deque(maxlen=8)

LIBRARIES = ("streamlit", "matplotlib", "numpy", "scipy", "rasterio", "shapely",
             "pyogrio", "pandas", "certifi")


def note(text):
    """Remember a small problem (e.g. settings that could not be saved)."""
    NOTES.append(f"{time.strftime('%H:%M')} {text}")


def system_line():
    if sys.platform == "darwin":
        name = f"macOS {platform.mac_ver()[0] or '?'}"
    elif sys.platform.startswith("win"):
        rel, ver = platform.release(), platform.version()
        name = f"Windows {rel} ({ver})"
    else:
        name = f"{platform.system()} {platform.release()}"
    return (f"{name} ({platform.machine() or '?'}) · Python "
            f"{platform.python_version()}")


def libraries_line():
    from importlib import metadata
    out = []
    for lib in LIBRARIES:
        try:
            out.append(f"{lib} {metadata.version(lib)}")
        except Exception:  # noqa: BLE001 - not installed
            out.append(f"{lib} -")
    return ", ".join(out)


def scrub(text, private=()):
    """The text with the home folder written as ~ and every private word
    (taxon names, point names, point-file names) replaced by its marker.
    private: iterable of (word, marker)."""
    text = str(text or "")
    homes = {str(Path.home())}
    try:
        homes.add(str(Path.home().resolve()))
    except OSError:
        pass
    for h in sorted(homes, key=len, reverse=True):
        if len(h) > 1:
            text = text.replace(h, "~")
    words = {}
    for word, marker in private:
        word = str(word or "").strip()
        if len(word) >= 3 and word not in words:
            words[word] = marker
    for word in sorted(words, key=len, reverse=True):
        text = re.sub(r"(?<!\w)" + re.escape(word) + r"(?!\w)", words[word], text)
    return text


def build(map_line, data_line, last_drawing, last_error, private=()):
    """The diagnostic text. Every line goes through scrub()."""
    lines = [f"Mapará {VERSION}",
             f"System: {system_line()}",
             f"Libraries: {libraries_line()}",
             f"Data: {data_line}",
             f"Map: {map_line}",
             f"Last drawing: {last_drawing}",
             "Last error: " + (("\n" + last_error.strip()) if last_error else "(none)"),
             "Notes: " + (" · ".join(NOTES) if NOTES else "(none)")]
    return scrub("\n".join(lines), private)
