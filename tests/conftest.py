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
# the record of a running Mapara (mapara.launch) never goes to the real home
import tempfile  # noqa: E402
os.environ.setdefault("MAPARA_RUNNING_FILE",
                      str(Path(tempfile.gettempdir()) / "mapara_tests_running.json"))


# the uploads folder exists before any test writes a file into it
(ROOT / ".uploads").mkdir(exist_ok=True)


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


def _pid_alive(pid):
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except OSError:
        return True          # exists but belongs to someone else (or Windows quirks)
    return True


@pytest.fixture(scope="session", autouse=True)
def one_run_at_a_time():
    """The tests use the program folder's own working folders (exports,
    uploads, styles), so two test runs in the same folder at the same time
    would disturb each other and fail in confusing ways. A second run stops
    at once with a clear message instead."""
    lock = ROOT / ".tests_running"
    try:
        fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    except FileExistsError:
        try:
            pid = int(lock.read_text().strip() or 0)
        except (OSError, ValueError):
            pid = 0
        if pid and pid != os.getpid() and _pid_alive(pid):
            pytest.exit(f"another test run (process {pid}) is using this folder; "
                        f"wait for it to finish", returncode=3)
        lock.unlink(missing_ok=True)                  # left by a run that crashed
        fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    os.write(fd, str(os.getpid()).encode())
    os.close(fd)
    yield
    lock.unlink(missing_ok=True)


@pytest.fixture(scope="session", autouse=True)
def offline_layers():
    """Natural Earth layers where the app expects them (no downloads)."""
    ne = ROOT / "natural_earth"
    ne.mkdir(exist_ok=True)
    for f in (FIX / "natural_earth").iterdir():
        if not (ne / f.name).exists():
            shutil.copy(f, ne / f.name)
    yield


def session_file():
    """This test's own remembered-settings file (see own_session_file)."""
    return Path(os.environ["MAPARA_SESSION_FILE"])


@pytest.fixture(autouse=True)
def own_session_file(tmp_path, monkeypatch):
    """Every test remembers its settings in its own file. Before 0.19.10 all
    tests shared .last_session.json in the program folder, so a file written
    by another run (a second test run at the same time, or an app run that
    ended late) could change the settings a test asked for (seen as one
    taxon instead of six, or a missing Remove button)."""
    monkeypatch.setenv("MAPARA_SESSION_FILE", str(tmp_path / "last_session.json"))
    yield


@pytest.fixture()
def clean_app():
    """A fresh app folder state: no memory, styles, uploads or exports."""
    session_file().unlink(missing_ok=True)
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
    # the sample files a test opens are always there, whatever ran before it
    # (in random order a test could come before any test that copied them)
    up = ROOT / ".uploads"
    up.mkdir(exist_ok=True)
    for f in files:
        if not (up / f).exists() and (FIX / f).is_file():
            shutil.copy(FIX / f, up / f)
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
