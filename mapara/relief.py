"""Hypsometric colours and hillshading."""
from __future__ import annotations

import math

import matplotlib
import numpy as np
from matplotlib.colors import LinearSegmentedColormap

from .geo import memo

# --------------------------------------------------------------------------
# Palettes. "relative" presets are stretched between low/high percentiles of
# the land elevation in the extent, so they adapt to any region; "absolute"
# presets use fixed elevations in metres.
# --------------------------------------------------------------------------
PRESETS = {
    # Green valleys grading through cream to tan plateaus (regional maps).
    "regional": dict(
        mode="relative",
        land=[(0.00, "#a9c78f"), (0.15, "#c3d6a0"), (0.32, "#e2e5b8"),
              (0.50, "#ebe2bc"), (0.70, "#d9c59c"), (0.88, "#c1a57d"),
              (1.00, "#a88c68")],
        sea="#9fb3bf", shade_strength=0.55),
    # The first, paler version: yellow-green valleys to tan plateaus.
    "pale": dict(
        mode="relative",
        land=[(0.00, "#dfe7b9"), (0.25, "#eef0cb"), (0.50, "#e7deb3"),
              (0.75, "#d5c294"), (1.00, "#b59c73")],
        sea="#9fb3bf", shade_strength=0.55),
    # Green lowlands, beige uplands, white summits; grey-blue sea floor.
    "continental": dict(
        mode="absolute",
        land=[(0, "#a9c490"), (150, "#c6d7a2"), (400, "#e3e1b6"),
              (900, "#dac8a0"), (1800, "#cbbba8"), (3200, "#e6e6e6"),
              (5000, "#ffffff")],
        bathy=[(-7000, "#3f4a54"), (-3000, "#56616b"), (-200, "#6f7a84"),
               (0, "#7f8a93")],
        sea="#6f7a84", shade_strength=0.6),
    # Neutral greys for print in black and white.
    "grey": dict(
        mode="relative",
        land=[(0.00, "#f2f2f2"), (0.35, "#e2e2e2"), (0.70, "#cdcdcd"),
              (1.00, "#b3b3b3")],
        sea="#d9d9d9", shade_strength=0.6),
}




def hillshade(z, grid, altitude=45.0, exaggeration=1.0,
              azimuths=(225, 270, 315, 360), weights=(0.1, 0.2, 0.5, 0.2)):
    """Multidirectional hillshade on a lon/lat grid (metric slopes)."""
    lats = grid.north - (np.arange(grid.nrows) + 0.5) * grid.res
    return _hillshade(z, lats, grid.res, altitude, exaggeration, azimuths, weights)


def _hillshade(z, lats, res, altitude=45.0, exaggeration=1.0,
               azimuths=(225, 270, 315, 360), weights=(0.1, 0.2, 0.5, 0.2)):
    """Hillshade of rows of a grid, in single precision (float32)."""
    dx = (res * 111_320.0 * np.cos(np.radians(lats))[:, None]).astype("float32")
    dy = np.float32(res * 110_574.0)
    zz = np.nan_to_num(z.astype("float32", copy=False), nan=0.0) * \
        np.float32(exaggeration)
    dzdx = np.gradient(zz, axis=1) / dx
    dzdy_north = -np.gradient(zz, axis=0) / dy
    norm = np.sqrt(dzdx ** 2 + dzdy_north ** 2 + 1.0)
    nx, ny, nz = -dzdx / norm, -dzdy_north / norm, 1.0 / norm
    alt = math.radians(altitude)
    shade = np.zeros_like(zz, dtype="float32")
    for az, wgt in zip(azimuths, weights):
        a = math.radians(az)
        lx, ly, lz = math.sin(a) * math.cos(alt), math.cos(a) * math.cos(alt), math.sin(alt)
        shade += wgt * np.clip(nx * lx + ny * ly + nz * lz, 0, 1)
    return shade / sum(weights), math.sin(alt)


def colour_range(z, preset):
    """The elevations the 'relative' palettes stretch over (2nd-98th
    percentile of land), from a regular sample (so a huge grid is not copied)."""
    p = PRESETS[preset]
    step = max(1, int(np.sqrt(z.size / 4e6)))
    s = z[::step, ::step]
    land = ~np.isnan(s) & (s > 0) if "bathy" in p else ~np.isnan(s)
    vals = s[land]
    return tuple(np.nanpercentile(vals, [2, 98])) if vals.size else (0.0, 1.0)


def colorize(z, preset, gamma=1.0, lohi=None):
    p = PRESETS[preset]
    land = ~np.isnan(z) & (z > 0) if "bathy" in p else ~np.isnan(z)
    rgb = np.empty(z.shape + (3,), dtype="float32")

    if p["mode"] == "relative":
        lo, hi = lohi if lohi is not None else colour_range(z, preset)
        lo, hi = np.float32(lo), np.float32(hi)
        stops = [(f, c) for f, c in p["land"]]
        t = np.clip((z - lo) / max(hi - lo, np.float32(1e-6)), 0, 1) ** np.float32(gamma)
    else:
        levels = [lv for lv, _ in p["land"]]
        lo, hi = levels[0], levels[-1]
        stops = [((lv - lo) / (hi - lo), c) for lv, c in p["land"]]
        t = np.clip((z - lo) / (hi - lo), 0, 1)
    cmap = LinearSegmentedColormap.from_list("land", stops)
    rgb[:] = cmap(np.nan_to_num(t))[..., :3]

    sea = ~land
    if "bathy" in p:
        levels = [lv for lv, _ in p["bathy"]]
        blo, bhi = levels[0], levels[-1]
        bstops = [((lv - blo) / (bhi - blo), c) for lv, c in p["bathy"]]
        bmap = LinearSegmentedColormap.from_list("bathy", bstops)
        tb = np.clip((np.nan_to_num(z, nan=blo) - blo) / (bhi - blo), 0, 1)
        rgb[sea] = bmap(tb[sea])[..., :3]
    else:
        rgb[sea] = matplotlib.colors.to_rgb(p["sea"])
    return rgb, land


def _relief_values(grid, preset, sea=None, rows=slice(None), cols=slice(None)):
    """The elevations the relief colours, with NaN where it shows sea. rows
    and cols: a part of the grid (the relief is drawn in blocks of rows, so
    the whole grid is never copied)."""
    z = grid.data[rows, cols]
    sea = sea[rows, cols] if sea is not None else None
    src = getattr(grid, "source", "")
    if "bathy" not in PRESETS[preset] and src == "copernicus":
        # Copernicus has no sea floor: with a sea from coastlines (1.0.0) that
        # is the sea, anything else is drawn as before
        z = np.where(sea, np.nan, z) if sea is not None else z
    elif "bathy" not in PRESETS[preset] and src in ("etopo", "merged"):
        # Land palettes show the sea flat. Sea is decided by real coastlines
        # when available (so land below sea level stays land), otherwise by
        # elevation. Both the ETOPO and the merged Copernicus+ETOPO relief
        # contain sea floor, so both are treated the same way.
        z = np.where(sea, np.nan, z) if sea is not None else np.where(z > 0, z, np.nan)
    return z.astype("float32", copy=False)


def relief_land(grid, preset, sea=None):
    """True where the relief is drawn as land: exactly the rule colorize()
    uses, so other layers (the basin darkening) meet the sea where the
    relief does, including land below sea level in an own elevation file."""
    z = _relief_values(grid, preset, sea)
    if "bathy" in PRESETS[preset]:
        return ~np.isnan(z) & (z > 0)
    return ~np.isnan(z)


def shaded_relief(grid, preset, exaggeration, gamma=1.0, sea=None):
    """sea: optional boolean array (True = sea) from real coastlines."""
    key = (getattr(grid, "serial", id(grid)), grid.data.shape, grid.west, grid.north, preset,
           exaggeration, gamma, None if sea is None else int(sea.sum()))
    return memo("relief", key, 3,
                lambda: _shaded_relief(grid, preset, exaggeration, gamma, sea))


def _shaded_relief(grid, preset, exaggeration, gamma=1.0, sea=None, rows=512):
    """Coloured, shaded relief as an 8-bit RGB image. Computed in blocks of
    rows (with one overlapping row each side, so the shading is exact at the
    block edges) and in single precision: the peak memory stays a small
    multiple of the image itself, whatever its size."""
    lohi = None
    if PRESETS[preset]["mode"] == "relative":
        # the same regular sample colour_range takes, without a full copy
        step = max(1, int(np.sqrt(grid.data.size / 4e6)))
        lohi = colour_range(_relief_values(grid, preset, sea, slice(None, None, step),
                                           slice(None, None, step)), preset)
    strength = np.float32(PRESETS[preset]["shade_strength"])
    lats = grid.north - (np.arange(grid.nrows) + 0.5) * grid.res
    out = np.empty(grid.data.shape + (3,), dtype="uint8")
    n = grid.data.shape[0]
    for r0 in range(0, n, rows):
        r1 = min(n, r0 + rows)
        a, b = max(0, r0 - 1), min(n, r1 + 1)
        zb = _relief_values(grid, preset, sea, slice(a, b))
        shade, flat = _hillshade(zb, lats[a:b], grid.res, exaggeration=exaggeration)
        rgb, land = colorize(zb, preset, gamma, lohi)
        factor = np.float32(1.0) + strength * (shade / np.float32(flat) - np.float32(1.0))
        if "bathy" not in PRESETS[preset]:
            factor = np.where(land, factor, np.float32(1.0))  # flat sea
        block = np.clip(rgb * factor[..., None], 0, 1)[r0 - a: r0 - a + (r1 - r0)]
        out[r0:r1] = (block * 255 + 0.5).astype("uint8")
    return out
