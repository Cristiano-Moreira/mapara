"""0.19.10: launchers, folders created at start, safer export publishing and
the two manuals on the welcome screen."""
import os
import sys
import threading
import time
from pathlib import Path

import pytest

from conftest import FIX, ROOT, new_app


# ------------------------------------------------------------- launchers
def test_launchers_listen_only_on_this_computer():
    found = [p for p in (ROOT / "Mapara.command", ROOT / "Mapara.bat") if p.exists()]
    if not found:
        pytest.skip("the launchers are not in this folder")
    import re
    for p in found:
        text = p.read_text(encoding="utf-8")
        # 127.0.0.1, never the name "localhost": on some Windows computers the
        # browser looks localhost up as IPv6 (::1) and waits on a black page
        # while the program listens on IPv4 (a tester's Firefox, 0.19.10)
        assert "--server.address 127.0.0.1" in text, p.name
        assert "--server.address localhost" not in text, p.name
        urls = re.findall(r"http://[^\s/'\"]+", text)
        assert urls and all(u == "http://127.0.0.1:8501" for u in urls), (p.name, urls)


def test_the_windows_launcher_hides_the_coloured_welcome_message():
    """The Windows console showed Streamlit's colour codes as text ("[34m")."""
    p = ROOT / "Mapara.bat"
    if not p.exists():
        pytest.skip("the launcher is not in this folder")
    assert "--logger.hideWelcomeMessage true" in p.read_text(encoding="utf-8")


def test_the_program_answers_on_127_0_0_1_with_the_launcher_settings():
    """Starts the real program as the launchers do and asks it, by IPv4
    address, whether it is ready."""
    import socket
    import subprocess
    import sys
    import time
    import urllib.request
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    proc = subprocess.Popen(
        [sys.executable, "-m", "streamlit", "run", "app.py", "--server.port", str(port),
         "--server.address", "127.0.0.1", "--server.headless", "true",
         "--browser.gatherUsageStats", "false", "--logger.hideWelcomeMessage", "true"],
        cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    try:
        url = f"http://127.0.0.1:{port}/_stcore/health"
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        for _ in range(60):
            try:
                with opener.open(url, timeout=2) as r:
                    assert r.read().strip() == b"ok"
                    break
            except OSError:
                time.sleep(0.5)
        else:
            pytest.fail("the program did not answer on 127.0.0.1")
    finally:
        proc.terminate()
        out = proc.communicate(timeout=20)[0].decode(errors="replace")
    assert "You can now view" not in out          # welcome message hidden


def test_old_launcher_names_are_gone_and_messages_use_the_new_ones():
    assert not (ROOT / "Mapas.command").exists()
    assert not (ROOT / "Mapas.bat").exists()
    for name in ("Instalar.command", "Instalar.bat"):
        p = ROOT / name
        if p.exists():
            text = p.read_text(encoding="utf-8")
            assert "Mapas." not in text and "Mapara." in text, name


# ------------------------------------------------------- folders and manuals
def test_my_relief_is_created_at_start(tmp_path, monkeypatch):
    from mapara.ui import config
    for name in ("STYLE_DIR", "UPLOAD_DIR", "EXPORT_DIR", "MY_RELIEF_DIR"):
        monkeypatch.setattr(config, name, tmp_path / name.lower())
    config.ensure_folders()
    assert (tmp_path / "my_relief_dir").is_dir()


def test_manuals_are_found_next_to_the_program_or_in_docs(tmp_path, monkeypatch):
    from mapara.ui import config
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs" / "MANUAL_Mapara_EN.pdf").write_bytes(b"%PDF")
    (tmp_path / "MANUAL_Mapara.pdf").write_bytes(b"%PDF")
    monkeypatch.setattr(config, "APP_DIR", tmp_path)
    assert config._manual("MANUAL_Mapara.pdf") == tmp_path / "MANUAL_Mapara.pdf"
    assert config._manual("MANUAL_Mapara_EN.pdf") == tmp_path / "docs" / "MANUAL_Mapara_EN.pdf"
    assert config._manual("absent.pdf") == tmp_path / "absent.pdf"


@pytest.mark.usefixtures("clean_app")
def test_welcome_screen_offers_both_manuals(tmp_path, monkeypatch):
    from mapara.ui import main_area
    pt, en = tmp_path / "MANUAL_Mapara.pdf", tmp_path / "MANUAL_Mapara_EN.pdf"
    pt.write_bytes(b"%PDF-pt")
    en.write_bytes(b"%PDF-en")
    monkeypatch.setattr(main_area, "MANUAL_FILE", pt)
    monkeypatch.setattr(main_area, "MANUAL_FILE_EN", en)
    opened = []
    monkeypatch.setattr(main_area, "open_file", lambda p: opened.append(p))
    at = new_app()
    labels = [b.label for b in at.button]
    assert "Manual (Português)" in labels and "Manual (English)" in labels
    # since 1.0: the manual is opened from the Mapará folder, not downloaded
    next(b for b in at.button if b.label == "Manual (English)").click().run()
    assert opened == [str(en)]
    assert not [e for e in at.get("download_button") if "Manual" in e.proto.label]


@pytest.mark.usefixtures("clean_app")
def test_a_manual_that_cannot_be_opened_is_offered_as_download(tmp_path, monkeypatch):
    from mapara.ui import main_area
    pt, en = tmp_path / "MANUAL_Mapara.pdf", tmp_path / "MANUAL_Mapara_EN.pdf"
    pt.write_bytes(b"%PDF-pt")
    en.write_bytes(b"%PDF-en")
    monkeypatch.setattr(main_area, "MANUAL_FILE", pt)
    monkeypatch.setattr(main_area, "MANUAL_FILE_EN", en)

    def fail(p):
        raise OSError("no PDF reader")
    monkeypatch.setattr(main_area, "open_file", fail)
    at = new_app()
    next(b for b in at.button if b.label == "Manual (Português)").click().run()
    assert any("could not be opened" in c.value for c in at.caption)
    assert [e.proto.label for e in at.get("download_button")
            if "Manual" in e.proto.label] == ["Manual (Português)"]


# ---------------------------------------------------------------- exports
def test_two_exports_with_the_same_name_never_mix_figure_and_record(tmp_path):
    from mapara.ui.main_area import _publish
    out, rec = tmp_path / "map.png", tmp_path / "map_png_record.txt"
    jobs = []
    for i in range(10):
        private = tmp_path / f"private{i}.png"
        private.write_bytes(f"figure {i}".encode() * 20000)
        jobs.append((private, f"record {i}"))
    threads = [threading.Thread(target=_publish, args=(p, out, r, rec)) for p, r in jobs]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    import re
    n_fig = re.match(rb"figure (\d+)", out.read_bytes()).group(1).decode()
    assert rec.read_text(encoding="utf-8") == f"record {n_fig}"
    assert not [p for p in tmp_path.iterdir() if p.name.endswith(".tmp")]


@pytest.mark.usefixtures("clean_app")
def test_a_failure_saving_the_copy_never_blocks_the_download(monkeypatch):
    from mapara.ui import main_area

    def boom(*a, **k):
        raise main_area.PublishError(OSError("disk full"), True, [])
    monkeypatch.setattr(main_area, "_publish", boom)
    at = new_app(["your_species.kml"], export_dpi=300)
    [b for b in at.button if b.label == "Create file"][0].click().run()
    assert not at.exception
    exp = at.session_state["export"]
    assert Path(exp["path"]).exists()
    assert any("could not be saved" in w.value for w in at.warning)
    assert not any("A copy is also saved" in c.value for c in at.caption)
    assert any(e.proto.label.startswith("Download") for e in at.get("download_button"))


@pytest.mark.usefixtures("clean_app")
def test_an_expired_download_says_to_create_the_file_again():
    at = new_app(["your_species.kml"], export_dpi=300)
    [b for b in at.button if b.label == "Create file"][0].click().run()
    Path(at.session_state["export"]["path"]).unlink()
    at.run()
    assert "export" not in at.session_state
    assert any("no longer available" in w.value for w in at.warning)


@pytest.mark.usefixtures("clean_app")
def test_an_open_tab_keeps_its_download_folder_alive_whenever_it_is_used():
    at = new_app(["your_species.kml"], export_dpi=300)
    [b for b in at.button if b.label == "Create file"][0].click().run()
    folder = Path(at.session_state["export"]["path"]).parent
    old = time.time() - 5 * 86400
    os.utime(folder, (old, old))
    at.run()                                # any redraw of the Export tab
    assert folder.stat().st_mtime > time.time() - 120


# ----------------------------------------------------------- older libraries
def test_nothing_needs_a_rasterio_newer_than_the_fallback_allows():
    """requirements-flexible.txt allows rasterio 1.4 (older Macs get it). CRS.equals
    exists only from rasterio 1.5, so relief from your own files broke there."""
    import re
    for p in (ROOT / "mapara").rglob("*.py"):
        text = p.read_text(encoding="utf-8")
        assert not re.search(r"CRS[^\n]*\.equals\(", text), f"{p.name} uses CRS.equals"


# ------------------------------------------- installing a zip never deletes user files
def _basins_zip(where):
    """A valid HydroBASINS zip, as downloaded from hydrosheds.org."""
    import zipfile
    z = where / "hybas_sa_lev01-12_v1c.zip"
    with zipfile.ZipFile(z, "w") as zf:
        for p in (FIX / "basins").iterdir():
            zf.write(p, p.name)
    return z


def _install(z, product="basins"):
    import contextlib
    import io
    from mapara import hydrosheds as hs
    with contextlib.redirect_stdout(io.StringIO()):
        return hs.install_zip(z, product, "sa", z.parent / "cache")


def test_zip_install_keeps_a_user_folder_with_the_same_name(tmp_path):
    """The reviewer's case: a folder named like the zip, holding the user's
    notes. The notes survive and the data go to a free name next to it."""
    from mapara import hydrosheds as hs
    z = _basins_zip(tmp_path)
    mine = tmp_path / "hybas_sa_lev01-12_v1c"
    mine.mkdir()
    (mine / "research_notes.txt").write_text("my notes", encoding="utf-8")
    shp = _install(z)
    assert (mine / "research_notes.txt").read_text(encoding="utf-8") == "my notes"
    assert shp.exists() and shp.parent != mine
    assert hs.installed("basins", tmp_path, "sa")


def test_zip_install_keeps_a_user_folder_named_like_the_old_partial(tmp_path):
    z = _basins_zip(tmp_path)
    old = tmp_path / "hybas_sa_lev01-12_v1c.partial"
    old.mkdir()
    (old / "notes.txt").write_text("keep me", encoding="utf-8")
    _install(z)
    assert (old / "notes.txt").read_text(encoding="utf-8") == "keep me"


def test_zip_install_replaces_only_its_own_untouched_earlier_install(tmp_path):
    z = _basins_zip(tmp_path)
    first = _install(z).parent
    assert first.name == "hybas_sa_lev01-12_v1c"
    assert _install(z).parent == first                  # replaced, no duplicate
    assert not (tmp_path / "hybas_sa_lev01-12_v1c_2").exists()
    (first / "added_by_me.txt").write_text("x", encoding="utf-8")
    third = _install(z).parent                          # now it holds a user file
    assert (first / "added_by_me.txt").exists() and third != first


def test_zip_install_never_replaces_an_edited_file_of_an_earlier_install(tmp_path):
    """The reviewer's case: a file of an earlier install was edited and another
    removed. Reinstalling must not overwrite the edit, so the data go to a new
    folder next to it."""
    z = _basins_zip(tmp_path)
    first = _install(z).parent
    prj = next(first.glob("*.prj"))
    prj.write_text("edited by me", encoding="utf-8")
    next(first.glob("*.shx")).unlink()                 # now incomplete
    again = _install(z).parent
    assert prj.read_text(encoding="utf-8") == "edited by me"
    assert again != first and next(again.glob("*.shx")).exists()


def test_zip_install_repairs_its_own_install_when_files_are_only_missing(tmp_path):
    z = _basins_zip(tmp_path)
    first = _install(z).parent
    shx = next(first.glob("*.shx"))
    shx.unlink()
    assert _install(z).parent == first and shx.exists()
    assert not (tmp_path / "hybas_sa_lev01-12_v1c_2").exists()


def test_zip_install_failure_leaves_no_temporary_folder_and_no_damage(tmp_path):
    import zipfile
    z = tmp_path / "hybas_sa_lev01-12_v1c.zip"
    with zipfile.ZipFile(z, "w") as zf:
        zf.writestr("readme.txt", "no shapefile here")
    mine = tmp_path / "hybas_sa_lev01-12_v1c"
    mine.mkdir()
    (mine / "notes.txt").write_text("x", encoding="utf-8")
    with pytest.raises(RuntimeError):
        _install(z)
    assert (mine / "notes.txt").exists() and z.exists()
    assert not [p for p in tmp_path.iterdir() if p.name.endswith(".partial")]


def test_a_zip_the_user_placed_outside_the_managed_folder_is_kept(tmp_path):
    """Installing rivers prepares a compact copy and deletes the full files,
    but a zip the user put in the Mapara folder (not in hydrosheds/) is kept."""
    import zipfile
    z = tmp_path / "HydroRIVERS_v10_sa_shp.zip"
    with zipfile.ZipFile(z, "w") as zf:
        for e in ("shp", "shx", "dbf", "prj"):
            zf.write(FIX / f"HydroRIVERS_v10_test.{e}", f"HydroRIVERS_v10_sa_shp/HydroRIVERS_v10_sa.{e}")
    _install(z, "rivers")
    assert z.exists()


# ------------------------------------------------------- figure and record as a pair
def test_each_format_keeps_its_own_record(tmp_path):
    """The reviewer's case: a PNG and then a PDF under the same name each keep
    their own record (before 0.19.10 the PDF's record replaced the PNG's)."""
    from mapara.ui.main_area import _publish, record_path
    for fmt in ("png", "pdf", "svg", "tif"):
        out = tmp_path / f"map.{fmt}"
        private = tmp_path / f"private.{fmt}"
        private.write_bytes(fmt.encode())
        _publish(private, out, f"record of the {fmt}", record_path(out))
    for fmt in ("png", "pdf", "svg", "tif"):
        assert (tmp_path / f"map_{fmt}_record.txt").read_text(encoding="utf-8") == \
            f"record of the {fmt}"


def test_a_failure_halfway_puts_the_previous_pair_back(tmp_path, monkeypatch):
    """Putting the new figure in place works but the record fails: the old
    figure and the old record are restored, never new figure + old record."""
    import os
    from mapara.ui import main_area
    out, rec = tmp_path / "map.png", tmp_path / "map_png_record.txt"
    out.write_bytes(b"old figure")
    rec.write_text("old record", encoding="utf-8")
    private = tmp_path / "private.png"
    private.write_bytes(b"new figure")
    real = os.replace

    def flaky(src, dst):
        if str(dst) == str(rec) and ".tmp" in str(src):
            raise PermissionError("the record is open in another program")
        return real(src, dst)
    monkeypatch.setattr(main_area.os, "replace", flaky)
    with pytest.raises(OSError):
        main_area._publish(private, out, "new record", rec)
    assert out.read_bytes() == b"old figure"
    assert rec.read_text(encoding="utf-8") == "old record"
    assert sorted(p.name for p in tmp_path.iterdir()) == \
        ["map.png", "map_png_record.txt", "private.png"]


def test_a_failed_recovery_is_reported_with_what_is_left(tmp_path, monkeypatch):
    """The reviewer's case: the record cannot be put in place and the earlier
    figure cannot be put back either. The error must say the folder was not
    restored and name the files there, never claim the old pair is intact."""
    import os
    from mapara.ui import main_area
    out, rec = tmp_path / "map.png", tmp_path / "map_png_record.txt"
    out.write_bytes(b"old figure")
    rec.write_text("old record", encoding="utf-8")
    private = tmp_path / "private.png"
    private.write_bytes(b"new figure")
    real = os.replace

    def flaky(src, dst):
        if str(dst) == str(rec) and ".tmp" in str(src):
            raise PermissionError("the record is open in another program")
        if str(dst) == str(out) and str(src).endswith(".old"):
            raise PermissionError("the figure is open in another program")
        return real(src, dst)
    monkeypatch.setattr(main_area.os, "replace", flaky)
    with pytest.raises(main_area.PublishError) as info:
        main_area._publish(private, out, "new record", rec)
    assert info.value.restored is False
    assert "map.png" in info.value.left
    assert any(n.endswith("_map.png.old") for n in info.value.left)
    old = [p for p in tmp_path.iterdir() if p.name.endswith("_map.png.old")]
    assert old and old[0].read_bytes() == b"old figure"     # earlier figure kept


def test_a_backup_that_cannot_be_deleted_does_not_turn_a_save_into_a_failure(
        tmp_path, monkeypatch):
    """The reviewer's case: both new files are in place, only deleting the
    hidden earlier copy fails. The save succeeded and must be reported so."""
    import pathlib
    from mapara.ui import main_area
    out, rec = tmp_path / "map.png", tmp_path / "map_png_record.txt"
    out.write_bytes(b"old figure")
    rec.write_text("old record", encoding="utf-8")
    private = tmp_path / "private.png"
    private.write_bytes(b"new figure")
    real = pathlib.Path.unlink

    def stubborn(self, *a, **k):
        if self.name.endswith(".old"):
            raise PermissionError("in use")
        return real(self, *a, **k)
    monkeypatch.setattr(pathlib.Path, "unlink", stubborn)
    left = main_area._publish(private, out, "new record", rec)
    assert out.read_bytes() == b"new figure"
    assert rec.read_text(encoding="utf-8") == "new record"
    assert len(left) == 2 and all(n.endswith(".old") for n in left)


@pytest.mark.usefixtures("clean_app")
def test_the_interface_never_promises_an_intact_earlier_copy_after_a_failed_recovery(
        monkeypatch):
    from mapara.ui import main_area

    def boom(*a, **k):
        raise main_area.PublishError(OSError("locked"), False,
                                     ["map.png", ".ab12_map.png.old"])
    monkeypatch.setattr(main_area, "_publish", boom)
    at = new_app(["your_species.kml"], export_dpi=300)
    [b for b in at.button if b.label == "Create file"][0].click().run()
    assert any("could not be fully put back" in e.value and ".ab12_map.png.old" in e.value
               for e in at.error)
    assert not any("left there unchanged" in w.value for w in at.warning)
    assert any(e.proto.label.startswith("Download") for e in at.get("download_button"))


@pytest.mark.usefixtures("clean_app")
def test_saved_copy_message_only_after_a_real_save(monkeypatch):
    """When the second half of saving fails, the app says so (and keeps saying
    so on the next redraws), offers the download, and never claims a copy."""
    import os
    from mapara.ui import main_area
    real = os.replace

    def flaky(src, dst):
        if str(dst).endswith("_record.txt") and ".tmp" in str(src):
            raise PermissionError("locked")
        return real(src, dst)
    monkeypatch.setattr(main_area.os, "replace", flaky)
    at = new_app(["your_species.kml"], export_dpi=300)
    [b for b in at.button if b.label == "Create file"][0].click().run()
    for _ in range(2):                       # the first draw and a later redraw
        assert any("could not be saved" in w.value for w in at.warning)
        assert not any("A copy is also saved" in c.value for c in at.caption)
        assert any(e.proto.label.startswith("Download") for e in at.get("download_button"))
        at.run()
    assert not (ROOT / "exports" / "map.png").exists()


@pytest.mark.usefixtures("clean_app")
def test_the_record_names_its_figure_and_its_checksum():
    import hashlib
    at = new_app(["your_species.kml"], export_dpi=300)
    [b for b in at.button if b.label == "Create file"][0].click().run()
    fig = (ROOT / "exports" / "map.png").read_bytes()
    rec = (ROOT / "exports" / "map_png_record.txt").read_text(encoding="utf-8")
    assert hashlib.sha256(fig).hexdigest() in rec
    assert any("map_png_record.txt" in c.value for c in at.caption)


# ------------------------------------------------------------- installers and launchers
def _run_mac_installer(tmp_path, pinned_ok, flexible_ok):
    """Runs the real Instalar.command with a stand-in python3.13 that records
    the commands it receives and pretends old libraries still import."""
    import shutil
    import subprocess
    if sys.platform.startswith("win") or not shutil.which("bash") or \
            not (ROOT / "Instalar.command").exists():
        pytest.skip("the Mac installer is tested on macOS and Linux")
    bindir = tmp_path / "bin"
    bindir.mkdir()
    fake = bindir / "python3.13"
    fake.write_text(f'''#!/bin/bash
echo "$*" >> "{tmp_path}/log"
case "$*" in
  "--version") echo "Python 3.13.16";;
  *"--upgrade pip"*) exit 0;;
  *"requirements.txt"*) exit {0 if pinned_ok else 1};;
  *"requirements-flexible.txt"*) exit {0 if flexible_ok else 1};;
  "-c "*) exit 0;;
esac
''', encoding="utf-8")
    fake.chmod(0o755)
    work = tmp_path / "mapara"
    work.mkdir()
    shutil.copy(ROOT / "Instalar.command", work)
    env = dict(os.environ, PATH=f"{bindir}{os.pathsep}{os.environ['PATH']}")
    res = subprocess.run(["bash", str(work / "Instalar.command")], input="\n\n",
                         capture_output=True, text=True, env=env, timeout=60)
    log = (tmp_path / "log").read_text(encoding="utf-8").splitlines()
    return res, [line for line in log if "pip install" in line and "upgrade pip" not in line]


def test_mac_installer_falls_back_even_when_old_libraries_still_import(tmp_path):
    """The reviewer's case: the tested versions cannot be installed but older
    libraries are importable. The fallback list must still be installed."""
    res, pips = _run_mac_installer(tmp_path, pinned_ok=False, flexible_ok=True)
    assert res.returncode == 0
    assert pips == ["-m pip install --only-binary :all: -r requirements.txt",
                    "-m pip install --only-binary :all: -r requirements-flexible.txt"]
    assert "not the exact tested ones" in res.stdout


def test_mac_installer_reports_failure_when_nothing_installs(tmp_path):
    res, _ = _run_mac_installer(tmp_path, pinned_ok=False, flexible_ok=False)
    assert res.returncode == 1 and "did NOT finish" in res.stdout
    assert "Done." not in res.stdout


def test_mac_installer_uses_only_the_tested_versions_when_they_install(tmp_path):
    res, pips = _run_mac_installer(tmp_path, pinned_ok=True, flexible_ok=True)
    assert res.returncode == 0
    assert pips == ["-m pip install --only-binary :all: -r requirements.txt"]


def test_installers_check_every_library_and_prefer_ready_made_packages():
    for name in ("Instalar.command", "Instalar.bat"):
        p = ROOT / name
        if not p.exists():
            pytest.skip("the installers are not in this folder")
        text = p.read_text(encoding="utf-8")
        assert "--only-binary :all: -r requirements.txt" in text, name
        assert "--only-binary :all: -r requirements-flexible.txt" in text, name
        assert "--prefer-binary" not in text, name     # never compile from source
        assert "import streamlit, rasterio, pyogrio, shapely, matplotlib, scipy, numpy" in text


def test_windows_scripts_keep_their_window_and_crlf():
    """start /b would make the hidden helper share (and hide) the launcher's
    own window. Every line of a .bat must end in CRLF."""
    for name in ("Mapara.bat", "Instalar.bat"):
        p = ROOT / name
        if not p.exists():
            pytest.skip("the launchers are not in this folder")
        raw = p.read_bytes()
        lines = raw.split(b"\n")[:-1]
        assert lines and all(line.endswith(b"\r") for line in lines), name
        assert b'start "" /b' not in raw, name


# ----------------------------------------------------------------- test isolation
@pytest.mark.usefixtures("clean_app")
def test_a_leftover_session_file_in_the_program_folder_changes_nothing():
    """The reviewer's order-dependent failures (one taxon instead of six, no
    Remove button) came from settings remembered by another run. Each test now
    has its own file, so a leftover one in the program folder is ignored."""
    import json
    import re
    stale = ROOT / ".last_session.json"
    stale.write_text(json.dumps({"group_mode": "file", "data_folder": "/nowhere",
                                 "_version": "0.19.10"}), encoding="utf-8")
    try:
        at = new_app(["south_america_beetles.csv"], group_mode="species")
        css = " ".join(m.value for m in at.markdown if "st-key-cpop-" in m.value)
        assert len(set(re.findall(r"st-key-cpop-(\d+) button", css))) == 6
        assert at.session_state["data_folder"] == str(FIX)
    finally:
        stale.unlink(missing_ok=True)


def test_the_program_still_remembers_settings_in_its_own_folder(monkeypatch):
    from mapara.ui import state
    monkeypatch.delenv("MAPARA_SESSION_FILE", raising=False)
    assert state.last_session_file() == state.LAST_SESSION
    assert state.LAST_SESSION.name == ".last_session.json"
