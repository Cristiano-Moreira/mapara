"""The edition printed in both manuals: the software version (read from
mapara/meta.py), the manual revision and its month. Change REVISION and the
months here when the manual is revised. The sources use the placeholders
@VERSION@, @REV@, @MONTH_PT@, @MONTH_PT_CAP@ and @MONTH_EN@."""
import re
from pathlib import Path

REVISION = 25
MONTH_PT = "dezembro de 2026"
MONTH_EN = "December 2026"

_META = Path(__file__).resolve().parents[3] / "mapara" / "meta.py"
VERSION = re.search(r'VERSION = "([^"]+)"', _META.read_text(encoding="utf-8")).group(1)


def fill(text):
    for key, value in (("@VERSION@", VERSION), ("@REV@", str(REVISION)),
                       ("@MONTH_PT_CAP@", MONTH_PT[:1].upper() + MONTH_PT[1:]),
                       ("@MONTH_PT@", MONTH_PT), ("@MONTH_EN@", MONTH_EN)):
        text = text.replace(key, value)
    left = re.findall(r"@[A-Z_]+@", text)
    if left:
        raise SystemExit(f"unknown placeholders in the manual: {sorted(set(left))}")
    return text
