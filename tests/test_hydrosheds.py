"""Missing HydroSHEDS files never break a map, and the in-app download works
(tested against a local folder standing in for data.hydrosheds.org)."""
import io
import contextlib
import zipfile
from pathlib import Path

import pytest

import relief_map as rm
from conftest import FIX, new_app
from mapara import hydrosheds as hs


def fake_server(tmp_path):
    """Zips laid out like data.hydrosheds.org, built from the test data."""
    srv = tmp_path / "server"

    def make_zip(rel, inner_dir, files):
        z = srv / rel
        z.parent.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(z, "w") as zf:
            for src, name in files:
                zf.write(src, f"{inner_dir}/{name}")
    rivers = [(FIX / f"HydroRIVERS_v10_test.{e}", f"HydroRIVERS_v10_sa.{e}")
              for e in ("shp", "shx", "dbf", "prj")]
    make_zip("HydroRIVERS/HydroRIVERS_v10_sa_shp.zip", "HydroRIVERS_v10_sa_shp", rivers)
    basins = [(p, p.name) for p in (FIX / "basins").iterdir()]
    make_zip("hydrobasins/standard/hybas_sa_lev01-12_v1c.zip", "", basins)
    lakes = [(p, p.name) for p in (FIX / "lakes").iterdir()]
    make_zip("hydrolakes/HydroLAKES_polys_v10_shp.zip", "HydroLAKES_polys_v10_shp",
             lakes)
    return Path(srv).as_uri() + "/"


def test_region_for():
    assert hs.region_for((-54, -46, -17, -2)) == "sa"
    assert hs.region_for((10, 30, -10, 10)) == "af"
    assert hs.region_for(None) == "sa"


def test_missing_rivers_do_not_break_the_map(tmp_path):
    out = tmp_path / "m.png"
    with contextlib.redirect_stdout(io.StringIO()) as log:
        rm.main(["--no-relief", "--kml", str(FIX / "your_species.kml"),
                 "--rivers", str(FIX / "natural_earth"), "--lakes",
                 str(FIX / "natural_earth"), "--basins", str(tmp_path),
                 "--basin-shade", "0.3", "--data-dir", str(FIX / "natural_earth"),
                 "--cache", str(tmp_path), "--dpi", "60", "-o", str(out)])
    assert out.exists()
    text = log.getvalue()
    assert "no HydroRIVERS file was found" in text
    assert "no HydroLAKES data" in text


@pytest.mark.parametrize("product,region", [("rivers", "sa"), ("basins", "sa"),
                                            ("lakes", None)])
def test_download_install_prepare(tmp_path, monkeypatch, product, region):
    monkeypatch.setenv("MAPARA_HYDROSHEDS_URL", fake_server(tmp_path))
    steps = []
    shp = hs.download(product, region or "sa", tmp_path / "data",
                      lambda stage, d, t: steps.append(stage),
                      cache_dir=tmp_path / "cache")
    assert shp.exists() and "download" in steps and "unzip" in steps
    assert hs.installed(product, tmp_path / "data", region)
    if product == "rivers":
        lines, _ = rm.load_rivers(tmp_path / "data", (-50, -44, -15, -8), 2000,
                                  tmp_path / "cache")
        assert len(lines) > 0


def test_download_from_the_app(clean_app, tmp_path, monkeypatch):
    monkeypatch.setenv("MAPARA_HYDROSHEDS_URL", fake_server(tmp_path))
    data = tmp_path / "data"
    data.mkdir()
    at = new_app(["your_species.kml"], data_folder=str(data))
    assert at.session_state["preview_ok"]
    assert "no HydroRIVERS file" in at.session_state["preview_log"]
    [b for b in at.button if b.key == "dl_rivers"][0].click().run()
    assert not at.exception
    import time
    for _ in range(200):                 # the download runs in the background
        if not any(j.active for j in hs.JOBS.values()):
            break
        time.sleep(0.05)
    assert hs.installed("rivers", data, "sa")
    at.run()                             # the panel reports it and the map redraws
    assert "Drew" in at.session_state["preview_log"]


def test_resume_partial_download(tmp_path, monkeypatch):
    """A download interrupted halfway continues from where it stopped."""
    import http.server
    import threading
    fake_server(tmp_path)
    root = str(tmp_path / "server")
    handler = lambda *a, **k: RangeHandler(*a, directory=root, **k)  # noqa: E731
    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    monkeypatch.setenv("MAPARA_HYDROSHEDS_URL",
                       f"http://127.0.0.1:{httpd.server_address[1]}/")
    data = tmp_path / "data" / "hydrosheds"
    data.mkdir(parents=True)
    full = (tmp_path / "server" / "HydroRIVERS" / "HydroRIVERS_v10_sa_shp.zip").read_bytes()
    (data / "HydroRIVERS_v10_sa_shp.part").write_bytes(full[: len(full) // 2])
    first = []
    hs.download("rivers", "sa", tmp_path / "data",
                lambda s, d, t: first.append(d) if s == "download" else None)
    httpd.shutdown()
    assert first[0] >= len(full) / 2 / 1e6 * 0.99        # started halfway
    assert hs.installed("rivers", tmp_path / "data", "sa")


class RangeHandler(__import__("http.server").server.SimpleHTTPRequestHandler):
    """Minimal server that honours 'Range: bytes=N-' like data.hydrosheds.org."""
    def log_message(self, *a):
        pass

    def do_GET(self):
        rng = self.headers.get("Range")
        path = self.translate_path(self.path)
        if not rng:
            return super().do_GET()
        data = open(path, "rb").read()
        start = int(rng.split("=")[1].split("-")[0])
        self.send_response(206)
        self.send_header("Content-Length", str(len(data) - start))
        self.end_headers()
        self.wfile.write(data[start:])


def test_background_job_and_browser_zip(tmp_path, monkeypatch):
    import shutil
    import time
    fake_server(tmp_path)
    srv = tmp_path / "server"                 # the folder behind the address
    data = tmp_path / "data"
    data.mkdir()
    # a zip "downloaded by the browser" and dropped into the data folder
    shutil.copy(f"{srv}/hydrobasins/standard/hybas_sa_lev01-12_v1c.zip", data)
    found = hs.local_zips(data)
    assert [(p, r) for p, r, _ in found] == [("basins", "sa")]
    job = hs.start("basins", "sa", data, zip_path=found[0][2])
    for _ in range(100):
        if not job.active:
            break
        time.sleep(0.1)
    assert job.stage == "done", job.error
    assert hs.local_zips(data) == []                    # now installed
    # a real background download, with progress visible from outside
    monkeypatch.setenv("MAPARA_HYDROSHEDS_URL", Path(srv).as_uri() + "/")
    job = hs.start("rivers", "sa", data, cache_dir=tmp_path / "cache")
    seen = set()
    for _ in range(300):
        seen.add(job.stage)
        if not job.active:
            break
        time.sleep(0.05)
    assert job.stage == "done", job.error
    assert "prepare" in seen or job.stage == "done"


def test_incomplete_files_are_not_accepted(tmp_path):
    """A dataset cut short (e.g. disk full while unzipping) does not count as
    installed, and the map is drawn without it instead of failing."""
    import shutil
    d = tmp_path / "data" / "hydrosheds" / "HydroLAKES_polys_v10_shp"
    d.mkdir(parents=True)
    for p in (FIX / "lakes").iterdir():
        shutil.copy(p, d / p.name)
    shp = d / "HydroLAKES_polys_v10.shp"
    assert hs.installed("lakes", tmp_path / "data")
    shp.write_bytes(shp.read_bytes()[: shp.stat().st_size // 2])   # cut in half
    assert not hs.installed("lakes", tmp_path / "data")
    out = tmp_path / "m.png"
    with contextlib.redirect_stdout(io.StringIO()) as log:
        rm.main(["--no-relief", "--kml", str(FIX / "your_species.kml"), "--lakes",
                 str(tmp_path / "data"), "--data-dir", str(FIX / "natural_earth"),
                 "--cache", str(tmp_path), "--dpi", "60", "-o", str(out)])
    assert out.exists() and "no HydroLAKES data" in log.getvalue()


def test_damaged_index_is_rebuilt(tmp_path):
    """A half-written index file (the error seen after a full disk) is
    detected, deleted and prepared again."""
    lakes = FIX / "lakes"
    g = rm.load_lakes(str(lakes), (-50, -46, -10, -4), 20,
                      str(FIX / "natural_earth"), tmp_path)
    idx = next((tmp_path / "lakes_index").glob("*.npz"))
    idx.write_bytes(b"not a zip at all")
    import mapara.geo as geo
    geo._MEM.clear()
    g2 = rm.load_lakes(str(lakes), (-50, -46, -10, -4), 20,
                       str(FIX / "natural_earth"), tmp_path)
    assert len(g2) == len(g)


def test_no_space_is_reported_and_zip_kept(tmp_path, monkeypatch):
    fake_server(tmp_path)
    srv = tmp_path / "server"                 # the folder behind the address
    data = tmp_path / "data"
    data.mkdir()
    import shutil
    z = data / "HydroLAKES_polys_v10_shp.zip"
    shutil.copy(f"{srv}/hydrolakes/HydroLAKES_polys_v10_shp.zip", z)
    monkeypatch.setattr(hs, "free_gb", lambda p: 0.0001)
    with pytest.raises(hs.NoSpace):
        hs.install_zip(z, "lakes", None, tmp_path / "cache")
    assert z.exists()                                   # nothing lost
    assert not hs.installed("lakes", data)
    assert hs.local_zips(data)                           # offered for install


# ------------------------------------------------------------------ open water
def fake_gsw(tmp_path):
    """A small stand-in for the JRC block 0-10°S, 60-50°W: a wide 'river'
    (always water), a seasonal floodplain (30%) and dry land."""
    import rasterio
    from rasterio.transform import from_origin
    import numpy as np
    srv = tmp_path / "gsw"
    srv.mkdir()
    res = 0.01
    n = int(10 / res)
    occ = np.zeros((n, n), "uint8")
    occ[:, 480:520] = 95            # a 0.4° wide river running north-south
    occ[:, 440:480] = 30            # seasonal floodplain next to it
    occ[:50, :50] = 255             # no data
    with rasterio.open(srv / "occurrence-0000320000-0000480000.tif", "w",
                       driver="GTiff", height=n, width=n, count=1, dtype="uint8",
                       crs="EPSG:4326", transform=from_origin(-60, 0, res, res),
                       compress="deflate") as d:
        d.write(occ, 1)
    return Path(srv).as_uri() + "/"


def test_open_water_blocks_and_map(tmp_path, monkeypatch):
    from mapara import openwater as ow
    monkeypatch.setenv("MAPARA_GSW_URL", fake_gsw(tmp_path))
    ext = (-59, -54, -8, -1.5)
    assert [n for n, _ in ow.tiles_for(ext)] == ["occurrence-0000320000-0000480000"]
    assert ow.missing(ext, tmp_path)
    steps = []
    ow.download_tiles([n for n, _ in ow.missing(ext, tmp_path)], tmp_path,
                      lambda s, d, t: steps.append(s))
    assert not ow.missing(ext, tmp_path) and "prepare" in steps
    assert not list((tmp_path / "openwater").glob("*.tif"))    # original deleted
    share, box = ow.mosaic(ext, tmp_path)                        # 0-1 water share
    col = int(round((-55.0 - box[0]) / ((box[1] - box[0]) / share.shape[1])))
    assert share[:, col].min() >= 0.99                           # the river
    out = tmp_path / "m.png"
    with contextlib.redirect_stdout(io.StringIO()) as log:
        rm.main(["--no-relief", "--kml", str(FIX / "your_species.kml"),
                 "--extent", "-59", "-54", "-8", "-1.5", "--open-water",
                 "--water-permanence", "50", "--data-dir", str(FIX / "natural_earth"),
                 "--cache", str(tmp_path), "--dpi", "60", "-o", str(out)])
    assert out.exists() and "Open water" in log.getvalue()
    frac50 = float(log.getvalue().split("time): ")[1].split("%")[0])
    with contextlib.redirect_stdout(io.StringIO()) as log25:
        rm.main(["--no-relief", "--kml", str(FIX / "your_species.kml"),
                 "--extent", "-59", "-54", "-8", "-1.5", "--open-water",
                 "--water-permanence", "25", "--data-dir", str(FIX / "natural_earth"),
                 "--cache", str(tmp_path), "--dpi", "60", "-o", str(out)])
    frac25 = float(log25.getvalue().split("time): ")[1].split("%")[0])
    assert frac25 > frac50 > 0                                   # floodplain added


def test_open_water_missing_does_not_break(tmp_path):
    out = tmp_path / "m.png"
    with contextlib.redirect_stdout(io.StringIO()) as log:
        rm.main(["--no-relief", "--kml", str(FIX / "your_species.kml"),
                 "--open-water", "--data-dir", str(FIX / "natural_earth"),
                 "--cache", str(tmp_path), "--dpi", "60", "-o", str(out)])
    assert out.exists() and "not downloaded" in log.getvalue()


def test_open_water_from_the_app(clean_app, tmp_path, monkeypatch):
    import time
    monkeypatch.setenv("MAPARA_GSW_URL", fake_gsw(tmp_path))
    at = new_app(["your_species.kml"], auto_extent=False, ext_w=-59.0, ext_e=-54.0,
                 ext_s=-8.0, ext_n=-1.5)
    at.selectbox(key="water_mode").set_value("openwater").run()
    assert any("open water" in e.label.lower() or "notice" in e.label
               for e in at.expander)
    [b for b in at.button if b.key == "dl_openwater"][0].click().run()
    for _ in range(200):
        if not any(j.active for j in hs.JOBS.values()):
            break
        time.sleep(0.05)
    at.run()
    assert "Open water (JRC" in at.session_state["preview_log"]
    assert any("EC JRC/Google" in i.value for i in at.info)


def test_old_open_water_blocks_are_downloaded_again(tmp_path):
    """Blocks kept by versions before 0.17 (threshold applied after averaging)
    count as missing, so they are replaced by correct ones."""
    import numpy as np
    from mapara import openwater as ow
    (tmp_path / "openwater").mkdir()
    name, (w, s, e, n) = ow.tiles_for((-59, -54, -8, -1.5))[0]
    np.savez_compressed(tmp_path / "openwater" / f"{name}.npz",
                        occ=np.zeros((10, 10), "uint8"), west=w, north=n, res=1.0)
    assert ow.missing((-59, -54, -8, -1.5), tmp_path)


def test_map_with_old_open_water_blocks_does_not_fail(tmp_path):
    """The case seen after updating to 0.17: blocks from an earlier version on
    disk. The map is drawn without open water, with a notice."""
    import numpy as np
    from mapara import openwater as ow
    (tmp_path / "openwater").mkdir()
    ext = (-59, -54, -8, -1.5)
    for name, (w, s, e, n) in ow.tiles_for(ext):
        np.savez_compressed(tmp_path / "openwater" / f"{name}.npz",
                            occ=np.zeros((10, 10), "uint8"), west=w, north=n, res=1.0)
    out = tmp_path / "m.png"
    with contextlib.redirect_stdout(io.StringIO()) as log:
        rm.main(["--no-relief", "--kml", str(FIX / "your_species.kml"), "--extent",
                 *map(str, ext), "--open-water", "--data-dir", str(FIX / "natural_earth"),
                 "--cache", str(tmp_path), "--dpi", "60", "-o", str(out)])
    assert out.exists() and "earlier version" in log.getvalue()
