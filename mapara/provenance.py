"""What went into a map: the data sources actually used (with versions),
the credits the map must carry, the references to cite, and a ready-made
methods paragraph. Built from the options of the map and the engine's log."""
from __future__ import annotations

import re

from .meta import APP_TITLE, CITATION_EN, VERSION

REF = {
    "mapara": CITATION_EN,
    "copernicus": ("European Space Agency (2021) Copernicus DEM - Global and "
                   "European Digital Elevation Model (COP-DEM), GLO-90. "
                   "https://doi.org/10.5270/ESA-c5d3d65"),
    "etopo": ("NOAA National Centers for Environmental Information (2022) ETOPO "
              "2022 15 Arc-Second Global Relief Model. "
              "https://doi.org/10.25921/fd45-gt74"),
    "hydrosheds": ("Lehner, B. & Grill, G. (2013) Global river hydrography and "
                   "network routing: baseline data and new approaches to study the "
                   "world's large river systems. Hydrological Processes 27: "
                   "2171-2186. https://doi.org/10.1002/hyp.9740"),
    "hydrolakes": ("Messager, M. L., Lehner, B., Grill, G., Nedeva, I. & Schmitt, O. "
                   "(2016) Estimating the volume and age of water stored in global "
                   "lakes using a geo-statistical approach. Nature Communications 7: "
                   "13603. https://doi.org/10.1038/ncomms13603"),
    "jrc": ("Pekel, J.-F., Cottam, A., Gorelick, N. & Belward, A. S. (2016) "
            "High-resolution mapping of global surface water and its long-term "
            "changes. Nature 540: 418-422. https://doi.org/10.1038/nature20584"),
    "naturalearth": "Natural Earth (public domain). https://www.naturalearthdata.com",
    "osm": ("OpenStreetMap contributors. OpenStreetMap. "
            "https://www.openstreetmap.org (data under ODbL)"),
}


def _and(items, sep=", "):
    items = [i for i in items if i]
    if len(items) < 2:
        return items[0] if items else ""
    return sep.join(items[:-1]) + (";" if sep == "; " else "") + " and " + items[-1]


def sources(info):
    """The data sources the drawing actually used, from the record the
    renderer returns ({'used': [...]}). Sources that were switched on but not
    available are left out here (see missing())."""
    used = (info or {}).get("used", [])
    out, seen = [], set()
    for u in used:
        if not u.get("ok", True):
            continue
        key = (u["what"], u["dataset"], u["version"])
        if key not in seen:
            seen.add(key)
            out.append(u)
    return out


def missing(info):
    """Layers that were switched on but could not be drawn."""
    return [u for u in (info or {}).get("used", []) if not u.get("ok", True)]


def credits(srcs):
    """Credits that must appear with the figure (caption or acknowledgements)."""
    need = [s["credit"] for s in srcs if s.get("ref") in ("jrc", "osm", "copernicus")]
    return list(dict.fromkeys(need))


def projection_text(extent):
    """How the map was projected (1.0.0rc11, approved text): the figure's
    aspect is 1/cos of the mean latitude, an equirectangular projection with
    the standard parallel there."""
    if not extent or len(extent) != 4:
        return ""
    mid = (extent[2] + extent[3]) / 2
    side = "" if round(abs(mid), 1) == 0 else (" S" if mid < 0 else " N")
    lat = f"{abs(mid):.1f}°{side}"
    return ("Coordinates are in WGS 84 and were drawn in an equirectangular "
            f"projection with the standard parallel at the mean latitude of the map ({lat}).")


def methods_text(srcs, extent=None):
    """A paragraph for the Methods section, naming only the data actually used,
    and how the map was projected when its extent is known."""
    ds = {s["dataset"]: s for s in srcs}
    parts = []
    relief = []
    if "Copernicus DEM GLO-90" in ds:
        relief.append("the Copernicus GLO-90 digital elevation model (European "
                      "Space Agency, 2021)")
    if "ETOPO 2022" in ds:
        relief.append("ETOPO 2022 (NOAA National Centers for Environmental "
                      "Information, 2022)")
    if relief:
        parts.append("shaded relief from " + " and ".join(relief))
    if "own elevation file(s)" in ds:
        parts.append("shaded relief from the authors' own elevation data")
    if "HydroRIVERS" in ds:
        parts.append("rivers from HydroRIVERS (Lehner & Grill, 2013)")
    if "HydroBASINS" in ds:
        parts.append("drainage basins from HydroBASINS (Lehner & Grill, 2013)")
    if "HydroLAKES" in ds:
        parts.append("lakes from HydroLAKES (Messager et al., 2016)")
    if "JRC Global Surface Water" in ds:
        pct = re.search(r"(\d+)%", ds["JRC Global Surface Water"]["version"])
        parts.append("open water surfaces (water present at least "
                     f"{pct.group(1) if pct else 50}% of the time between 1984 and "
                     "2021) from the JRC Global Surface Water dataset (Pekel et al., "
                     "2016)")
    ne = [s["what"] for s in srcs if s["dataset"] == "Natural Earth"]
    if ne:
        items = [_NE_WORDS.get(w, w.lower()) for w in dict.fromkeys(ne)]
        parts.append(f"{_and(items)} from Natural Earth")
    if "OpenStreetMap" in ds:
        parts.append("river names from OpenStreetMap")
    # commas only (style): "A, B, and C" for the main list
    body = (", ".join(parts[:-1]) + ", and " + parts[-1]) if len(parts) > 2 \
        else _and(parts)
    proj = projection_text(extent)
    return (f"Distribution maps were prepared with Mapará version {VERSION} "
            f"(Moreira, 2026)" + (f", using {body}" if body else "") + "."
            + (f" {proj}" if proj else ""))


_NE_WORDS = {"Coastline": "the coastline", "Country borders": "country borders",
             "State borders": "state borders", "Large lakes": "large lakes",
             "Land outlines (plain map)": "land outlines",
             "Locator map": "the locator map", "River names": "river names"}


def references(srcs):
    keys = ["mapara"] + [s["ref"] for s in srcs if s.get("ref")]
    return [_ne_reference(srcs) if k == "naturalearth" else REF[k]
            for k in dict.fromkeys(keys)]


def _ne_reference(srcs):
    """Natural Earth as a dataset reference, with the release used and the
    date of this export as the access date."""
    import time
    v = next((re.search(r"release (\d[\d.]*)", s.get("version", "")) for s in srcs
              if s.get("ref") == "naturalearth"), None)
    version = f", version {v.group(1)}" if v else ""
    months = ["January", "February", "March", "April", "May", "June", "July",
              "August", "September", "October", "November", "December"]
    t = time.localtime()
    return (f"Natural Earth. Free vector and raster map data{version}. "
            f"https://www.naturalearthdata.com (accessed {t.tm_mday} "
            f"{months[t.tm_mon - 1]} {t.tm_year}).")


def app_line():
    return f"{APP_TITLE} {VERSION}"
