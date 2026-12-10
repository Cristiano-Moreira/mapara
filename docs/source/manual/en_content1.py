P = []
P.append(sec("s3", "How to use this manual", """
<p>Mapará produces distribution maps from georeferenced records, with relief, hydrography and layout elements. It was designed for Neotropical fish systematics but can represent other taxonomic groups. No previous experience with geographic information systems (GIS) is needed.</p>
<p>This manual uses version @VERSION@ as its reference. Control names are in English, as in the interface. The screenshots show illustrative settings. Values and data availability may vary on your computer.</p>
<h2>Choose your path</h2>
<ul>
<li><b>First use:</b> complete the installation and follow “Your first map”.</li>
<li><b>Your own data:</b> see “Point files” and “Coordinates and CSV”.</li>
<li><b>A specific task:</b> use the recipes or the clickable contents.</li>
<li><b>Preparing for publication:</b> check export, record, credits and limitations.</li>
</ul>
<h2>Installing, opening and updating</h2>
<ol>
<li>Follow the installation guide that comes with the program: <b>INSTALLATION_Mac.pdf</b> or <b>INSTALLATION_Windows.pdf</b> in English, or <b>INSTALACAO_Mac.pdf</b> or <b>INSTALACAO_Windows.pdf</b> in Portuguese. Python 3.13 is the recommended version in the reference guides.</li>
<li>Unzip the <b>Mapara</b> folder in a fixed place, such as Documents. Run <b>Instalar.command</b> on a Mac or <b>Instalar.bat</b> on Windows and confirm that the installation has finished.</li>
<li>Open <b>Mapara.command</b> or <b>Mapara.bat</b>. Keep the Terminal or Command Prompt window open while you use the program.</li>
<li>To update, close Mapará, back up your work and copy the contents of the new Mapara folder (not the folder itself) over the previous installation. Run the installer again to check the dependencies.</li>
</ol>
<p>The browser is the interface of a program that runs on your computer. Point files are processed locally. The internet is used to obtain layers and, when requested, river names. Also keep important projects and figures outside the program's working folder.</p>
"""))
P.append(sec("s4", "Your first map", f"""
<p>Use the example to learn the path from records to figure. The first run takes longer because of the downloads.</p>
{fig(1, 2, "Welcome screen. The examples let you explore the program before opening your own data.", "wide")}
<ol>
<li>Click <b>Try with example data</b>. Mapará opens the records of <i>Thayeria tapajonica</i>. There is also an example with two species.</li>
<li>Wait for the preview. If there are notices about missing layers, read them. You can continue without those layers or download them with the buttons shown.</li>
<li>Open <b>Points table</b> and check the records. The <b>Check</b> column highlights situations that deserve review.</li>
<li>In <b>2 · Map</b>, adjust relief and water. In <b>3 · Layout</b>, adjust legend, coordinates, scale and locator map. With <b>Live preview</b> off, click <b>Redraw now</b> to see the changes.</li>
<li>In <b>Export</b>, choose the width, format and DPI. To explore, try PNG, 17 cm and 600 dpi. Click <b>Create file</b> and wait for the confirmation.</li>
<li>Check the figure and the record. Use <b>Save project</b> to download the <b>.mapara</b> file and keep the work editable.</li>
</ol>
{box("When you finish, you should have three distinct items: the figure for your work, the record that documents how it was made, and the project for further editing.")}
"""))
P.append(sec("s5", "Getting to know the window", f"""
{fig(2, 4, "Window with the example loaded: controls in the sidebar and preview in the main area.", "wide")}
<table class="t2"><colgroup><col style="width:30%"><col></colgroup>
<tr><th>Where</th><th>What it is for</th></tr>
<tr><td>Style</td><td>Apply or save an appearance. Reset restores the defaults (see “Styles for other maps”).</td></tr>
<tr><td>Save project / Open project</td><td>Save or open a mapping project with its data and settings.</td></tr>
<tr><td>Advanced settings</td><td>Show additional settings. Hiding the controls does not undo the chosen values.</td></tr>
<tr><td>1 · Points</td><td>Open files, group records and choose how taxa are represented.</td></tr>
<tr><td>2 · Map</td><td>Define the area and the background layers.</td></tr>
<tr><td>3 · Layout</td><td>Compose legend, frame, coordinates, scale and locator map.</td></tr>
<tr><td>4 · Data</td><td>Download rivers, basins and lakes and see the disk space used.</td></tr>
<tr><td>Preview / Points table / Export</td><td>Examine the map, check the records and create the final files.</td></tr>
</table>
<p>The sidebar sections open and close. Their titles summarise the current setting, such as <b>Relief · regional</b>. Many controls have an explanation under the <b>?</b> symbol. More appearance options, such as colours, widths, fonts and sizes, are under <b>Advanced settings</b>, above the tabs.</p>
"""))
P.append(sec("s6", "Point files", f"""
{fig(3, 6, "Files: loading data and the summary of what was read.", "side")}
<p>In <b>1 · Points → Files</b>, drag <b>KML</b>, <b>KMZ</b> or <b>CSV</b> files into the upload box. You can also select files used before in <b>reuse files added before</b>.</p>
<p>Each file appears with a summary of the number of points, type localities, genera and species recognised. Check this summary before adjusting the map.</p>
<p>Open <b>Columns</b> if the program assigned a field to the wrong column. You tell it which fields hold longitude, latitude, genus, species, type status and point name. The original file is not modified.</p>
<p>You can combine several files in the same map, and the program sets no fixed limit on their number. Upload accepts up to <b>200 MB per file</b>, and practical capacity depends on the content of the files and the available memory. In general, thousands of points work well. With tens of thousands, drawing and the points table become slower.</p>
<p>Each points file you add is copied to the <b>.uploads</b> folder inside the Mapará folder, and later appears in <b>reuse files added before</b>. The copies stay on the computer and are never sent anywhere. To delete them, close Mapará and delete the files in that folder. On a Mac it is hidden in the Finder, and Command+Shift+period shows hidden folders. Before copying the Mapará folder to someone else, delete the contents of .uploads and the file .last_session.json, which keeps the taxon names of the last session.</p>
<p class="note">If you edit the CSV by hand, prefer the format with spaces (47 34 48 W), which needs no quotation marks. The ASCII quote (") of the seconds needs special handling inside a CSV, and Excel does this by itself when saving.</p>
<h2>KML and KMZ</h2>
<p>Besides the name and folder of the placemark, Mapará can read <b>ExtendedData</b> fields and structured information in the description, such as <b>Taxon:</b> <i>Hoplias lacerdae</i> and <b>Type status:</b> Holotype lines, or tables. When recognised, these fields become available in Columns.</p>
<h2>A file does not have to represent one species</h2>
<p>What the entries mean depends on <b>Group by</b>. Grouping by file keeps each file as one legend entry. Grouping by genus or species gathers records by those names. A record present in two files may enter twice. Check repeated positions in the table.</p>
"""))
P.append(sec("s7", "Coordinates and CSV", """
<p>Organise one row per record. Longitude and latitude must be in separate columns, in geographic degrees, in the WGS 84 reference system. UTM coordinates in metres should not be pasted into those columns. Convert them before importing the points.</p>
<table class="t4"><tr><th>Species</th><th>Longitude</th><th>Latitude</th><th>Name</th></tr>
<tr><td>Taxon A</td><td>-47.5800</td><td>-3.7528</td><td>Locality 1</td></tr>
<tr><td>Taxon A</td><td>-47.6200</td><td>-3.8100</td><td>Locality 2</td></tr></table>
<p class="note">Fictitious example of structure, not of biological occurrences. Longitude and latitude are indispensable to position the point. Species identifies the group when you group by species, and Name is optional. Use Columns to check the assignments.</p>
<ul>
<li>In Excel or an equivalent program, use Save as CSV. Changing only the .xlsx extension does not convert the file. Prefer UTF-8 to keep accents.</li>
<li>If you use a decimal comma, also check the field separator. A CSV separated by semicolons avoids confusing the comma of the number with the division between columns.</li>
<li>For full names, such as <i>Thayeria tapajonica</i>, tell Columns that the column holds the full name. If the genus is separate from the epithet, choose the corresponding option.</li>
</ul>
<h2>Coordinate formats</h2>
<table class="t2"><colgroup><col style="width:42%"><col></colgroup>
<tr><th>Format</th><th>Example of a west longitude</th></tr>
<tr><td>Decimal degrees</td><td>-47.58 or -47,58</td></tr>
<tr><td>Degrees, minutes and seconds</td><td>47°34′48″W or 47 34 48 W</td></tr>
<tr><td>Degrees and decimal minutes</td><td>47 34.8 W</td></tr>
<tr><td>With the letters d, m and s</td><td>47d34m48sW</td></tr></table>
<p>Keep each complete coordinate in a single cell. Indicate the hemisphere by letter or sign: west and south are negative. Without an indication, the value is read as east or north. N, S, E and W are accepted, as are L (leste) and O (oeste) from Portuguese. O always means west, even in German files, where O stands for east (Ost). Minutes may be marked with ', ’, ´ or ‘, and seconds with ", '', ’’ or ´´. Minutes and seconds must be less than 60. Colons, as in 47:34:48, are not accepted.</p>
<p><b>Rejected rows.</b> A row is left out of the map when the program cannot parse the coordinate unambiguously. The cases are:</p>
<ul class="compact">
<li>an empty cell or one that is not a number (<i style="white-space:nowrap">n/a</i>)</li>
<li>minutes or seconds of 60 or more</li>
<li>a hemisphere letter of the wrong axis (W in latitude) or in conflict with the sign (<i>-47 E</i>)</li>
<li>extra numbers</li>
<li>seconds without minutes, as in 22°30"S</li>
<li>values beyond ±90 (latitude) or ±180 (longitude)</li>
<li>a CSV row with more fields than the header, usually because of an extra comma in unquoted text (<i>river X, tributary</i>)</li>
</ul>
<p>The notices under the map show file, row number and reason. Correct the original and import again.</p>
"""))
P.append(sec("s8", "Grouping and filtering", f"""
{fig(4, 8, "Grouping: choice of grouping and filters.", "side")}
<h2 class="first">Group by</h2>
<ul>
<li><b>file:</b> one entry per file.</li>
<li><b>genus:</b> gathers records by genus.</li>
<li><b>species:</b> gathers records by species.</li>
</ul>
<p>Use <b>Show only these genera</b> and <b>Show only these species</b> to select the groups you want to show. Filters do not erase the original file.</p>
<p>When grouping by species, <b>Colour by genus, symbol by species</b> (two level symbols) uses one colour per genus and tells species apart by symbols.</p>
{box("Automatic colours and symbols follow the taxon's position among all taxa of the open files. Filtering or unticking records does not change the look of the others. Manual choices follow the name.")}
<h2>Check what each name means</h2>
<p>For the program, <i>Thayeria tapajonica</i>, <i>T. tapajonica</i> and any other spelling are different names. Standardise identification in the dataset when you want them gathered.</p>
<p>An underscore is read as a space: <i>Gobio_gobio</i> is the same as <i>Gobio gobio</i>. Abbreviations such as sp, cf. and aff. appear as they are in the file and can be edited in the legend text.</p>
<h2>One file with several species</h2>
<p>Open the CSV, check the species field in Columns, select <b>species</b> in Group by and examine the legend and the table. If all rows end up in one unexpected group, review the chosen column before changing colours and symbols.</p>
"""))
P.append(sec("s9", "Taxon appearance", f"""
{fig(5, 10, "Taxa: colour, symbol and size of a taxon, and default colours.", "side")}
<p>In <b>Taxa</b>, adjust the displayed name, colour, symbol and size of each entry. Click the coloured square to open the palette. <b>Custom colour</b> lets you choose another colour. The <b>Smaller</b> and <b>Larger</b> buttons below the list change the size of every taxon in the current map at once, keeping the differences between them. Taxa excluded by filters are not changed.</p>
<p>The options <b>colour-blind safe</b> and <b>greyscale</b> define the automatic colours. The first favours distinction between colours and the second uses shades of grey. The colour palette has eight colours and the greyscale palette has four, so up to <b>8 taxa</b> (4 in greyscale) receive different colours. This does not guarantee good visual distinction, because small symbols, coloured backgrounds, overlapping points and differences in colour vision can make reading difficult. Beyond these limits, the colours repeat, so combine colours and symbols and check the figure at its final size.</p>
<p>Changing the palette affects the taxa that still use automatic colours. <b>Clear hand-picked colours</b> removes colours chosen manually, so those entries return to the palette.</p>
<h2>What is remembered</h2>
<ul>
<li>Colour, symbol and size chosen manually are tied to the <b>group name</b>. When the same name appears again, the program can reuse those choices.</li>
<li>Grouping by species, the choice follows the species. By genus, it follows the genus. By file, it follows the entry for that file.</li>
<li>The name shown in the legend is stored separately. An abbreviated display name does not merge groups with different identifications.</li>
<li><b>Reset</b>, in Style, clears the colours, symbols and sizes chosen manually. Legend names are kept. Saved styles and projects can also keep these choices.</li>
</ul>
{box("Maps made with the same files keep the same colours and symbols. Adding or removing files changes the position of the taxa. To keep the same look across different works, choose the colours of the main taxa manually. Projects saved with earlier versions open with the colours and symbols they had.")}
"""))
P.append(sec("s10", "Type localities and names", f"""
{fig(6, 12, "Type locality and Point names.", "side")}
<p>The star is a graphic device to highlight localities associated with types. Automatic recognition considers statuses such as <b>holotype, lectotype, neotype and syntype</b>, in Portuguese or English. Paratypes and paralectotypes do not receive a star automatically.</p>
<p>The status can be in fields such as <b>type</b>, <b>type status</b>, <b>typeStatus</b>, <b>type_category</b>, <b>status</b> or <b>tipo</b>. Check in Columns which field was used.</p>
<p>In <b>Type locality</b>, change the legend text and the relative size of the star. The star appears in the legend whenever there is one on the map. With a single taxon, choose <b>Legend → Show: always</b> so that the legend is shown. In <b>Point names</b>, choose to show the names of all points, only of the highlighted ones, or none.</p>
<p>In maps with many records, showing the names of all points usually produces overlapping, unreadable labels. In such cases, show only the type localities' names, or none, and identify the other records in the figure caption or in a table of examined material.</p>
<p>At small scales, a point can be hidden under the star of a nearby type locality. Mapará gives a notice when this happens. To see both, tick <b>Draw points over the stars</b>: the taxon's symbol is drawn on top of the star, and no point is moved.</p>
<h2>Symbol and type status are distinct</h2>
<p>In the table, the <b>Type locality</b> column lets you mark or unmark the star. This edit does not turn a specimen into a type or change the original type status. The exported CSV keeps the status and the star choice in separate columns.</p>
<p>When you reimport a CSV exported by Mapará, the star column preserves the graphic choice.</p>
"""))
P.append(sec("s11", "Checking the points table", f"""
{fig(7, 14, "Points table: each row is a record, and the editable columns control how it is presented.", "wide", width=330)}
<table class="t2"><colgroup><col style="width:30%"><col></colgroup>
<tr><th>Control</th><th>Effect</th></tr>
<tr><td>Include</td><td>Includes or excludes the record from this map.</td></tr>
<tr><td>Type locality</td><td>Marks or unmarks the star.</td></tr>
<tr><td>Name</td><td>Edits the name shown for the point.</td></tr>
<tr><td>Search / taxon filter</td><td>Helps locate records in the table.</td></tr>
<tr><td>Reset edits</td><td>Discards the table edits and returns to the information read from the files.</td></tr>
<tr><td>Save a copy: CSV / KML</td><td>Downloads a copy of the points used, without overwriting the original file.</td></tr></table>
<p>The exported CSV also carries every column of the original file, such as institution, catalogue number and collector, with the suffix (original) in the name.</p>
<h2>Interpreting Check</h2>
<p>Notices may involve similar names, missing genus or species, repeated positions, 0,0 coordinates or points at sea. They do not block the use of the records. Identical coordinates can be legitimate for several lots from the same locality. A coastal point can also be flagged because of the limits of the cartographic base.</p>
<p>The included total should not be confused with the visible total. Filters and frame limits can leave points outside the figure. The export record tells these situations apart.</p>
{box("Edits do not change the original CSV or KML. Save the project to resume the work. Use Save a copy when you need a copy of the records.")}
"""))
P.append(sec("s12", "Area and relief", f"""
{fig(8, 16, "Area and Relief with the basic controls.", "side")}
<p>In <b>2 · Map → Area</b>, automatic framing uses the points and a margin. To define the area manually, enter west, east, south and north in decimal degrees. Check the signs: in Brazil, west longitude and south latitude are negative.</p>
<p><b>Show relief</b> turns on shaded relief. When it is off, the figure uses flat colours for land and sea, keeping the other selected layers.</p>
<p><b>Lowland green extent</b> controls the visual extent of lowland colours in the relative palettes. <b>Hillshade strength</b>, in the advanced settings, changes the shading effect.</p>
{box("The colours of a relative palette adapt to the distribution of altitudes in the area. The same colour can represent different altitudes in different maps.")}
<table class="t2 clear"><colgroup><col style="width:22%"><col></colgroup>
<tr><th>Palette</th><th>Use and interpretation</th></tr>
<tr><td>regional</td><td>Green, cream and brown, with adjustment relative to the distribution of altitudes.</td></tr>
<tr><td>pale</td><td>A lighter relative palette, to emphasise points and rivers.</td></tr>
<tr><td>continental</td><td>Fixed altitude bands and bathymetry treatment. Useful for a continental view.</td></tr>
<tr><td>greyscale</td><td>Shades of grey for printing without colour.</td></tr></table>
<p>In <b>Elevation data</b>, choose Copernicus GLO-90, ETOPO 2022 or auto. Automatic selection considers the area and the resolution requested for export. Maximum quality and memory limits also influence processing. The <b>DEM grid</b> line, in Details, reports the computed resolution.</p>
"""))
P.append(sec("s13", "Using your own elevation data", f"""
{fig(9, 18, "Relief with Advanced settings: choosing the source and your own files.", "side", width=150)}
<ol>
<li>Put an elevation <b>GeoTIFF</b> in the <b>my_relief</b> folder, inside Mapara. The program creates this folder the first time it opens.</li>
<li>Turn on <b>Advanced settings</b>. In <b>2 · Map → Relief</b>, select the file in the <b>Own elevation files</b> menu. You can select neighbouring tiles.</li>
<li>For a file in another location, use the full path field. Check that the status line shows <i>own-file relief</i>.</li>
</ol>
<p>The file must be a <b>single band</b> raster, with altitudes in metres and a stated coordinate system. Files in UTM or other systems are converted as they are read. This applies only to relief. The coordinates of the <b>points</b> must be in degrees, in WGS 84.</p>
<p>Files with several bands, such as satellite images or photographs, are rejected. Data stored as 8 bit values, with few distinct values, or with <i>hillshade</i> in the name only produce a notice. The file is used, because low and flat terrain can have these characteristics. If the relief looks wrong, check the origin of the file or use Mapará's relief.</p>
<h2>Partial coverage and failures</h2>
<p>A user-supplied file has priority where it has data. Copernicus or ETOPO can fill the rest, with a transition at the edge. The record reports the sources and the coverage. If the fill fails, the local relief is kept and the remaining area is left without relief. Check the notice and try to redraw after solving the cause.</p>
{box("Approximate illustration of the sampling: a 17 cm map at 600 dpi is about 4,000 pixels wide. If the map covers 360 km, each pixel measures about 90 m, the resolution of Copernicus GLO-90 (the default relief). If it covers 120 km, each pixel measures about 30 m. A 30 m file may therefore preserve additional detail in maps up to a few hundred kilometres wide, if the processing keeps the resolution of the file. In wider maps the difference tends to disappear, and at 8 cm wide these values are halved.")}
"""))
