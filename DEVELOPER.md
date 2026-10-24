# Notes for whoever maintains the code

## Layout

| Path | What it is |
|---|---|
| `app.py` | starts the interface (only assembles the pieces) |
| `relief_map.py` | command-line entry to the same engine (`python3 relief_map.py --help`) |
| `mapara/` | the engine: `meta` (name, version, citation), `geo`, `elevation`, `relief`, `points`, `water`, `hydrosheds` (downloads), `openwater` (JRC), `rivernames`, `storage` (compact copies, lakes by region, relief-cache limit, space accounting, safe removal), `provenance` (data actually used, methods text, references), `layout`, `render`, `cli`. `engine.py` re-exports everything |
| `mapara/ui/` | the interface: `config`, `texts` (all visible text), `state` (settings, memory, styles), `data` (points model), `args`, `widgets`, `sidebar_points`, `sidebar_map_layout`, `river_names`, `downloads` (downloads and the Space panel), `project` (.mapara files: validation, safe import, clean opening), `main_area`, `logo` |
| `mapara/examples/` | the example records shown on the welcome screen |
| `tests/` | automatic tests (pytest + Streamlit AppTest) |
| `docs/` | the manuals (Portuguese and English) and the installation guides (PDF, Portuguese and English), and the images used by the README |
| `docs/source/` | the sources of those PDFs: `manual/build_all.py` (manuals, needs weasyprint and the DejaVu fonts) and `guides/build_guides.py` (guides, needs reportlab) |
| `tools/` | `make_release.py` (builds and checks the three zips) and `LEIA-ME.txt` (the bilingual read-me put in the user packages) |

## Running the tests

```
python3 -m pip install -r requirements.txt pytest pytest-randomly pypdf reportlab
python3 tests/make_fixtures.py      # once, needs internet: builds the synthetic test data
python3 -m pytest -q tests          # about 3 to 7 minutes, in random order
```

The tests use the synthetic data in `tests/fixtures`. If a test runner limits
time or memory, run the files one by one (`pytest tests/test_engine.py`, ...).
pytest-randomly shuffles the order on every run and prints its seed. To repeat a
run, use `-p randomly --randomly-seed=<seed>`. Run the suite in random order
before every release.

The suite is offline by design: `tests/conftest.py` points Copernicus, ETOPO,
HydroSHEDS, JRC and OpenStreetMap at local synthetic data or at local addresses
that fail at once (`MAPARA_*_URL`), and makes any other connection attempt fail
immediately, so results do not depend on the network.

Every test gets its own session memory file (`MAPARA_SESSION_FILE`, set by an
autouse fixture in `tests/conftest.py`), so a `.last_session.json` left by one
test, or by using the program in the same folder, cannot change another test.
Before 0.19.10 this leaked between tests and made some orders fail. Only one run
of the suite may use a program folder at a time (the tests share `exports/` and
`.uploads/`): a second run started while one is going stops at once with exit
code 3 (lock file `.tests_running`).

The interface tests set `MAPARA_NO_AUTO_TIDY=1` (in `tests/conftest.py`) so
the automatic compaction never touches the fixtures folder. The compaction
itself is tested separately in isolated folders (`tests/test_storage.py`,
`tests/test_safety.py`).

## Library versions

`requirements.txt` lists the exact versions the tests pass with. Instalar uses
it first and falls back to `requirements-flexible.txt` (minimum versions) only
when the exact set cannot be installed. Both steps use `--only-binary :all:`, so
nothing is ever compiled on the user's computer (which would fail without GDAL
anyway), and versions already installed that fit are kept (rasterio 1.5.1 needs Python 3.12+ and,
on Macs, macOS 14 on Apple chips or macOS 15 on Intel chips, so older Macs end up
with rasterio 1.4.x). Update the pins deliberately: run the full suite with the
new versions, then change `requirements.txt` in the same release.

Test the fallback too, because it is what older Macs get. With `uv` you can see
what would be installed on a Mac with macOS 13 and run the suite with exactly
those versions:

```
uv pip compile requirements-flexible.txt --python-platform x86_64-apple-darwin \
    --python-version 3.13 --only-binary :all: -o fallback.txt
uv venv fallback-env --python 3.13
uv pip install --python fallback-env/bin/python -r fallback.txt pytest pytest-randomly pypdf reportlab
fallback-env/bin/python -m pytest -q tests
```

Repeat with `--python-platform aarch64-apple-darwin` for Apple chips. Do not call
anything that exists only in the newest rasterio (for example `CRS.equals`, which
0.19.9 used and which broke relief from your own files on rasterio 1.4).

## Data ownership (never break this)

Mapará may delete only what it created: files inside `<data folder>/hydrosheds`
(its downloads and `hydrosheds/prepared`, the compact copies the maps read),
its cache folder and `exports/`. Removal works on exact file lists
(`storage.remove_files`), never on folders found by name, and never on the data
folder itself. Compaction touches only full shapefiles inside `hydrosheds/`,
verifies the compact copy (`storage.valid_prepared` reads every array and
checks sizes) before deleting the original, reuses an existing copy only when
its recorded source fingerprint (SHA-256 of .shp + .dbf) matches, and deletes
only the known shapefile parts. Removal of a prepared dataset deletes only its
own files (`storage.RIVER_FILES` / `LAKE_FILES`). Project settings are checked
against an explicit schema (`ui/project.py::_schema`): add a rule there for
every new setting. Files the user placed
elsewhere are read, never modified.

On Windows an antivirus or the search indexer may hold a new file for a while,
and renaming it then fails with "Access denied" (WinError 5). Every rename of a
finished download, unpacked folder, prepared copy or cache tile goes through
`storage.replace_path`, which waits and tries again for up to a minute before
raising `storage.InstallBlocked`. The download keeps its zip in that case, the
job records which zip (`Job.blocked`) and the interface says to install that zip
from 4 · Data later, with no new download. If the refusal comes earlier, while
renaming the finished `.part` to `.zip`, the job sets `blocked_part` and the
interface says to click the same download button again: `_fetch` treats a 416
answer as complete only when its `Content-Range: bytes */N` equals the size we
have (otherwise it starts again), and `download` first asks the exact size
(`remote_bytes`): a `.part` of exactly that size is only renamed, one that is
larger is discarded, and a finished download of another size is refused. Deleting a zip we no longer need uses
`storage.try_unlink`, which leaves the file if the system refuses.

## What the packages contain (never break this)

The packages for users hold only program files: launchers, installers, `app.py`,
`relief_map.py`, `mapara/`, `.streamlit/`, requirements, the licence, the readme
and the PDFs. They never contain a folder where users keep data (`styles`,
`exports`, `my_relief`, `hydrosheds`, `.relief_cache`), because updating means
copying the new files over the old ones, and on macOS "Replace" replaces a whole
folder. The program creates `my_relief` and the other folders when it starts
(`ui/config.py::ensure_folders`). Both launchers pass `--server.address
127.0.0.1` and open http://127.0.0.1:8501, so the program is reachable only from
the same computer (without it, Streamlit listens on every network interface).
Never use the name `localhost` there: 0.19.10 did, and on a tester's Windows
computer Firefox looked localhost up as IPv6 (::1) while the program listened on
IPv4, which left a black page. The Windows launcher also passes
`--logger.hideWelcomeMessage true`, because that console showed Streamlit's
colour codes as text. `tests/test_01910.py` checks the launchers and starts the
program once to confirm it answers on 127.0.0.1.

On a Mac, users update by selecting the contents of the new folder with Cmd + A
and copying them over the old ones. Cmd + A does not select hidden items, so a
change to `.streamlit/` does not reach Mac users who update. Keep everything that
matters in visible files, or say in the release notes that `.streamlit` must be
copied too.

## Exported figures

Each export writes the figure and its record as a pair, `map.png` with
`map_png_record.txt` (`map.tif` with `map_tif_record.txt`, and so on), so that two
formats never share one record. The record holds the SHA-256 of the figure file.
The pair is published together (`ui/main_area.py::_publish`): if writing either
file fails, the previous pair is put back and the interface says the copy in
`exports/` was not saved. The "saved" message appears only after both files are
in place.

## Rivers over wide water

HydroRIVERS was traced on a 15" grid. Over a flat water surface (the lower
Tapajós, Amazon floodplain lakes) the computed course of each small tributary
runs straight across the water to the main channel, which on a map shows as
rows of parallel lines. Mapará draws HydroRIVERS exactly as it is (the author's
decision: no changes to the downloaded data in the drawing). With Copernicus
relief and no open water layer, `water.straight_lines_over_water` counts such
crossings: Copernicus flattens wide rivers and lakes to one exact height, so
cells whose 3×3 neighbourhood has a single height, in patches of at least 5 km²,
are water (`flat_water_mask`), and a small reach (under 10 000 km²) with a
straight run over that water is a crossing (points outside the map never count as water). The notice is worded as a possibility, since a flat patch is a strong hint of water, not proof. From three crossings on, the map
gets a notice (`render.STRAIGHT_LINES_NOTICE`) that explains the lines and
points to the open water layer, which is drawn over them. The manual explains it
with the lower Tapajós with and without open water.

## Points hidden under other symbols

`render.hidden_points` measures, at the figure's final size, which points of a
taxon are covered by another symbol: a type-locality star (its centre area,
`STAR_CORE` of the outer radius) or the symbol of a taxon drawn later. Records
of one taxon on top of each other are not counted (they look the same either
way). The map only gets a notice (`render.HIDDEN_POINTS_NOTICE`); no point is
ever moved. *Draw points over the stars* (`--points-over-stars`) draws the
other points above the stars, with a thinner white rim, and draws the star's
outline once more on top, so a point never hides the star (even at Star size
1.0). The notice says "possibly": the test uses symbol sizes and distances,
not the drawn pixels.

## Basin emphasis and the sea

The darkening outside the basins covers land only (`render._darken_land`). With
relief, the land is exactly what the relief colours as land
(`relief.relief_land`, the rule `colorize` uses, so land below sea level in an
own elevation file stays land), drawn as a masked image clipped by the vector
outline of the basins. On a plain map it is the
Natural Earth land the background draws. Either way the edge along the coast
is exactly where the background's sea begins.

## Locator map

`layout.LOCATOR_REGIONS` holds the regions of the Region menu. `auto`
(`layout.locator_area`) takes the continent of the map among those that hold
it whole. In the Americas a rough line splits them: west of the
Panama-Colombia border (77.2° W) or north of 13° N is North and Central
America, the rest South America. So Panama and most of the Antilles get Central
America, and the Caribbean coast of Colombia and Venezuela gets South America,
but islands just off that coast (Trinidad, Grenada, Aruba) get South America too; elsewhere, where boxes overlap, it takes the one the map lies in most
deeply (Tangier gets Africa). This is an approximation, and the manual says so,
and joins the continents a map touches when it holds none; South American maps
keep the area all earlier versions used. `--inset-extent` still works from the
command line when `--inset-region` is not given.

## Names with underscores

Since 0.19.16 an underscore in the genus or species column reads as a space
(`points.taxon_words`: "Gobio_sp_nov" -> "Gobio sp nov"; nothing else changes,
no dots are added). Settings saved before that name taxa the old way, so
projects and the remembered session pass through `state.migrate_names`: each
taxon setting (colour, symbol, size, legend text) is also given under the new
name, the species/genus filters are rewritten, and a species column that was
read as epithets with no genus column is guessed again. Old keys stay (a file
label keeps its underscores when grouping by file); a setting already present
under the new name is never overwritten. When a project opens,
`project.legacy_merges` reads the project's own files to find names that were
separate then and are one now ("Gobio_gobio" and "Gobio gobio"), whatever the
colours, and reports them; if the project showed only some species, the records
of the merged name that were not shown are marked as not included, so the map
keeps exactly its records. Styles add the new name next to the old one.

## Exported CSV and editable vector files

Since 0.19.17 the points CSV (`main_area.points_csv`) carries, after Mapará's
own columns, every column of the original files (`data.original_rows`), as text
exactly as written (leading zeros kept), each named "<column> (original)" so a
CSV read again still uses Mapará's columns. Rows are matched by the points'
index ("file#row").

`render.set_fonts` sets `pdf.fonttype`/`ps.fonttype` to 42 (TrueType embedded,
text editable) and `svg.fonttype` to "none" (real `<text>` in SVG). In
`render._render` each drawing step runs through `_named`, which gives the new
artists without a gid a group name ("relief-or-land", "rivers-and-lakes",
"coast-and-borders", "basin-emphasis", "grid-lines", "point-names",
"river-names", "legend"); repeated names get -2, -3. Points and stars are named
per taxon in `draw_points` ("points-<taxon>", "stars-<taxon>"), and
`layout` names the locator ("locator-map") and the scale bar and north arrow
("scale-bar-and-north-arrow"). The signature is left unnamed on purpose.

## One rule for the interface

During a redraw, code never overwrites the value of a widget. Use
`state.keep_valid()` or a button/callback instead. Re-setting widget values on
every redraw caused the "vanishing selection" bugs of versions 0.10–0.11.

## Releasing a new version

1. Change `VERSION` in `mapara/meta.py` and `version`/`date-released` in `CITATION.cff`, and the version in the README citation.
2. Rebuild the manuals (`cd docs/source/manual && python3 build_all.py`, after changing the revision and its month in `docs/source/manual/edition.py`) and the installation guides (`cd docs/source/guides && python3 build_guides.py`). Both write into `docs/` and take the version from `mapara/meta.py`. In the packages they sit next to `app.py` as `MANUAL_Mapara.pdf`, `MANUAL_Mapara_EN.pdf`, `INSTALACAO_*.pdf` and `INSTALLATION_*.pdf`. Also change the version in the first line of `requirements.txt` (`tools/LEIA-ME.txt` gets it automatically).
3. Run the tests, once in normal order and at least once in random order.
4. Build the packages with `python3 tools/make_release.py` (writes the three zips into `dist/` and stops with an error if a package breaks the rules above), unzip them in a fresh folder and run the suite from the repository package.
5. On GitHub, create a release with the tag `v` + version (e.g. `v0.19.17`). Zenodo then archives it and gives it a DOI.
