"""Shared building blocks: a lon/lat grid, a small in-memory cache,
downloads, and Natural Earth layers (borders, coastline, land, lakes)."""
from __future__ import annotations

import math

from pathlib import Path

import numpy as np
from rasterio.enums import Resampling
from rasterio.windows import from_bounds

GDAL_ENV = dict(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR",
                CPL_VSIL_CURL_ALLOWED_EXTENSIONS=".tif",
                GDAL_HTTP_MAX_RETRY="3", GDAL_HTTP_RETRY_DELAY="2")


# ------------------------------------------------------------------ grid
class Grid:
    """Regular lon/lat grid aligned to the map extent."""

    def __init__(self, west, east, south, north, res):
        self.west, self.east, self.south, self.north = west, east, south, north
        self.res = res
        self.ncols = int(math.ceil((east - west) / res - 1e-6))
        self.nrows = int(math.ceil((north - south) / res - 1e-6))
        self.data = np.full((self.nrows, self.ncols), np.nan, dtype="float32")

    def paste(self, src, bounds_hint=None):
        """Read the part of an open raster that overlaps the grid, resampled."""
        sw, ss, se, sn = src.bounds.left, src.bounds.bottom, src.bounds.right, src.bounds.top
        w, e = max(self.west, sw), min(self.east, se)
        s, n = max(self.south, ss), min(self.north, sn)
        if w >= e or s >= n:
            return
        c0 = int(round((w - self.west) / self.res))
        c1 = int(round((e - self.west) / self.res))
        r0 = int(round((self.north - n) / self.res))
        r1 = int(round((self.north - s) / self.res))
        c1, r1 = min(c1, self.ncols), min(r1, self.nrows)
        if c1 <= c0 or r1 <= r0:
            return
        # Snap the read window to the target pixel edges.
        win = from_bounds(self.west + c0 * self.res, self.north - r1 * self.res,
                          self.west + c1 * self.res, self.north - r0 * self.res,
                          src.transform)
        kw = dict(window=win, out_shape=(r1 - r0, c1 - c0),
                  resampling=Resampling.average, masked=True)
        try:
            arr = src.read(1, boundless=True, fill_value=src.nodata or 0, **kw)
        except ValueError:          # reprojected files (WarpedVRT): no boundless
            arr = src.read(1, **kw)
        arr = arr.astype("float32").filled(np.nan)
        target = self.data[r0:r1, c0:c1]
        ok = ~np.isnan(arr)
        target[ok] = arr[ok]



# ------------------------------------------------------------------ cache
_MEM = {}


def memo(store, key, maxn, fn):
    """Small in-process LRU cache: the app keeps finished layers between
    redraws, so changing points or text does not rebuild relief or rivers."""
    cache = _MEM.setdefault(store, {})
    if key in cache:
        val = cache.pop(key)
        cache[key] = val
        return val
    val = fn()
    cache[key] = val
    while len(cache) > maxn:
        cache.pop(next(iter(cache)))
    return val

class IncompleteDownload(RuntimeError):
    pass


def _download(url, dest, validate=None, attempts=3):
    """Download url to dest, keeping it only when it is complete: the bytes
    received must match the size the server announced (a dropped connection
    otherwise ends the read silently), continuing a partial download when the
    server allows it, and `validate(path)` - if given - must accept the file.
    Nothing is left at dest unless all of that holds."""
    import ssl
    import urllib.request
    try:
        import certifi
        ctx = ssl.create_default_context(cafile=certifi.where())
    except ImportError:
        ctx = ssl.create_default_context()
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(dest.suffix + ".part")
    last = "no answer"
    for _ in range(attempts):
        have = tmp.stat().st_size if tmp.exists() else 0
        headers = {"Range": f"bytes={have}-"} if have and url.startswith("http") else {}
        try:
            req = urllib.request.Request(url, headers=headers)
            opener = (urllib.request.urlopen(req, context=ctx, timeout=120)
                      if url.startswith("https") else urllib.request.urlopen(req, timeout=120))
            with opener as r:
                resumed = getattr(r, "status", 200) == 206
                size = r.headers.get("Content-Length")
                expected = (int(size) + (have if resumed else 0)) if size else None
                with open(tmp, "ab" if resumed else "wb") as fh:
                    while True:
                        chunk = r.read(1 << 20)
                        if not chunk:
                            break
                        fh.write(chunk)
        except OSError as exc:              # network error: try again (resuming)
            last = str(exc)
            continue
        got = tmp.stat().st_size
        if expected is not None and got != expected:
            last = f"{got} of {expected} bytes received"
            if got > expected:
                tmp.unlink(missing_ok=True)
            continue                         # resume the rest next time
        if validate is not None and not validate(tmp):
            last = "the file received is damaged"
            tmp.unlink(missing_ok=True)
            continue
        tmp.replace(dest)
        return dest
    raise IncompleteDownload(f"{Path(url).name} could not be downloaded completely "
                             f"({last})")


# ------------------------------------------------------------------ Natural Earth
NE_VERSION = "5.1.2"      # a fixed release, so every map uses the same data
NE_BASE = ("https://raw.githubusercontent.com/nvkelso/natural-earth-vector/"
           f"v{NE_VERSION}/")
NE_LAYERS = {
    "countries": "10m_cultural/ne_10m_admin_0_boundary_lines_land",
    "states": "10m_cultural/ne_10m_admin_1_states_provinces_lines",
    "land50": "50m_physical/ne_50m_land",
    "countries50": "50m_cultural/ne_50m_admin_0_boundary_lines_land",
    "lakes": "10m_physical/ne_10m_lakes",
    "coastline": "10m_physical/ne_10m_coastline",
    "land10": "10m_physical/ne_10m_land",
    "rivers": "10m_physical/ne_10m_rivers_lake_centerlines",
}


NE_FIELDS = {"rivers": ("name",), "states": ("ADM0_NAME",)}


def _ne_ok(shp, layer):
    """A Natural Earth layer is usable when all four files are there and
    complete, and the attributes Mapará needs (names) are present."""
    if not (shp.exists() and shapefile_complete(shp) and shp.with_suffix(".prj").exists()):
        return False
    need = NE_FIELDS.get(layer)
    if need:
        try:
            import pyogrio
            fields = {f.lower() for f in pyogrio.read_info(str(shp))["fields"]}
            return all(n.lower() in fields for n in need)
        except Exception:  # noqa: BLE001
            return False
    return True


def natural_earth(layer, data_dir):
    """Path to a Natural Earth shapefile, downloading it on first use.
    Files are downloaded to a temporary name and only kept when all parts
    (.shp .shx .dbf .prj) arrived complete, with their attributes (names)."""
    import urllib.request
    rel = NE_LAYERS[layer]
    folder = Path(data_dir).expanduser()
    shp = folder / (Path(rel).name + ".shp")
    if _ne_ok(shp, layer):
        return shp
    folder.mkdir(parents=True, exist_ok=True)
    print(f"Downloading Natural Earth {Path(rel).name} (once)...")
    exts = (".shp", ".shx", ".dbf", ".prj")
    tmp = {ext: folder / (Path(rel).name + ext + ".part") for ext in exts}
    try:
        import ssl
        try:  # certifi comes with rasterio; avoids macOS certificate trouble
            import certifi
            ctx = ssl.create_default_context(cafile=certifi.where())
        except ImportError:
            ctx = ssl.create_default_context()
        for ext in exts:
            with urllib.request.urlopen(NE_BASE + rel + ext, context=ctx,
                                        timeout=60) as r:
                tmp[ext].write_bytes(r.read())
    except Exception:
        # Python could not verify the site's certificate (common on a fresh
        # macOS Python): let GDAL, which has its own certificates, fetch each
        # part as it is (so names and other attributes are kept).
        for p in tmp.values():
            p.unlink(missing_ok=True)
        import pyogrio.raw
        meta, _fids, geom, fields = pyogrio.raw.read(
            "/vsicurl/" + NE_BASE + rel + ".shp", encoding="UTF-8")
        out = folder / (Path(rel).name + ".partial.shp")
        pyogrio.raw.write(str(out), geom, list(fields), list(meta["fields"]),
                          crs=meta["crs"], geometry_type=meta["geometry_type"],
                          driver="ESRI Shapefile", encoding="UTF-8")
        for ext in exts:
            part = out.with_suffix(ext)
            if part.exists():
                part.replace(tmp[ext])
    for ext in exts:
        if tmp[ext].exists():
            tmp[ext].replace(folder / (Path(rel).name + ext))
    if not _ne_ok(shp, layer):
        raise RuntimeError(f"Natural Earth {Path(rel).name} could not be downloaded "
                           f"completely - check the internet connection")
    shp.with_suffix(".version").write_text(NE_VERSION)   # which release
    return shp


def ne_version(data_dir, layers=("coastline", "countries", "states", "land10")):
    """The Natural Earth release of the layers on this computer: '5.1.2', or
    None if they were downloaded before Mapará recorded the release."""
    found = set()
    for layer in layers:
        f = Path(data_dir).expanduser() / (Path(NE_LAYERS[layer]).name + ".version")
        if f.exists():
            found.add(f.read_text().strip())
    return found.pop() if len(found) == 1 else None


def read_geoms(shp, bbox=None):
    import pyogrio.raw
    import shapely

    def make():
        result = pyogrio.raw.read(str(shp), columns=[], bbox=bbox)
        return shapely.from_wkb(result[-2])
    return memo("geoms", (str(shp), tuple(bbox) if bbox else None), 16, make)


def line_segments(geoms):
    import shapely
    coords, idx = shapely.get_coordinates(
        shapely.get_parts(geoms), return_index=True)
    return np.split(coords, np.flatnonzero(np.diff(idx)) + 1) if len(coords) else []


def draw_lines(ax, geoms, color, width, dashes=None, zorder=3):
    from matplotlib.collections import LineCollection
    segs = line_segments(geoms)
    if not segs:
        return
    lc = LineCollection(segs, colors=color, linewidths=width, zorder=zorder,
                        capstyle="round", joinstyle="round")
    if dashes:
        lc.set_linestyle((0, dashes))
    ax.add_collection(lc)


def polygon_patch(geoms, **kw):
    """One matplotlib PathPatch for (multi)polygons, holes included."""
    import shapely
    from matplotlib.path import Path as MPath
    from matplotlib.patches import PathPatch
    from shapely.geometry.polygon import orient
    verts, codes = [], []
    for poly in shapely.get_parts(geoms):
        if poly.geom_type != "Polygon" or poly.is_empty:
            continue
        poly = orient(poly, 1.0)        # holes wind the other way: they stay empty
        for ring in [poly.exterior, *poly.interiors]:
            xy = np.asarray(ring.coords)
            verts.append(xy)
            codes += [MPath.MOVETO] + [MPath.LINETO] * (len(xy) - 2) + [MPath.CLOSEPOLY]
    return PathPatch(MPath(np.concatenate(verts), codes), **kw)


def shapefile_complete(shp):
    """True if a shapefile and its .shx/.dbf are whole - a file cut short
    (e.g. unzipping stopped because the disk was full) is not accepted.
    The .shp and .dbf headers state their own full length."""
    import struct
    shp = Path(shp)
    try:
        shx, dbf = shp.with_suffix(".shx"), shp.with_suffix(".dbf")
        if not (shp.is_file() and shx.is_file() and dbf.is_file()):
            return False
        with open(shp, "rb") as fh:
            head = fh.read(28)
        if len(head) < 28 or struct.unpack(">i", head[:4])[0] != 9994:
            return False
        if shp.stat().st_size < struct.unpack(">i", head[24:28])[0] * 2:
            return False
        with open(dbf, "rb") as fh:
            h = fh.read(12)
        nrec, hlen, rlen = struct.unpack("<IHH", h[4:12])
        return dbf.stat().st_size >= hlen + nrec * rlen
    except (OSError, struct.error):
        return False

