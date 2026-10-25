"""A short diagnostic text for reporting a problem: versions, system, data
layers, the kind of map and the last error. It never holds the records,
their coordinates, the map area, taxon names or the names of point files.

This holds by construction (since 1.0.0rc2): every line is made only of
fixed words, numbers, version strings and names from Mapará's own code. No
free text is ever copied in: of an error only its type and the places in
Mapará's code where it happened are kept (never its message, which can hold
names, paths or coordinates), and notes are fixed sentences. The full
message stays in the drawing log shown above the box in Details, for the
person to read and decide. scrub() remains as a second, extra layer."""
from __future__ import annotations

import platform
import re
import sys
import time
import traceback
from collections import deque
from pathlib import Path

from .meta import VERSION

# small problems that do not stop the program but leave a trace here
NOTES = deque(maxlen=8)

LIBRARIES = ("streamlit", "matplotlib", "numpy", "scipy", "rasterio", "shapely",
             "pyogrio", "pandas", "certifi")


# the only notes there can be: fixed sentences, plus the type of the error
NOTE_TEXTS = {
    "settings_not_saved": "could not save the appearance settings",
    "settings_not_read": "the remembered settings could not be read, defaults used",
    "cache_not_tidied": "the relief cache could not be tidied",
}

PROGRAM_DIR = Path(__file__).resolve().parents[1]      # app.py, mapara/, ...


def note(code, exc=None):
    """Remember a small problem that did not stop the program: one of the
    fixed sentences, with only the type of the error (never its message)."""
    text = NOTE_TEXTS[code]
    if exc is not None:
        text += f" ({type(exc).__name__})"
    NOTES.append(f"{time.strftime('%H:%M')} {text}")


_IDENT = re.compile(r"^[A-Za-z_][A-Za-z0-9_.<>]*$")


def error_summary(exc, frames=4):
    """What the Diagnostic keeps of an error: its type and the places in
    Mapará's own code where it happened, innermost first, e.g.
    "ValueError in render.choose_extent (line 412) < render._render (line 990)".
    Places in other libraries and the message itself are left out."""
    kind = type(exc).__name__
    if not _IDENT.match(kind):
        kind = "Error"
    where = []
    for fr in reversed(traceback.extract_tb(exc.__traceback__)):
        try:
            rel = Path(fr.filename).resolve().relative_to(PROGRAM_DIR)
        except (ValueError, OSError):
            continue                                   # not Mapará's code
        if rel.suffix != ".py" or "site-packages" in rel.parts:
            continue
        mod = ".".join(rel.with_suffix("").parts)
        if mod.startswith("mapara."):
            mod = mod[len("mapara."):]
        func = fr.name if _IDENT.match(fr.name or "") else "?"
        if not _IDENT.match(mod):
            continue
        where.append(f"{mod}.{func} (line {int(fr.lineno or 0)})")
        if len(where) == frames:
            break
    stamp = time.strftime("%H:%M")
    return f"{stamp} {kind}" + (" in " + " < ".join(where) if where else "")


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
             "Last error: " + (last_error.strip() if last_error else "(none)"),
             "Notes: " + (" · ".join(NOTES) if NOTES else "(none)")]
    return scrub("\n".join(lines), private)
