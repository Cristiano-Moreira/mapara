"""Downloading HydroSHEDS data (rivers, basins, lakes) from inside Mapará.

Files come from data.hydrosheds.org, are unzipped into a `hydrosheds` folder
and then prepared once for fast reading. The data are free for scientific,
educational and commercial use under the HydroSHEDS licence, which requires
attribution; by downloading them the user agrees to that licence.

A mirror can be used instead of the official server by setting the
environment variable MAPARA_HYDROSHEDS_URL (the tests use a local folder)."""
from __future__ import annotations

import os
import re
import shutil
import ssl
import threading
import time
import urllib.error
import urllib.request
import zipfile
from dataclasses import dataclass, field
from pathlib import Path

from .storage import InstallBlocked, replace_path, try_unlink

BASE = "https://data.hydrosheds.org/file/"
AGENT = {"User-Agent": "Mapara (distribution maps for fish systematics)"}
LICENCE_URL = "https://www.hydrosheds.org/products/hydrorivers"

# HydroSHEDS continental regions, with a rough box (W, S, E, N) used only to
# suggest the region that contains a map.
REGIONS = {
    "sa": ("South America", (-93, -56, -32, 15)),
    "na": ("North and Central America", (-138, 5, -52, 62)),
    "af": ("Africa", (-26, -35, 60, 38)),
    "eu": ("Europe and Middle East", (-25, 12, 70, 82)),
    "as": ("Asia", (57, -12, 150, 55)),
    "au": ("Australasia", (93, -56, 180, 25)),
    "si": ("Siberia", (58, 45, 180, 82)),
    "ar": ("Arctic (northern Canada)", (-180, 50, -52, 85)),
    "gr": ("Greenland", (-75, 58, -10, 85)),
}

PRODUCTS = {
    "rivers": dict(name="HydroRIVERS (rivers)", regional=True,
                   path="HydroRIVERS/HydroRIVERS_v10_{r}_shp.zip",
                   pattern="HydroRIVERS*.shp"),
    "basins": dict(name="HydroBASINS (basins, all levels)", regional=True,
                   path="hydrobasins/standard/hybas_{r}_lev01-12_v1c.zip",
                   pattern="hybas_*_lev*.shp"),
    "lakes": dict(name="HydroLAKES (detailed lakes, whole world)", regional=False,
                  path="hydrolakes/HydroLAKES_polys_v10_shp.zip",
                  pattern="HydroLAKES*.shp"),
}


# sizes listed on hydrosheds.org (MB), used when the server cannot be asked
KNOWN_MB = {("rivers", "af"): 108, ("rivers", "ar"): 22, ("rivers", "as"): 91,
            ("rivers", "au"): 49, ("rivers", "eu"): 68, ("rivers", "gr"): 9,
            ("rivers", "na"): 66, ("rivers", "sa"): 95, ("rivers", "si"): 47,
            ("lakes", None): 780}


def base_url():
    return os.environ.get("MAPARA_HYDROSHEDS_URL", BASE).rstrip("/") + "/"


def url(product, region="sa"):
    return base_url() + PRODUCTS[product]["path"].format(r=region)


def region_for(extent):
    """The region whose box contains the centre of the map (default: sa)."""
    if not extent:
        return "sa"
    w, e, s, n = extent
    x, y = (w + e) / 2, (s + n) / 2
    for code, (_name, (bw, bs, be, bn)) in REGIONS.items():
        if bw <= x <= be and bs <= y <= bn:
            return code
    return "sa"


def installed(product, folder, region=None, _inside_partial=False):
    """Shapefiles of this product already in the folder (any region, or the
    given one)."""
    folder = Path(folder).expanduser()
    if not folder.is_dir():
        return []
    from .geo import shapefile_complete
    from .storage import find_data
    hits = [h for h in find_data(folder, PRODUCTS[product]["pattern"])
            if (_inside_partial or ".partial" not in str(h))
            and "prepared" not in h.parts and shapefile_complete(h)]
    if region and PRODUCTS[product]["regional"]:
        tag = f"_{region}"
        hits = [h for h in hits if tag in h.stem.lower()]
    if product in ("rivers", "lakes") and not _inside_partial:
        # compact prepared copies (0.19+); lakes are kept per region too
        from .storage import prepared
        for d, info in prepared(folder, product):
            if region is None or info.get("region") == region or \
                    (product == "lakes" and region is None):
                hits.insert(0, d)
    return hits


def _opener():
    try:
        import certifi
        ctx = ssl.create_default_context(cafile=certifi.where())
    except ImportError:
        ctx = ssl.create_default_context()
    return urllib.request.build_opener(urllib.request.HTTPSHandler(context=ctx))


def remote_bytes(product, region="sa"):
    """Exact size in bytes announced by the server (or of a local file), or
    None if it cannot be asked. Used to recognise a download that is already
    complete; never estimated."""
    u = url(product, region)
    if not u.startswith("http"):
        p = Path(urllib.request.url2pathname(u.split("file://", 1)[-1]))
        return p.stat().st_size if p.exists() else None
    try:
        req = urllib.request.Request(u, method="HEAD", headers=AGENT)
        with _opener().open(req, timeout=15) as r:
            n = r.headers.get("Content-Length")
            return int(n) if n else None
    except Exception:  # noqa: BLE001 - unknown: download as usual
        return None


def remote_size(product, region="sa"):
    """Size in MB announced by the server, or None if it cannot be asked."""
    u = url(product, region)
    if not u.startswith("http"):
        p = Path(urllib.request.url2pathname(u.split("file://", 1)[-1]))
        return p.stat().st_size / 1e6 if p.exists() else None
    try:
        req = urllib.request.Request(u, method="HEAD", headers=AGENT)
        with _opener().open(req, timeout=15) as r:
            n = r.headers.get("Content-Length")
            return int(n) / 1e6 if n else None
    except Exception:  # noqa: BLE001 - size is only informative
        return KNOWN_MB.get((product, region if PRODUCTS[product]["regional"] else None))


# ------------------------------------------------------------------ downloading
def _fetch(u, part, report):
    """Download u into the .part file, continuing a previous partial download
    when the server allows it. report(done_bytes, total_bytes)."""
    have = part.stat().st_size if part.exists() else 0
    headers = dict(AGENT)
    if have and u.startswith("http"):
        headers["Range"] = f"bytes={have}-"
    opener = _opener() if u.startswith("http") else urllib.request.build_opener()
    req = urllib.request.Request(u, headers=headers) if u.startswith("http") else u
    try:
        r = opener.open(req, timeout=60)
    except urllib.error.HTTPError as exc:
        if exc.code != 416 or not have:
            raise
        # nothing left to send from that point: complete only if the server's
        # size ("bytes */N") is exactly what we have; otherwise start again
        rng = exc.headers.get("Content-Range", "") if exc.headers is not None else ""
        m = re.match(r"bytes \*/(\d+)", rng or "")
        if m and int(m.group(1)) == have:
            report(have, have)
            return have
        part.unlink(missing_ok=True)
        return _fetch(u, part, report)
    with r:
        resumed = getattr(r, "status", 200) == 206
        size = int(r.headers.get("Content-Length") or 0)
        done = have if resumed else 0
        total = done + size if size else 0
        with open(part, "ab" if resumed else "wb") as fh:
            report(done, total)
            while True:
                chunk = r.read(1 << 20)
                if not chunk:
                    break
                fh.write(chunk)
                done += len(chunk)
                report(done, total)
    if total and done != total:
        # the connection dropped: keep what arrived, the next attempt resumes
        raise RuntimeError(f"the download stopped at {done / 1e6:.0f} of "
                           f"{total / 1e6:.0f} MB - click the button again to "
                           f"continue where it stopped")
    return done


class NoSpace(RuntimeError):
    pass


def free_gb(path):
    p = Path(path)
    while not p.exists():
        p = p.parent
    return shutil.disk_usage(p).free / 1e9


def check_space(path, need_gb, what):
    """Refuse to start when the disk clearly cannot hold the result."""
    have = free_gb(path)
    if have < need_gb:
        raise NoSpace(f"not enough free disk space for {what}: about "
                      f"{need_gb:.1f} GB are needed and {have:.1f} GB are free")


UNZIP_MARK = ".mapara_unzipped.json"     # the files Mapará itself unzipped, with
                                         # the SHA-256 of each


def _file_sha256(path):
    import hashlib
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def _only_ours(folder):
    """True only for a folder that an earlier install_zip made and that holds
    exactly the files it unzipped there, unchanged: no file added, and none
    edited (each file's SHA-256 still matches the one recorded at unzipping).
    Missing files are allowed, because reinstalling is how an incomplete
    dataset is repaired."""
    import json
    try:
        listed = json.loads((folder / UNZIP_MARK).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False
    if not isinstance(listed, dict):
        return False
    for f in folder.rglob("*"):
        if f.is_symlink() or (f.is_file() and f.name != UNZIP_MARK and (
                f.relative_to(folder).as_posix() not in listed
                or _file_sha256(f) != listed[f.relative_to(folder).as_posix()])):
            return False
    return True


def _free_name(path):
    """path itself if nothing has that name, else path_2, path_3, ..."""
    if not path.exists():
        return path
    for i in range(2, 1000):
        candidate = path.with_name(f"{path.name}_{i}")
        if not candidate.exists():
            return candidate
    raise RuntimeError(f"no free folder name next to {path}")


def install_zip(zip_path, product, region=None, cache_dir=None, progress=None):
    """Unzip a HydroSHEDS zip next to it (in its own folder) and prepare it
    for fast reading. Works for zips downloaded here or by a browser.
    Unzipping goes to a new temporary folder with a unique name, which only
    becomes the real folder when complete, so an interruption (e.g. a full
    disk) never leaves half a dataset that looks installed. The zip is kept if
    anything fails. An existing folder is never deleted unless an earlier
    install made it and it holds nothing else, unchanged (no file added or
    edited): any other folder with the zip's name is left as it is, and the
    data go to a free name next to it."""
    import errno
    import json
    import tempfile
    zip_path = Path(zip_path)
    if progress:
        progress("unzip", 0, 0)
    partial = Path(tempfile.mkdtemp(prefix=f".{zip_path.stem}.", suffix=".partial",
                                    dir=zip_path.parent))
    try:
        with zipfile.ZipFile(zip_path) as z:
            need = sum(i.file_size for i in z.infolist()) / 1e9
            # the unzipped files, plus room for the fast-reading index
            check_space(zip_path.parent, need * 1.3 + 0.2, zip_path.name)
            try:
                z.extractall(partial)
            except OSError as exc:
                if exc.errno == errno.ENOSPC:
                    raise NoSpace(f"the disk became full while unzipping "
                                  f"{zip_path.name}") from exc
                raise
        hits = installed(product, partial, region if product != "lakes" else None,
                         _inside_partial=True) \
            or installed(product, partial, _inside_partial=True)
        if not hits:
            raise RuntimeError(f"The file did not contain {PRODUCTS[product]['pattern']}")
        files = {f.relative_to(partial).as_posix(): _file_sha256(f)
                 for f in sorted(partial.rglob("*")) if f.is_file()}
        (partial / UNZIP_MARK).write_text(json.dumps(files, indent=0), encoding="utf-8")
        target = zip_path.parent / zip_path.stem
        if target.exists():
            if target.is_dir() and _only_ours(target):
                shutil.rmtree(target)                 # an earlier install, untouched
            else:
                target = _free_name(target)           # someone else's folder: keep it
        replace_path(partial, target)   # waits while an antivirus reads the files
    except InstallBlocked as exc:
        shutil.rmtree(partial, ignore_errors=True)    # our own temporary folder only
        exc.zip_name = zip_path.name                  # the zip stays: install it later
        raise
    except BaseException:
        shutil.rmtree(partial, ignore_errors=True)    # our own temporary folder only
        raise
    from .storage import forget_scan
    forget_scan()
    hits = [target / h.relative_to(partial) for h in hits]
    if product in ("rivers", "lakes"):
        # keep one compact copy (what the maps read) and delete the rest;
        # lakes only for the region of the map (the world file is large)
        from . import storage
        folder = zip_path.parent.parent if zip_path.parent.name == "hydrosheds" \
            else zip_path.parent
        try:
            out = _prepare(storage, product, hits[0], folder, region, cache_dir,
                           progress)
        except InstallBlocked as exc:
            exc.zip_name = zip_path.name
            raise
        if storage.is_managed(zip_path, folder):
            try_unlink(zip_path)        # Mapará's own download; a zip the
        return out                      # user placed elsewhere is kept
    return hits[0]


def _prepare(storage, product, shp, folder, region, cache_dir, progress):
    """The compact copy the maps read (rivers by size class, lakes by region)."""
    if product == "rivers":
        return storage.prepare_rivers(
            shp, folder, cache_dir=cache_dir,
            progress=(lambda d, t: progress("prepare", d, t)) if progress else None)
    return storage.prepare_lakes(shp, folder, [region or "sa"], progress)[0]


def download(product, region, folder, progress=None, cache_dir=None):
    """Download (continuing a partial download if there is one), unzip into
    <folder>/hydrosheds and prepare. progress(stage, done, total): stage is
    'download' (MB), 'unzip' or 'prepare' (features). Returns the shapefile."""
    dest = Path(folder).expanduser() / "hydrosheds"
    dest.mkdir(parents=True, exist_ok=True)
    u = url(product, region)
    zip_path = dest / Path(u).name
    part = zip_path.with_suffix(".part")
    size = remote_size(product, region)
    if size:           # the zip itself, then roughly twice that unzipped
        have = part.stat().st_size / 1e6 if part.exists() else 0
        check_space(dest, ((size - have) + size * 2.5) / 1000 + 0.2,
                    f"{PRODUCTS[product]['name']}")
    exact = remote_bytes(product, region)
    have = part.stat().st_size if part.exists() else 0
    if exact and have > exact:
        part.unlink()                    # not this file: start again
        have = 0
    if exact and have == exact:
        # finished earlier (e.g. Windows refused the rename): no new download
        if progress:
            progress("download", have / 1e6, have / 1e6)
    else:
        _fetch(u, part, lambda d, t: progress and progress("download", d / 1e6,
                                                           t / 1e6))
        if exact and part.stat().st_size != exact:
            raise RuntimeError(f"the download has {part.stat().st_size / 1e6:.0f} MB "
                               f"instead of {exact / 1e6:.0f} MB - click the button "
                               f"again")
    try:
        replace_path(part, zip_path)     # waits while an antivirus reads it
    except InstallBlocked as exc:
        exc.part = True                  # complete, but still named .part: the
        raise                            # next click finishes it, no new download
    shp = install_zip(zip_path, product, region, cache_dir, progress)
    try_unlink(zip_path)
    return shp


# ------------------------------------------------------------------ zips from a browser
ZIP_PATTERNS = {"rivers": r"^HydroRIVERS_v10_([a-z]{2})_shp\.zip$",
                "basins": r"^hybas_([a-z]{2})_lev\d\d-\d\d_v1c\.zip$",
                "lakes": r"^HydroLAKES_polys_v10_shp\.zip$"}


def local_zips(folder):
    """HydroSHEDS zips put in the data folder (e.g. downloaded with a
    browser) whose data are not installed yet: [(product, region, path)]."""
    import re
    folder = Path(folder).expanduser()
    found = []
    for d in (folder, folder / "hydrosheds"):
        if not d.is_dir():
            continue
        for z in sorted(d.glob("*.zip")):
            for product, rx in ZIP_PATTERNS.items():
                m = re.match(rx, z.name, re.IGNORECASE)
                if m:
                    region = m.group(1).lower() if m.groups() else None
                    if not installed(product, folder, region):
                        found.append((product, region, z))
    return found


# ------------------------------------------------------------------ background jobs
@dataclass
class Job:
    """A download/installation running in the background. The interface reads
    its fields to show progress; closing or using the app does not stop it."""
    product: str
    region: str
    stage: str = "starting"         # download, unzip, prepare, done, failed
    done: float = 0.0               # MB downloaded, or features prepared
    total: float = 0.0
    speed: float = 0.0              # MB/s
    started: float = field(default_factory=time.time)
    error: str = ""
    no_space: bool = False          # failed because the disk was (nearly) full
    blocked: str = ""               # the system kept refusing to finish the
                                    # install: the zip to install again later
    blocked_part: bool = False      # ... or to rename the finished download
    result: str = ""
    _t0: float = 0.0
    _d0: float = 0.0

    @property
    def active(self):
        return self.stage not in ("done", "failed")

    @property
    def eta(self):
        """Seconds left for the download, or None."""
        if self.stage != "download" or not self.speed or not self.total:
            return None
        return max(0.0, (self.total - self.done) / self.speed)


JOBS = {}
_LOCK = threading.Lock()


def _update(job, stage, done, total):
    now = time.time()
    if stage == "download":
        if job.stage != "download" or not job._t0:
            job._t0, job._d0 = now, done
        elif now - job._t0 >= 1.5:          # speed over the last seconds
            job.speed = (done - job._d0) / (now - job._t0)
            job._t0, job._d0 = now, done
    job.stage, job.done, job.total = stage, done, total


def _run(job, folder, cache_dir, zip_path=None):
    try:
        if zip_path:
            shp = install_zip(zip_path, job.product, job.region, cache_dir,
                              lambda s, d, t: _update(job, s, d, t))
        else:
            shp = download(job.product, job.region, folder,
                           lambda s, d, t: _update(job, s, d, t), cache_dir)
        job.result, job.stage = str(shp), "done"
    except NoSpace as exc:
        job.error, job.no_space, job.stage = str(exc), True, "failed"
    except InstallBlocked as exc:
        job.error, job.stage = str(exc), "failed"
        if getattr(exc, "part", False):
            job.blocked_part = True
        else:
            job.blocked = exc.zip_name or (Path(zip_path).name if zip_path else "")
            job.blocked_part = not job.blocked
    except Exception as exc:  # noqa: BLE001 - reported in the interface
        job.error, job.stage = str(exc), "failed"


def start(product, region, folder, cache_dir=None, zip_path=None):
    """Start (or return the running) background job for this product."""
    with _LOCK:
        job = JOBS.get(product)
        if job and job.active:
            return job
        job = Job(product, region)
        JOBS[product] = job
        threading.Thread(target=_run, args=(job, folder, cache_dir, zip_path),
                         daemon=True).start()
        return job


def start_task(key, fn, label=""):
    """Run any long task (e.g. open-water blocks) as a background job.
    fn(report) where report(stage, done, total)."""
    def run(job):
        try:
            job.result, job.stage = str(fn(lambda s, d, t: _update(job, s, d, t))), "done"
        except NoSpace as exc:
            job.error, job.no_space, job.stage = str(exc), True, "failed"
        except Exception as exc:  # noqa: BLE001 - reported in the interface
            job.error, job.stage = str(exc), "failed"
    with _LOCK:
        job = JOBS.get(key)
        if job and job.active:
            return job
        job = Job(key, label)
        JOBS[key] = job
        threading.Thread(target=run, args=(job,), daemon=True).start()
        return job


def forget(product):
    with _LOCK:
        JOBS.pop(product, None)
