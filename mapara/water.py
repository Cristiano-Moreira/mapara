"""Rivers (HydroRIVERS), lakes (HydroLAKES / Natural Earth) and basins
(HydroBASINS). Large files are indexed once for fast reading."""
from __future__ import annotations


import math
import re
from pathlib import Path

import numpy as np

from .geo import file_id, memo, natural_earth, read_geoms, shapefile_complete

def find_rivers_file(path):
    """The HydroRIVERS shapefile in a folder (or the file itself), or None.
    Only files named HydroRIVERS... are accepted: any other shapefile in the
    folder (e.g. Natural Earth borders) must never be mistaken for rivers."""
    p = Path(path).expanduser()
    if p.is_file():
        return p if p.name.lower().startswith("hydrorivers") else None
    from .storage import prepared
    ready = [d for d, _ in prepared(p, "rivers")] if p.is_dir() else []
    if ready:
        return ready[0]
    from .storage import find_data
    hits = find_data(p, "HydroRIVERS*.shp") if p.is_dir() else []
    hits = [h for h in hits if ".partial" not in str(h) and shapefile_complete(h)]
    return hits[0] if hits else None


def shp_bounds(shp):
    """(west, south, east, north) from a shapefile's header (instant), or
    from the info of a prepared copy."""
    import struct
    if Path(shp).is_dir():
        from .storage import _info
        info = _info(shp)
        return tuple(info["bounds"]) if info else None
    try:
        with open(shp, "rb") as fh:
            head = fh.read(68)
        return struct.unpack("<4d", head[36:68])
    except (OSError, struct.error):
        return None


def by_overlap(files, box):
    """The files whose area overlaps the box, most overlap first. Used so that
    with several regions installed (e.g. South America and Africa) the data
    for the map's own area are used."""
    if box is None:
        return list(files)
    w, s, e, n = box
    scored = []
    for f in files:
        b = shp_bounds(f)
        if b is None:
            continue
        ow_ = max(0.0, min(e, b[2]) - max(w, b[0]))
        oh = max(0.0, min(n, b[3]) - max(s, b[1]))
        if ow_ * oh > 0 or (ow_ >= 0 and oh >= 0 and (e - w) * (n - s) == 0
                            and b[0] <= w <= b[2] and b[1] <= s <= b[3]):
            scored.append((ow_ * oh, f))
    return [f for _, f in sorted(scored, key=lambda t: -t[0])]


def rivers_files(path, extent):
    """All river data sets that cover part of the map, most coverage first:
    compact prepared copies (0.19+) and full HydroRIVERS shapefiles."""
    from .storage import prepared
    p = Path(path).expanduser()
    if p.is_file():
        return [p] if p.name.lower().startswith("hydrorivers") else []
    hits = [d for d, _ in prepared(p, "rivers")] if p.is_dir() else []
    have = {d.name.lower() for d in hits}
    from .storage import find_data
    for h in (find_data(p, "HydroRIVERS*.shp") if p.is_dir() else []):
        if ".partial" in str(h) or "prepared" in h.parts or not shapefile_complete(h):
            continue
        if h.stem.lower() not in have:
            hits.append(h)
    w, e, s, n = extent
    return by_overlap(hits, (w, s, e, n))


def map_area_km2(extent):
    w, e, s, n = extent
    return ((e - w) * 111.32 * math.cos(math.radians((s + n) / 2))
            * (n - s) * 110.57)


RIVER_CLASSES = (0, 100, 1000, 10000)     # drainage-area classes, km2
CHUNK = 200_000


def _savez(path, **arrays):
    """Write an .npz completely or not at all (temporary file, then rename),
    so a full disk or a crash never leaves a damaged index behind."""
    tmp = path.with_name(path.name + ".tmp")
    with open(tmp, "wb") as fh:
        np.savez(fh, **arrays)
    tmp.replace(path)


def _load_npz(path, rebuild):
    """Read an index; if it is damaged, delete it and build it again."""
    try:
        return dict(np.load(path, allow_pickle=True))
    except Exception:  # noqa: BLE001 - damaged: BadZipFile, EOFError, ...
        print(f"Index {path.name} was damaged - preparing it again.")
        path.unlink(missing_ok=True)
        rebuild()
        return dict(np.load(path, allow_pickle=True))


# ------------------------------------------------- indexes kept in the cache
# An index made from a full shapefile is kept on disk. It is named and checked
# by the identity of every part of the shapefile that matters (geometry,
# record index, attributes such as UPLAND_SKM or Lake_area, projection):
# full path, size and modification time in ns. A file of the same name in
# another folder, a file replaced within the same second or a change in the
# attributes only gives another index. Indexes without this identity (made
# before 0.19.19) are never used.
SHP_PARTS = (".shp", ".shx", ".dbf", ".prj", ".cpg")


def source_identity(shp):
    """What an index was made from: the identity of each shapefile part."""
    import json
    return json.dumps([list(file_id(Path(shp).with_suffix(ext)))
                       for ext in SHP_PARTS])


def _index_name(shp, ident):
    import hashlib
    return f"{Path(shp).stem}_{hashlib.sha256(ident.encode()).hexdigest()[:16]}"


def _same_file(entry, shp):
    """Was this index made from the shapefile at this path (any version), or is
    it an old index without identity for a file of this name?"""
    import json
    side = entry / "source.json" if entry.is_dir() else \
        entry.with_name(entry.name[:-4] + ".source.json")
    try:
        first = json.loads(side.read_text(encoding="utf-8"))[0][0]
    except Exception:  # noqa: BLE001 - no identity (old) or unreadable
        return True
    return first == file_id(shp)[0]


def _drop_old_indexes(root, shp, keep):
    """Remove the other indexes of this same file (older versions, or made
    before indexes carried an identity), so the cache does not grow. Indexes
    of other files, even with the same name elsewhere, are kept."""
    import shutil
    if not root.is_dir():
        return
    stem = Path(shp).stem
    for entry in root.iterdir():
        base = entry.name.split(".")[0]
        if base == keep or base.rsplit("_", 1)[0] != stem or \
                entry.name.endswith(".source.json"):
            continue
        if _same_file(entry, shp):
            if entry.is_dir():
                shutil.rmtree(entry, ignore_errors=True)
            else:
                entry.unlink(missing_ok=True)
                entry.with_name(entry.name[:-4] + ".source.json").unlink(missing_ok=True)


def identified_river_index(shp, cache_dir):
    """The kept index made from exactly this version of the file, or None."""
    ident = source_identity(shp)
    folder = Path(cache_dir) / "rivers_index" / _index_name(shp, ident)
    try:
        ok = (folder / "done").exists() and \
            (folder / "source.json").read_text(encoding="utf-8") == ident
    except OSError:
        ok = False
    return folder if ok else None


def river_index(shp, cache_dir, progress=None):
    """Split HydroRIVERS once into drainage-area classes with bounding boxes,
    so any later area/detail is read in seconds instead of scanning the file."""
    import shutil
    shp = Path(shp)
    found = identified_river_index(shp, cache_dir)
    if found is not None:
        return found
    ident = source_identity(shp)
    root = Path(cache_dir) / "rivers_index"
    folder = root / _index_name(shp, ident)
    shutil.rmtree(folder, ignore_errors=True)          # incomplete or not ours
    build_river_classes(shp, folder, progress)
    if source_identity(shp) != ident:
        shutil.rmtree(folder, ignore_errors=True)
        raise RuntimeError(f"{shp.name} changed while it was being prepared; "
                           f"draw the map again")
    (folder / "source.json").write_text(ident, encoding="utf-8")
    (folder / "done").touch()
    _drop_old_indexes(root, shp, folder.name)
    return folder


def build_river_classes(shp, folder, progress=None):
    """Write HydroRIVERS split by drainage-area class (with bounding boxes)
    into `folder`: what the maps read."""
    import pyogrio
    import pyogrio.raw
    import shapely
    folder = Path(folder)
    print(f"Preparing {shp.name} for fast reading (once, a few minutes)...")
    n = pyogrio.read_info(str(shp))["features"]
    parts = {k: {"xy": [], "cnt": [], "bbox": [], "area": []}
             for k in range(len(RIVER_CLASSES))}
    for start in range(0, n, CHUNK):
        res = pyogrio.raw.read(str(shp), columns=["UPLAND_SKM"],
                               skip_features=start, max_features=CHUNK)
        geoms = shapely.from_wkb(res[-2])
        area = np.asarray(res[-1][0], dtype="float64")
        coords, idx = shapely.get_coordinates(geoms, return_index=True)
        cnt = np.bincount(idx, minlength=len(geoms))
        bounds = shapely.bounds(geoms)
        cls = np.clip(np.searchsorted(RIVER_CLASSES, area, side="right") - 1,
                      0, len(RIVER_CLASSES) - 1)
        for k in parts:
            m = cls == k
            parts[k]["xy"].append(coords[m[idx]].astype("float32"))
            parts[k]["cnt"].append(cnt[m])
            parts[k]["bbox"].append(bounds[m].astype("float32"))
            parts[k]["area"].append(area[m].astype("float32"))
        print(f"  {min(start + CHUNK, n)}/{n} reaches")
        if progress:
            progress(min(start + CHUNK, n), n)
    folder.mkdir(parents=True, exist_ok=True)
    for k, d in parts.items():
        cnt = np.concatenate(d["cnt"]) if d["cnt"] else np.zeros(0, int)
        _savez(folder / f"class_{k}.npz",
                 xy=np.concatenate(d["xy"]) if d["xy"] else np.zeros((0, 2), "f4"),
                 off=np.concatenate([[0], np.cumsum(cnt)]).astype("int64"),
                 bbox=np.concatenate(d["bbox"]) if d["bbox"] else np.zeros((0, 4), "f4"),
                 area=np.concatenate(d["area"]) if d["area"] else np.zeros(0, "f4"))
    return folder


def _redo_rivers(folder, shp, cache_dir):
    import shutil
    shutil.rmtree(folder, ignore_errors=True)
    river_index(shp, cache_dir)


def load_rivers(path, extent, min_upland, cache_dir, tolerance=0.0):
    """Reaches in the extent draining >= min_upland km2, simplified to the
    given tolerance (degrees; about half a printed pixel)."""
    shps = rivers_files(path, extent)
    if not shps:
        if find_rivers_file(path) is None:
            print("WARNING: rivers are switched on but no HydroRIVERS file was "
                  "found - the map is drawn without rivers (download it under "
                  "Data folder).")
        else:
            print("WARNING: the HydroRIVERS region(s) on this computer do not cover "
                  "this map - download the region of the map in 4 · Data.")
        return [], np.zeros(0)
    if len(shps) == 1:
        return _load_rivers_one(shps[0], extent, min_upland, cache_dir, tolerance)
    lines, areas = [], []
    for shp in shps:              # a map across two regions uses both
        ln, ar = _load_rivers_one(shp, extent, min_upland, cache_dir, tolerance)
        lines += list(ln)
        areas.append(ar)
    return lines, np.concatenate(areas) if areas else np.zeros(0)


def _load_rivers_one(shp, extent, min_upland, cache_dir, tolerance):
    import shapely
    print(f"Rivers from {Path(shp).name}")
    folder = Path(shp) if Path(shp).is_dir() else river_index(shp, cache_dir)
    # each class file's identity is part of the key: prepared again or
    # replaced, the rivers are read again
    key = (str(folder), tuple(file_id(folder / f"class_{k}.npz")
                              for k in range(len(RIVER_CLASSES))),
           tuple(extent), float(min_upland), round(tolerance, 9))

    def make():
        w, e, s, n = extent
        lines, areas = [], []
        for k, lo in enumerate(RIVER_CLASSES):
            hi = RIVER_CLASSES[k + 1] if k + 1 < len(RIVER_CLASSES) else np.inf
            if hi <= min_upland:
                continue
            d = memo("rivcls", (file_id(folder / f"class_{k}.npz"), k), 4,
                     lambda k=k: _load_npz(folder / f"class_{k}.npz",
                                           lambda: _redo_rivers(folder, shp,
                                                                cache_dir)))
            b = d["bbox"]
            sel = np.flatnonzero((d["area"] >= min_upland) & (b[:, 2] >= w)
                                 & (b[:, 0] <= e) & (b[:, 3] >= s) & (b[:, 1] <= n))
            off, xy = d["off"], d["xy"]
            lines += [xy[off[i]:off[i + 1]] for i in sel]
            areas.append(d["area"][sel])
        area = np.concatenate(areas) if areas else np.zeros(0)
        if tolerance > 0 and lines:
            geoms = shapely.simplify(
                shapely.linestrings(np.concatenate(lines),
                                    indices=np.repeat(np.arange(len(lines)),
                                                      [len(l) for l in lines])),
                tolerance, preserve_topology=False)
            coords, idx = shapely.get_coordinates(geoms, return_index=True)
            lines = np.split(coords, np.flatnonzero(np.diff(idx)) + 1)
        return lines, area
    return memo("rivers", key, 4, make)


FLAT_WATER_MIN_KM2 = 5.0       # a flat patch smaller than this is not water
FLAT_WATER_KEEP_UPLAND = 10000  # km2: main channels do run through the water
FLAT_WATER_MIN_LINES = 3        # fewer crossings than this are not worth a notice


def flat_water_mask(grid, min_km2=FLAT_WATER_MIN_KM2):
    """Wide rivers and lakes in a Copernicus relief grid. Copernicus flattens
    water surfaces to one exact height (the lower Tapajós is 4 m everywhere),
    while land, even very flat land, varies from cell to cell. A cell is water
    when it and its 8 neighbours have the same height, inside a patch of at
    least min_km2. Sea (no data or 0 m) is left out."""
    from scipy import ndimage as ndi
    z = np.asarray(grid.data, dtype="float64")
    land = np.isfinite(z) & (z > 0)
    if not land.any():
        return None
    zz = np.where(land, z, -1e9)
    flat = (ndi.maximum_filter(zz, 3) == ndi.minimum_filter(zz, 3)) & land
    lab, n = ndi.label(flat, structure=np.ones((3, 3)))
    if n == 0:
        return None
    lat = math.radians((grid.north + grid.south) / 2)
    cell_km2 = (grid.res * 111.32) * (grid.res * 111.32 * math.cos(lat))
    sizes = np.bincount(lab.ravel())
    keep = sizes * cell_km2 >= min_km2
    keep[0] = False
    mask = keep[lab]
    return mask if mask.any() else None


def _straight(xy, step):
    """True for a run longer than two grid cells lying on one straight line
    (within a tenth of a cell). Over flat water the routing that made
    HydroRIVERS has no slope to follow and draws such ruler-straight runs,
    while channels traced over real terrain bend. Used only to count lines
    for the notice; no line is changed."""
    d = xy[-1] - xy[0]
    length = math.hypot(d[0], d[1])
    if length < 2 * step:
        return False
    off = np.abs(d[0] * (xy[:, 1] - xy[0, 1]) - d[1] * (xy[:, 0] - xy[0, 0])) / length
    return bool(off.max() <= 0.1 * step)


def straight_lines_over_water(lines, area, grid, keep_upland=FLAT_WATER_KEEP_UPLAND):
    """How many small rivers cross a wide river or lake in a straight line.

    HydroRIVERS was computed from the terrain, and on a flat water surface
    there is no slope to follow, so the computed course of each small
    tributary runs straight across the water to the main channel (seen on the
    lower Tapajós as rows of parallel lines). Nothing is changed: the lines
    are drawn as they are in HydroRIVERS, and this count only decides whether
    the map gets a notice suggesting the open water layer."""
    mask = flat_water_mask(grid) if grid is not None else None
    if mask is None or not len(lines):
        return 0
    nrows, ncols = mask.shape
    step = grid.res
    found = 0
    for xy, up in zip(lines, area):
        if up >= keep_upland or len(xy) < 2:
            continue
        # points along the line at the grid's spacing, so a long straight
        # segment is tested along its whole length, not only at its ends
        seg = np.diff(xy, axis=0)
        n = np.maximum(1, np.ceil(np.hypot(seg[:, 0], seg[:, 1]) / step).astype(int))
        t = np.concatenate([np.arange(k) / k for k in n])
        i0 = np.repeat(np.arange(len(seg)), n)
        pts = np.vstack([xy[i0] + seg[i0] * t[:, None], xy[-1:]])
        # points outside the grid (the map) are never water: a reach that
        # only passes the map over land must not borrow the water of the cell
        # at the map's edge (found in review of 0.19.11)
        c = np.floor((pts[:, 0] - grid.west) / step).astype(int)
        r = np.floor((grid.north - pts[:, 1]) / step).astype(int)
        inside = (c >= 0) & (c < ncols) & (r >= 0) & (r < nrows)
        hit = np.zeros(len(pts), dtype=bool)
        hit[inside] = mask[r[inside], c[inside]]
        wet = np.flatnonzero(hit)
        if len(wet) < 3:
            continue
        runs = np.split(wet, np.flatnonzero(np.diff(wet) > 1) + 1)
        if any(len(r) >= 3 and _straight(pts[r], step) for r in runs):
            found += 1
    return found


def clip_rivers_to_land(lines, area, land):
    """The river reaches cut where the map shows sea (1.0.0, lower Xingu and
    Amazon mouth). HydroRIVERS has its own coastline, which agrees neither with
    Natural Earth nor with the 0 m of the relief; where they differ (wide
    estuaries above all) the lines used to cross the painted sea. land is
    (bool array, (west, east, south, north)) or None (nothing is cut). Each
    reach is followed in steps of half a mask pixel and kept only along its
    runs over land; a reach split by sea becomes several pieces, each with the
    reach's drainage area. The river data themselves are not changed."""
    if land is None or not len(lines):
        return lines, area
    mask, (w, e, s, n) = land
    if mask.all():
        return lines, area
    h, wd = mask.shape
    px, py = (e - w) / wd, (n - s) / h
    step = 0.5 * min(px, py)
    pts, ids, orig = [], [], []
    for i, ln in enumerate(lines):
        ln = np.asarray(ln, dtype="float64")
        if len(ln) < 2:
            continue
        seg = np.hypot(*np.diff(ln, axis=0).T)
        k = np.maximum(1, np.ceil(seg / step).astype(int))
        if k.max() > 1:             # densify long segments (crossing an estuary)
            t = np.concatenate([np.arange(m) / m for m in k])
            j = np.repeat(np.arange(len(seg)), k)
            ln = np.vstack([ln[j] + (ln[j + 1] - ln[j]) * t[:, None], ln[-1:]])
            o = np.r_[t == 0, True]
        else:
            o = np.ones(len(ln), bool)
        pts.append(ln)
        ids.append(np.full(len(ln), i))
        orig.append(o)
    if not pts:
        return lines, area
    p = np.vstack(pts)
    ids = np.concatenate(ids)
    orig = np.concatenate(orig)
    r = np.clip(((n - p[:, 1]) / py).astype(int), 0, h - 1)
    c = np.clip(((p[:, 0] - w) / px).astype(int), 0, wd - 1)
    on = mask[r, c]
    if on.all():
        return lines, area
    # runs of consecutive points of the same reach on the same side
    brk = np.flatnonzero((ids[1:] != ids[:-1]) | (on[1:] != on[:-1])) + 1
    out, out_a = [], []
    for a_, b_ in zip(np.r_[0, brk], np.r_[brk, len(p)]):
        if on[a_] and b_ - a_ >= 2:
            keep = orig[a_:b_].copy()           # the reach's own vertices,
            keep[0] = keep[-1] = True           # plus where it meets the sea
            out.append(p[a_:b_][keep])
            out_a.append(area[ids[a_]])
    return out, np.asarray(out_a, dtype=np.asarray(area).dtype)


def draw_rivers(ax, lines, area, min_upland, width_range, color, alpha):
    from matplotlib.collections import LineCollection
    if len(lines) == 0:
        print("No river reaches in this extent above the size threshold.")
        return
    a_max = max(float(area.max()), min_upland * 10)
    t = np.log(np.maximum(area, min_upland) / min_upland) / math.log(a_max / min_upland)
    wmin, wmax = width_range
    widths = wmin + (wmax - wmin) * np.clip(t, 0, 1)
    order = np.argsort(area)  # small rivers first, big ones drawn on top
    lc = LineCollection([lines[i] for i in order], linewidths=widths[order],
                        colors=color, alpha=alpha, capstyle="round",
                        joinstyle="round", zorder=2)
    ax.add_collection(lc)
    print(f"Drew {len(lines)} river reaches")



def _find_lakes_file(source):
    """The HydroLAKES shapefile in a folder (or the file itself), or None."""
    p = Path(source).expanduser()
    if p.is_file():
        return p if p.name.lower().startswith("hydrolakes") else None
    from .storage import prepared
    ready = [d for d, _ in prepared(p, "lakes")] if p.is_dir() else []
    if ready:
        return ready[0]
    from .storage import find_data
    hits = find_data(p, "HydroLAKES*.shp") if p.is_dir() else []
    hits = [h for h in hits if ".partial" not in str(h) and shapefile_complete(h)]
    return hits[0] if hits else None


def lakes_index(shp, cache_dir, progress=None):
    """All HydroLAKES lakes >= 1 km2 with bounding boxes, prepared once."""
    import pyogrio
    import pyogrio.raw
    import shapely
    shp = Path(shp)
    ident = source_identity(shp)
    root = Path(cache_dir) / "lakes_index"
    f = root / (_index_name(shp, ident) + ".npz")
    side = f.with_name(f.name[:-4] + ".source.json")
    try:
        ok = f.exists() and side.read_text(encoding="utf-8") == ident
    except OSError:
        ok = False
    if not ok:
        f.unlink(missing_ok=True)
        print(f"Preparing {shp.name} for fast reading (once, a few minutes)...")
        n = pyogrio.read_info(str(shp))["features"]
        wkb, bbox, area = [], [], []
        for start in range(0, n, CHUNK):
            res = pyogrio.raw.read(str(shp), columns=["Lake_area"],
                                   skip_features=start, max_features=CHUNK)
            a = np.asarray(res[-1][0], dtype="float64")
            m = a >= 1.0
            g = shapely.from_wkb(res[-2][m])
            wkb.append(np.array(shapely.to_wkb(g), dtype=object))
            bbox.append(shapely.bounds(g).astype("float32"))
            area.append(a[m].astype("float32"))
            if progress:
                progress(min(start + CHUNK, n), n)
        if source_identity(shp) != ident:
            raise RuntimeError(f"{shp.name} changed while it was being prepared; "
                               f"draw the map again")
        f.parent.mkdir(parents=True, exist_ok=True)
        side.unlink(missing_ok=True)
        _savez(f, wkb=np.concatenate(wkb), bbox=np.concatenate(bbox),
               area=np.concatenate(area))
        side.write_text(ident, encoding="utf-8")       # written last: complete
        _drop_old_indexes(root, shp, f.name[:-4])
    return f


def load_lakes(source, extent, min_area, data_dir, cache_dir):
    """Lake/reservoir polygons: 'naturalearth' or a HydroLAKES shapefile/folder."""
    return load_lakes_used(source, extent, min_area, data_dir, cache_dir)[0]


def load_lakes_used(source, extent, min_area, data_dir, cache_dir):
    """(polygons, what was actually loaded): the second item is
    {'loaded': bool, 'files': [...]} - 'loaded' means the data were available
    for this map (even if no lake is large enough to be drawn)."""
    import pyogrio.raw
    import shapely
    w, e, s, n = extent
    if source == "naturalearth":
        g = read_geoms(natural_earth("lakes", data_dir), (w, s, e, n))
        print(f"Lakes: {len(g)} Natural Earth polygons")
        return g, {"loaded": True, "files": ["ne_10m_lakes"]}
    from .storage import prepared
    ready = [(d, i) for d, i in (prepared(source, "lakes")
                                 if Path(str(source)).expanduser().is_dir() else [])
             if i["bounds"][2] >= w and i["bounds"][0] <= e
             and i["bounds"][3] >= s and i["bounds"][1] <= n]
    if ready:                          # compact copies hold every lake (>= 10 ha)
        parts = []
        for d, _ in ready:
            z = memo("lakeprep", file_id(d / "lakes.npz"), 2, lambda d=d: dict(
                np.load(d / "lakes.npz", allow_pickle=True)))
            b = z["bbox"]
            sel = np.flatnonzero((z["area"] >= min_area) & (b[:, 2] >= w)
                                 & (b[:, 0] <= e) & (b[:, 3] >= s) & (b[:, 1] <= n))
            parts.append(shapely.from_wkb(z["wkb"][sel]))
        g = np.concatenate(parts) if parts else shapely.from_wkb(
            np.array([], dtype=object))
        print(f"Lakes: {len(g)} polygons >= {min_area:g} km2 "
              f"({', '.join(d.name for d, _ in ready)})")
        return g, {"loaded": True, "files": [d.name for d, _ in ready]}
    shp = _find_lakes_file(source)
    if shp is not None and shp.is_dir():
        shp = None                  # prepared copies exist but not for this map
    if shp is None:
        print("WARNING: detailed lakes are switched on but no HydroLAKES data "
              "cover this map - the map is drawn without them (download them "
              "next to the lakes option).")
        return shapely.from_wkb(np.array([], dtype=object)), {"loaded": False,
                                                              "files": []}
    if min_area < 1.0:   # below the index threshold: read the file directly
        res = pyogrio.raw.read(str(shp), columns=["Lake_area"], bbox=(w, s, e, n),
                               where=f"Lake_area >= {min_area}")
        g = shapely.from_wkb(res[-2])
    else:
        f = lakes_index(shp, cache_dir)
        d = memo("lakeidx", file_id(f), 1,
                 lambda: _load_npz(f, lambda: lakes_index(shp, cache_dir)))
        b = d["bbox"]
        sel = np.flatnonzero((d["area"] >= min_area) & (b[:, 2] >= w)
                             & (b[:, 0] <= e) & (b[:, 3] >= s) & (b[:, 1] <= n))
        g = shapely.from_wkb(d["wkb"][sel])
    print(f"Lakes: {len(g)} polygons >= {min_area:g} km2")
    return g, {"loaded": True, "files": [Path(shp).name]}


# ------------------------------------------------------------------ basins
def find_basins_file(path, level, box=None):
    """Locate the HydroBASINS shapefile for a level: unzipped or still zipped.
    With several regions installed, the one covering `box` is chosen."""
    import zipfile
    p = Path(path).expanduser()
    if p.is_file() and p.suffix.lower() == ".shp":
        return p
    pat = re.compile(rf"hybas.*lev{level:02d}.*\.shp$", re.IGNORECASE)
    root = p if p.is_dir() else p.parent
    from .storage import data_files
    hits = sorted(f for f in data_files(root) if pat.search(f.name)
                  and ".partial" not in str(f))
    if hits:
        covering = by_overlap(hits, box) if box else hits
        if covering:
            return covering[0]
        print("WARNING: the HydroBASINS region(s) on this computer do not cover "
              "the points - download the region of the map in 4 · Data.")
        return None
    zips = [p] if p.suffix.lower() == ".zip" else sorted(
        f for f in data_files(root) if f.suffix.lower() == ".zip"
        and "hybas" in f.name.lower())
    for z in zips:
        with zipfile.ZipFile(z) as zf:
            inner = next((n for n in zf.namelist() if pat.search(n)), None)
        if inner:
            print(f"Reading HydroBASINS directly from {z.name}")
            return f"/vsizip/{z.resolve().as_posix()}/{inner}"
    seen = sorted({f.name for f in data_files(root) if "hybas" in f.name.lower()})
    msg = f"No HydroBASINS level {level} shapefile found in {root.resolve()}."
    if seen:
        msg += ("\nFiles with 'hybas' in the name that I did find:\n  "
                + "\n  ".join(seen[:15])
                + "\nIf these end in .gdb, the geodatabase version was downloaded;"
                  " please download the shapefile version instead.")
    else:
        msg += "\nNo file with 'hybas' in its name is in this folder or below it."
    print("WARNING: " + msg.replace("\n", " "))
    return None


_NO_INDEX = set()     # shapefiles whose spatial index cannot be used


def _read_bbox(shp, columns, bbox):
    """Read the features of a shapefile inside a box. Some copies of
    HydroBASINS come with an ESRI spatial index (.sbn) that GDAL cannot read
    ('Invalid node descriptor size in .sbn'); then the whole file is read
    without the index and the box is applied here instead."""
    import os
    import pyogrio
    import pyogrio.raw
    import shapely
    if str(shp) not in _NO_INDEX:
        # GDAL would also print the index problem in the terminal: keep quiet
        pyogrio.set_gdal_config_options({"CPL_LOG": os.devnull})
        try:
            return pyogrio.raw.read(str(shp), columns=columns, bbox=bbox)
        except Exception as exc:  # noqa: BLE001 - index problem: read without it
            _NO_INDEX.add(str(shp))           # don't try the index again
            print(f"Note: the spatial index next to {Path(shp).name} could not "
                  f"be used ({str(exc).splitlines()[0]}); reading the file "
                  f"without it.")
        finally:
            pyogrio.set_gdal_config_options({"CPL_LOG": None})
    res = memo("shpall", (file_id(shp), tuple(columns)), 2,
               lambda: pyogrio.raw.read(str(shp), columns=columns))
    geoms = shapely.from_wkb(res[-2])
    keep = shapely.intersects(geoms, shapely.box(*bbox))
    return (*res[:-2], res[-2][keep], [f[keep] for f in res[-1]])


def basins_for_points(path, level, pts, ids=None):
    """Union of the HydroBASINS polygons that contain the points (or given IDs)."""
    import pyogrio.raw
    import shapely
    box = None
    if pts:
        lo = [q[0] for q in pts]
        la = [q[1] for q in pts]
        box = (min(lo), min(la), max(lo), max(la))
    shp = find_basins_file(path, level, box)
    if shp is None:
        return None
    if ids:
        where = "HYBAS_ID IN (" + ",".join(str(int(i)) for i in ids) + ")"
        res = pyogrio.raw.read(str(shp), columns=["HYBAS_ID"], where=where)
        geoms = shapely.from_wkb(res[-2])
        found = [int(v) for v in res[-1][0]]
    else:
        if not pts:
            print("Basins: no points on the map, so no basin to highlight.")
            return None
        lons = np.array([q[0] for q in pts])
        lats = np.array([q[1] for q in pts])
        bbox = (lons.min(), lats.min(), lons.max(), lats.max())
        res = _read_bbox(shp, ["HYBAS_ID"], bbox)
        cand = shapely.from_wkb(res[-2])
        keep = [i for i, g in enumerate(cand)
                if shapely.contains_xy(g, lons, lats).any()]
        geoms = cand[keep]
        found = [int(res[-1][0][i]) for i in keep]
    print(f"Basins (HydroBASINS level {level}): highlighting HYBAS_ID "
          + ", ".join(map(str, found)))
    if len(geoms) == 0:
        return None
    return shapely.union_all(shapely.simplify(geoms, 0.01))
