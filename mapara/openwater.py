"""Open water: the real surface of wide rivers, rias and lakes, from the JRC
Global Surface Water dataset (Pekel et al. 2016, Nature 540: 418-422).

The data come as 10° x 10° GeoTIFF blocks of 'water occurrence' (the % of
observations 1984-2021 in which each 30 m pixel was water). Each block is
downloaded once, reduced to about 110 m per pixel (plenty for a printed map)
and kept as a small file; the original is deleted.

Maps using this layer must credit: "Source: EC JRC/Google".
A mirror can be used by setting MAPARA_GSW_URL (the tests use a local folder).
"""
from __future__ import annotations

import math
import os
from pathlib import Path

import numpy as np

# A fixed release (folder VER5-0, dataset v1.4, observations 1984-2021), never
# the moving LATEST folder: a new release would otherwise bring blocks of
# another period while the record and the Methods text still said 1984-2021
# (1.0.0rc11, audit). VER5-0 and LATEST were dated alike when this changed. A new
# version is a decision, made together with the texts.
BASE = ("https://jeodpp.jrc.ec.europa.eu/ftp/jrc-opendata/GSWE/Aggregated/"
        "VER5-0/occurrence/tiles/")
CREDIT = "Source: EC JRC/Google"
CITATION = ("Pekel, J.-F., Cottam, A., Gorelick, N. & Belward, A. S. (2016) "
            "High-resolution mapping of global surface water and its long-term "
            "changes. Nature 540: 418-422.")
TILE_DEG = 10                 # the blocks are 10° x 10°
TILE_PX = 40000               # ... of 40000 x 40000 pixels (0.00025°)
NORTH, SOUTH = 80, -60        # the dataset covers 80°N to 60°S
TARGET_RES = 0.001            # kept resolution, about 110 m
PERMANENCE = (25, 50, 75)     # % of the time a pixel must be water


def base_url():
    return os.environ.get("MAPARA_GSW_URL", BASE).rstrip("/") + "/"


def tiles_for(extent):
    """[(name, (west, south, east, north))] of the blocks a map needs."""
    w, e, s, n = extent
    out = []
    for i in range(max(0, math.floor((NORTH - min(n, NORTH)) / TILE_DEG)),
                   math.ceil((NORTH - max(s, SOUTH)) / TILE_DEG)):
        top = NORTH - i * TILE_DEG
        for j in range(math.floor((w + 180) / TILE_DEG),
                       math.ceil((e + 180) / TILE_DEG)):
            left = -180 + (j % 36) * TILE_DEG
            name = f"occurrence-{i * TILE_PX:010d}-{(j % 36) * TILE_PX:010d}"
            out.append((name, (left, top - TILE_DEG, left + TILE_DEG, top)))
    return out


def folder(cache_dir):
    return Path(cache_dir) / "openwater"


def reduced_path(cache_dir, name):
    return folder(cache_dir) / f"{name}.npz"


def missing(extent, cache_dir):
    return [(n, b) for n, b in tiles_for(extent)
            if not (reduced_path(cache_dir, n).exists()
                    and _current(reduced_path(cache_dir, n)))]


def tile_size_mb(name):
    """Size announced by the server for one block, or None."""
    from .hydrosheds import AGENT, _opener
    import urllib.request
    u = base_url() + f"{name}.tif"
    if not u.startswith("http"):
        p = Path(urllib.request.url2pathname(u.split("file://", 1)[-1]))
        return p.stat().st_size / 1e6 if p.exists() else None
    try:
        req = urllib.request.Request(u, method="HEAD", headers=AGENT)
        with _opener().open(req, timeout=15) as r:
            n = r.headers.get("Content-Length")
            return int(n) / 1e6 if n else None
    except Exception:  # noqa: BLE001 - size is only informative
        return None


FORMAT = 2        # kept-block format: water share per threshold (v0.17)


def reduce_tile(tif, out, progress=None):
    """Keep, for each ~110 m cell, the share of the original 30 m pixels that
    are water at least 25 %, 50 % and 75 % of the time (0-255). The threshold
    is applied at the original resolution, so a narrow permanent channel is
    kept as a narrow share of its cell rather than averaged away. Pixels with
    no observation (values above 100) count as not water. Read in strips."""
    import rasterio
    from rasterio.windows import Window
    with rasterio.open(tif) as src:
        res = abs(src.transform.a)
        k = max(1, round(TARGET_RES / res))
        h, w = src.height // k * k, src.width // k * k
        rows_per = max(k, (4000 // k) * k)
        parts = {t: [] for t in PERMANENCE}
        for r0 in range(0, h, rows_per):
            nr = min(rows_per, h - r0)
            a = src.read(1, window=Window(0, r0, w, nr))
            valid = a <= 100
            for t in PERMANENCE:
                # the mask stays boolean (1 byte per pixel, not 4); the mean
                # is taken in float32 as before, so the result is the same
                wet = (a >= t) & valid
                share = wet.reshape(nr // k, k, w // k, k).mean(axis=(1, 3),
                                                                dtype="float32")
                parts[t].append(np.round(share * 255).astype("uint8"))
            if progress:
                progress(r0 + nr, h)
        west, north = src.transform.c, src.transform.f
    arrays = {f"p{t}": np.vstack(parts[t]) for t in PERMANENCE}
    tmp = out.with_name(out.name + ".tmp")
    with open(tmp, "wb") as fh:
        np.savez_compressed(fh, west=west, north=north, res=res * k,
                            format=FORMAT, **arrays)
    from .storage import replace_path
    replace_path(tmp, out)
    return out


def _current(path):
    """True if a kept block is in the current format (older blocks, which
    averaged before applying the threshold, are downloaded again)."""
    try:
        with np.load(path) as z:
            return int(z["format"]) >= FORMAT if "format" in z.files else False
    except Exception:  # noqa: BLE001 - damaged: download again
        return False


def download_tiles(names, cache_dir, progress=None):
    """Download (continuing partial downloads), reduce and keep each block.
    progress(stage, done, total): 'download' in MB over all blocks, then
    'prepare' in rows while reducing."""
    from .hydrosheds import _fetch, check_space
    from .storage import replace_path, try_unlink
    d = folder(cache_dir)
    d.mkdir(parents=True, exist_ok=True)
    sizes = {n: tile_size_mb(n) for n in names}
    total = sum(s for s in sizes.values() if s) or 0
    check_space(d, total / 1000 * 1.2 + 0.2, "the open-water blocks")
    before = 0.0
    for name in names:
        if reduced_path(cache_dir, name).exists() and \
                _current(reduced_path(cache_dir, name)):
            before += sizes.get(name) or 0
            continue
        part = d / f"{name}.part"
        u = base_url() + f"{name}.tif"
        _fetch(u, part, lambda dn, t, b=before: progress and progress(
            "download", b + dn / 1e6, total or (t / 1e6)))
        tif = d / f"{name}.tif"
        replace_path(part, tif)       # waits while an antivirus reads it
        reduce_tile(tif, reduced_path(cache_dir, name),
                    (lambda dn, t: progress("prepare", dn, t)) if progress else None)
        try_unlink(tif)
        before += sizes.get(name) or 0
    return [reduced_path(cache_dir, n) for n in names]


def mosaic(extent, cache_dir, permanence=50, target_res=None):
    """(water share 0-1, (west, east, south, north)) for the map area at about
    `target_res` degrees (the size of one pixel of the figure), or None if a
    block is missing. Only the part of each block inside the map is used, so
    memory stays proportional to the figure, not to the area."""
    blocks = tiles_for(extent)
    # missing blocks, and blocks kept by an older version (different format),
    # mean "not ready": the map is drawn without open water, never an error
    if not blocks or missing(extent, cache_dir):
        return None
    from .geo import file_id, memo
    t = min(PERMANENCE, key=lambda p: abs(p - int(permanence)))
    w, e, s, n = extent

    def load(p):
        with np.load(p) as z:
            return {"a": z[f"p{t}"], "west": float(z["west"]),
                    "north": float(z["north"]), "res": float(z["res"])}
    def blocks_iter():                       # one block in memory at a time
        for name, _ in blocks:
            yield memo("owtile", (file_id(reduced_path(cache_dir, name)), t), 1,
                       lambda p=reduced_path(cache_dir, name): load(p))
    first = next(blocks_iter())
    res = first["res"]
    del first                                # only one block in memory at a time
    per_block = int(round(TILE_DEG / res))                # cells along a block
    want = max(1, int((target_res or res) // res))        # cells per figure pixel
    # a factor that divides the block evenly, so blocks meet without seams
    f = max(d for d in range(1, want + 1) if per_block % d == 0)
    out_res = res * f
    x0 = math.floor(w / out_res + 1e-9) * out_res
    y1 = math.ceil(n / out_res - 1e-9) * out_res
    ncol = int(math.ceil((e - x0) / out_res - 1e-9))
    nrow = int(math.ceil((y1 - s) / out_res - 1e-9))
    out = np.zeros((nrow, ncol), "float32")
    for z in blocks_iter():
        a = z["a"]
        c0 = int(round((x0 - z["west"]) / res))      # block cell of output col 0
        r0 = int(round((z["north"] - y1) / res))     # block cell of output row 0
        j0 = max(0, -(c0 // f)) if c0 < 0 else 0
        i0 = max(0, -(r0 // f)) if r0 < 0 else 0
        j1 = min(ncol, (a.shape[1] - c0) // f)
        i1 = min(nrow, (a.shape[0] - r0) // f)
        if i0 >= i1 or j0 >= j1:
            continue
        part = a[r0 + i0 * f:r0 + i1 * f, c0 + j0 * f:c0 + j1 * f].astype("float32")
        part = part.reshape(i1 - i0, f, j1 - j0, f).mean(axis=(1, 3)) / 255
        np.maximum(out[i0:i1, j0:j1], part, out=out[i0:i1, j0:j1])
    return out, (x0, x0 + ncol * out_res, y1 - nrow * out_res, y1)


def _without_sea(share, box, data_dir, land_grid=None):
    """Remove the sea (which the JRC data also contain near the coast) from the
    open water. Nothing is done when the map has no sea.
    - With Copernicus relief: its own grid decides (land = elevation above
      0 m; Copernicus has no values over open sea). This is an elevation rule,
      not an independent coastline: land at or below 0 m counts as sea.
    - Otherwise: Natural Earth land outlines, plus a clean-up of water that is
      connected to the open sea within ~2 km of the coastline (where the
      generalised outline lies off the real coast)."""
    if land_grid is not None:
        land, (gw, ge, gs, gn) = land_grid
        if land.all():
            return share
        h, w_ = share.shape
        w, e, s, n = box
        lat = n - (np.arange(h) + 0.5) * (n - s) / h
        lon = w + (np.arange(w_) + 0.5) * (e - w) / w_
        r = np.clip(((gn - lat) / (gn - gs) * land.shape[0]).astype(int), 0,
                    land.shape[0] - 1)
        c = np.clip(((lon - gw) / (ge - gw) * land.shape[1]).astype(int), 0,
                    land.shape[1] - 1)
        return share * land[np.ix_(r, c)]
    if data_dir is None:
        return share
    land = _land_mask(share.shape, box, data_dir)
    if land.all():
        return share                                # no sea in this map
    share = share * land
    try:
        import scipy.ndimage as ndi
    except ImportError:                             # clean-up needs scipy
        return share
    w, e, s, n = box
    km_per_px = (e - w) / share.shape[1] * 111.0
    near_px = max(1.0, 2.0 / km_per_px)
    sea = land == 0
    lab, _ = ndi.label((share > 0.2) | sea)
    sea_ids = np.unique(lab[sea])
    connected = np.isin(lab, sea_ids[sea_ids > 0])
    near_coast = ndi.distance_transform_edt(land > 0) <= near_px
    share[connected & near_coast] = 0
    return share


def _land_mask(shape, box, data_dir):
    """1 on land, 0 at sea (Natural Earth land outlines), so the sea near the
    coast - which the JRC data also contain - is not painted as open water.
    Coastal lagoons inside the land outline are kept."""
    try:
        from rasterio.features import rasterize
        from rasterio.transform import from_bounds
        from .geo import natural_earth, read_geoms
        w, e, s, n = box
        land = read_geoms(natural_earth("land10", data_dir), (w - 1, s - 1, e + 1, n + 1))
        if not len(land):
            return np.zeros(shape, "float32")
        m = rasterize(((g, 1) for g in land), out_shape=shape,
                      transform=from_bounds(w, s, e, n, shape[1], shape[0]),
                      fill=0, dtype="uint8", all_touched=True)
        return m.astype("float32")
    except Exception as exc:  # noqa: BLE001 - no outlines: keep all water
        print(f"Land outlines not available for open water ({exc})")
        return np.ones(shape, "float32")


def draw_open_water(ax, extent, cache_dir, permanence, color, target_res=None,
                    data_dir=None, land_grid=None):
    """Fill the water surface in the river colour, above the river lines, so
    wide rivers and rias show their width and the straight flow lines
    crossing them disappear. Each figure pixel is shaded by the share of it
    that is water (at the chosen permanence), so edges are smooth."""
    from matplotlib.colors import to_rgb
    try:
        got = mosaic(extent, cache_dir, permanence, target_res)
    except Exception as exc:  # noqa: BLE001 - damaged block: map without it
        print(f"WARNING: open water could not be read ({exc}) - download it again "
              f"under 2 · Map → Water.")
        return False
    if got is None:
        print("WARNING: open water is switched on but not downloaded for this "
              "area yet (or was kept by an earlier version) - download it under "
              "2 · Map → Water.")
        return False
    share, (w, e, s, n) = got
    share = _without_sea(share, (w, e, s, n), data_dir, land_grid)
    rgba = np.zeros(share.shape + (4,), "uint8")
    rgba[..., :3] = np.round(np.array(to_rgb(color)) * 255).astype("uint8")
    rgba[..., 3] = np.round(np.clip(share * 1.6, 0, 1) * 255).astype("uint8")
    ax.imshow(rgba, extent=(w, e, s, n), origin="upper", zorder=2.2,
              interpolation="antialiased")
    print(f"Open water (JRC, at least {permanence}% of the time): "
          f"{(share >= 0.5).mean() * 100:.1f}% of the map")
    return True
