"""Builds the three release zips into dist/ and checks them:

    python3 tools/make_release.py

  Mapara_mac_v<version>.zip         package for Mac users (folder Mapara/)
  Mapara_windows_v<version>.zip     package for Windows users (folder Mapara/)
  mapara_repository_v<version>.zip  the whole repository (code, tests, docs, sources)

The version comes from mapara/meta.py. The script stops with an error if a
package breaks the rules in DEVELOPER.md ("What the packages contain")."""
import re
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "dist"
VERSION = re.search(r'VERSION = "([^"]+)"',
                    (ROOT / "mapara" / "meta.py").read_text(encoding="utf-8")).group(1)
DATE = (2026, 10, 7, 12, 0, 0)            # fixed date: the same files give the same zip

COMMON = ["app.py", "relief_map.py", "LICENSE", "CITATION.cff", "requirements.txt",
          "requirements-flexible.txt", ".streamlit/config.toml"]
PER_OS = {"mac": ["Mapara.command", "Instalar.command"],
          "windows": ["Mapara.bat", "Instalar.bat"]}
GUIDE = {"mac": "Mac", "windows": "Windows"}
# never in a user package: folders where users keep data, and development files
USER_FORBIDDEN = ("styles/", "exports/", "my_relief/", "hydrosheds/", ".relief_cache/",
                  "tests/", "docs/", "tools/", ".github/", ".uploads/", "natural_earth/")
JUNK = ("__pycache__", ".pyc", ".DS_Store", "Thumbs.db", ".pytest_cache", ".last_session",
        ".tests_running", "_record.txt", ".mapara", ".part")
# generated test data, rebuilt by tests/make_fixtures.py
FIXTURES = ("tests/fixtures/natural_earth/", "tests/fixtures/cop/",
            "tests/fixtures/etopo_src/", "tests/fixtures/basins/", "tests/fixtures/lakes/",
            "tests/fixtures/HydroRIVERS_v10_test.", "tests/fixtures/cris.tif")


def fail(msg):
    sys.exit(f"ERROR: {msg}")


def code_files():
    return sorted(p.relative_to(ROOT).as_posix() for p in (ROOT / "mapara").rglob("*")
                  if p.is_file() and "__pycache__" not in p.parts and p.suffix != ".pyc")


def leia_me():
    text = (ROOT / "tools" / "LEIA-ME.txt").read_text(encoding="utf-8")
    return text.replace("{VERSION}", VERSION).replace("\r\n", "\n").replace("\n", "\r\n")


def add(z, arcname, data, executable=False):
    info = zipfile.ZipInfo(arcname, DATE)
    info.compress_type = zipfile.ZIP_DEFLATED
    info.external_attr = ((0o755 if executable else 0o644) | 0o100000) << 16
    z.writestr(info, data)


def add_dirs(z, names):
    dirs = set()
    for n in names:
        parts = n.split("/")[:-1]
        for i in range(1, len(parts) + 1):
            dirs.add("/".join(parts[:i]) + "/")
    for d in sorted(dirs):
        info = zipfile.ZipInfo(d, DATE)
        info.external_attr = (0o755 | 0o040000) << 16 | 0x10
        z.writestr(info, b"")


def user_package(osname):
    path = DIST / f"Mapara_{osname}_v{VERSION}.zip"
    entries = {}                               # name in package -> bytes
    for f in COMMON + code_files() + PER_OS[osname]:
        entries[f] = (ROOT / f).read_bytes()
    docs = {"MANUAL_Mapara.pdf": "docs/MANUAL_Mapara.pdf",
            "MANUAL_Mapara_EN.pdf": "docs/MANUAL_Mapara_EN.pdf",
            f"INSTALACAO_{GUIDE[osname]}.pdf": f"docs/INSTALACAO_{GUIDE[osname]}.pdf",
            f"INSTALLATION_{GUIDE[osname]}.pdf": f"docs/INSTALLATION_{GUIDE[osname]}.pdf"}
    for name, src in docs.items():
        entries[name] = (ROOT / src).read_bytes()
    entries["LEIA-ME.txt"] = leia_me().encode("utf-8")
    names = [f"Mapara/{n}" for n in sorted(entries)]
    with zipfile.ZipFile(path, "w") as z:
        add_dirs(z, names)
        for n in sorted(entries):
            add(z, f"Mapara/{n}", entries[n], executable=n.endswith(".command"))
    return path


def repository_package():
    path = DIST / f"mapara_repository_v{VERSION}.zip"
    out = subprocess.run(["git", "ls-files", "-co", "--exclude-standard"], cwd=ROOT,
                         capture_output=True, text=True, check=True).stdout.split("\n")
    files = sorted(f for f in out if f and (ROOT / f).is_file()
                   and not f.startswith(FIXTURES) and not f.startswith("dist/"))
    names = [f"mapara/{f}" for f in files]
    with zipfile.ZipFile(path, "w") as z:
        add_dirs(z, names)
        for f in files:
            add(z, f"mapara/{f}", (ROOT / f).read_bytes(), executable=f.endswith(".command"))
    return path


def check_launchers(read, prefix):
    for name in ("Mapara.command", "Mapara.bat"):
        try:
            text = read(prefix + name).decode("utf-8")
        except KeyError:
            continue
        if "--server.address localhost" not in text:
            fail(f"{name} does not pass --server.address localhost")
    for name in ("Mapara.bat", "Instalar.bat", "LEIA-ME.txt"):
        try:
            data = read(prefix + name)
        except KeyError:
            continue
        lines = data.split(b"\n")
        if lines[-1] == b"":
            lines = lines[:-1]
        bad = [i + 1 for i, line in enumerate(lines) if not line.endswith(b"\r")]
        if bad:
            fail(f"{name}: lines without CRLF: {bad[:10]}")


def check(path, user):
    with zipfile.ZipFile(path) as z:
        names = z.namelist()
        prefix = names[0].split("/")[0] + "/"
        rel = [n[len(prefix):] for n in names]
        for n in rel:
            if any(j in n for j in JUNK) and not n.startswith("tests/"):
                fail(f"{path.name}: junk file {n}")
            if Path(n).name.startswith("Mapas."):
                fail(f"{path.name}: old launcher {n}")
            if user and n.startswith(USER_FORBIDDEN):
                fail(f"{path.name}: must not contain {n}")
            if not user and n.startswith(FIXTURES):
                fail(f"{path.name}: generated test data {n}")
        for info in z.infolist():
            if info.filename.endswith(".command") and not (info.external_attr >> 16) & 0o100:
                fail(f"{path.name}: {info.filename} is not executable")
        check_launchers(z.read, prefix)
        need = (["app.py", "mapara/meta.py", "LEIA-ME.txt", "MANUAL_Mapara.pdf",
                 "MANUAL_Mapara_EN.pdf", ".streamlit/config.toml"] if user else
                ["app.py", "tests/make_fixtures.py", "tools/make_release.py",
                 "docs/source/manual/build_all.py", "docs/source/guides/build_guides.py",
                 "my_relief/.keep", "docs/MANUAL_Mapara.pdf"])
        for n in need:
            if n not in rel:
                fail(f"{path.name}: {n} missing")
        meta = z.read(prefix + "mapara/meta.py").decode("utf-8")
        cff = z.read(prefix + "CITATION.cff").decode("utf-8")
        req = z.read(prefix + "requirements.txt").decode("utf-8").splitlines()[0]
        if f'VERSION = "{VERSION}"' not in meta or f'version: "{VERSION}"' not in cff \
                or f"Mapará {VERSION} " not in req:
            fail(f"{path.name}: version {VERSION} not in meta.py, CITATION.cff and "
                 "requirements.txt")
        if user and f"MAPARÁ {VERSION}" not in z.read(prefix + "LEIA-ME.txt").decode("utf-8"):
            fail(f"{path.name}: LEIA-ME.txt has the wrong version")
    print(f"ok  {path.name}  ({len(names)} entries, {path.stat().st_size / 1e6:.1f} MB)")


def check_pdfs():
    try:
        from pypdf import PdfReader
    except ImportError:
        print("pypdf not installed: PDF versions not checked")
        return
    for pdf in sorted((ROOT / "docs").glob("*.pdf")):
        text = PdfReader(pdf).pages[1].extract_text() + PdfReader(pdf).pages[0].extract_text()
        if VERSION not in text:
            fail(f"{pdf.name} does not mention version {VERSION}. Rebuild it.")


if __name__ == "__main__":
    DIST.mkdir(exist_ok=True)
    check_pdfs()
    for osname in ("mac", "windows"):
        check(user_package(osname), user=True)
    check(repository_package(), user=False)
