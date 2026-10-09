"""Builds both manuals: MANUAL_Mapara.pdf (Portuguese) and MANUAL_Mapara_EN.pdf
(English), here in docs/source/manual.

    cd docs/source/manual && python3 build_all.py

build_rev.py holds the Portuguese text and the whole design (CSS, cover,
contents). en_content1-3.py hold the English text. make_en.py writes
build_en.py from the design part of build_rev.py plus the English text.
Needs: weasyprint, pypdf (pip install weasyprint pypdf) and the DejaVu Sans font."""
import shutil
import subprocess
import sys
from pathlib import Path

here = Path(__file__).resolve().parent
for step in ("build_rev.py", "make_en.py", "build_en.py"):
    subprocess.run([sys.executable, step], cwd=here, check=True)
for made, final in (("Manual_Mapara.pdf", "MANUAL_Mapara.pdf"),
                    ("Manual_Mapara_EN.pdf", "MANUAL_Mapara_EN.pdf")):
    shutil.copy(here / made, here.parent.parent / final)
    (here / made).unlink()
for tmp in ("manual.html", "manual_en.html", "build_en.py"):
    (here / tmp).unlink(missing_ok=True)
print("manuals written to docs/")
