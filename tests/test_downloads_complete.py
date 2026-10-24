"""0.19.4: a download cut short is never kept; a damaged relief block is
repaired; the map is drawn without relief rather than failing."""
import contextlib
import http.server
import io
import threading

import pytest

import relief_map as rm
from conftest import FIX
from mapara import elevation as elev
from mapara.geo import IncompleteDownload, _download

BLOCK = "ETOPO_2022_v1_15s_N00W060_surface.tif"


class CutOnce(http.server.SimpleHTTPRequestHandler):
    """Sends the full size but closes halfway on the first request; honours
    'Range: bytes=N-' afterwards (like the NOAA server with a dropped line)."""
    calls = 0

    def log_message(self, *a):
        pass

    def do_GET(self):
        data = open(self.translate_path(self.path), "rb").read()
        CutOnce.calls += 1
        rng = self.headers.get("Range")
        if rng:
            start = int(rng.split("=")[1].split("-")[0])
            self.send_response(206)
            self.send_header("Content-Length", str(len(data) - start))
            self.end_headers()
            self.wfile.write(data[start:])
            return
        self.send_response(200)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        if CutOnce.calls == 1:
            self.wfile.write(data[: len(data) // 2])     # connection drops here
            self.close_connection = True
            return
        self.wfile.write(data)


def _server(root):
    h = lambda *a, **k: CutOnce(*a, directory=str(root), **k)  # noqa: E731
    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), h)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd, f"http://127.0.0.1:{httpd.server_address[1]}/"


def test_download_cut_short_is_completed_not_kept(tmp_path):
    CutOnce.calls = 0
    httpd, base = _server(FIX / "etopo_src")
    try:
        out = _download(base + BLOCK, tmp_path / BLOCK, validate=elev._readable_tif)
    finally:
        httpd.shutdown()
    assert out.read_bytes() == (FIX / "etopo_src" / BLOCK).read_bytes()
    assert CutOnce.calls >= 2 and not list(tmp_path.glob("*.part"))


def test_damaged_file_is_never_kept(tmp_path):
    bad = tmp_path / "src"
    bad.mkdir()
    (bad / BLOCK).write_bytes((FIX / "etopo_src" / BLOCK).read_bytes()[:3000])
    with pytest.raises(IncompleteDownload):
        _download((bad / BLOCK).as_uri(), tmp_path / "out.tif",
                  validate=elev._readable_tif)
    assert not (tmp_path / "out.tif").exists()


def test_damaged_block_already_here_is_repaired(tmp_path, monkeypatch):
    """The friend's case: a cut-short ETOPO block in the cache."""
    monkeypatch.setattr(elev, "ETOPO_BASE", (FIX / 'etopo_src').as_uri() + "/")
    (tmp_path / "etopo").mkdir()
    full = (FIX / "etopo_src" / BLOCK).read_bytes()
    (tmp_path / "etopo" / BLOCK).write_bytes(full[: len(full) // 2])
    with contextlib.redirect_stdout(io.StringIO()):
        g = elev.etopo_grid((-55, -50, -8, -3), 0.05, tmp_path)
    assert (tmp_path / "etopo" / BLOCK).read_bytes() == full
    assert g.data.size and (tmp_path / "etopo" / (BLOCK + ".ok")).exists()


def test_map_is_drawn_without_relief_when_relief_fails(tmp_path, monkeypatch):
    monkeypatch.setattr(elev, "ETOPO_BASE", "file:///nonexistent/")
    out = tmp_path / "m.png"
    with contextlib.redirect_stdout(io.StringIO()) as log:
        rm.main(["--kml", str(FIX / "your_species.kml"), "--elevation", "etopo",
                 "--data-dir", str(FIX / "natural_earth"), "--cache", str(tmp_path),
                 "--dpi", "60", "-o", str(out)])
    assert out.exists()
    assert "drawn without relief" in log.getvalue()


def test_copernicus_read_error_is_not_remembered_as_sea(tmp_path):
    tiles = tmp_path / "copernicus"
    with pytest.raises(elev.ReliefUnavailable):
        elev._cop_tile("Copernicus_DSM_COG_30_S10_00_W050_00_DEM", -10, -50, 30,
                       tiles, "/vsicurl/http://127.0.0.1:9/{name}.tif")
    assert not (tiles / "missing").exists()
