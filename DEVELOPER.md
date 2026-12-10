# Notes for whoever maintains the code

Mapará was written with the help of an AI assistant (Claude, by Anthropic). The conception, specifications, testing and every decision are the author's. Each change was checked by automated tests and by external review.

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
On GitHub the same suite runs on macOS, Windows and Linux at every push
(`.github/workflows/tests.yml`, Python 3.13, the exact versions of
requirements.txt). The synthetic data are built there by make_fixtures.py and
kept in the Actions cache.
`.gitattributes` fixes the line endings in git (CRLF for the .bat files and
the read-me, LF for the .command files): a commit from a Mac would otherwise
store the .bat files with LF. When the repository is updated from a
repository zip, its contents replace the old ones (files removed in a version
must disappear from the repository too, e.g. the old Mapas.command).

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
other points above the stars, with a thinner black edge, and draws the star's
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

## Cached layers follow the files they were read from

Since 0.19.18 every in-memory cache keyed by a file uses `geo.file_id(path)`
(resolved path, size, modification time in ns), never the bare path: own
elevation files (`build_dem`), prepared rivers and lakes, open-water blocks,
shapefiles, the land union, OSM names. This catches files replaced in the
usual ways. A replacement that keeps size and date escapes it, so whenever
Mapará itself installs, prepares, tidies or removes data it calls
`storage.forget_scan(*changed)`, which also drops (`geo.forget`) the cached
layers read from those files or folders, and only those.

The grid built from own elevation files carries `grid.files`, the name and
SHA-256 of exactly the content it was read from (an error if a file changes
while being read); the figure record takes the hashes from there, never from
the files' current state. `geo.file_sha256` computes a file's hash once per
`file_id`; `geo.sha256_of` always reads the file and is used where certainty
matters (finding the elevation file a project needs, verifying installs, the
exported figure). Grids have a never-reused `serial`, used by the shaded
relief cache instead of `id(grid)`.

Indexes kept on disk for full shapefiles (`water.river_index`,
`water.lakes_index`, since 0.19.19) are named and checked by
`water.source_identity`: the `file_id` of every part that matters (.shp,
.shx, .dbf, .prj, .cpg). The identity is written inside the index last
(`source.json`, or `<name>.source.json` next to a lakes index), and an index is
used only if it matches. Indexes without identity (made before 0.19.19) are
never used, also not when preparing the compact rivers copy, and are removed
together with older indexes of the same file when a new one is made. Indexes
of other files with the same name are kept.

Opening a project hashes the elevation file afresh with
`geo.verified_sha256`; if the content differs from the hash remembered for the
same `file_id`, or from the hash a kept relief grid carries in `grid.files`
(the remembered hash may have left its small cache while the grid stayed;
`geo._stale_grids`, since 0.19.20), the layers cached from that file are dropped, the new hash is
remembered and `data_ver` goes up, so the pending-file check, the relief and
the preview all follow the file just verified.

The figure is saved with an explicit box (`render.final_box`) exactly the
chosen width, centred on everything drawn, with a 0.05 in margin. Before
0.19.24 the saving measured a "tight" box again with the text of the export
resolution, which other fonts made a little wider or narrower (an 8 cm
figure came out 7.9 cm on macOS). `fit_final_width` makes up to four passes.
When what is drawn is wider than the chosen width (a long legend), the
figure is saved as wide as it needs and a WARNING says so (shown in the
preview notices and in the Export tab): nothing is ever cut. The half pixel
of rounding is added for PNG and TIFF only. The drawing returns the size actually saved
(`render.saved_size`: chosen and saved width, height, pixels read back from
PNG and TIFF, enlarged or not); the figure record uses it. The export's
memory estimate scales its image part (not the program's base) by the
widening seen in the last preview, and only while that preview has the same
layout (`main_area._layout_sig`: every setting except resolution and file
name); otherwise no widening is assumed.
Tests build file addresses with `Path.as_uri()` (never "file://" + a path,
which Windows does not read).

`render.render` draws on a shallow copy of the options (`scale_elements` and
others only rebind attributes, never change lists or dicts in place), so the
options passed in stay unchanged and can be drawn again with the same result.

`render.hidden_points` checks each taxon only against what can cover it
(stars unless points are drawn over them, and taxa drawn later), one check per
position and taxon, counted for all its records; tests compare it with
0.19.17's version on random cases.

## Diagnostic box

Since 0.19.21 Details (Preview) ends with a Diagnostic box
(`main_area.diagnostic_text`, built by `mapara/diagnostic.py`): Mapará version,
system and Python, library versions, data layers installed and free space,
the kind of map (counts of files, taxa and points, relief source, layers,
width, dpi, format), the last drawing and the last error (`run` keeps the
traceback in `st.session_state["last_error"]`), and notes left by problems
that do not stop the program (`diagnostic.note`: appearance settings not
saved or not read, relief cache not tidied). It never carries records,
coordinates, the map area, taxon names (as read, grouped or written in the
legend), point names or point-file names: `diagnostic.scrub` replaces any of
them found in a message by a marker and writes the home folder as ~.
Since 1.0.0rc2 that promise holds by construction: no free text ever enters
the box. Of an error only its type and the places in Mapará's own code are
kept (`diagnostic.error_summary`), notes are fixed sentences
(`diagnostic.NOTE_TEXTS`, plus the type of the error), and the map and data
lines use only fixed words and numbers. `scrub` stays as an extra layer. A
new line in the box must follow the same rule.

## Manual buttons on the welcome screen

Since 1.0.0rc6 the two manual buttons open the PDF already in the Mapará
folder with the computer's own reader (`main_area.open_file`: `os.startfile`
on Windows, `open` on macOS, `xdg-open` elsewhere). This works because the
server runs on the same computer as the browser. Only the two manuals can be
opened this way. If the system cannot open them, the manual is offered as a
download instead.

## Symbol edges and sizes

Since 1.0.0rc7 every symbol (points, stars, legend) has a black edge,
`render.EDGE` and `render.EDGE_WIDTH` (0.7 pt). The white edge of earlier
versions vanished on light green relief and the shapes became blots of colour.
When points are drawn over the stars their edge is thinner (0.5 pt).
The Smaller and Larger buttons under Taxa (`sidebar_points.sizes_row`) move
every `size::<taxon>` by 0.5 in a callback. They add no setting of their own
and are disabled before any size would leave the size boxes' bounds (3 to 20).

## Address already in use

Both launchers first run `python -m mapara.launch`. If Mapará's address
(port 8501) is free, Mapará starts. If it is taken, the window says that
Mapará or another program is there and how to close the other copy, and
Mapará does not start (exit code 3). Since 1.0.0rc11 pressing Enter shows
the address in the browser (`webbrowser.open`), the common case being a
Mapará left running after its tab was closed. Nothing is opened without
Enter: no answer (end of input) or Ctrl+C opens nothing. Any other failure
of the check lets the launcher start as before. The check never closes a
program and never starts one. rc8 and rc9 identified the other
copy from a record and offered to close it, but the reviewer showed that no
simple check proves which program holds the port (a reused process number,
another Streamlit app, several local addresses on Windows), so 1.0.0rc10
removed it.

## Column choices are never widget keys

Every column choice of a file (`map::<file>::<role>`, including
`species_is`) lives in its own key, and the menu or radio showing it has a
separate key that copies a change back. Streamlit drops a widget's key after
any redraw in which that widget is not drawn. Before 1.0.0rc8 `species_is`
was the radio's own key, so it could be lost and guessed again, and every
species read from an epithet column became "Genus sp.".

## Preview resolution in steps

`main_area.preview_dpi` picks the preview's resolution from a few fixed steps
(`PREVIEW_DPI_STEPS`). Most zoom changes then only show the same image larger
or smaller. The map is redrawn only when the zoom passes into another step.

## One rule for the interface

During a redraw, code never overwrites the value of a widget. Use
`state.keep_valid()` or a button/callback instead. Re-setting widget values on
every redraw caused the "vanishing selection" bugs of versions 0.10–0.11.

## Releasing a new version

1. Change `VERSION` in `mapara/meta.py` and `version`/`date-released` in `CITATION.cff`, and the version in the README citation. The DOI is in `meta.DOI`, `CITATION.cff`, the README and the manuals.
2. Rebuild the manuals (`cd docs/source/manual && python3 build_all.py`, after changing the revision and its month in `docs/source/manual/edition.py`) and the installation guides (`cd docs/source/guides && python3 build_guides.py`). Both write into `docs/` and take the version from `mapara/meta.py`. In the packages they sit next to `app.py` as `MANUAL_Mapara.pdf`, `MANUAL_Mapara_EN.pdf`, `INSTALACAO_*.pdf` and `INSTALLATION_*.pdf`. Also change the version in the first line of `requirements.txt` (`tools/LEIA-ME.txt` gets it automatically).
3. Run the tests, once in normal order and at least once in random order.
4. Build the packages with `python3 tools/make_release.py` (writes the three zips into `dist/` and stops with an error if a package breaks the rules above), unzip them in a fresh folder and run the suite from the repository package.
5. On GitHub, create a release with the tag `v` + version (e.g. `v1.0.0`), with the three zips and the four installation guides as separate PDFs, and their SHA-256 in the text.
6. Publish the same files on Zenodo by hand. The DOI 10.5281/zenodo.24134574 is reserved for 1.0.0 in an unpublished draft: publish 1.0.0 in that draft, never in a new record, and never delete the draft. Each later version is added with "New version" on the 1.0.0 record, so all versions share one concept DOI.
7. Never switch on the automatic GitHub and Zenodo integration for this repository. It cannot be attached to an existing record: a release would create a second record with another concept DOI, splitting the citations, and a published record cannot be deleted (1.0.0rc11, from the audit).
