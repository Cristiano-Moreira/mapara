"""How much memory an export will need, and how much the computer has, so a
too-large export is announced before it starts instead of freezing the
computer. The estimate comes from measured exports (0.19.7): about 13 bytes
per relief cell plus 7 per figure pixel, on top of ~0.3 GB for the program.
Since 1.0.0rc11 a PNG or TIFF is converted to RGB by Pillow after matplotlib
has drawn it. On its own that step needs about 8 bytes per pixel, but it
comes after the relief work, whose peak is higher: in full exports with
relief (rc12, 17 x 31 cm, 600 and 1200 dpi) a PNG peaked 1 to 1.8 bytes per
pixel above the same map as PDF (2441 against 2217 MB at 1200 dpi; rc11,
with more copies, peaked at 3878 MB). So 2 bytes per pixel are added for PNG
and TIFF only. The relief size limit is left as it was, so the relief of a
map does not get coarser. Since 1.0.0 a map with relief also reads the
Natural Earth land outlines for its sea and for cutting the rivers at the
coast: in a full Copernicus export (7.5 x 5.9 degrees, 17 cm, 600 dpi, 8.1
million relief cells) the peak rose by about 140 MB, nearly all of it a fixed
cost of the outline libraries and polygons, so RELIEF_EXTRA_MB is added to
maps with relief (the relief size limit still unchanged)."""
from __future__ import annotations

import os

BASE_MB = 300
PER_RELIEF_CELL = 13.0
PER_FIGURE_PIXEL = 7.0
RGB_PIXEL = 2.0           # PNG and TIFF only (rc12, measured)
RELIEF_EXTRA_MB = 150     # outlines for the sea and the river cut (1.0.0, measured)
SAFE_SHARE = 0.4          # leave the rest for the browser and other programs


def total_ram_mb():
    """The computer's memory in MB (None if it cannot be found)."""
    try:
        if hasattr(os, "sysconf"):
            return os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES") / 1e6
    except (ValueError, OSError):
        pass
    try:                                   # Windows
        import ctypes

        class _M(ctypes.Structure):
            _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong),
                        ("ullTotalPhys", ctypes.c_ulonglong),
                        ("ullAvailPhys", ctypes.c_ulonglong),
                        ("ullTotalPageFile", ctypes.c_ulonglong),
                        ("ullAvailPageFile", ctypes.c_ulonglong),
                        ("ullTotalVirtual", ctypes.c_ulonglong),
                        ("ullAvailVirtual", ctypes.c_ulonglong),
                        ("sullAvailExtendedVirtual", ctypes.c_ulonglong)]
        m = _M()
        m.dwLength = ctypes.sizeof(_M)
        ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
        return m.ullTotalPhys / 1e6
    except Exception:  # noqa: BLE001
        return None


def export_mb(width_cm, height_cm, dpi, relief=True, max_quality=False, rgb=False):
    """Estimated peak memory (MB) of an export. rgb: a PNG or TIFF, converted
    to RGB after drawing."""
    px = (width_cm / 2.54 * dpi) * (height_cm / 2.54 * dpi)
    cells = px * (4 if max_quality else 1) if relief else 0
    per_px = PER_FIGURE_PIXEL + (RGB_PIXEL if rgb else 0)
    extra = RELIEF_EXTRA_MB if relief else 0
    return BASE_MB + extra + (cells * PER_RELIEF_CELL + px * per_px) / 1e6


def safe_mb():
    ram = total_ram_mb()
    return ram * SAFE_SHARE if ram else None


def relief_cell_limit():
    """The most relief cells that fit safely in this computer's memory."""
    s = safe_mb()
    if not s:
        return 150e6
    return max(10e6, min(150e6, (s - BASE_MB) * 1e6 / (PER_RELIEF_CELL + PER_FIGURE_PIXEL)))


def export_mb_for(args):
    """Estimated peak memory (MB) of exporting exactly these settings: the map
    area is worked out as the export will do it (manual bounds, or the points
    plus margins), without needing a drawn preview."""
    import math
    from .layout import auto_extent
    if args.extent:
        w, e, s, n = args.extent
    else:
        pts = getattr(args, "points", None) or []
        if not pts:
            return BASE_MB
        w, e, s, n = auto_extent(pts, args.margin, args.interval, args.width_cm)
    if not (e > w and n > s):
        return BASE_MB
    aspect = 1.0 / math.cos(math.radians((s + n) / 2))
    width_in = args.width_cm / 2.54
    map_w = width_in * 0.80
    map_h = map_w * (n - s) / (e - w) * aspect
    height_cm = map_h / 0.80 * 2.54
    out = str(getattr(args, "output", "") or "").lower()
    return export_mb(args.width_cm, height_cm, args.dpi, relief=bool(args.relief),
                     max_quality=bool(getattr(args, "max_quality", False)),
                     rgb=out.endswith((".png", ".tif", ".tiff")))
