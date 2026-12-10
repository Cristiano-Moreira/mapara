"""Reading point files: CSV and KML/KMZ, coordinates in any common format,
column detection (genus, species, Darwin Core), type localities and the
italic formatting of names."""
from __future__ import annotations

import csv
import math
import io
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

# ------------------------------------------------------------------ points
# Star = type locality: holotype, lectotype or neotype (EN/PT), "type locality",
# "localidade-tipo", "loc. tipo", or a bare "type"/"tipo". Paratypes, topotypes
# etc. are deliberately NOT matched.
# Type statuses that mark the type locality (drawn as a star). Paratypes,
# paralectotypes, topotypes and negations ("not holotype") do not.
_TYPE_WORDS = re.compile(
    r"(?<![a-z])(para|topo|allo)?\s*-?\s*(hol[oó]|lect[oó]|ne[oó]|s[iíy]n)\s*-?\s*t[iy]p[eo]s?",
    re.IGNORECASE)
_TYPE_PLACE = re.compile(
    r"type[- ]?local|local(idade)?[- ]?(do )?tipo|loc\.? ?tipo|^\s*(type|tipo)\s*$",
    re.IGNORECASE)
_NEGATION = re.compile(r"\b(not|no|non|n[aã]o)\b\s*$", re.IGNORECASE)
# kept for code that recognises type-locality folder names in KML files
TYPE_PATTERN = re.compile(_TYPE_PLACE.pattern + r"|hol[oó] ?t[iy]p|lect[oó] ?t[iy]p"
                          r"|ne[oó] ?t[iy]p|s[iíy]n ?t[iy]p", re.IGNORECASE)


def _marks_type(text):
    text = text or ""
    if _TYPE_PLACE.search(text):
        return True
    for m in _TYPE_WORDS.finditer(text):
        if m.group(1):                      # para-, topo-, allo- types
            continue
        if _NEGATION.search(text[:m.start()]):
            continue                        # "not holotype", "não holótipo"
        return True
    return False


def is_type_locality(name, folders):
    """True if the text (a status, a placemark name or a KML folder) marks a
    type locality: holotype, lectotype, neotype, syntype or 'type locality'
    in English or Portuguese. Paratypes, paralectotypes and negations do not."""
    return _marks_type(name) or any(_marks_type(f) for f in folders)


def read_kml(path, group_by="file"):
    """Return points as (lon, lat, name, is_type, group) tuples.

    Accepts .kml and .kmz, any nesting of Folders/Documents. The group is the
    file's Document name (or file name) when group_by="file", or the nearest
    folder that is not a type-locality folder when group_by="folder".
    """
    import zipfile
    if zipfile.is_zipfile(path):
        with zipfile.ZipFile(path) as z:
            inner = next(n for n in z.namelist() if n.lower().endswith(".kml"))
            root = ET.fromstring(z.read(inner))
    else:
        root = ET.parse(path).getroot()

    def local(tag):
        return tag.rsplit("}", 1)[-1] if isinstance(tag, str) else ""

    def child_text(el, name):
        return next((c.text or "" for c in el if local(c.tag) == name), "")

    doc = next((el for el in root.iter() if local(el.tag) == "Document"), None)
    file_label = (child_text(doc, "name").strip() if doc is not None else "") \
        or Path(path).stem
    parent = {c: p for p in root.iter() for c in p}
    pts = []
    for pm in root.iter():
        if local(pm.tag) != "Placemark":
            continue
        name = child_text(pm, "name").strip()
        folders, anc = [], parent.get(pm)
        while anc is not None:
            if local(anc.tag) == "Folder":
                folders.append(child_text(anc, "name").strip())
            anc = parent.get(anc)
        group = file_label
        if group_by == "folder":
            group = next((f for f in folders if f and not TYPE_PATTERN.search(f)),
                         file_label)
        for el in pm.iter():
            if local(el.tag) == "Point":
                for c in el.iter():
                    if local(c.tag) == "coordinates":     # empty too (rc12)
                        try:
                            lon, lat = _kml_point(c.text or "")
                        except ValueError as exc:
                            print(f"WARNING: {Path(path).name} placemark "
                                  f"'{name}' skipped: {exc}")
                            continue
                        pts.append((lon, lat, name,
                                    is_type_locality(name, folders), group))
    return pts


def _kml_point(text):
    """(lon, lat) of a KML <coordinates> text ("lon,lat[,alt] ..."; the first
    position). A ValueError, with a reason, when it cannot be read or is
    outside -180..180 / -90..90 (1.0.0rc11: one bad placemark no longer stops
    the whole file)."""
    words = re.sub(r",\s+", ",", text.strip()).split()
    if not words:                       # only spaces, tabs or line breaks (rc12)
        raise ValueError("empty coordinates")
    first = words[0]
    parts = first.split(",")
    try:
        lon, lat = float(parts[0]), float(parts[1])
    except (ValueError, IndexError):
        raise ValueError(f"cannot read the coordinates '{first}'") from None
    if not (math.isfinite(lon) and math.isfinite(lat)
            and abs(lon) <= 180 and abs(lat) <= 90):
        raise ValueError(f"the coordinates '{first}' are outside -180..180, -90..90")
    return lon, lat


_MINUS = dict.fromkeys(map(ord, "\u2212\u2013\u2014\u2012\ufe63\uff0d"), "-")
# A number never continues into another digit or a dot, so the pattern can
# never split "40" into 4 minutes and 0 seconds to make a text fit (1.0.0rc11,
# found by the November 2026 audit). Minutes may be marked with ' ′ ’ ´ ‘ or m,
# seconds with " ″ ” '' ′′ ’’ ´´ ‘‘ or s.
_NUM = r"\d+(?:\.\d+)?(?![\d.])"
_COORD = re.compile(
    r"^\s*(?P<h1>[NSEWLO])?\s*(?P<sign>[+-])?\s*"
    r"(?P<d>" + _NUM + r")\s*(?:[°º˚d]\s*)?"
    r"(?:(?P<m>" + _NUM + r")\s*(?:['′’´‘m]\s*)?)?"
    r"(?:(?P<s>" + _NUM + r")\s*(?:\"|″|”|''|′′|’’|´´|‘‘|s(?=\s*[NSEWLO]))?\s*)?"
    r"(?P<h2>[NSEWLO])?\s*$", re.IGNORECASE)


def parse_coord(text, axis):
    """Decimal degrees or degrees/minutes/seconds -> signed decimal degrees.

    Accepts e.g. -47.58, -47,58, 47°34'48"W, 47 34 48 W, 47°34.8'W, 7°26'S,
    3°40’36’’S, with the Unicode minus sign too. S, W and O (oeste) give negative values.
    Refuses, with a reason, anything that could put a point in the wrong place:
    unreadable or extra numbers, a number that would have to be split in two
    to fit, seconds without minutes, minutes or seconds of 60 or more, a
    hemisphere of the other axis (e.g. W in a latitude), a sign that
    contradicts the hemisphere, and values outside +-90 / +-180."""
    raw = str(text)
    t = raw.translate(_MINUS).strip().replace(",", ".")
    if not t:
        raise ValueError("empty coordinate")
    m = _COORD.match(t)
    if not m:
        raise ValueError(f"cannot read '{raw}'")
    if (m.group("h2") == "s" and re.search(r"\d\s*[mM]", t)) or \
            (m.group("h2") == "S" and re.search(r"\d\s*M", t)):
        # "22d45m30s", "22D45M30s", "22D45M30S": the final s could be seconds or
        # South - never guess (any case since 1.0.0rc12, from the rc11 review)
        raise ValueError(f"unclear hemisphere in '{raw}': add N or S (or a minus "
                         f"sign) after the seconds")
    h1, h2 = (m.group("h1") or "").upper(), (m.group("h2") or "").upper()
    if h1 and h2:
        raise ValueError(f"two hemisphere letters in '{raw}'")
    hemi = h1 or h2
    allowed = {"x": "EWLO", "y": "NS"}.get(axis, "NSEWLO")
    if hemi and hemi not in allowed:
        other = "latitude" if axis == "x" else "longitude"
        raise ValueError(f"'{raw}' has a {other} letter ({hemi})")
    d, mi, se = m.group("d"), m.group("m"), m.group("s")
    if mi is not None and "." in d:
        raise ValueError(f"decimal degrees followed by minutes in '{raw}'")
    if se is not None and mi is None:
        raise ValueError(f"seconds without minutes in '{raw}'")
    if se is not None and "." in mi:
        raise ValueError(f"decimal minutes followed by seconds in '{raw}'")
    minutes, seconds = float(mi or 0), float(se or 0)
    if minutes >= 60 or seconds >= 60:
        raise ValueError(f"minutes or seconds of 60 or more in '{raw}'")
    value = float(d) + minutes / 60 + seconds / 3600
    south_west = hemi in ("S", "W", "O")
    if m.group("sign") == "-" and hemi in ("N", "E", "L"):
        raise ValueError(f"minus sign contradicts {hemi} in '{raw}'")
    if m.group("sign") == "+" and south_west:          # 1.0.0rc12
        raise ValueError(f"plus sign contradicts {hemi} in '{raw}'")
    if m.group("sign") == "-" or south_west:
        value = -value
    limit = 90 if axis == "y" else 180
    if not math.isfinite(value) or abs(value) > limit:
        raise ValueError(f"'{raw}' is outside -{limit}..{limit}")
    return value


def read_csv(path):
    """CSV/TSV with longitude and latitude columns (decimal or DMS), and
    optionally species/taxon/group, type/status and name/label columns.
    Comma, semicolon or tab separated; decimal commas are accepted."""
    data = Path(path).read_bytes()
    try:
        raw = data.decode("utf-8-sig")
    except UnicodeDecodeError:  # Excel "CSV" on Windows/Mac: ANSI encoding
        raw = data.decode("cp1252", errors="replace")
    try:
        dialect = csv.Sniffer().sniff(raw.splitlines()[0], delimiters=",;\t")
        delim = dialect.delimiter
    except csv.Error:
        delim = ","
    # newline="": lines may end in \r\n, \n or \r alone (Excel "CSV
    # Macintosh"), and csv reads all of them (1.0.0rc11)
    rows = csv.DictReader(io.StringIO(raw, newline=""), delimiter=delim)
    cols = {c.lower().strip(): c for c in rows.fieldnames}

    def col(*names):
        return next((cols[n] for n in names if n in cols), None)

    # the coordinate columns are recognised by the same names as in the app
    # (e.g. decimalLongitude/decimalLatitude); the other columns keep the
    # command line's own rules
    guess = guess_columns(list(rows.fieldnames), [], "csv")
    lon_c = guess.get("lon") or col("lon", "long", "longitude", "longitud")
    lat_c = guess.get("lat") or col("lat", "latitude", "latitud")
    if not lon_c or not lat_c:
        sys.exit(f"{Path(path).name}: needs a longitude and a latitude column "
                 f"(e.g. 'longitude'/'latitude', 'lon'/'lat' or "
                 f"'decimalLongitude'/'decimalLatitude'); found {list(cols)}")
    grp_c = col("species", "taxon", "group", "especie", "espécie")
    typ_c = col("type", "status", "tipo")
    nam_c = col("name", "label", "locality", "localidade", "nome", "voucher")
    pts = []
    for i, r in enumerate(rows, start=2):
        try:
            lon, lat = parse_coord(r[lon_c], "x"), parse_coord(r[lat_c], "y")
        except ValueError as exc:
            print(f"WARNING: {Path(path).name} line {i} skipped: {exc}")
            continue
        typ = r[typ_c] if typ_c else ""
        pts.append((lon, lat, (r[nam_c] or "").strip() if nam_c else "",
                    is_type_locality(typ, []),
                    taxon_words(r[grp_c]) if grp_c else Path(path).stem))
    return pts


# ------------------------------------------------------------------ tables
KML_COLS = ("[placemark name]", "[folder]", "[document]")
ROLE_WORDS = {
    "lon": ("longitude", "lon", "long", "lng", "decimallongitude", "longitud", "x"),
    "lat": ("latitude", "lat", "decimallatitude", "latitud", "y"),
    "genus": ("genus", "genero", "genre"),
    "species": ("species", "especie", "specificepithet", "epithet", "epiteto",
                "scientificname", "scientific_name", "taxon", "taxonname",
                "binomial", "nomecientifico", "nome_cientifico", "especies"),
    "type": ("type", "typestatus", "typecategory", "status", "tipo"),
    "label": ("name", "label", "locality", "localidade", "voucher", "nome",
              "catalognumber", "catalogo", "tombo", "lote", "[placemark name]"),
}


def _norm(s):
    import unicodedata
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9\[\] ]", "", s.lower()).replace(" ", "")


_TAG = re.compile(r"<[^>]+>")
_KEY = re.compile(r"^[A-Za-zÀ-ÿ][\w ./()À-ÿ-]{0,40}$")


def _description_fields(text):
    """[(key, value)] from a placemark description: HTML table rows
    (<td>Key</td><td>Value</td>) and "Key: value" lines (also after <br>).
    Only short, name-like keys are taken, so ordinary sentences are ignored."""
    import html
    if not text or not text.strip():
        return []
    out = []
    for k, v in re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>\s*<td[^>]*>(.*?)</td>", text,
                           flags=re.I | re.S):
        k = html.unescape(_TAG.sub("", k)).strip().rstrip(":")
        v = html.unescape(_TAG.sub("", v)).strip()
        if k and _KEY.match(k):
            out.append((k, v))
    plain = re.sub(r"<br\s*/?>|</p>|</div>|</tr>", "\n", text, flags=re.I)
    plain = html.unescape(_TAG.sub("", plain))
    seen = {k for k, _ in out}
    for line in plain.splitlines():
        if ":" not in line:
            continue
        k, v = line.split(":", 1)
        k, v = k.strip(), v.strip()
        if k and v and _KEY.match(k) and "http" not in k.lower() \
                and not v.startswith("//") and k not in seen:
            out.append((k, v))
            seen.add(k)
    return out


def read_table(path):
    """(columns, rows, kind) for a CSV or a KML/KMZ. KML rows carry the point
    in '_lon'/'_lat', the pseudo-columns in KML_COLS, '_type' when the
    placemark is marked as a type, and any ExtendedData fields."""
    path = Path(path)
    if path.suffix.lower() == ".csv":
        data = path.read_bytes()
        try:
            raw = data.decode("utf-8-sig")
        except UnicodeDecodeError:
            raw = data.decode("cp1252", errors="replace")
        try:
            delim = csv.Sniffer().sniff(raw.splitlines()[0], delimiters=",;\t").delimiter
        except (csv.Error, IndexError):
            delim = ","
        rd = csv.DictReader(io.StringIO(raw, newline=""), delimiter=delim)
        cols = [c.strip() for c in (rd.fieldnames or [])]
        rows = []
        for r in rd:
            extra = r.pop(None, None)          # more values than column names
            row = {(k or "").strip(): (v or "").strip() if isinstance(v, str) else ""
                   for k, v in r.items()}
            if extra:
                row["_problem"] = (f"{len(extra)} more value(s) than there are "
                                   f"column names")
            rows.append(row)
        return cols, rows, "csv"
    import zipfile
    if zipfile.is_zipfile(path):
        with zipfile.ZipFile(path) as z:
            inner = next(n for n in z.namelist() if n.lower().endswith(".kml"))
            root = ET.fromstring(z.read(inner))
    else:
        root = ET.parse(path).getroot()

    def local(tag):
        return tag.rsplit("}", 1)[-1] if isinstance(tag, str) else ""

    def child_text(el, name):
        return next((c.text or "" for c in el if local(c.tag) == name), "")
    doc = next((el for el in root.iter() if local(el.tag) == "Document"), None)
    doc_name = (child_text(doc, "name").strip() if doc is not None else "") \
        or path.stem
    parent = {c: q for q in root.iter() for c in q}
    rows, extra = [], []
    for pm in root.iter():
        if local(pm.tag) != "Placemark":
            continue
        name = child_text(pm, "name").strip()
        folders, anc = [], parent.get(pm)
        while anc is not None:
            if local(anc.tag) == "Folder":
                folders.append(child_text(anc, "name").strip())
            anc = parent.get(anc)
        row = {"[placemark name]": name, "[document]": doc_name,
               "[folder]": next((f for f in folders
                                 if f and not TYPE_PATTERN.search(f)), ""),
               "_type": is_type_locality(name, folders)}
        # fields written in the description: "Key: value" lines (e.g. the MNRJ
        # portal) or an HTML table (Google Earth, GBIF and other exports).
        # ExtendedData (below) wins when both give the same field.
        for key, val in _description_fields(child_text(pm, "description")):
            if key not in row:
                row[key] = val
                if key not in extra:
                    extra.append(key)
        for el in pm.iter():
            t = local(el.tag)
            if t == "Data":
                key = el.get("name", "").strip()
                val = next((c.text or "" for c in el if local(c.tag) == "value"), "")
                if key:
                    row[key] = val.strip()
                    if key not in extra:
                        extra.append(key)
            elif t == "SimpleData":
                key = el.get("name", "").strip()
                if key:
                    row[key] = (el.text or "").strip()
                    if key not in extra:
                        extra.append(key)
        for el in pm.iter():
            if local(el.tag) == "Point":
                for c in el.iter():
                    if local(c.tag) == "coordinates":     # empty too (rc12)
                        try:
                            lon, lat = _kml_point(c.text or "")
                            rows.append(dict(row, _lon=lon, _lat=lat))
                        except ValueError as exc:   # only this placemark is left out
                            rows.append(dict(row, _problem=str(exc)))
                        break
                break
    return list(KML_COLS) + extra, rows, "kml"


def guess_columns(cols, rows, kind):
    """Best guess of which column plays which role. The 'species' role also
    says whether it holds the full name or only the epithet."""
    normed = {c: _norm(c) for c in cols}
    out = {}
    for role, words in ROLE_WORDS.items():
        if role in ("lon", "lat") and kind == "kml":
            continue
        hit = next((c for w in words for c in cols if normed[c] == _norm(w)), None)
        if hit is None and role == "species":
            hit = next((c for c in cols if "species" in normed[c]
                        or "especie" in normed[c]), None)
        if hit is not None and hit not in out.values():
            out[role] = hit
    if "species" in out:
        vals = [taxon_words(r.get(out["species"], "")) for r in rows[:200]]
        vals = [v for v in vals if v]
        two = sum(len(v.split()) >= 2 and v[0].isupper() for v in vals)
        out["species_is"] = "full" if vals and two / len(vals) >= 0.6 else "epithet"
    if kind == "kml" and any(r.get("[placemark name]") for r in rows[:200]):
        out["label"] = "[placemark name]"     # e.g. the catalogue number
    return out


# Default colours of the taxa, in order. Okabe-Ito colour-blind-safe colours,
# with a darker red first. Since 1.0.0rc11 the dark blue comes 6th, away from
# the navy rivers and lakes of most maps, and the 8th colour is black. The
# app and the command line use this one list.
DEFAULT_COLORS = ["#b3262d", "#56b4e9", "#e69f00", "#009e73", "#cc79a7",
                  "#0072b2", "#d55e00", "#000000"]
DEFAULT_MARKERS = ["o", "s", "^", "D", "v", "p", "h", "<"]
# qualifiers kept upright in the legend, with or without the dot
# (files from genomic work often write "Gobio_sp_nov", "Cottus_conf_x")
UPRIGHT = {"sp.", "spp.", "sp", "spp", "cf.", "cf", "conf.", "conf", "aff.", "aff",
           "n.", "n", "nov.", "nov", "gen.", "gen", "var.", "var", "ssp.", "ssp",
           "subsp.", "subsp", "&", "and", "e"}


def taxon_words(text):
    """A taxon name with underscores read as spaces ("Gobio_sp_nov" ->
    "Gobio sp nov") and single spaces. Nothing else is changed: no dots are
    added, the words stay as written."""
    return " ".join(str(text or "").replace("_", " ").split())


def taxon_label(text, italic=True):
    """Italicise genus/species words, keep sp., cf., aff., authors etc. upright."""
    if not italic or text.startswith("("):
        return text
    out = []
    for tok in text.split():
        if (tok.lower() in UPRIGHT or tok[0] in "(0123456789\"'"
                or re.search(r"[$_^{}\\]", tok)):
            out.append(tok)
        else:
            out.append(r"$\mathit{" + tok + "}$")
    return " ".join(out)
