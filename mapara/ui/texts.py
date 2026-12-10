"""All texts shown by the interface, in one place (ready for translation)."""

UPLOAD_HELP = """
**KML / KMZ** (e.g. saved from Google Earth): every placemark (point) is read,
whatever folders it is in. Its *name* is the point name that can be shown on
the map.

**CSV** (a spreadsheet saved as CSV; comma, semicolon or tab separated):

- `longitude` and `latitude` columns (or `lon` / `lat`) - required.
  Decimal degrees (`-47.58` or `-47,58`) or degrees-minutes-seconds
  (`47°34'48"W`, `47 34 48 W`, `47°34.8'W`). S, W and O (oeste) are negative.
- names, optional: a `genus` column and/or a `species` column (full name or
  only the epithet), or Darwin Core `scientificName`, `genus`,
  `specificEpithet`. The program shows what it understood under
  "Columns" and you can change it there.
- `type` (or `status`, `tipo`) - optional; write e.g. `holotype`.
- `name` (or `label`, `locality`, `localidade`, `voucher`) - optional;
  the text that can be shown next to the point.

**Star (type locality)** - a point gets a star when its name, its KML
folder, or its CSV type column says *holotype / holótipo*, *lectotype*,
*neotype*, *type locality / localidade-tipo*, *loc. tipo*, or just *type* /
*tipo*. Paratypes and topotypes do **not** get a star.
"""


T = dict(
    title="MAPARÁ", subtitle="mapas rápidos de distribuição de peixes",
    version="versão {v}",
    style_ready="ready-made",
    advanced="Advanced settings",
    advanced_help=("Shows settings that are rarely needed (elevation source, own "
                   "elevation file, shading strength, opacities, maximum quality, "
                   "data folder path). Their values are kept when hidden."),
    advanced_hidden="More settings with Advanced settings (above the tabs).",
    could_not_read="Could not read {f}: {err}",
    n_points="{n} points", n_types="{n} type locality", n_gen_sp="{g} genera, {s} species",
    n_gen="{g} genera, no species names", no_names_read="no genus or species names read",
    files_state="{f} file(s), {n} points", files_none="no files yet",
    by="by", filtered="filtered",
    show_all_taxa="Show all {n} taxa",
    size_all="Make all", size_smaller="Smaller", size_larger="Larger",
    size_all_help="Changes the size of every taxon in the current map by the "
                  "same amount, keeping the differences between them. Taxa "
                  "excluded by filters are not changed.",
    palette_now="Default colours",
    palette_opts={"colour": "colour-blind safe", "grey": "greyscale"},
    palette_apply="Clear hand-picked colours",
    palette_apply_help=("Taxa whose colour you chose by hand keep it, whatever the "
                        "palette. This clears those choices, so they follow the "
                        "palette above like the others."),
    preset_names={"regional": "regional", "pale": "pale",
                  "continental": "continental", "grey": "greyscale"},
    off="off", names_all="all", names_type="type localities",
    welcome_title="Welcome to MAPARÁ",
    feedback_note=("You can also say how you use Mapará in this short "
                   "[feedback form]({url}) (a few minutes, optional)."),
    welcome_sub="Distribution maps ready for publication, in three steps.",
    step1_t="Add your points",
    step1_d=("KML/KMZ from Google Earth or a CSV spreadsheet, in **1 · Points → "
             "Files**. Genus and species columns are recognised."),
    step2_t="Adjust the map",
    step2_d=("Relief, rivers, borders and basin in **2 · Map**; legend, frame and "
             "scale in **3 · Layout**. Ready-made styles are in the Style menu, and "
             "more appearance options under **Advanced settings**."),
    step3_t="Export",
    step3_d=("PNG, TIFF, PDF or SVG at journal widths (8, 12 or 17 cm) in the "
             "**Export** tab."),
    try_example="Try with example data",
    example_note=("Two examples to see a finished map in a few seconds: records of "
                  "*Thayeria tapajonica* (one species, a CSV file) and of "
                  "*Scleromystax barbatus* and *S. prionotos* in Rio de Janeiro "
                  "(two species, a KML from the MNRJ collection portal)."),
    try_example2="Try with two species (KML)",
    manual_btn_pt="Manual (Português)",
    manual_btn_en="Manual (English)",
    manual_not_opened=("The manual could not be opened on this computer. "
                       "Download it here:"),
    notices="{n} notice(s)",
    tab_points="1 · Points", tab_map="2 · Map", tab_layout="3 · Layout",
    tab_data="4 · Data",
    style_pick="Style", style_none="— no style —", style_save="Save",
    style_save_help="Save the current appearance as a style",
    style_name="Style name", style_name_ph="e.g. cris-regional",
    style_save_btn="Save style", style_reset="Reset", style_reset_help=(
        "Reset appearance to the defaults (files, names and map area are kept)"),
    style_delete="Delete", style_delete_help="Delete the selected style",
    files="Files", upload="KML, KMZ or CSV files",
    reuse="…or reuse files added before",
    reuse_help="Files you added earlier are kept, so you can reuse them.",
    file_options="File options",
    taxa_are="Taxa are", taxa_file="one taxon per file",
    taxa_folder="taken from KML folders / CSV 'species' column",
    taxa_help=("One taxon per file: every file gets its own name, colour, symbol "
               "and size. The other option splits a single file into several "
               "taxa using its KML folders or its CSV species column."),
    active="Active: {files}", no_files="No files yet.",
    taxa="Taxa", taxon_name="{t} · name in the legend",
    taxon_name_help="Text shown in the legend. It follows the legend format "
                    "(3 · Layout → Legend) until you type your own.",
    columns_of="Columns of {f}", columns_btn="Columns",
    columns_help="What the program understood in this file. Change a choice if "
                 "it guessed wrong - the file itself is not changed.",
    role_lon="Longitude", role_lat="Latitude", role_genus="Genus",
    role_species="Species", role_type="Type status", role_label="Point name",
    species_holds="This column holds",
    species_holds_opts={"full": "the full name (Genus species)",
                        "epithet": "only the epithet (species)"},
    rows_skipped=("{n} row(s) of {f} not used because a coordinate could not be "
                  "read safely - {ex}. Correct them in the file (or choose the right "
                  "columns in 'Columns · {f}') and open it again."),
    repeated_columns=("{f}: more than one column is called {cols}. Only the last "
                      "of them is read. Give each column its own name in the file "
                      "and open it again."),
    read_as="{f}: {g} genera, {s} species - e.g. {ex}",
    read_genus_only=("{f}: {g} genera but NO species names were read. If the file "
                     "has a species column, choose it in 'Columns · {f}'."),
    read_no_names=("{f}: no genus or species names read (each file is then one "
                   "taxon). If the file has name columns, choose them in "
                   "'Columns · {f}'."),
    grouping="Grouping", group_by="Group points by",
    group_opts={"file": "file", "genus": "genus", "species": "species"},
    group_help="file: each file is one taxon. genus / species: points are "
               "grouped by the names in the files, across all files.",
    show_genera="Show only these genera", show_species="Show only these species",
    all_placeholder="all", two_level="Colour by genus, symbol by species",
    two_level_help="Each genus gets one colour and each of its species a "
                   "different symbol.",
    genus_colours="Genus colours", no_genus="(no genus)",
    no_species="(no species name)",
    chk_invalid="invalid coordinates (swapped?) - not drawn", chk_zero="at 0,0",
    chk_no_genus="no genus", chk_no_species="no species name",
    chk_similar="similar to '{o}' (spelling?)", chk_outside="outside map",
    chk_duplicate="duplicate position", chk_sea="in the sea",
    all_taxa="all taxa", taxon="Taxon", search="Search name, genus or species",
    search_ph="e.g. MNRJ or 53251", include_all="Include all",
    exclude_all="Exclude all",
    table_note=("Changes made here affect only this map. **Your original KML/CSV "
                "files are not modified.** Edits last while the app is open; "
                "closing it or clicking 'Reset edits' returns to the files as "
                "they are."),
    hidden_by_filter="{n} point(s) hidden by 'Show only' (1 · Points → Grouping).",
    reset_edits="Reset edits",
    reset_edits_help="Forget all changes and use the files as they are",
    multi_type=("'{t}' has {n} points marked as type locality. That can be right "
                "(e.g. syntypes); otherwise untick the extra ones."),
    flagged="{n} point(s) flagged in the 'Check' column - nothing was changed.",
    save_copy=("**Save a copy of the points used in this map** (for your records - "
               "the original files stay unchanged):"),
    legend_fmt="Species names",
    legend_fmt_opts={"full": "full names (Eleusis andina)",
                     "abbrev": "abbreviated genus if only one (E. andina)",
                     "sections": "epithets under genus headings"},
    colour="Colour", symbol="Symbol", size="Size",
    star="Type locality (star)", star_text="Text for the star in the legend",
    names_merged=("Since 0.19.14 an underscore in a name reads as a space, so these "
                  "names, kept apart in this project, are now one taxon: {names}. "
                  "Check the legend and the taxon colours before exporting."),
    names_merged_kept=("To keep the map as it was, {n} record(s) of those names that "
                       "the project did not show are marked as not included in the "
                       "Points table."),
    star_over="Draw points over the stars",
    star_over_help=("Where a point lies under a type-locality star, its symbol is "
                    "drawn on top of the star, so both can be seen. No point is "
                    "moved."),
    star_size="Star size (× the taxon's symbol)",
    star_size_help="Stars look smaller than solid symbols of the same size, so "
                   "they are drawn larger by default.",
    relief_show="Show relief",
    relief_show_help="Switch off for a plain map: flat land and sea with rivers, "
                     "lakes and borders. Faster, and no elevation download.",
    land="Land", sea="Sea",
    star_help=("Legend entry for type localities, e.g. 'Localidade-tipo' or "
               "'Holotype'. Shown whenever a star is on the map and the legend is "
               "shown. With a single taxon, choose Legend > Show: always."),
    names="Point names", names_show="Show names",
    names_opts={"none": "none", "all": "all points", "type": "type localities only"},
    names_help=("Writes each point's name (KML placemark name, or the CSV name "
                "column) next to the symbol."),
    names_spread="Spread overlapping names (leader lines)",
    text_size="Text size (pt)",
    area="Area", area_auto="automatic", auto_frame="Frame the points automatically",
    auto_frame_help="Switch off to set the area by hand; the fields start from the "
                    "current view.",
    margin="Margin around points (°)", w_deg="West (°)", e_deg="East (°)",
    s_deg="South (°)", n_deg="North (°)", neg_note="Negative values for W and S.",
    relief="Relief", palette="Palette", green="Lowland green extent",
    green_help="Higher values carry the green further up the slopes",
    shading="Hillshade strength", elev="Elevation data",
    elev_opts={"auto": "auto (from the export settings)",
               "copernicus": "Copernicus 90 m (land only)",
               "etopo": "ETOPO 2022 ~450 m (land + sea floor)"},
    elev_help=("auto uses ETOPO only when a pixel of the exported figure is "
               "larger than an ETOPO cell (15″), so no detail is lost."),
    dem_file="…or the full path of a file kept elsewhere",
    dem_help=("For an elevation GeoTIFF outside the my_relief folder: paste its full "
              "path (on a Mac: select the file, hold Option, right-click → Copy as "
              "Pathname). Several paths can be separated by commas."),
    water="Water", rivers="Rivers (HydroRIVERS)", river_detail="River detail",
    river_detail_help=("Smallest drainage area shown. Fewer = only large rivers; "
                       "more = many tributaries. 'auto' chooses from the map size."),
    thinnest="Thinnest (pt)", thickest="Thickest (pt)", opacity="Opacity",
    lakes="Lakes and reservoirs", lake_min="Smallest lake shown (km²)",
    lake_opts={"none": "none", "naturalearth": "large only (Natural Earth)",
               "hydrolakes": "detailed (HydroLAKES)"},
    no_rivers_data="HydroRIVERS not found - download it in 4 · Data.",
    bounds="Boundaries", coastline="Coastline", countries="Countries",
    states="States", borders="Political borders",
    borders_opts={"none": "none", "states": "states", "countries": "countries",
                  "both": "states and countries"},
    line="Line", width="Width (pt)",
    basin="Basin emphasis",
    basin_note="Emphasises the drainage basin(s) that contain your points "
               "(HydroBASINS).",
    basin_size="Basin size", basin_darken="Darken outside the basin(s)",
    basin_darken_help="0 = off", basin_outline="Outline the basin(s)",
    basin_missing="No HydroBASINS level {lv} file in the data folder.",
    hs_licence=("Rivers, basins and detailed lakes come from HydroSHEDS "
                "(free for scientific, educational and commercial use, with "
                "attribution). By downloading them you agree to the "
                "[HydroSHEDS licence]({url})."),
    hs_region="Region to download", hs_rivers="Rivers", hs_basins="Basins",
    hs_lakes="Lakes (detailed)", hs_found="found:",
    hs_missing="not downloaded yet",
    hs_other_region="only another region is here ({f})",
    hs_download="Download {what} - {region} ({size})", hs_world="whole world",
    hs_size_unknown="size unknown", hs_starting="Starting…",
    hs_stage_starting="Starting…",
    hs_stage_download="Downloading {what}: {done:,.1f} of {total:,.0f} MB",
    hs_speed=" · {speed} · about {eta} left",
    hs_stage_unzip="Unzipping {what}…",
    hs_stage_prepare="Preparing {what} for fast reading: {done:,} of {total:,} features",
    hs_background=("Runs in the background: you can keep making maps. If it is "
                   "interrupted, the next download continues from where it stopped."),
    hs_zip_found="A downloaded file is in the data folder: {f}",
    hs_zip_install="Install {f}",
    water_mode="Lakes and water surfaces",
    water_opts={"none": "none",
                "naturalearth": "large lakes (no download)",
                "hydrolakes": "detailed lakes (HydroLAKES)",
                "openwater": "open water: rivers and lakes (JRC)"},
    water_state={"none": "no lakes", "naturalearth": "large lakes",
                 "hydrolakes": "detailed lakes", "openwater": "open water"},
    water_help=("**Large lakes** - Natural Earth: only the largest lakes, "
                "simplified outlines. Built in, nothing to download. Good for "
                "continental maps.  \n"
                "**Detailed lakes** - HydroLAKES: every lake and reservoir of 10 ha "
                "or more, sharp outlines. One world file of about 780 MB.  \n"
                "**Open water** - JRC Global Surface Water (satellite, 30 m): all "
                "water surfaces, including wide rivers and rias (e.g. the lower "
                "Tapajós) and floodplain lakes; choose how permanent the water "
                "must be. Downloaded in 10° blocks (10-60 MB) for the map area; "
                "maps must credit 'Source: EC JRC/Google'. Best for regional maps."),
    north_style="Arrow", north_style_opts={"fish": "Mapará (fish tail)",
                                            "classic": "classic"},
    colour_panel_help="Pick a colour for this taxon",
    recent_colours="Recently used", custom_colour="Custom colour",
    open_water="Open water (wide rivers, rias, lakes)",
    open_water_help=("Fills the real water surface from satellite images (JRC "
                     "Global Surface Water, 30 m, 1984-2021), so wide rivers like "
                     "the lower Tapajós show their true width. Downloaded once per "
                     "10° block for the area of the map."),
    permanence="Water at least this % of the time",
    permanence_help=("25% includes seasonally flooded areas (várzea); 75% keeps "
                     "only water that is almost always there."),
    ow_no_area="Add points or set the map area first.",
    ow_ready="Open water ready for this map ({n} block(s)).",
    ow_licence=("Data: JRC Global Surface Water (Pekel et al. 2016). Maps using it "
                "must credit: Source: EC JRC/Google."),
    ow_download="Download open water for this map ({n} block(s), {size})",
    ow_missing_notice=("Open water is on but not downloaded for this map area yet "
                       "(2 · Map → Water)."),
    ow_credit=("This map uses open water from JRC Global Surface Water: add "
               "'Source: EC JRC/Google' to the figure caption or credits."),
    rn_title="River names", rn_unavailable="River names not available: {err}",
    rn_choose="Rivers to name",
    rn_choose_help=("Named rivers of this map area, largest first. Names come from "
                    "Natural Earth (major rivers, no download); '(OSM)' marks names "
                    "from OpenStreetMap."),
    rn_placeholder="choose rivers", rn_prefix="Before the name",
    rn_prefix_opts={"Rio": "Rio", "R.": "R.", "none": "nothing"},
    rn_text="Text for {n}", rn_pos="Position along the river",
    rn_pos_help=("auto: the program picks a smooth stretch away from the points "
                 "and boxes. A % puts the name that far along the river's course "
                 "on this map."),
    rn_auto="auto", rn_side="Side", rn_side_opts={"above": "above", "below": "below"},
    italic_short="Italic",
    rn_osm_btn="Find more river names (OpenStreetMap)",
    rn_osm_help=("Asks OpenStreetMap for all named rivers around this map "
                 "(igarapés and small tributaries included) and keeps the answer. "
                 "Maps using these names must credit: © OpenStreetMap contributors."),
    rn_osm_asking="Asking OpenStreetMap for river names…",
    rn_osm_ready="OpenStreetMap names for this area are on this computer ({n} rivers).",
    rn_osm_failed=("OpenStreetMap did not answer ({err}). Its servers are often "
                   "busy: try again in a few minutes."),
    osm_credit=("This map uses river names from OpenStreetMap: add "
                "'© OpenStreetMap contributors' to the figure caption or credits."),
    export_summary=("Created at {time}: {n} points, {taxa}, {fmt}, {dpi} dpi."),
    export_stale=("The map has changed since the file was created - click "
                  "'Create file' again to get a file of the map as it is now."),
    export_expired=("The file for this download is no longer available. Click "
                    "'Create file' again."),
    publish_failed=("The figure was created and can be downloaded below, but its copy "
                    "in the folder {folder} could not be saved. Any earlier copy with "
                    "the same name was left there unchanged. Reason: {err}"),
    publish_unrestored=("The figure was created and can be downloaded below, but its copy "
                        "in the folder {folder} could not be saved, and the earlier copy "
                        "could not be fully put back either. The figure and the record "
                        "now in that folder may not belong together. Do not use them "
                        "without checking. Files there now: {files}. Names starting "
                        "with a dot and ending in .old are the earlier copies. Reason: "
                        "{err}"),
    publish_leftover=("An earlier copy could not be deleted and is still in {folder} "
                      "under a hidden name ({files}). You can delete it."),
    proj_save="Save project", proj_open="Open project",
    proj_save_help=("Saves everything about this map in one .mapara file: the point "
                    "files, your edits in the points table, the map area, all "
                    "settings and the river names. Open it later to get the same "
                    "figure back, or send it to a colleague."),
    proj_open_help="Reopens a map saved with 'Save project'.",
    proj_name="Project name", proj_name_ph="e.g. Thayeria figure 2",
    proj_download="Download the project file", proj_file="Project file (.mapara)",
    methods_title="Text for the Methods section",
    methods_help=("A sentence naming Mapará and the data used in this map, with the "
                  "references - adapt it to your paper. It follows the current map."),
    references="References",
    record_download="Download the record of this figure (.txt)",
    record_help=("How the figure was made: map area, taxa and points drawn, points "
                 "excluded, data layers with versions, credits, methods text and "
                 "references. A copy is saved next to the figure in the exports "
                 "folder."),
    ow_old_blocks=("The open-water blocks kept by an earlier version are downloaded "
                   "again once: this version applies the permanence threshold at "
                   "the original 30 m, which keeps narrow permanent channels."),
    inline_missing=("{what}: the data for this map's region are not on this "
                    "computer yet, so this layer is not drawn. Download them here "
                    "(once) - or later in 4 · Data."),
    inline_zip=("{what}: the data for this map's region are not on this computer "
                "yet, but the downloaded file {f} is in the data folder. Install "
                "it here, with no new download."),
    state_countries="State borders only for",
    state_countries_all="all countries",
    state_countries_help=("Leave empty to draw state borders for every country. "
                          "Choose countries to keep a large map clear, e.g. only "
                          "Brazil on a map of South America."),
    rl_spacing="Letter spacing",
    rl_spacing_help=("Space between the letters of river names: 0 is normal; higher "
                     "values spread the name along the river, as on many printed "
                     "maps."),
    proj_incomplete=("This project used the elevation file '{name}', which is not "
                     "selected on this computer, so the relief is not drawn. Locate "
                     "the file under 2 · Map → Relief (Advanced: own elevation "
                     "file), or use the built-in relief instead."),
    proj_use_builtin="Use the built-in relief instead",
    star_bad=("{f}: {n} value(s) in the 'Type locality (star)' column are not yes/no "
              "(e.g. {ex}); for those rows the type status decides the star."),
    hs_world_kept="world file; only {r} is kept",
    space_title="Space used by Mapará",
    space_items={"rivers": "Rivers (HydroRIVERS)", "basins": "Basins (HydroBASINS)",
                 "lakes": "Detailed lakes (HydroLAKES)", "openwater": "Open water (JRC)",
                 "relief": "Relief tiles (cache)",
                 "indexes": "Old fast-reading copies (before 0.19)",
                 "rivernames": "River names (OpenStreetMap)",
                 "exports": "Exported figures"},
    space_after={"rivers": "Needed for rivers; downloaded again if removed.",
                 "basins": "Needed for basin emphasis; downloaded again if removed.",
                 "lakes": "Kept only for your regions; downloaded again if removed.",
                 "openwater": "Blocks of your map areas; downloaded again if removed.",
                 "relief": "Kept under 1 GB automatically; tiles return when needed.",
                 "indexes": "No longer needed from 0.19 on - safe to remove.",
                 "rivernames": "Names asked from OpenStreetMap; asked again if removed.",
                 "exports": "Copies of the figures you created (the downloads you "
                            "saved are not affected)."},
    space_remove="Remove", space_remove_yes="Yes, remove",
    space_confirm=("Remove {what} from this computer ({size})? Only the files of "
                   "this data set are deleted, never whole folders. The folders "
                   "hydrosheds, .relief_cache and exports are Mapará's working "
                   "folders: don't keep your own files there."),
    space_yours=("{size} of it are files you placed in the data folder yourself: "
                 "Mapará reads them but never deletes them."),
    space_limit=("Relief tiles are limited to 1 GB: the tiles unused for the longest "
                 "time are removed automatically, never those of the map you are "
                 "working on."),
    tidy_running=("Making the river and lake data compact (once): the full files are "
                  "replaced by the smaller copy the maps read, and lakes are kept "
                  "only for the regions of your rivers. Maps can be made meanwhile."),
    rl_word_spacing="Word spacing",
    rl_word_spacing_help=("Space between the words of river names ('Rio' and "
                          "'Tapajós'): 0 is a normal space; higher values separate "
                          "the words along the river."),
    coast_source="Coastline from",
    coast_source_opts={"ne": "Natural Earth", "relief": "the relief (Copernicus)"},
    coast_source_help=("Natural Earth is a generalised world coastline (good for "
                       "large maps). 'The relief' traces the coast from the "
                       "Copernicus relief itself (where the elevation rises above "
                       "0 m), so the line, the relief and the open water follow the "
                       "same coast - best for regional coastal maps. It needs "
                       "Copernicus relief; otherwise Natural Earth is used."),
    main_points_title="Points table",
    points_included="{n} point(s) included in the map.",
    no_relief_failed="No relief (could not be obtained - see the notices)",
    own_title="own file: {names}",
    own_active="Relief from your own file: {names} (the rest of the map, if any, "
               "uses Mapará's relief).",
    own_problem="Own elevation file {name}: {why}. It is not used - the map has no "
                "relief from it.",
    own_pick="Own elevation files (folder my_relief)",
    own_pick_none="none - Mapará's relief",
    own_pick_empty="put .tif files in the Mapara/my_relief folder",
    own_pick_help=("GeoTIFF elevation files (heights in metres, one band) placed in "
                   "the my_relief folder inside the Mapara folder. Your file is used "
                   "where it covers the map; Mapará's relief fills the rest."),
    mem_warning=("This export would need about {need:.1f} GB of memory, more than is "
                 "safe on this computer ({have:.0f} GB in total, shared with the browser "
                 "and other programs). Use 600 dpi, a smaller width, or PDF (lines and "
                 "text stay sharp at any size)."),
    mem_anyway="Create it anyway (other programs may slow down or freeze)",
    own_caution="Own elevation file {name}: {why}. It is used; if the relief looks "
                "wrong, use Mapará's relief instead.",
    hs_nospace=("Stopped: {err}. Free some space and click the button again - "
                "what was already downloaded is kept and will not be downloaded "
                "again."),
    hs_failed=("The download did not work: {err}. Check the internet connection "
               "(institutional networks sometimes block it) or download the file "
               "by hand from hydrosheds.org and put it in the data folder."),
    hs_blocked=("The data were downloaded, but Windows did not let Mapará finish "
                "installing them. This usually happens while the antivirus is still "
                "checking the new files. Wait a minute and click 'Install {f}' in "
                "4 · Data. The file does not need to be downloaded again. "
                "(Details: {err})"),
    hs_blocked_part=("The file was downloaded, but Windows did not let Mapará finish "
                     "saving it. This usually happens while the antivirus is still "
                     "checking the new file. Wait a minute and click the same download "
                     "button again: the file already received is kept and, when the "
                     "server confirms its size, it is used without downloading it "
                     "again. (Details: {err})"),
    hs_done="{what} is ready.",
    data="Data folder",
    data_intro=("Data for rivers, basins and lakes (HydroSHEDS), downloaded once "
                "and kept on this computer, and the space Mapará uses."),
    data_path="Folder with HydroRIVERS / HydroLAKES / HydroBASINS",
    frame="Frame and coordinates", interval="Coordinate interval",
    interval_help="auto: chosen from the map size and figure width, about one "
                  "label every 3 cm (e.g. every 10° on a continental map).",
    coord_format="Format", label_sides="Labels on", top="Top", bottom="Bottom",
    left="Left", right="Right", vertical="Vertical latitude labels",
    grid="Grid lines", grid_on="Draw grid lines",
    legend="Legend", legend_show="Show",
    legend_opts={"auto": "auto (2+ taxa)", "always": "always", "none": "never"},
    position="Position", italic="Italic names",
    italic_help="Genus and species in italics; sp., cf., aff., n. upright",
    legend_title="Title (optional)",
    inset="Locator map", inset_show="Show locator map", inset_size="Size",
    inset_basin="Colour the basin(s)",
    inset_region="Region", inset_auto="Auto",
    inset_region_help=("Area shown in the locator map. Auto picks the continent of "
                       "the map, and widens the area when the map lies between "
                       "continents."),
    scale="Scale bar and north arrow", scalebar="Scale bar",
    north="North arrow", font="Font",
    main_preview="Preview", main_points="Points table ({n})",
    main_export="Export", live="Live preview",
    live_help="Redraw after every change. Switch off to change several settings, "
              "then click 'Redraw now'.",
    redraw="Redraw now", fit="Fit", zoom="Zoom (% of the window width)",
    zoom_help="Size of the preview on screen only. 100% = fits the window.",
    stale="Settings changed since this preview - click 'Redraw now'.",
    drawing="Drawing the map…", failed="The map could not be drawn - see Details.",
    details="Details",
    diag_title="Diagnostic",
    diag_help=("Copy this text (icon at the top right) and send it with your report. "
               "It lists versions, system and the last error. It never includes your "
               "records, coordinates, taxon names or file names."),
    no_input=("Add KML/CSV files in the 1 · Points tab, or switch off automatic "
              "framing in 2 · Map → Area and type the map area."),
    all_excluded="All points are excluded - include some in the Points table.",
    no_points_table="Add files in the 1 · Points tab to see their points here.",
    fig_width="Figure width", width_custom="Custom width (cm)",
    file_name="File name", fmt="Format", dpi="Resolution (dpi)",
    dpi_help="600 dpi suits most journals. The relief source is chosen from this "
             "setting, for the preview too.",
    maxq="Maximum quality (very slow, very large files)",
    maxq_help="Relief at twice the pixel resolution from the most detailed source, "
              "rivers without any simplification; allows 2400 dpi.",
    maxq_warn=("**Maximum quality is on.** The export can take many minutes (and "
               "download much more elevation the first time for a large area), use "
               "a lot of memory and produce files of tens or hundreds of MB. The "
               "difference is usually visible only when zooming far into the file. "
               "The preview is not affected."),
    create="Create file", download="Download {name}",
    cite_title="Please cite Mapará when you use this figure",
    cite_help="Click the copy icon at the right of the box to copy the text.",
    saved_copy="A copy is also saved in {folder} as {name}, with its record {record}.",
    size_info="Figure ≈ {w:.1f} × {h:.1f} cm · {pw:,} × {ph:,} px at {dpi} dpi",
    size_raster="Raster file up to ~{mb:.0f} MB uncompressed (PNG is usually "
                "much smaller).",
    size_vector="Vector file: lines and text stay editable; the relief is "
                "embedded as an image.",
    export_first="Draw the preview first to see the figure size.",
)
