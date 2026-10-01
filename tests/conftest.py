"""Shared set-up for the Mapará tests.

Run from the program folder with:   python3 -m pytest -q tests
The fixtures folder holds small synthetic elevation/river/basin/lake data,
Natural Earth layers and two real point files, so the tests run offline.
"""
import os
import shutil
import sys
from pathlib import Path

import pytest

# the tests' data folder holds full shapefiles on purpose: never tidy it
os.environ["MAPARA_NO_AUTO_TIDY"] = "1"

ROOT = Path(__file__).resolve().parents[1]
FIX = ROOT / "tests" / "fixtures"
sys.path.insert(0, str(ROOT))

# Offline by design: every data source points at local synthetic data or at a
# local address that fails at once, so the suite runs the same way anywhere
# (no waiting on real servers). Set before the program is imported.
_NOWHERE = (FIX / "no_server").as_uri() + "/"
os.environ.setdefault("MAPARA_COPERNICUS_URL", str(FIX / "cop" / "{name}.tif"))
os.environ.setdefault("MAPARA_ETOPO_URL", (FIX / "etopo_src").as_uri() + "/")
os.environ.setdefault("MAPARA_HYDROSHEDS_URL", _NOWHERE)
os.environ.setdefault("MAPARA_GSW_URL", _NOWHERE)
os.environ.setdefault("MAPARA_OVERPASS_URL", _NOWHERE + "overpass.json")


def _no_internet():
    """Any attempt to reach a real server fails immediately in the tests."""
    import socket
    real = socket.create_connection

    def local_only(address, *a, **k):
        host = address[0] if isinstance(address, tuple) else address
        if host not in ("127.0.0.1", "localhost", "::1"):
            raise OSError(f"tests are offline (attempted {host})")
        return real(address, *a, **k)
    socket.create_connection = local_only


_no_internet()


@pytest.fixture(scope="session", autouse=True)
def offline_layers():
    """Natural Earth layers where the app expects them (no downloads)."""
    ne = ROOT / "natural_earth"
    ne.mkdir(exist_ok=True)
    for f in (FIX / "natural_earth").iterdir():
        if not (ne / f.name).exists():
            shutil.copy(f, ne / f.name)
    yield


@pytest.fixture()
def clean_app():
    """A fresh app folder state: no memory, styles, uploads or exports."""
    for name in (".last_session.json",):
        (ROOT / name).unlink(missing_ok=True)
    for d in ("styles", ".work", "exports", ".uploads", ".relief_cache/openwater",
              ".relief_cache/rivernames"):
        shutil.rmtree(ROOT / d, ignore_errors=True)
    (ROOT / ".uploads").mkdir()
    for f in ("south_america_beetles.csv", "your_species.kml", "sp2.kml",
              "checks.csv"):
        shutil.copy(FIX / f, ROOT / ".uploads" / f)
    yield ROOT


def new_app(files=(), **state):
    """Start the app like a user would, optionally opening files from the
    'reuse files added before' list, and return the AppTest after the run."""
    from streamlit.testing.v1 import AppTest
    at = AppTest.from_file(str(ROOT / "app.py"), default_timeout=300)
    at.session_state["data_folder"] = str(FIX)
    at.session_state["relief"] = False
    for k, v in state.items():
        at.session_state[k] = v
    at.run()
    if files:
        at.multiselect(key="prev_files").set_value(list(files)).run()
    return at


def log_groups(at):
    return [ln for ln in at.session_state["preview_log"].splitlines()
            if ln.startswith("Group ")]


def points_tab(at):
    """'Points table (N)': N = points included in the map. Since 0.19.1 the tab
    title is fixed and N is shown inside the table tab."""
    import re
    for m in at.markdown:
        hit = re.search(r"(\d+) point\(s\) included in the map", m.value)
        if hit:
            return f"Points table ({hit.group(1)})"
    return "Points table (0)"


def walk(node, out=None):
    out = [] if out is None else out
    ch = getattr(node, "children", None)
    items = ch.values() if isinstance(ch, dict) else (ch or [])
    for c in items:
        out.append(c)
        walk(c, out)
    return out


def table(at):
    for e in walk(at._tree):
        if type(e).__name__ == "Dataframe":
            return e.value
    return None
