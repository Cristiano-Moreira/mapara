"""River names on the map.

Names come from Natural Earth (major rivers, installed with the program) and,
optionally, from OpenStreetMap (almost every named river, asked once per map
area and kept on disk). Pieces with the same name are joined, and names that
differ only by "Rio"/"Río", accents or case are merged.

Each chosen river is labelled with letters that follow its course, in italics
with a light halo, on a smooth stretch away from the points and the boxes in
the corners. Position along the river and side can be set by hand.

OpenStreetMap names require the credit "© OpenStreetMap contributors".
"""
from __future__ import annotations

import json
import math
import os
import re
import unicodedata
import urllib.parse
import urllib.request
from pathlib import Path

import numpy as np

from .geo import memo, natural_earth

OSM_CREDIT = "© OpenStreetMap contributors"
OVERPASS = ["https://overpass-api.de/api/interpreter",
            "https://overpass.kumi.systems/api/interpreter",
            "https://overpass.private.coffee/api/interpreter"]
PREFIXES = ("rio ", "río ", "rio do ", "rio da ", "river ", "r. ")


# ------------------------------------------------------------------ names
def key_of(name):
    """Name used to merge variants: no 'Rio', no accents, lower case."""
    s = unicodedata.normalize("NFKD", str(name)).encode("ascii", "ignore").decode()
    s = re.sub(r"\s+", " ", s.strip().lower())
    for p in ("rio ", "river ", "r. "):
        if s.startswith(p):
            s = s[len(p):]
    return s


def bare(name):
    """The name without a leading 'Rio'/'Río'/'River'."""
    n = str(name).strip()
    low = n.lower()
    for p in ("rio ", "río ", "river "):
        if low.startswith(p):
            return n[len(p):]
    return n


def label_text(name, prefix):
    """Default label: 'Rio Tapajós', 'R. Tapajós' or 'Tapajós'."""
    b = bare(name)
    return {"Rio": f"Rio {b}", "R.": f"R. {b}"}.get(prefix, b)


# ------------------------------------------------------------------ sources
def natural_earth_rivers(extent, data_dir):
    """{key: {'name', 'lines', 'source'}} from Natural Earth."""
    import pyogrio.raw
    import shapely
    w, e, s, n = extent
    shp = natural_earth("rivers", data_dir)
    meta, _, geom, fields = pyogrio.raw.read(
        str(shp), columns=["name", "name_pt"], bbox=(w, s, e, n), encoding="UTF-8")
    cols = dict(zip(meta["fields"], fields))
    out = {}
    for g, nm, pt in zip(shapely.from_wkb(geom), cols["name"], cols["name_pt"]):
        name = (nm or pt or "").strip()
        if not name:
            continue
        rec = out.setdefault(key_of(name), {"name": name, "lines": [],
                                            "source": "Natural Earth",
                                            "alt": set()})
        if pt and key_of(pt) != key_of(name):
            rec["alt"].add(pt)
        rec["lines"] += _lines(g)
    return out


def _lines(g):
    import shapely
    if g is None or g.is_empty:
        return []
    parts = shapely.get_parts(g)
    return [np.asarray(p.coords) for p in parts if p.geom_type == "LineString"]


def osm_box(extent):
    """The area asked from OpenStreetMap: the map area widened to whole
    degrees plus a margin, so small changes of the map need no new request."""
    w, e, s, n = extent
    return (math.floor(w - 0.5), math.ceil(e + 0.5),
            math.floor(s - 0.5), math.ceil(n + 0.5))


def _osm_dir(cache_dir):
    return Path(cache_dir) / "rivernames"


def osm_file_for(extent, cache_dir):
    """A kept OpenStreetMap answer covering the map area, or None."""
    w, e, s, n = extent
    d = _osm_dir(cache_dir)
    if not d.is_dir():
        return None
    for f in sorted(d.glob("osm_*.json")):
        try:
            bw, be, bs, bn = (float(v) for v in f.stem.split("_")[1:5])
        except ValueError:
            continue
        if bw <= w and be >= e and bs <= s and bn >= n:
            return f
    return None


def osm_cached(extent, cache_dir):
    return osm_file_for(extent, cache_dir) is not None


def fetch_osm(extent, cache_dir, report=None):
    """Ask OpenStreetMap (Overpass) for the named rivers around the map area
    and keep the answer on disk. Tries the next server if one is busy."""
    w, e, s, n = osm_box(extent)
    q = (f'[out:json][timeout:180];way["waterway"="river"]["name"]'
         f'({s},{w},{n},{e});out geom;')
    servers = [os.environ["MAPARA_OVERPASS_URL"]] \
        if os.environ.get("MAPARA_OVERPASS_URL") else OVERPASS
    last = None
    for i, base in enumerate(servers):
        if report:
            report("download", i, len(servers))
        try:
            if base.startswith("file://"):
                data = Path(urllib.request.url2pathname(base[7:])).read_bytes()
            else:
                from .hydrosheds import _opener
                req = urllib.request.Request(
                    base, data=urllib.parse.urlencode({"data": q}).encode(),
                    headers={"User-Agent": "Mapara (distribution maps)"})
                with _opener().open(req, timeout=200) as r:
                    data = r.read()
            js = json.loads(data)
            if "elements" not in js:
                raise RuntimeError(js.get("remark", "unexpected answer"))
            break
        except Exception as exc:  # noqa: BLE001 - busy server: try the next
            last = exc
    else:
        raise RuntimeError(f"the OpenStreetMap servers did not answer ({last})")
    rivers = []
    for el in js["elements"]:
        name = (el.get("tags") or {}).get("name", "").strip()
        geom = el.get("geometry") or []
        if name and len(geom) > 1:
            rivers.append({"name": name,
                           "coords": [[p["lon"], p["lat"]] for p in geom]})
    d = _osm_dir(cache_dir)
    d.mkdir(parents=True, exist_ok=True)
    f = d / f"osm_{w}_{e}_{s}_{n}.json"
    tmp = f.with_name(f.name + ".tmp")
    tmp.write_text(json.dumps(rivers), encoding="utf-8")
    tmp.replace(f)
    return f


def osm_rivers(extent, cache_dir):
    f = osm_file_for(extent, cache_dir)
    if f is None:
        return {}
    out = {}
    for r in json.loads(f.read_text(encoding="utf-8")):
        rec = out.setdefault(key_of(r["name"]), {"name": r["name"], "lines": [],
                                                 "source": "OpenStreetMap",
                                                 "alt": set()})
        if bare(r["name"]) != bare(rec["name"]) and r["name"].lower().startswith("rio"):
            rec["name"] = r["name"]          # prefer the 'Rio ...' spelling
        rec["lines"].append(np.asarray(r["coords"], float))
    return out


def rivers_in(extent, data_dir, cache_dir, use_osm=True):
    """All named rivers of the map area, largest first:
    [{'key', 'name', 'lines', 'source', 'km'}]."""
    def build():
        merged = {}
        try:
            merged.update(natural_earth_rivers(extent, data_dir))
        except Exception as exc:  # noqa: BLE001 - layer missing / offline
            print(f"River names: Natural Earth rivers not available ({exc})")
        if use_osm:
            for k, r in osm_rivers(extent, cache_dir).items():
                if k in merged:          # OSM geometry is more detailed
                    merged[k]["lines"] = r["lines"]
                    merged[k]["source"] = "OpenStreetMap"
                else:
                    merged[k] = r
        out = []
        for k, r in merged.items():
            km = sum(_length_km(_clip(ln, extent)) for ln in r["lines"])
            if km > 0:
                out.append(dict(r, key=k, km=km))
        return sorted(out, key=lambda r: -r["km"])
    from .geo import file_id
    osm = osm_file_for(extent, cache_dir) if use_osm else None
    stamp = file_id(osm) if osm else ""          # None: no names kept yet
    return memo("rivernames", (tuple(round(v, 3) for v in extent), str(data_dir),
                               str(cache_dir), use_osm, stamp), 4, build)


def _clip(line, extent):
    w, e, s, n = extent
    m = (line[:, 0] >= w) & (line[:, 0] <= e) & (line[:, 1] >= s) & (line[:, 1] <= n)
    return line[m]


def _length_km(line):
    if len(line) < 2:
        return 0.0
    lat = np.radians(line[:, 1].mean())
    d = np.diff(line, axis=0) * [111.32 * math.cos(lat), 110.57]
    return float(np.hypot(d[:, 0], d[:, 1]).sum())


# ------------------------------------------------------------------ drawing
def _main_path(river, extent):
    """The longest continuous stretch of the river inside the map."""
    import shapely
    w, e, s, n = extent
    lines = [ln for ln in river["lines"] if len(ln) > 1]
    if not lines:
        return None
    merged = shapely.line_merge(shapely.MultiLineString(lines))
    clipped = shapely.intersection(merged, shapely.box(w, s, e, n))
    parts = [p for p in shapely.get_parts(clipped) if p.geom_type == "LineString"]
    if not parts:
        return None
    return np.asarray(max(parts, key=lambda p: p.length).coords)


def _resample(xy, step):
    d = np.hypot(*np.diff(xy, axis=0).T)
    cum = np.concatenate([[0], np.cumsum(d)])
    if cum[-1] <= 0:
        return xy, cum
    t = np.arange(0, cum[-1], step)
    return np.column_stack([np.interp(t, cum, xy[:, 0]), np.interp(t, cum, xy[:, 1])]), t


def _smooth(xy, k):
    """Moving average over k points (ends padded by reflection)."""
    k = int(k)
    if k < 2 or len(xy) < 3:
        return xy
    k = min(k, len(xy) - 1)
    ker = np.ones(k) / k
    out = np.empty_like(xy, dtype=float)
    for j in (0, 1):
        pad = np.pad(xy[:, j], (k, k), mode="reflect")
        out[:, j] = np.convolve(pad, ker, mode="same")[k:-k]
    return out


def _letters(px, start, total, widths, off):
    """(x, y, rotation) of each letter on a gentle curve fitted through the
    stretch of the river under the label (a parabola in the river's own
    direction): letters follow the general course, not every small wiggle."""
    raw = px[int(start):int(start + total) + 1]
    if len(raw) < 3:
        return None
    cen = raw.mean(axis=0)
    u = np.linalg.svd(raw - cen, full_matrices=False)[2][0]
    if u[0] < 0 or (abs(u[0]) < 0.2 and u[1] < 0):
        u = -u                              # read left to right (or upwards)
    v = np.array([-u[1], u[0]])             # left of the reading direction
    sx, ty = (raw - cen) @ u, (raw - cen) @ v
    a, b, c0 = np.polyfit(sx, ty, 2) if np.ptp(sx) > 0 else (0.0, 0.0, 0.0)
    half = total / 2
    a = float(np.clip(a, -0.9 / total, 0.9 / total))   # at most a mild bend
    ss = np.linspace(-half * 1.3, half * 1.3, 800)
    curve = cen + np.outer(ss, u) + np.outer(a * ss ** 2 + b * ss + c0, v)
    arc = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(curve, axis=0).T))])
    pos = np.interp(0.0, ss, arc) - total / 2
    out = []
    for wd in widths:
        j = int(np.clip(np.searchsorted(arc, pos + wd / 2), 1, len(arc) - 2))
        d = curve[j + 1] - curve[j - 1]
        nrm = np.array([-d[1], d[0]]) / (np.hypot(*d) or 1)
        x, y = curve[j] + nrm * off
        out.append((x, y, math.degrees(math.atan2(d[1], d[0]))))
        pos += wd
    return out


def draw_river_labels(ax, extent, rivers, labels, style, avoid_px, dpi_scale=1.0):
    """Write the chosen river names along their course.
    labels: [{'key', 'text', 'pos' (0-1 or None = auto), 'side' (+1/-1)}]
    style: {'size', 'color', 'italic', 'halo'}; avoid_px: [(x, y, r)] in
    display pixels (points, corner boxes)."""
    import matplotlib.patheffects as pe
    from matplotlib.textpath import TextPath
    from matplotlib.font_manager import FontProperties
    by_key = {r["key"]: r for r in rivers}
    fig = ax.figure
    tr = ax.transData
    inv = tr.inverted()
    fp = FontProperties(size=style["size"],
                        style="italic" if style.get("italic", True) else "normal")
    k = fig.dpi / 72.0                      # points -> pixels
    halo = [pe.withStroke(linewidth=style.get("halo", 2.2), foreground="white")]
    bbox_ax = ax.get_window_extent()
    placed, done = [], []
    for lab in labels:
        river = by_key.get(lab["key"])
        if not lab.get("text"):
            continue
        if not river:
            print(f"WARNING: river label '{lab['text']}': no river of that name on this map")
            continue
        path = _main_path(river, extent)
        if path is None or len(path) < 2:
            print(f"WARNING: river label '{lab['text']}': the river is not inside the map")
            continue
        px = tr.transform(path)
        px, cum = _resample(px, 1.0)
        if len(px) < 10:
            continue
        px = _smooth(px, max(3, int(6 * k)))
        # word spacing: 0 = a normal space; 1 = about two letters wider
        space = style["size"] * (0.25 + 0.6 * float(style.get("word_spacing", 0) or 0))
        widths = [TextPath((0, 0), ch, prop=fp).get_extents().width
                  if ch.strip() else space for ch in lab["text"]]
        # letter spacing: 0 = normal; 1 = one extra letter width between letters
        track = style["size"] * (0.06 + 0.55 * float(style.get("spacing", 0) or 0))
        widths = [(wd + track) * k for wd in widths]
        total = sum(widths)
        if total >= cum[-1] * 0.95:
            print(f"WARNING: river label '{lab['text']}': the river is too short on this "
                  f"map for the name - use a smaller text or a shorter name")
            continue
        off = (style["size"] * 0.55 + 2.0) * k * (1 if lab.get("side", 1) >= 0 else -1)

        def fits(start):
            seg = px[int(start):int(start + total)]
            return len(seg) > 1 and all(
                bbox_ax.x0 < x < bbox_ax.x1 and bbox_ax.y0 < y < bbox_ax.y1
                for x, y in seg[:: max(1, len(seg) // 8)])

        def score(start):
            seg = px[int(start):int(start + total)]
            if len(seg) < 3 or not fits(start):
                return -1e9
            sm = _smooth(seg, max(5, int(total * 0.8)))[::4]
            ang = np.unwrap(np.arctan2(*np.diff(sm, axis=0).T[::-1]))
            bend = float(np.abs(np.diff(ang)).sum()) + float(np.ptp(ang))
            # distance from the whole length of the name (not only its centre)
            # to the points, boxes and names already placed
            near = 999.0
            if avoid_px or placed:
                obs = np.array([(x, y, r_) for x, y, r_ in avoid_px + placed])
                samp = seg[:: max(1, len(seg) // 12)]
                d = np.hypot(samp[:, None, 0] - obs[None, :, 0],
                             samp[:, None, 1] - obs[None, :, 1]) - obs[None, :, 2]
                near = float(d.min())
            clash = 400 if near < abs(off) + style["size"] * k else 0
            return -bend * 120 + min(near, 60) - clash

        span = len(px) - total - 1
        if lab.get("pos") is not None:
            starts = [max(0, min(span, lab["pos"] * len(px) - total / 2))]
        else:
            cands = list(np.linspace(0, span, 40))
            starts = sorted(cands, key=score, reverse=True)
        side = -1 if lab.get("side", 1) < 0 else 1
        layout = None
        for start in starts:
            layout = _letters(px, start, total, widths, side * abs(off))
            if layout and all(bbox_ax.x0 + 2 < x < bbox_ax.x1 - 2 and
                              bbox_ax.y0 + 2 < y < bbox_ax.y1 - 2
                              for x, y, _ in layout):
                break
            layout = None
        if layout is None:
            where = "at this position" if lab.get("pos") is not None else "on this map"
            print(f"WARNING: river label '{lab['text']}': the name does not fit "
                  f"inside the frame {where} - try another position or a shorter text")
            continue
        for ch, (x, y, rot) in zip(lab["text"], layout):
            kw = dict(fontproperties=fp, rotation=rot, rotation_mode="anchor",
                      ha="center", va="center", clip_on=True)
            # the white halo of every letter goes under all the letters, so a
            # halo never covers part of the neighbouring letter
            ax.text(*inv.transform((x, y)), ch, color="white", path_effects=halo,
                    zorder=6.9, **kw)
            ax.text(*inv.transform((x, y)), ch, color=style.get("color", "#1d3a57"),
                    zorder=7, **kw)
        seg = np.array([(x, y) for x, y, _ in layout])
        centre = seg[len(seg) // 2]
        placed.append((centre[0], centre[1], total / 2))
        frac = (start + total / 2) / len(px)
        print(f"River label '{lab['text']}' at {frac * 100:.0f}% of its course "
              f"({river['source']})")
        done.append((lab["text"], river["source"]))
    return done
