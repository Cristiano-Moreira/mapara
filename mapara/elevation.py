"""Relief data: Copernicus GLO-90 in 1° tiles (land) and ETOPO 2022 in 15°
blocks (land and sea floor), kept on disk and fetched in parallel."""
from __future__ import annotations

import math
import os
from pathlib import Path

import numpy as np
import rasterio
import rasterio.windows
from rasterio.enums import Resampling
from rasterio.errors import RasterioIOError

from .geo import GDAL_ENV, Grid, _download, file_id, file_sha256, memo

COPERNICUS_URL = ("/vsicurl/https://copernicus-dem-90m.s3.amazonaws.com/"
                  "{name}/{name}.tif")

ELEV_LEVELS = (3, 6, 12, 24, 48, 96)        # cached resolutions, arc-seconds
COPERNICUS_URL = os.environ.get("MAPARA_COPERNICUS_URL", COPERNICUS_URL)
ETOPO_BASE = ("https://www.ngdc.noaa.gov/mgg/global/relief/ETOPO2022/data/15s/"
              "15s_surface_elev_gtif/")
ETOPO_BASE = os.environ.get("MAPARA_ETOPO_URL", ETOPO_BASE)
ETOPO_AUTO_DEG = 12.0   # maps wider or taller than this use ETOPO in "auto"
WORKERS = 12


def _save_tile(path, arr):
    path.parent.mkdir(parents=True, exist_ok=True)
    out = np.where(np.isnan(arr), -32768, np.round(arr)).astype("int16")
    tmp = path.with_suffix(".tmp.npy")
    np.save(tmp, out)
    from .storage import replace_path
    replace_path(tmp, path, wait=15)


def _load_tile(path):
    a = np.load(path).astype("float32")
    a[a == -32768] = np.nan
    return a


def _block_mean(a, f):
    import warnings
    n0, n1 = a.shape[0] // f, a.shape[1] // f
    b = a[:n0 * f, :n1 * f].reshape(n0, f, n1, f)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)
        return np.nanmean(b, axis=(1, 3)).astype("float32")


def copernicus_tiles(west, east, south, north):
    for lat in range(math.floor(south), math.ceil(north)):
        for lon in range(math.floor(west), math.ceil(east)):
            ns = "N" if lat >= 0 else "S"
            ew = "E" if lon >= 0 else "W"
            yield (f"Copernicus_DSM_COG_30_{ns}{abs(lat):02d}_00_"
                   f"{ew}{abs(lon):03d}_00_DEM", lat, lon)


def _touch(path):
    from .storage import touch
    touch(path)


def _cop_tile(name, lat0, lon0, level, tile_dir, url_template):
    """One 1°x1° Copernicus tile at a cached resolution level (None = sea)."""
    path = tile_dir / f"L{level:02d}" / f"{name}.npy"
    missing = tile_dir / "missing" / name
    if missing.exists():
        return None
    if path.exists():
        _touch(path)                    # just used: kept by the cache limit
        try:
            return _load_tile(path)
        except Exception:  # noqa: BLE001 - damaged tile: rebuild it below
            print(f"Relief tile {path.name} was damaged - rebuilding it")
            path.unlink(missing_ok=True)
    # derive from a finer level already on disk instead of downloading
    for fl in sorted((l for l in ELEV_LEVELS if l < level and level % l == 0),
                     reverse=True):
        fp = tile_dir / f"L{fl:02d}" / f"{name}.npy"
        if fp.exists():
            _touch(fp)
            try:
                arr = _block_mean(_load_tile(fp), level // fl)
            except Exception:  # noqa: BLE001 - damaged: skip it, read the source
                fp.unlink(missing_ok=True)
                continue
            _save_tile(path, arr)
            return arr
    g = Grid(lon0, lon0 + 1, lat0, lat0 + 1, level / 3600)
    try:
        with rasterio.Env(**GDAL_ENV):
            with rasterio.open(url_template.format(name=name)) as src:
                g.paste(src)
    except RasterioIOError as exc:
        msg = str(exc).lower()
        # only a tile that does not exist is sea; any other error (a dropped
        # connection, a damaged answer) is never remembered as sea
        if any(k in msg for k in ("404", "not exist", "no such file")):
            missing.parent.mkdir(parents=True, exist_ok=True)
            missing.touch()
            return None
        raise ReliefUnavailable(f"Copernicus tile {name} could not be read "
                                f"({str(exc).splitlines()[0]})") from exc
    _save_tile(path, g.data)
    return g.data


def copernicus_grid(extent, res, cache_dir, url_template=COPERNICUS_URL):
    from concurrent.futures import ThreadPoolExecutor, as_completed
    west, east, south, north = extent
    level = max([l for l in ELEV_LEVELS if l <= res * 3600 + 1e-9] or [3])
    tile_dir = Path(cache_dir) / "copernicus"
    tiles = list(copernicus_tiles(west, east, south, north))
    todo = [t for t in tiles
            if not (tile_dir / f"L{level:02d}" / f"{t[0]}.npy").exists()
            and not (tile_dir / "missing" / t[0]).exists()]
    if todo:
        print(f"Elevation (Copernicus): {len(todo)} of {len(tiles)} tiles to prepare "
              f"at {level}\" ...")
    results, done = {}, 0
    with ThreadPoolExecutor(max_workers=WORKERS) as ex:
        futs = {ex.submit(_cop_tile, n, la, lo, level, tile_dir, url_template):
                (n, la, lo) for n, la, lo in tiles}
        for f in as_completed(futs):
            results[futs[f]] = f.result()
            done += 1
            if todo and (done % max(1, len(tiles) // 10) == 0):
                print(f"  {done}/{len(tiles)} tiles")
    grid = Grid(*extent, res)
    for (name, la, lo), arr in results.items():
        if arr is not None:
            _paste_array(grid, arr, lo, la + 1, level / 3600)
    return grid


def _paste_array(grid, arr, west0, north0, ares):
    from rasterio.io import MemoryFile
    from rasterio.transform import from_origin
    prof = dict(driver="GTiff", height=arr.shape[0], width=arr.shape[1], count=1,
                dtype="float32", crs="EPSG:4326", nodata=np.nan,
                transform=from_origin(west0, north0, ares, ares))
    with MemoryFile() as mf:
        with mf.open(**prof) as dst:
            dst.write(arr.astype("float32"), 1)
        with mf.open() as src:
            grid.paste(src)


def _resample(mos, west0, north0, mres, extent, res):
    from rasterio.io import MemoryFile
    from rasterio.transform import from_origin
    grid = Grid(*extent, res)
    prof = dict(driver="GTiff", height=mos.shape[0], width=mos.shape[1], count=1,
                dtype="float32", crs="EPSG:4326", nodata=np.nan,
                transform=from_origin(west0, north0, mres, mres))
    with MemoryFile() as mf:
        with mf.open(**prof) as dst:
            dst.write(mos, 1)
        with mf.open() as src:
            grid.paste(src)
    return grid


def etopo_tiles(west, east, south, north):
    top = math.ceil(north / 15) * 15
    while top > south:
        left = math.floor(west / 15) * 15
        while left < east:
            name = (f"{'N' if top >= 0 else 'S'}{abs(top):02d}"
                    f"{'E' if left >= 0 else 'W'}{abs(left):03d}")
            yield f"ETOPO_2022_v1_15s_{name}_surface.tif"
            left += 15
        top -= 15




class ReliefUnavailable(RuntimeError):
    """The relief could not be obtained (download or damaged file)."""


def _readable_tif(path):
    """True if every block of a GeoTIFF can be read (a file cut short fails)."""
    try:
        with rasterio.Env(**GDAL_ENV), rasterio.open(path) as src:
            step = 512
            for r0 in range(0, src.height, step):
                src.read(1, window=rasterio.windows.Window(0, r0, src.width,
                                                           min(step, src.height - r0)))
        return True
    except Exception:  # noqa: BLE001
        return False


def _etopo_block(folder, nm):
    """One ETOPO block, checked once after download (a '.ok' mark), and
    downloaded again if a block already here turns out to be damaged."""
    f, ok = folder / nm, folder / (nm + ".ok")
    if f.exists() and ok.exists():
        return f
    if f.exists() and _readable_tif(f):          # from an earlier version
        ok.touch()
        return f
    f.unlink(missing_ok=True)
    try:
        _download(ETOPO_BASE + nm, f, validate=_readable_tif)
    except Exception as exc:  # noqa: BLE001
        raise ReliefUnavailable(f"ETOPO block {nm}: {exc}") from exc
    ok.touch()
    return f


def etopo_grid(extent, res, cache_dir):
    """ETOPO 2022 (15", land + sea floor): 15°x15° files downloaded once."""
    from concurrent.futures import ThreadPoolExecutor
    folder = Path(cache_dir) / "etopo"
    names = list(etopo_tiles(*extent))
    todo = [nm for nm in names if not (folder / (nm + ".ok")).exists()]
    if todo:
        print(f"Elevation (ETOPO 2022): getting {len(todo)} file(s) of 10-35 MB "
              f"each, once (checked after download)...")
        with ThreadPoolExecutor(max_workers=6) as ex:
            list(ex.map(lambda nm: _etopo_block(folder, nm), todo))
    grid = Grid(*extent, res)
    with rasterio.Env(**GDAL_ENV):
        for nm in names:
            _touch(folder / nm)
            try:
                with rasterio.open(folder / nm) as src:
                    grid.paste(src)
            except RasterioIOError:
                # damaged since it was checked: remove, get it again, once
                print(f"ETOPO block {nm} was damaged - downloading it again")
                (folder / nm).unlink(missing_ok=True)
                (folder / (nm + ".ok")).unlink(missing_ok=True)
                with rasterio.open(_etopo_block(folder, nm)) as src:
                    grid.paste(src)
    return grid


_CLEANED = set()


def cleanup_old_cache(cache_dir):
    """Remove per-area files left by versions before 0.7 (they can be large
    and are no longer used)."""
    cache_dir = Path(cache_dir)
    if str(cache_dir) in _CLEANED or not cache_dir.exists():
        return
    _CLEANED.add(str(cache_dir))
    freed = 0
    for pat in ("dem_*.npy", "rivers_*.npz", "lakes_*.npy"):
        for f in cache_dir.glob(pat):
            freed += f.stat().st_size
            f.unlink(missing_ok=True)
    if freed:
        print(f"Removed {freed / 1e6:.0f} MB of old-format cache")


ETOPO_ARCSEC = 15.0


def elevation_source(extent, choice, pixel_arcsec=None):
    """auto: ETOPO only when one pixel of the exported figure is at least as
    large as an ETOPO cell (15"), so ETOPO never costs detail."""
    if choice in ("copernicus", "etopo", "merged"):
        return choice
    if pixel_arcsec is not None:
        return "etopo" if pixel_arcsec >= ETOPO_ARCSEC else "copernicus"
    w, e, s, n = extent
    return "etopo" if max(e - w, n - s) > ETOPO_AUTO_DEG else "copernicus"


def _blend(own, base, covered, feather=8):
    """Own elevation where available, the built-in relief elsewhere, with a
    soft transition (a few cells wide) inside the edge of the own data."""
    out = np.where(covered, own, base).astype("float32")
    try:
        import scipy.ndimage as ndi
        w = np.clip(ndi.distance_transform_edt(covered) / feather, 0, 1)
        both = covered & np.isfinite(base)
        out[both] = (w[both] * own[both] + (1 - w[both]) * base[both]).astype("float32")
    except ImportError:
        pass
    return out


def looks_like_elevation(path):
    """('ok' | 'warn' | 'refuse', reason) for a GeoTIFF used as elevation.
    Only what cannot be elevation is refused (several bands: a colour image).
    8-bit values, very few distinct values or a 'hillshade'/'viz' name are
    only reasons for caution: low coastal terrain can legitimately be stored
    as small integers or 8-bit values, so such files are used, with a warning."""
    import re as _re
    name = Path(path).name.lower()
    try:
        with rasterio.Env(**GDAL_ENV), rasterio.open(path) as s:
            if s.count > 1:
                return "refuse", f"it has {s.count} bands (a colour image, not elevations)"
            dtype = s.dtypes[0]
            step = max(1, max(s.width, s.height) // 400)
            sample = s.read(1, out_shape=(max(1, s.height // step),
                                          max(1, s.width // step)), masked=True)
    except Exception as exc:  # noqa: BLE001
        return "refuse", f"it cannot be opened ({str(exc).splitlines()[0]})"
    vals = sample.compressed()
    if _re.search(r"hillshade|\bviz\b|^viz[._]", name):
        return "warn", ("its name suggests a shaded (visualisation) image rather than "
                        "elevations - check that it holds heights in metres")
    if dtype == "uint8":
        return "warn", ("its values are 8-bit (0-255), as in shaded or photographic "
                        "images - fine if they are heights in metres")
    if vals.size and np.issubdtype(vals.dtype, np.integer) and \
            len(np.unique(vals[: 200000])) <= 32:
        return "warn", ("it has only a few distinct values, as in class maps - fine "
                        "for low, flat terrain")
    return "ok", ""


def _geographic(src, name):
    """The raster in longitude/latitude (WGS 84). A file in another coordinate
    system (e.g. UTM) is reprojected on the fly; a file without coordinate
    system information is refused, since its position cannot be known."""
    from rasterio.crs import CRS
    from rasterio.vrt import WarpedVRT
    if src.crs is None:
        raise ValueError(f"{name} has no coordinate system information, so its "
                         f"position on the map cannot be known.")
    # (CRS.equals exists only in rasterio 1.5 and later; == works in 1.4 as well)
    if src.crs.is_geographic and CRS.from_epsg(4326) == src.crs or \
            src.crs.to_epsg() == 4326:
        return src
    print(f"{name}: coordinate system {src.crs.to_string()} - reprojecting to "
          f"longitude/latitude")
    return WarpedVRT(src, crs="EPSG:4326", resampling=Resampling.bilinear)


def build_dem(extent, res, dem_files=None, url_template=COPERNICUS_URL,
              cache_dir=Path(".relief_cache"), source="auto", pixel_arcsec=None):
    cleanup_old_cache(cache_dir)
    src = "files" if dem_files else elevation_source(extent, source, pixel_arcsec)
    # the built-in source that fills what own files do not cover
    fill = elevation_source(extent, "auto" if source in ("auto", "files") else source,
                            pixel_arcsec)
    # own files enter the key with their identity (path, size, date), so a file
    # replaced at the same path is read again instead of the old grid reused
    ids = tuple(file_id(f) for f in dem_files or ())
    key = (tuple(extent), round(res, 10), src, ids, url_template, fill)
    # (ids stays the 4th item: geo._stale_grids looks for it there)

    def make():
        if src == "files":
            grid = Grid(*extent, res)
            # the grid carries the identity and SHA-256 of exactly the files it
            # was read from, so the figure record names what was drawn
            grid.files = [(Path(f).name, file_sha256(f)) for f in dem_files]
            with rasterio.Env(**GDAL_ENV):
                for f in dem_files:
                    print(f"Reading {f}")
                    with rasterio.open(f) as s_:
                        grid.paste(_geographic(s_, f))
            if tuple(file_id(f) for f in dem_files) != ids:
                raise ValueError("an elevation file changed while it was being "
                                 "read. Draw the map again.")
            covered = np.isfinite(grid.data)
            if not covered.any():
                raise ValueError(
                    "the elevation file(s) do not cover this map area (or "
                    "contain only 'no data'). Check the file, or leave "
                    "'Own elevation file' empty to use the built-in relief.")
            grid.coverage = float(covered.mean())
            grid.fill = None
            grid.fill_failed = None
            if grid.coverage < 0.999:
                # own files have priority; the built-in relief fills the rest,
                # blended over a few cells so no seam shows at the file's edge.
                # If the fill cannot be obtained, the own relief is kept and the
                # rest of the map is drawn without relief.
                try:
                    base = (etopo_grid(extent, res, cache_dir) if fill == "etopo"
                            else copernicus_grid(extent, res, cache_dir, url_template))
                except Exception as exc:  # noqa: BLE001
                    grid.fill_failed = fill
                    grid.source = src             # recorded as the own file
                    print(f"WARNING: the relief to fill the rest of the map "
                          f"({'ETOPO 2022' if fill == 'etopo' else 'Copernicus'}) could "
                          f"not be obtained ({str(exc).splitlines()[0]}); your file's "
                          f"relief is kept and the rest of the map has no relief - "
                          f"check the internet connection and redraw.")
                    return grid
                grid.data = _blend(grid.data, base.data, covered)
                grid.fill = fill
                print(f"Own elevation file(s) cover {grid.coverage * 100:.0f}% of the "
                      f"map; the rest uses {'ETOPO 2022' if fill == 'etopo' else 'Copernicus'}")
        elif src == "etopo":
            grid = etopo_grid(extent, res, cache_dir)
        elif src == "merged":   # Copernicus on land, ETOPO sea floor elsewhere
            grid = etopo_grid(extent, res, cache_dir)
            land = copernicus_grid(extent, res, cache_dir, url_template)
            ok = np.isfinite(land.data)
            grid.data[ok] = land.data[ok]
        else:
            grid = copernicus_grid(extent, res, cache_dir, url_template)
        grid.source = src
        return grid
    grid = memo("dem", key, 3, make)
    if getattr(grid, "fill_failed", None):
        # an incomplete relief is never kept as finished: the next drawing
        # tries the missing part again (your file's part is re-read from disk)
        from .geo import _MEM
        _MEM.get("dem", {}).pop(key, None)
    return grid
