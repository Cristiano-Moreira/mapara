# Notes for whoever maintains the code

## Layout

| Path | What it is |
|---|---|
| `app.py` | starts the interface (only assembles the pieces) |
| `relief_map.py` | command-line entry to the same engine (`python3 relief_map.py --help`) |
| `mapara/` | the engine: `meta` (name, version, citation), `geo`, `elevation`, `relief`, `points`, `water`, `hydrosheds` (downloads), `openwater` (JRC), `rivernames`, `storage` (compact copies, lakes by region, relief-cache limit, space accounting, safe removal), `provenance` (data actually used, methods text, references), `layout`, `render`, `cli`; `engine.py` re-exports everything |
| `mapara/ui/` | the interface: `config`, `texts` (all visible text), `state` (settings, memory, styles), `data` (points model), `args`, `widgets`, `sidebar_points`, `sidebar_map_layout`, `river_names`, `downloads` (downloads and the Space panel), `project` (.mapara files: validation, safe import, clean opening), `main_area`, `logo` |
| `mapara/examples/` | the example records shown on the welcome screen |
| `tests/` | automatic tests (pytest + Streamlit AppTest) |
| `docs/` | manual and installation guides (PDF) and `build_docs.py`, which builds them |

## Running the tests

```
python3 -m pip install -r requirements.txt pytest pypdf reportlab
python3 tests/make_fixtures.py      # once: builds the synthetic test data
python3 -m pytest -q tests          # about 2-7 minutes
```

The tests use the synthetic data in `tests/fixtures`. If a test runner limits
time or memory, run the files one by one (`pytest tests/test_engine.py`, ...).

The suite is offline by design: `tests/conftest.py` points Copernicus, ETOPO,
HydroSHEDS, JRC and OpenStreetMap at local synthetic data or at local addresses
that fail at once (`MAPARA_*_URL`), and makes any other connection attempt fail
immediately, so results do not depend on the network.

The interface tests set `MAPARA_NO_AUTO_TIDY=1` (in `tests/conftest.py`) so
the automatic compaction never touches the fixtures folder; the compaction
itself is tested separately in isolated folders (`tests/test_storage.py`,
`tests/test_safety.py`).

## Library versions

`requirements.txt` lists the exact versions the tests pass with; Instalar uses
it first and falls back to `requirements-flexible.txt` (minimum versions) only
when the exact set cannot be installed (e.g. rasterio 1.5.1 needs Python 3.12+
and, on Macs, macOS 14+). Update the pins deliberately: run the full suite with
the new versions, then change `requirements.txt` in the same release.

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

## One rule for the interface

During a redraw, code never overwrites the value of a widget; use
`state.keep_valid()` or a button/callback instead. Re-setting widget values on
every redraw caused the "vanishing selection" bugs of versions 0.10-0.11.

## Releasing a new version

1. Change `VERSION` in `mapara/meta.py` and `version`/`date-released` in `CITATION.cff`.
2. Add a line to the version history in `docs/build_docs.py`, then run it and copy the PDFs from `docs/out/` to `docs/`.
3. Run the tests.
4. On GitHub, create a release with the tag `v` + version (e.g. `v0.17`); Zenodo then archives it and gives it a DOI.
