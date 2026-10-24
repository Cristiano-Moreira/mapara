"""Everything placed on or around the map: borders, the locator map
(inset), corner placement, scale bar, north arrow, point names and the
coordinate frame."""
from __future__ import annotations

import math

from matplotlib.ticker import FuncFormatter

from .geo import draw_lines, natural_earth, polygon_patch, read_geoms

LINE_STYLES = {"solid": None, "dashed": (4, 2), "long dashes": (8, 3),
               "dotted": (1, 1.6), "dash-dot": (5, 2, 1, 2)}


def countries_with_states(extent, data_dir):
    """Names of the countries whose state borders fall in the map area."""
    import pyogrio.raw
    w, e, s, n = extent
    try:
        meta, _, _, fields = pyogrio.raw.read(
            str(natural_earth("states", data_dir)), columns=["ADM0_NAME"],
            bbox=(w, s, e, n), encoding="UTF-8", read_geometry=False)
        return sorted({str(v) for v in fields[0] if v})
    except Exception:  # noqa: BLE001 - layer not available yet
        return []


def draw_borders(ax, extent, which, data_dir, style, state_countries=None):
    """Country and/or state borders. state_countries: draw state borders only
    for these countries (None = all), e.g. to keep a continental map clear."""
    w, e, s, n = extent
    bbox = (w - 1, s - 1, e + 1, n + 1)
    if which in ("states", "both"):
        if state_countries:
            import pyogrio.raw
            import shapely
            meta, _, geom, fields = pyogrio.raw.read(
                str(natural_earth("states", data_dir)), columns=["ADM0_NAME"],
                bbox=(bbox[0], bbox[1], bbox[2], bbox[3]), encoding="UTF-8")
            keep = [str(v) in set(state_countries) for v in fields[0]]
            g = shapely.from_wkb(geom[keep]) if len(geom) else []
        else:
            g = read_geoms(natural_earth("states", data_dir), bbox)
        draw_lines(ax, g, style["state_color"], style["state_width"],
                   dashes=LINE_STYLES[style["state_style"]], zorder=3)
    if which in ("countries", "both"):
        g = read_geoms(natural_earth("countries", data_dir), bbox)
        draw_lines(ax, g, style["country_color"], style["country_width"],
                   dashes=LINE_STYLES[style["country_style"]], zorder=3.05)


# Locator map regions (W, E, S, N in degrees), in the order of the menu
LOCATOR_REGIONS = {
    "sa": ("South America", (-82.0, -34.0, -56.0, 13.0)),
    "nca": ("North and Central America", (-170.0, -50.0, 5.0, 75.0)),
    "eu": ("Europe", (-25.0, 45.0, 34.0, 72.0)),
    "af": ("Africa", (-20.0, 55.0, -36.0, 38.0)),
    "as": ("Asia", (25.0, 150.0, -12.0, 62.0)),
    "oc": ("Oceania", (110.0, 180.0, -48.0, 0.0)),
    "world": ("World", (-180.0, 180.0, -60.0, 85.0)),
}


def locator_area(extent, region="auto"):
    """(name, (W, E, S, N)) of the locator map. A named region is used as it
    is. 'auto' takes the continent of the map among those that hold it all
    (an approximation where the boxes overlap); a map
    between continents gets the continents it touches together (the whole
    world when they span most of it)."""
    if region in LOCATOR_REGIONS:
        return LOCATOR_REGIONS[region]
    w, e, s, n = extent
    conts = {k: v for k, v in LOCATOR_REGIONS.items() if k != "world"}
    holds = [v for v in conts.values()
             if v[1][0] <= w and e <= v[1][1] and v[1][2] <= s and n <= v[1][3]]
    if holds:
        cx, cy = (w + e) / 2, (s + n) / 2
        sa, nca = LOCATOR_REGIONS["sa"], LOCATOR_REGIONS["nca"]
        if sa in holds and nca in holds:
            # a rough line for the Americas: west of the Panama-Colombia border
            # or north of 13° N is Central America (Panama, most Antilles); the
            # rest, including islands just off Venezuela (Trinidad, Grenada),
            # is South America
            south = cy < 6.0 or (cy <= 13.0 and cx > -77.2)
            return sa if south else nca
        # elsewhere, where boxes overlap (Tangier), the one the map sits
        # deepest in: an approximation, the Region menu decides otherwise
        return max(holds, key=lambda v: min(cx - v[1][0], v[1][1] - cx,
                                            cy - v[1][2], v[1][3] - cy))
    touch = [v for v in conts.values()
             if v[1][0] < e and w < v[1][1] and v[1][2] < n and s < v[1][3]]
    if not touch:                     # e.g. an island away from every box
        cx, cy = (w + e) / 2, (s + n) / 2
        touch = [min(conts.values(), key=lambda v: (
            (v[1][0] + v[1][1]) / 2 - cx) ** 2 + ((v[1][2] + v[1][3]) / 2 - cy) ** 2)]
    bw = min([w] + [v[1][0] for v in touch]) - 3
    be = max([e] + [v[1][1] for v in touch]) + 3
    bs = min([s] + [v[1][2] for v in touch]) - 3
    bn = max([n] + [v[1][3] for v in touch]) + 3
    if be - bw > 200:
        return LOCATOR_REGIONS["world"]
    name = " + ".join(v[0] for v in touch)
    return name, (max(bw, -180.0), min(be, 180.0), max(bs, -90.0), min(bn, 90.0))


def draw_inset(ax, box, extent, inset_extent, data_dir, basin=None,
               basin_color="#3f7896", box_color="#b3262d"):
    """Locator map: land, countries, optional basin, main extent as a box
    (red, or dark grey in greyscale maps)."""
    iax = ax.inset_axes(list(box), zorder=10)
    iax.set_gid("locator-map")                  # a named group in SVG files
    _fill_inset(iax, extent, inset_extent, data_dir, basin, basin_color, box_color)


def _fill_inset(iax, extent, inset_extent, data_dir, basin=None,
                basin_color="#3f7896", box_color="#b3262d"):
    iw, ie, is_, in_ = inset_extent
    iax.set_facecolor("white")
    land = read_geoms(natural_earth("land50", data_dir), (iw, is_, ie, in_))
    iax.add_artist(polygon_patch(land, facecolor="#d6d6d6", edgecolor="#8c8c8c",
                                linewidth=0.3))
    if basin is not None:
        iax.add_artist(polygon_patch(basin, facecolor=basin_color,
                                    edgecolor="none", zorder=1.5))
    draw_lines(iax, read_geoms(natural_earth("countries50", data_dir),
                               (iw, is_, ie, in_)), "black", 0.3, zorder=2)
    w, e, s, n = extent
    iax.plot([w, e, e, w, w], [s, s, n, n, s], color=box_color, lw=1.0, zorder=5)
    iax.set_xlim(iw, ie)
    iax.set_ylim(is_, in_)
    iax.set_aspect("auto")
    iax.set_xticks([])
    iax.set_yticks([])
    for sp in iax.spines.values():
        sp.set_linewidth(0.6)



CORNERS = ("lower-right", "lower-left", "upper-right", "upper-left")


def corner_box(corner, wf, hf, pad_x=0.015, pad_y=0.015):
    x0 = pad_x if "left" in corner else 1 - pad_x - wf
    y0 = pad_y if "lower" in corner else 1 - pad_y - hf
    return x0, y0, wf, hf


def points_under(box, extent, pts):
    x0, y0, wf, hf = box
    w, e, s, n = extent
    bx0, bx1 = w + x0 * (e - w), w + (x0 + wf) * (e - w)
    by0, by1 = s + y0 * (n - s), s + (y0 + hf) * (n - s)
    return sum(bx0 <= q[0] <= bx1 and by0 <= q[1] <= by1 for q in pts)


def allocate_corners(requests, extent, pts, pad_y):
    """requests: list of (name, wanted_corner, wf, hf). Returns name -> box."""
    used, out = set(), {}
    for name, want, wf, hf in requests:
        if want != "auto":
            corner = want
        else:
            free = [c for c in CORNERS if c not in used] or list(CORNERS)
            corner = min(free, key=lambda c: points_under(
                corner_box(c, wf, hf, pad_y=pad_y), extent, pts))
        used.add(corner)
        out[name] = (corner, corner_box(corner, wf, hf, pad_y=pad_y))
        print(f"{name.capitalize()} placed {corner}")
    return out


# ------------------------------------------------------------------ scale bar
def nice_length(max_km):
    exp = 10 ** math.floor(math.log10(max_km))
    for m in (5, 2, 1):
        if m * exp <= max_km:
            return m * exp
    return exp


def scalebar_length(extent, fraction):
    w, e, s, n = extent
    width_km = (e - w) * 111.32 * math.cos(math.radians((s + n) / 2))
    return nice_length(width_km * fraction), width_km


def furniture_size(args, map_w_in, extent):
    """Size (inches) of the scale-bar / north-arrow box."""
    k = getattr(args, "_k", 1.0)
    w = 0.0
    h = 0.08 * k
    if args.scalebar:
        length, width_km = scalebar_length(extent, args.scalebar_fraction)
        w = max(w, length / width_km * map_w_in + 0.45 * k)
        h += 0.30 * k
    if args.north_arrow:
        w = max(w, 0.45 * k)
        h += 0.55 * k
    return w, h


def draw_furniture(ax, box, extent, args, map_w_in, map_h_in):
    from matplotlib.patches import Polygon, Rectangle
    x0, y0, wf, hf = box
    bw, bh = wf * map_w_in, hf * map_h_in
    fax = ax.inset_axes([x0, y0, wf, hf], zorder=9)
    fax.set_gid("scale-bar-and-north-arrow")    # a named group in SVG files
    fax.set_xlim(0, bw)
    fax.set_ylim(0, bh)
    fax.set_axis_off()
    fax.add_patch(Rectangle((0, 0), bw, bh, facecolor="white", alpha=0.75,
                            edgecolor="none", zorder=0))
    fs = args.scalebar_fontsize
    k = getattr(args, "_k", 1.0)
    y = 0.10 * k
    if args.scalebar:
        length, width_km = scalebar_length(extent, args.scalebar_fraction)
        bar_in = length / width_km * map_w_in
        left = (bw - bar_in) / 2
        seg_h = 0.045 * k
        for i in range(4):
            fax.add_patch(Rectangle((left + i * bar_in / 4, y), bar_in / 4, seg_h,
                                    facecolor="black" if i % 2 == 0 else "white",
                                    edgecolor="black", linewidth=0.5, zorder=2))
        marks = ((0, "0"), (0.5, f"{length / 2:g}"), (1, f"{length:g} km"))
        # a short bar has no room for the middle label
        if bar_in < 0.28 * fs / 7 * len(f"{length:g} km") * 0.55 + 0.6:
            marks = ((0, "0"), (1, f"{length:g} km"))
        for frac, lab in marks:
            fax.text(left + frac * bar_in, y + seg_h + 0.03 * k, lab, ha="center",
                     va="bottom", fontsize=fs, zorder=3)
        y += 0.30 * k
    if args.north_arrow:
        cx, ah, aw = bw / 2, 0.34 * k, 0.15 * k
        X = lambda f: cx + aw * f
        Yy = lambda f: y + ah * f
        if getattr(args, "north_style", "fish") == "classic":
            # the classic split arrow with a notch in its base
            left = [(X(0), Yy(1.0)), (X(-0.5), Yy(0.0)), (X(0), Yy(0.28))]
            right = [(X(0), Yy(1.0)), (X(0.5), Yy(0.0)), (X(0), Yy(0.28))]
        else:
            # Mapará's north arrow: the base is forked like a fish tail
            left = [(X(0), Yy(1.0)), (X(-0.5), Yy(0.42)), (X(-0.14), Yy(0.26)),
                    (X(-0.5), Yy(0.0)), (X(0), Yy(0.12))]
            right = [(X(0), Yy(1.0)), (X(0.5), Yy(0.42)), (X(0.14), Yy(0.26)),
                     (X(0.5), Yy(0.0)), (X(0), Yy(0.12))]
        fax.add_patch(Polygon(left, closed=True, facecolor="black",
                              edgecolor="black", linewidth=0.5, zorder=2,
                              joinstyle="miter"))
        fax.add_patch(Polygon(right, closed=True, facecolor="white",
                              edgecolor="black", linewidth=0.5, zorder=2,
                              joinstyle="miter"))
        fax.text(cx, y + ah + 0.03 * k, "N", ha="center", va="bottom",
                 fontsize=fs + 2, fontweight="bold", zorder=3)


# ------------------------------------------------------------------ names
def place_names(fig, ax, shown, inside, size_of, args, halo):
    """Put each name in the first free spot around its point (right, left,
    above, below, diagonals); if all are taken and spreading is on, try rings
    further out and draw a thin leader line. Fast: no figure redraws."""
    renderer = fig.canvas.get_renderer()
    to_disp, to_data = ax.transData.transform, ax.transData.inverted().transform
    k = fig.dpi / 72.0
    obstacles = []
    for q in inside:
        x, y = to_disp((q[0], q[1]))
        r = size_of.get(q[4], args.point_size) * k * 0.5 + 1
        if q[3]:
            r *= args.star_scale * 0.8
        obstacles.append((x - r, y - r, x + r, y + r))
    axb = ax.bbox
    placed = []

    def overlap(a, b):
        w = min(a[2], b[2]) - max(a[0], b[0])
        h = min(a[3], b[3]) - max(a[1], b[1])
        return w * h if (w > 0 and h > 0) else 0.0

    for q in sorted(shown, key=lambda q: (-q[1], q[0])):
        x, y = to_disp((q[0], q[1]))
        t = ax.text(q[0], q[1], q[2], ha="left", va="bottom",
                    fontsize=args.name_fontsize, zorder=6, path_effects=halo)
        bb = t.get_window_extent(renderer)
        w, h = bb.width, bb.height
        r = size_of.get(q[4], args.point_size) * k * 0.5 * \
            (args.star_scale * 0.8 if q[3] else 1)
        d = r + 2 * k
        dirs = [(1, 0), (-1, 0), (0.7, 0.7), (0.7, -0.7), (-0.7, 0.7),
                (-0.7, -0.7), (0, 1), (0, -1)]
        rings = (1, 2, 3, 4.5) if args.spread_names else (1,)
        best = None
        for ring in rings:
            for dx, dy in (dirs if args.spread_names else dirs[:1]):
                cx, cy = x + dx * d * ring, y + dy * d * ring
                bx = cx if dx > 0.1 else (cx - w if dx < -0.1 else cx - w / 2)
                by = cy - h / 2 if abs(dy) < 0.1 else (cy if dy > 0 else cy - h)
                box = (bx, by, bx + w, by + h)
                score = sum(overlap(box, o) for o in placed)
                score += sum(overlap(box, o) for o in obstacles) * 2
                if box[0] < axb.x0 or box[2] > axb.x1 or box[1] < axb.y0 \
                        or box[3] > axb.y1:
                    score += w * h * 3
                score += (ring - 1) * 0.01   # prefer close spots on ties
                if best is None or score < best[0]:
                    best = (score, box, ring)
                if score < 0.5:
                    break
            if best[0] < 0.5:
                break
        _, box, ring = best
        t.set_position(to_data((box[0], box[1])))
        placed.append(box)
        if ring > 1:   # leader line from the symbol to the nearest box edge
            ex = min(max(x, box[0]), box[2])
            ey = min(max(y, box[1]), box[3])
            ang = math.atan2(ey - y, ex - x)
            sx, sy = x + math.cos(ang) * r, y + math.sin(ang) * r
            (lx0, ly0), (lx1, ly1) = to_data((sx, sy)), to_data((ex, ey))
            ax.plot([lx0, lx1], [ly0, ly1], color="#333333", lw=0.45, zorder=5.5,
                    solid_capstyle="round")


# ------------------------------------------------------------------ frame
def dms_formatter(axis, fmt, edges=()):
    def f(v, _pos):
        if any(abs(v - e) < 1e-9 for e in edges):
            return ""
        hemi = ("E" if v > 0 else "W" if v < 0 else "") if axis == "x" else \
               ("N" if v > 0 else "S" if v < 0 else "")
        a = abs(v)
        d = int(a)
        m = int(round((a - d) * 60))
        if m == 60:
            d, m = d + 1, 0
        if fmt == "deg":
            # whole degrees as 48°W; fractional ticks keep their decimals
            # (47.25°W, 47.5°W), so no two ticks ever get the same label
            dec = next((k for k in range(0, 4) if abs(round(a, k) - a) < 1e-9), 3)
            txt = f"{a:.{dec}f}" if dec else f"{round(a):d}"
            return f"{txt}°{hemi}" if hemi else "0°"
        return f"{d}°{m:02d}′{hemi}" if hemi else "0°00′"
    return FuncFormatter(f)


NICE_STEPS = (0.1, 0.25, 0.5, 1, 2, 5, 10, 15, 20, 30)


def nice_interval(lon_span, width_cm):
    """Coordinate interval giving roughly one label per 3-3.5 cm of width."""
    n = max(3, min(7, round(width_cm / 3.3)))
    raw = lon_span / n
    return next((s for s in NICE_STEPS if s >= raw), NICE_STEPS[-1])


def parse_interval(value):
    return "auto" if str(value).lower() == "auto" else float(value)


def auto_extent(pts, margin, interval, width_cm=17.0):
    lons = [p[0] for p in pts]
    lats = [p[1] for p in pts]
    w, e = min(lons) - margin, max(lons) + margin
    s, n = min(lats) - margin, max(lats) + margin
    # a single point (or points in a line) with no margin: give the map some
    # size around them instead of a zero-width map
    if e - w < 0.5:
        c = (e + w) / 2
        w, e = c - 0.25, c + 0.25
    if n - s < 0.5:
        c = (n + s) / 2
        s, n = c - 0.25, c + 0.25
    if interval == "auto":
        interval = nice_interval(e - w, width_cm)
    snap = interval / 2
    return (math.floor(w / snap) * snap, math.ceil(e / snap) * snap,
            math.floor(s / snap) * snap, math.ceil(n / snap) * snap)
