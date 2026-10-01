"""Rebuild the synthetic test data in tests/fixtures (run once, needs internet
only for the Natural Earth layers):   python3 tests/make_fixtures.py

The real point files (south_america_beetles.csv, your_species.kml, sp2.kml,
checks.csv) are kept in the folder; everything else is generated here."""
import os
import sys
from pathlib import Path

import numpy as np
import pyogrio.raw
import rasterio
import shapely
from rasterio.transform import from_origin

FIX = Path(__file__).resolve().parent / "fixtures"
sys.path.insert(0, str(FIX.parents[1]))
rng = np.random.default_rng(1)


def write_tif(path, west, north, res, z, **kw):
    with rasterio.open(path, "w", driver="GTiff", height=z.shape[0],
                       width=z.shape[1], count=1, dtype="float32",
                       crs="EPSG:4326", transform=from_origin(west, north, res, res),
                       nodata=-9999, **kw) as d:
        d.write(z.astype("float32"), 1)


def fractal(n, m, beta=3.2):
    kx = np.fft.fftfreq(m)[None, :]
    ky = np.fft.fftfreq(n)[:, None]
    k = np.sqrt(kx ** 2 + ky ** 2)
    k[0, 0] = 1
    spec = (rng.normal(size=(n, m)) + 1j * rng.normal(size=(n, m))) / k ** (beta / 2)
    f = np.real(np.fft.ifft2(spec))
    return (f - f.mean()) / f.std()


def elevation():
    res, W, N = 1 / 60, -55, -1                        # regional relief file
    nx, ny = int(10 / res), int(17 / res)
    lat = N - (np.arange(ny) + .5) * res
    z = 200 + 60 * fractal(ny, nx, 1.6) + np.maximum(0, -lat - 9)[:, None] * 60
    write_tif(FIX / "cris.tif", W, N, res, z)
    (FIX / "cop").mkdir(exist_ok=True)                 # Copernicus-like 1° tiles
    for la in range(-12, -9):
        for lo in range(-50, -47):
            if (la, lo) == (-10, -48):
                continue                               # a "sea" tile
            x = np.linspace(0, 1, 1200)
            z = 300 + 200 * np.sin((lo + x[None, :]) * 3) * np.cos((la + x[:, None]) * 2)
            name = f"Copernicus_DSM_COG_30_S{abs(la):02d}_00_W{abs(lo):03d}_00_DEM"
            write_tif(FIX / "cop" / f"{name}.tif", lo, la + 1, 1 / 1200, z)
    (FIX / "etopo_src").mkdir(exist_ok=True)           # ETOPO-like 15° blocks
    for top in (0, -15):
        for left in (-60, -45):
            res, n = 1 / 60, 900
            la = top - (np.arange(n) + .5) * res
            lo = left + (np.arange(n) + .5) * res
            LON, LAT = np.meshgrid(lo, la)
            z = np.where(LON > -40, -3000 + 200 * np.sin(LAT),
                         400 + 300 * np.sin(LON / 3) * np.cos(LAT / 4))
            nm = f"{'N' if top >= 0 else 'S'}{abs(top):02d}W{abs(left):03d}"
            write_tif(FIX / "etopo_src" / f"ETOPO_2022_v1_15s_{nm}_surface.tif",
                      left, top, res, z)


def water():
    geoms, areas = [], []

    def river(x, y, dx, dy, n, a0, depth):
        pts = [(x, y)]
        for k in range(n):
            x += dx + rng.normal(0, .03)
            y += dy + rng.normal(0, .03)
            pts.append((x, y))
            if k:
                geoms.append(shapely.LineString(pts[-2:]))
                areas.append(a0 * (k + 1) / n)
            if depth < 3 and rng.random() < .35:
                river(x, y, rng.choice([-.08, .08]), -dy * .5, max(4, n // 3),
                      a0 * .15, depth + 1)
    river(-45.5, -9.2, 0, -.09, 110, 600000, 0)
    river(-48.5, -9.2, .02, -.08, 60, 80000, 0)
    pyogrio.raw.write(str(FIX / "HydroRIVERS_v10_test.shp"),
                      np.array(shapely.to_wkb(geoms), dtype=object),
                      [np.array(areas)], ["UPLAND_SKM"], geometry_type="LineString",
                      crs="EPSG:4326", driver="ESRI Shapefile")
    (FIX / "basins").mkdir(exist_ok=True)
    polys = [shapely.box(-60, -20, -50.5, 0), shapely.box(-50.5, -20, -47, 0),
             shapely.box(-47, -20, -35, 0), shapely.box(-80, -40, -35, -20)]
    pyogrio.raw.write(str(FIX / "basins" / "hybas_sa_lev03_v1c.shp"),
                      np.array(shapely.to_wkb(polys), dtype=object),
                      [np.array([6030000010, 6030000020, 6030000030, 6030000040])],
                      ["HYBAS_ID"], geometry_type="Polygon", crs="EPSG:4326",
                      driver="ESRI Shapefile")
    (FIX / "lakes").mkdir(exist_ok=True)
    lakes, la = [], []
    for _ in range(60):
        x, y, r = rng.uniform(-54, -46), rng.uniform(-17, -2), rng.uniform(.02, .25)
        lakes.append(shapely.Point(x, y).buffer(r))
        la.append((r * 111) ** 2 * 3.14)
    pyogrio.raw.write(str(FIX / "lakes" / "HydroLAKES_polys_v10.shp"),
                      np.array(shapely.to_wkb(lakes), dtype=object), [np.array(la)],
                      ["Lake_area"], geometry_type="Polygon", crs="EPSG:4326",
                      driver="ESRI Shapefile")


def natural_earth():
    from mapara.geo import natural_earth as ne
    for layer in ("countries", "states", "land50", "countries50", "lakes",
                  "coastline", "land10", "rivers"):
        ne(layer, FIX / "natural_earth")


if __name__ == "__main__":
    FIX.mkdir(exist_ok=True)
    elevation()
    water()
    natural_earth()
    print("fixtures ready in", FIX, os.listdir(FIX))
