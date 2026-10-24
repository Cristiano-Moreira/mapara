"""Disk space: one compact copy of the hydrological data, lakes kept only for
the regions in use, a size limit for the relief cache, and a summary of what
takes space.

Prepared data live in <data folder>/hydrosheds/prepared/:
  HydroRIVERS_v10_<region>/  class_*.npz + info.json   (rivers, by size class)
  HydroLAKES_v10_<region>/   lakes.npz  + info.json    (every lake, from 10 ha)
Once prepared, the original shapefiles are deleted: the prepared copy is what
the maps read, and it is several times smaller than shapefile + index.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import time
from pathlib import Path

import numpy as np

RELIEF_CACHE_LIMIT = 1_000_000_000          # 1 GB of relief tiles
PREP_FORMAT = 1
# the exact files of each prepared dataset (nothing else in its folder is
# Mapará's, so nothing else is ever deleted with it)
RIVER_FILES = ("info.json", "done") + tuple(f"class_{k}.npz" for k in range(4))
LAKE_FILES = ("info.json", "done", "lakes.npz")


class InstallBlocked(RuntimeError):
    """The system kept refusing to rename a finished folder or file. On
    Windows this happens while an antivirus or the search indexer is still
    reading the new files. `zip_name` is the downloaded file to install
    again later (no new download needed)."""
    zip_name = ""
    part = False             # True: the download itself was still to be renamed


REPLACE_WAIT = 60.0          # seconds to keep trying before giving up


def replace_path(src, dst, wait=None):
    """Path.replace that waits and tries again while the system refuses
    (PermissionError: on Windows a file being scanned cannot be renamed for
    a moment). Raises InstallBlocked if it still refuses after `wait` s."""
    wait = REPLACE_WAIT if wait is None else wait
    deadline = time.monotonic() + wait
    delay = 0.25
    while True:
        try:
            return Path(src).replace(dst)
        except PermissionError as exc:
            if time.monotonic() >= deadline:
                raise InstallBlocked(str(exc)) from exc
            time.sleep(delay)
            delay = min(delay * 1.6, 4.0)


def try_unlink(path):
    """Delete a file we no longer need; if the system refuses (a file being
    scanned), leave it: it is harmless and can be removed later."""
    try:
        Path(path).unlink(missing_ok=True)
        return True
    except OSError:
        return False


SHP_PARTS = (".shp", ".shx", ".dbf", ".prj", ".cpg", ".sbn", ".sbx", ".qix",
             ".shp.xml", ".fix", ".aih", ".ain", ".atx")


# folders that never hold data layers: never searched (the relief cache alone
# can hold thousands of files, and searching it on every click was slow)
SKIP_DIRS = {".relief_cache", "exports", ".uploads", "natural_earth", "mapara",
             "styles", ".streamlit", "__pycache__", ".git", "prepared", "tests",
             "docs"}
_SCAN = {}                     # folder -> (time, files)
SCAN_SECONDS = 15


def data_files(folder):
    """Every file under the data folder where data layers can be, skipping the
    cache and program folders. Remembered for a few seconds, so the several
    checks made while the page is drawn cost one search."""
    root = Path(folder).expanduser()
    key = str(root.resolve()) if root.exists() else str(root)
    hit = _SCAN.get(key)
    if hit and time.time() - hit[0] < SCAN_SECONDS:
        return hit[1]
    out = []
    if root.is_dir():
        for dirpath, dirnames, filenames in os.walk(root):
            dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS
                           and not d.endswith(".partial")]
            out += [Path(dirpath) / f for f in filenames]
    _SCAN[key] = (time.time(), out)
    return out


def find_data(folder, pattern):
    """Files matching a name pattern (e.g. 'HydroRIVERS*.shp'), sorted."""
    import fnmatch
    pat = pattern.lower()
    return sorted(p for p in data_files(folder) if fnmatch.fnmatch(p.name.lower(), pat))


def forget_scan():
    """Call after files were added or removed (downloads, tidy, Remove)."""
    _SCAN.clear()


def managed_root(folder):
    """The only folder whose contents Mapará may delete: <data>/hydrosheds
    (where its downloads and prepared copies go). Files placed elsewhere by the
    user are read, never deleted."""
    return Path(folder).expanduser() / "hydrosheds"


def is_managed(path, folder):
    root = managed_root(folder).resolve()
    try:
        return root in Path(path).resolve().parents
    except OSError:
        return False


def prepared_root(folder):
    return managed_root(folder) / "prepared"


def _info(d):
    try:
        return json.loads((Path(d) / "info.json").read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001 - incomplete or damaged
        return None


_VALID = {}          # verification results, per folder state (reading is slow)


def _state(d):
    try:
        return tuple(sorted((f.name, f.stat().st_size, int(f.stat().st_mtime))
                            for f in Path(d).iterdir() if f.is_file()))
    except OSError:
        return None


def valid_prepared(d):
    """A prepared copy is usable only if its description is complete and all
    its arrays can actually be read, with consistent sizes (e.g. river
    segments pointing inside the coordinate array). Lakes copies must also
    hold every lake (copies made by 0.19 kept only lakes >= 1 km2 and are
    therefore treated as outdated). The result is remembered until a file of
    the folder changes."""
    d = Path(d)
    key = (str(d), _state(d))
    if key[1] is None:
        return False
    if key not in _VALID:
        _VALID[key] = _check_prepared(d)
    return _VALID[key]


def _check_prepared(d):
    info = _info(d)
    if not info or not (d / "done").exists() or info.get("format") != PREP_FORMAT:
        return False
    try:
        if info.get("dataset") == "HydroRIVERS":
            if len(info.get("bounds", [])) != 4:
                return False
            from .water import RIVER_CLASSES
            for k in range(len(RIVER_CLASSES)):
                with np.load(d / f"class_{k}.npz") as z:
                    xy, off, bbox, area = (np.asarray(z[n]) for n in
                                           ("xy", "off", "bbox", "area"))
                m = len(area)
                if xy.ndim != 2 or xy.shape[1] != 2 or bbox.shape != (m, 4) \
                        or off.shape != (m + 1,) or (m and (off[0] != 0 or
                                                            off[-1] != len(xy)
                                                            or np.any(np.diff(off) < 0))):
                    return False
                if not (np.isfinite(xy).all() and np.isfinite(bbox).all()):
                    return False
        elif info.get("dataset") == "HydroLAKES":
            with np.load(d / "lakes.npz", allow_pickle=True) as z:
                wkb, bbox, area = (np.asarray(z[n]) for n in ("wkb", "bbox", "area"))
            if bbox.shape != (len(wkb), 4) or area.shape != (len(wkb),):
                return False
            if not info.get("all_lakes"):
                # no mark: made by 0.19 (lakes < 1 km2 dropped) or by 0.19.1
                # (all lakes kept, mark not yet written). Every real region has
                # many lakes under 1 km2, so their presence tells the two apart.
                if not (len(area) and float(np.min(area)) < 1.0):
                    return False                # 0.19: small lakes missing
                try:                            # 0.19.1: complete; add the mark
                    info["all_lakes"] = True
                    (d / "info.json").write_text(json.dumps(info, indent=1),
                                                 encoding="utf-8")
                except OSError:
                    pass
            import shapely
            if len(wkb):                         # the geometry must be readable
                shapely.from_wkb(wkb[: min(len(wkb), 50)])
        else:
            return False
    except Exception:  # noqa: BLE001 - damaged
        return False
    return True


def fingerprint(shp):
    """SHA-256 of a shapefile's geometry and attributes (.shp + .dbf): two
    files with the same name but different content differ here."""
    import hashlib
    h = hashlib.sha256()
    for ext in (".shp", ".dbf"):
        f = Path(shp).with_suffix(ext)
        if f.is_file():
            with open(f, "rb") as fh:
                for chunk in iter(lambda: fh.read(1 << 20), b""):
                    h.update(chunk)
    return h.hexdigest()


def prepared(folder, kind):
    """Prepared data sets of one kind ('rivers' or 'lakes'): [(dir, info)]."""
    root = prepared_root(folder)
    prefix = {"rivers": "HydroRIVERS_", "lakes": "HydroLAKES_"}[kind]
    out = []
    if root.is_dir():
        for d in sorted(root.glob(prefix + "*")):
            info = _info(d)
            if info and not d.name.endswith(".partial") and valid_prepared(d):
                out.append((d, info))
    return out


def region_of(name):
    m = re.search(r"_([a-z]{2})(?:_shp)?$", Path(name).stem.lower())
    return m.group(1) if m else None


def _write_info(d, **info):
    info = dict(info, format=PREP_FORMAT, prepared=time.strftime("%Y-%m-%d"))
    (d / "info.json").write_text(json.dumps(info, indent=1), encoding="utf-8")
    (d / "done").touch()


def _remove_shapefile(shp, folder):
    """Delete the parts of one shapefile (its known companion files only, not
    other files with the same name), and only inside the managed folder; then
    remove folders left empty, up to (not including) the managed folder."""
    shp = Path(shp)
    if not is_managed(shp, folder):
        return
    for ext in SHP_PARTS:
        f = shp.with_name(shp.stem + ext)
        if f.is_file():
            f.unlink()
    root = managed_root(folder).resolve()
    parent = shp.parent.resolve()
    mark = ".mapara_unzipped.json"     # the list install_zip leaves (hydrosheds.UNZIP_MARK)
    while parent != root and root in parent.parents and parent.is_dir() \
            and not any(x.name != mark for x in parent.iterdir()):
        (parent / mark).unlink(missing_ok=True)
        parent.rmdir()
        parent = parent.parent


# ------------------------------------------------------------------ rivers
def prepare_rivers(shp, folder, progress=None, cache_dir=None):
    """Make the compact copy of a HydroRIVERS file, then delete the file."""
    from .water import build_river_classes, shp_bounds
    shp = Path(shp)
    region = region_of(shp.name) or "xx"
    d = prepared_root(folder) / f"HydroRIVERS_v10_{region}"
    fp = fingerprint(shp)
    if valid_prepared(d) and _info(d).get("source_sha256") == fp:
        _remove_shapefile(shp, folder)          # a verified copy of this very file
        return d
    tmp = d.with_name(d.name + ".partial")
    shutil.rmtree(tmp, ignore_errors=True)
    old = _old_river_index(shp, cache_dir)
    if old is not None:                         # already prepared by 0.18 or before
        shutil.copytree(old, tmp)
        (tmp / "done").unlink(missing_ok=True)
    else:
        build_river_classes(shp, tmp, progress)
    w, s, e, n = shp_bounds(shp)
    _write_info(tmp, dataset="HydroRIVERS", version="v1.0", region=region,
                source=shp.name, source_sha256=fp, bounds=[w, s, e, n])
    shutil.rmtree(d, ignore_errors=True)
    if not valid_prepared(tmp):
        shutil.rmtree(tmp, ignore_errors=True)
        raise RuntimeError(f"the compact copy of {shp.name} could not be verified; "
                           f"the original file was kept")
    replace_path(tmp, d)
    _remove_shapefile(shp, folder)              # only after the copy is verified
    forget_scan()
    if old is not None:
        shutil.rmtree(old, ignore_errors=True)
    return d


def _old_river_index(shp, cache_dir):
    """The index made by versions before 0.19 for exactly this file (its name
    records the file's modification time), if complete; otherwise None."""
    if cache_dir is None:
        return None
    d = Path(cache_dir) / "rivers_index" / f"{Path(shp).stem}_{int(Path(shp).stat().st_mtime)}"
    if not (d / "done").exists():
        return None
    from .water import RIVER_CLASSES
    try:
        for k in range(len(RIVER_CLASSES)):
            with np.load(d / f"class_{k}.npz") as z:
                if not {"xy", "off", "bbox", "area"} <= set(z.files):
                    return None
    except Exception:  # noqa: BLE001
        return None
    return d


# ------------------------------------------------------------------ lakes
def prepare_lakes(shp, folder, regions, progress=None):
    """Keep the lakes of the given regions (all of them: HydroLAKES starts at
    10 ha), one compact file per region; delete the world file only when every
    regional copy has been verified."""
    import pyogrio
    import pyogrio.raw
    import shapely
    from .hydrosheds import REGIONS
    shp = Path(shp)
    fp = fingerprint(shp)
    n = pyogrio.read_info(str(shp))["features"]
    boxes = {r: REGIONS[r][1] for r in regions}
    parts = {r: {"wkb": [], "bbox": [], "area": []} for r in regions}
    chunk = 200_000
    for start in range(0, n, chunk):
        res = pyogrio.raw.read(str(shp), columns=["Lake_area"],
                               skip_features=start, max_features=chunk)
        a = np.asarray(res[-1][0], dtype="float64")
        g = shapely.from_wkb(res[-2])
        b = shapely.bounds(g)
        for r, (w, s, e, nn) in boxes.items():
            m = (b[:, 2] >= w) & (b[:, 0] <= e) & (b[:, 3] >= s) & (b[:, 1] <= nn)
            parts[r]["wkb"].append(np.array(shapely.to_wkb(g[m]), dtype=object))
            parts[r]["bbox"].append(b[m].astype("float32"))
            parts[r]["area"].append(a[m].astype("float32"))
        if progress:
            progress("prepare", min(start + chunk, n), n)
    out = []
    for r, p in parts.items():
        d = prepared_root(folder) / f"HydroLAKES_v10_{r}"
        tmp = d.with_name(d.name + ".partial")
        shutil.rmtree(tmp, ignore_errors=True)
        tmp.mkdir(parents=True)
        wkb = np.concatenate(p["wkb"]) if p["wkb"] else np.zeros(0, object)
        with open(tmp / "lakes.npz", "wb") as fh:
            np.savez_compressed(fh, wkb=wkb,
                                bbox=np.concatenate(p["bbox"]) if p["bbox"] else
                                np.zeros((0, 4), "f4"),
                                area=np.concatenate(p["area"]) if p["area"] else
                                np.zeros(0, "f4"))
        _write_info(tmp, dataset="HydroLAKES", version="v1.0", region=r,
                    source=shp.name, source_sha256=fp, bounds=list(REGIONS[r][1]),
                    lakes=int(len(wkb)), all_lakes=True)
        if not valid_prepared(tmp):
            shutil.rmtree(tmp, ignore_errors=True)
            raise RuntimeError("the compact copy of the lakes could not be "
                               "verified; the original file was kept")
        shutil.rmtree(d, ignore_errors=True)
        replace_path(tmp, d)
        out.append(d)
    _remove_shapefile(shp, folder)              # only after all copies are verified
    forget_scan()
    return out


# ------------------------------------------------------------------ tidying
def _managed_full_files(folder, pattern):
    """Full shapefiles that Mapará itself downloaded (inside hydrosheds/,
    outside prepared/). Files the user placed elsewhere are never tidied."""
    from .geo import shapefile_complete
    root = managed_root(folder)
    if not root.is_dir():
        return []
    return [s for s in find_data(root, pattern)
            if ".partial" not in str(s) and "prepared" not in s.parts
            and shapefile_complete(s)]


def needs_tidy(folder):
    """True if full rivers/lakes shapefiles downloaded by Mapará (versions
    before 0.19) can be made compact."""
    return bool(_managed_full_files(folder, "HydroRIVERS*.shp")
                or _managed_full_files(folder, "HydroLAKES*.shp"))


def lake_regions(folder, fallback="sa"):
    """Regions to keep lakes for: those of the rivers and basins on this
    computer (South America if there are none)."""
    regs = {i.get("region") for _, i in prepared(folder, "rivers")}
    f = Path(folder).expanduser()
    for s in find_data(f, "HydroRIVERS*.shp") + find_data(f, "hybas_*"):
        regs.add(region_of(s.name) or (re.search(r"hybas_([a-z]{2})_", s.name.lower())
                                       or [None, None])[1])
    regs -= {None, "xx"}
    return sorted(regs) or [fallback]


def tidy(folder, cache_dir=None, progress=None, lock=None):
    """Make every full rivers/lakes shapefile that Mapará downloaded compact
    (see module text). `lock`: held while files are deleted, so no map is being
    drawn then."""
    f = Path(folder).expanduser()
    done = []
    rivers = _managed_full_files(f, "HydroRIVERS*.shp")
    for i, shp in enumerate(rivers):
        if progress:
            progress("prepare", i, len(rivers) + 1)
        with (lock or _NoLock()):
            done.append(prepare_rivers(shp, f, cache_dir=cache_dir))
    lakes = _managed_full_files(f, "HydroLAKES*.shp")
    for shp in lakes:
        regions = lake_regions(f)
        with (lock or _NoLock()):
            done += prepare_lakes(shp, f, regions, progress)
    if cache_dir is not None:
        shutil.rmtree(Path(cache_dir) / "lakes_index", ignore_errors=True)
    forget_scan()
    return done


class _NoLock:
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


# ------------------------------------------------------------------ relief cache
RELIEF_DIRS = ("copernicus", "etopo")


def prune_relief_cache(cache_dir, limit=RELIEF_CACHE_LIMIT, keep_after=None):
    """Remove the relief tiles unused for the longest time until the relief
    cache is under `limit`. Tiles used at or after `keep_after` (a time) -
    those of the map just drawn - are never removed. Returns bytes freed."""
    files = []
    for sub in RELIEF_DIRS:
        d = Path(cache_dir) / sub
        if d.is_dir():
            files += [p for p in d.rglob("*") if p.is_file()]
    stats = [(p, p.stat()) for p in files]
    total = sum(st.st_size for _, st in stats)
    freed = 0
    for p, st in sorted(stats, key=lambda t: t[1].st_mtime):
        if total <= limit:
            break
        if keep_after is not None and st.st_mtime >= keep_after:
            continue
        p.unlink(missing_ok=True)
        total -= st.st_size
        freed += st.st_size
    return freed


def touch(path):
    """Mark a cached file as just used (for the relief-cache limit)."""
    try:
        os.utime(path, None)
    except OSError:
        pass


# ------------------------------------------------------------------ space used
def dir_size(p):
    p = Path(p)
    if not p.exists():
        return 0
    if p.is_file():
        return p.stat().st_size
    return sum(f.stat().st_size for f in p.rglob("*") if f.is_file())


def usage(folder, cache_dir, app_dir):
    """What takes space: [(key, bytes, owned files, bytes placed by the user)].
    'owned files' is the exact list Mapará may delete for that item: only files
    it created (downloads and prepared copies inside hydrosheds/, its caches
    and its exports). Files the user placed elsewhere are counted separately
    and never offered for removal."""
    f = Path(folder).expanduser()
    c = Path(cache_dir)
    root = managed_root(f)

    def files(base, pattern="*"):
        base = Path(base)
        return [p for p in base.rglob(pattern) if p.is_file()] if base.is_dir() else []

    def shapefile_parts(pattern):
        owned, external = [], 0
        for shp in (f.rglob(pattern) if f.is_dir() else []):
            if "prepared" in shp.parts or ".partial" in str(shp) or not shp.suffix:
                continue
            if shp.suffix.lower() != ".shp":
                continue
            parts = [shp.with_name(shp.stem + e) for e in SHP_PARTS]
            parts = [p for p in parts if p.is_file()]
            if is_managed(shp, f):
                owned += parts
            else:
                external += sum(p.stat().st_size for p in parts)
        return owned, external

    items = []
    for key, prep, pattern in (("rivers", "HydroRIVERS_*", "HydroRIVERS*.shp"),
                               ("lakes", "HydroLAKES_*", "HydroLAKES*.shp"),
                               ("basins", None, "hybas_*.shp")):
        owned, ext = shapefile_parts(pattern)
        if prep:
            names = RIVER_FILES if key == "rivers" else LAKE_FILES
            for d in (prepared_root(f).glob(prep) if prepared_root(f).is_dir() else []):
                owned += [d / n for n in names if (d / n).is_file()]
        if key == "basins":
            owned += [z for z in files(root, "hybas_*.zip")]
        items.append((key, sum(p.stat().st_size for p in owned), owned, ext))
    for key, paths in (("openwater", files(c / "openwater")),
                       ("relief", files(c / "copernicus") + files(c / "etopo")),
                       ("indexes", files(c / "rivers_index") + files(c / "lakes_index")),
                       ("rivernames", files(c / "rivernames")),
                       ("exports", [p for p in (Path(app_dir) / "exports").glob("*")
                                    if p.is_file()]
                        if (Path(app_dir) / "exports").is_dir() else [])):
        items.append((key, sum(p.stat().st_size for p in paths), paths, 0))
    return items


def remove_files(paths, folder, cache_dir, app_dir):
    """Delete exactly these files - and only if each lies inside a folder that
    Mapará owns (hydrosheds/, the cache, exports/). Empty folders left behind
    inside those are removed too. Returns the number of files deleted."""
    owned = [managed_root(folder), Path(cache_dir), Path(app_dir) / "exports"]
    owned = [o.expanduser().resolve() for o in owned]
    n = 0
    for p in paths:
        p = Path(p)
        try:
            rp = p.resolve()
        except OSError:
            continue
        if not p.is_file() or not any(o in rp.parents for o in owned):
            continue
        p.unlink()
        n += 1
        parent = rp.parent
        while parent.is_dir() and not any(parent.iterdir()) and \
                any(o in parent.parents for o in owned):
            parent.rmdir()
            parent = parent.parent
    forget_scan()
    return n
