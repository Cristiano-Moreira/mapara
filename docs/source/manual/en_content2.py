P.append(sec("s14", "Rivers, lakes and open water", f"""
{fig(10, 20, "Water: rivers, water surfaces and occurrence threshold.", "side")}
<p><b>Rivers (HydroRIVERS)</b> draws the river network. <b>River detail</b> controls how many smaller streams appear. Line thickness represents the <b>drainage area</b>, not the measured width of the channel.</p>
<p>In <b>Lakes and water surfaces</b>, choose between drawing no water surfaces, large Natural Earth lakes, detailed HydroLAKES lakes or JRC open water.</p>
<p>HydroLAKES includes lakes from 10 ha, but the display threshold may omit the smallest ones in the figure. An available dataset does not mean that all its elements will be drawn at every scale.</p>
<p>Open water represents surfaces detected by satellite, including wide rivers, lakes and reservoirs. The <b>Water at least this % of the time</b> threshold selects the frequency of water occurrence. Lower values include less frequent occurrence.</p>
<h2>What the threshold does not mean</h2>
<p>The JRC product used in this version summarises observations from the period 1984–2021. Occurrence is calculated for each calendar month (January, February and so on), pooling the observations of that month across all years, as the ratio between water detections and valid observations. The monthly values are then averaged. This prevents the season with more cloud free observations, usually the dry season, from weighing more in the result. It is not a direct count of days with water. Thresholds such as 25% and 75% do not, by themselves, define ecological classes of seasonal floodplain or permanent water.</p>
{box("The layer is not a current survey or an exact measurement of river width.")}
"""))
P.append(sec("s14b", "Small rivers crossing wide rivers and lakes", f"""
<p>HydroRIVERS was computed from the terrain, following the path water would take downhill. On the surface of a wide river or lake, the terrain is flat and gives no direction. There, the computed course of each tributary crosses the water in a straight line to the main channel. On the map this shows as thin, straight, parallel lines across the river, as on the lower Tapajós (Figure 11, left). These lines are not real channels, but they are part of HydroRIVERS, and Mapará draws them as they are in the data.</p>
<p>To show the water surface, choose <b>open water: rivers and lakes (JRC)</b> in <b>Lakes and water surfaces</b>. Open water is drawn over the rivers, covers these lines and shows the water surface represented at the chosen threshold, and the tributaries then reach a visible shore (Figure 11, right). With Copernicus relief, the program may show a notice when it finds possible lines of this kind and the map has no open water.</p>
<p>Open water replaces the HydroLAKES lakes in that menu, but it also shows lakes. The first use needs the JRC blocks for the map area to be downloaded.</p>
{figpair(11, "tapajos_sem_jrc", "tapajos_com_jrc", "The lower Tapajós without open water, left, with the tributaries crossing the river in straight lines to the main channel, near the left bank. Right, the same map with JRC open water.", w=200)}
"""))
P.append(sec("s15", "River names", f"""
{fig(12, 22, "River names: selection and adjustment of names.", "side")}
<p>In <b>River names</b>, choose among the rivers available for the area. The list uses Natural Earth names. <b>Find more river names</b> lets you search for additional names in OpenStreetMap when needed.</p>
<ul>
<li><b>Before the name:</b> chooses a prefix, such as Rio or R., or none.</li>
<li><b>Text:</b> lets you adjust the displayed name.</li>
<li><b>Position along the river:</b> auto looks for a suitable position, and the percentage lets you shift the text along the course.</li>
<li><b>Side:</b> changes the side of the line on which the name appears.</li>
<li><b>Letter spacing / Word spacing:</b> adjust the spaces between letters and words.</li>
</ul>
<p>Adjust size, colour and italics consistently across rivers. Check the names in the exported figure. Legibility can change when the figure is reduced to one column.</p>
<h2>Geographic review</h2>
<p>Available names depend on the coverage of the datasets and on the map area. A name missing from the list does not mean the river does not exist or has no name. Check spellings and the match with the courses before publication.</p>
{box("When you use names obtained from OpenStreetMap, include the credit indicated by the program: © OpenStreetMap contributors. Editing the text shown in Mapará does not change the source dataset.")}
"""))
P.append(sec("s16", "Coast and political boundaries", f"""
{fig(13, 24, "Boundaries: coast, countries and states.", "side")}
<p>In <b>Boundaries</b>, turn on the coastline and choose the political divisions. Adjust colour, style and thickness so that the background does not compete with the records.</p>
<p><b>State borders only for</b> restricts state boundaries to the chosen countries. This helps reduce unnecessary information in wide maps.</p>
<p><b>Coastline from</b> lets you use Natural Earth or, when available, a coast derived from the Copernicus relief. The second option can improve visual coherence in regional coastal maps.</p>
<p>HydroRIVERS lines end at the coastline drawn on the map. HydroRIVERS has a coastline of its own, which in wide estuaries such as the Amazon mouth agrees neither with Natural Earth nor with the relief. With Copernicus relief, areas without elevation or at 0 m are treated as sea only near the Natural Earth sea. Wide rivers near sea level, such as the lower Xingu, remain rivers, and the open water shows them.</p>
{box("The coast derived from the relief is an approximation that depends on the grid. It is not an exact coastline, nor one updated for all tides.")}
<div class="clearfix"></div>
{fig(14, 26, "Coastal example with records of <i>Scleromystax barbatus</i> and <i>S. prionotos</i>.", "center", width=300)}
"""))
P.append(sec("s17", "Highlighting basins", f"""
{fig(15, 28, "Example of a highlighted basin shown in the locator map.", "side")}
<p><b>Basin emphasis</b> uses HydroBASINS to select the units that contain the records. You can darken the outside area, draw the outline or use both options. Only the land outside the basins is darkened. The sea keeps its normal colour.</p>
<ol>
<li>Select the basin size or level available in the control.</li>
<li>Adjust <b>Darken outside the basin(s)</b> and <b>Outline the basin(s)</b>.</li>
<li>In <b>Locator map</b>, turn on basin colouring if you also want to show it in the locator map.</li>
</ol>
<p>HydroBASINS levels 1–12 represent hierarchical subdivisions. Higher numbers correspond to more detailed subdivisions. They are not area classes with a universal size.</p>
<p>Depending on the selected level, a unit may represent an entire tributary basin or only a subdivision of it. In the Amazon, for example, level 3 is the whole basin, and at level 4 the Tapajós and the Xingu each appear whole. At more detailed levels the same river is split into stretches, and the emphasis shows only the stretches that contain records. A record on the main channel of a larger river adds the stretch of that channel where it lies.</p>
<p>Records in different units can highlight more than one basin. Check the selection, especially near drainage divides, and compare levels if the chosen unit does not match your question.</p>
<p class="after">If the layer is not available, use the HydroBASINS download in the 4 · Data tab. A missing highlight can be caused by missing data or by the relation between the points and the selected units. Read the notices.</p>
"""))
P.append(sec("s18", "Data and disk space", f"""
{fig(16, 30, "The 4 · Data tab: available layers and space used.", "side")}
<p>The <b>4 · Data</b> tab reports which hydrographic data were found. Choose the right region and use the download buttons when a layer is missing.</p>
<p>Notices and buttons can also appear next to the rivers, basins or lakes option. The size shown helps plan the download. Wait for it to finish and for the data to be prepared before judging the layer.</p>
<p>Interrupted downloads can be resumed with the button. If installing a download fails, the downloaded file stays in the data folder. Use the <b>Install</b> button of this tab to install it with no new download. If the notice reports an invalid file or a read failure, follow the guidance shown. Not every problem can be solved automatically.</p>
<p><b>Space used by Mapará</b> shows the space occupied by category. Read the effect indicated before using <b>Remove</b>, because the layer may need to be downloaded again.</p>
<h2>What Mapará keeps</h2>
<ul>
<li>Rivers and lakes obtained by the program can be prepared as compact copies. Managed originals are removed only after the copy is verified.</li>
<li>HydroLAKES is distributed globally, but local copies are kept for the regions in use. Another region may require a new download.</li>
<li>The relief cache has a limit policy of about 1 GB and discards old unused blocks, preserving those needed by the map being processed.</li>
</ul>
{box("Reserve hydrosheds, .relief_cache and exports for the program's work. Do not use these folders to store personal files unrelated to Mapará. Also archive final figures, records and important projects in another folder. The <b>my_relief</b> folder, by contrast, is yours: Remove does not delete files from that folder.")}
"""))
P.append(sec("s19", "Frame and coordinates", f"""
{fig(17, 32, "Frame and coordinates and Grid lines.", "side")}
<p>In <b>3 · Layout → Frame and coordinates</b>, choose the interval, the format and the sides on which coordinate labels appear. <b>auto</b> looks for a legible interval for the area and the figure size.</p>
<p>Use degrees and minutes when you need more detail in reading the frame. Degrees alone may be enough in wide maps. Avoid so many labels that they overlap.</p>
<p><b>Vertical latitude labels</b> rotates the latitude labels. The choice should favour reading at the final width, not only on the enlarged screen.</p>
<p>In <b>Grid lines</b>, turn the grid lines on or off and adjust colour, style and opacity. A discreet grid helps locate the records without covering relief and hydrography.</p>
<h2>Fonts</h2>
<p>The <b>Font</b> section offers Arial, Helvetica and Times New Roman. Availability depends on the installed fonts. If there is substitution or a difference between computers, check the exported file and its texts.</p>
{box("Changing the final width changes the space available for the elements. After choosing 8, 12, 17 cm or a custom value, check the frame, names and legend again.")}
"""))
P.append(sec("s20", "Legend, locator map and scale", f"""
<div class="row">
{fig(18, 34, "Legend: content and position.", "inrow", width=140)}
{figpair(19, "c18a", "c18b", "Locator map and Scale bar and north arrow.")}
</div>
<ul>
<li><b>Legend:</b> show always, only when there is more than one taxon, or never. Adjust corner, title, size and name format. Check the italics of scientific names.</li>
<li><b>Locator map:</b> shows the map area in a wider view. Adjust corner, size and, when available, basin colouring. In <b>Region</b>, choose the area of the locator map. <b>Auto</b> uses the continent of the map and widens the area when the map lies between two continents. Near the border between continents the choice is approximate: check it and, if needed, choose the region in the menu.</li>
<li><b>Scale bar and north arrow:</b> controls scale and north. Choose the Mapará arrow, shaped like a fish tail, or the classic arrow.</li>
</ul>
<p>The <b>auto</b> position looks for corners with the least conflict with the points. It does not guarantee entirely free space. Also review rivers, labels, basins and the overall composition.</p>
{box("The scale is valid for the mean latitude of the map. In maps with a large north to south extent, distortions vary along the figure.")}
"""))
P.append(sec("s21", "Preview and notices", f"""
{fig(20, 38, "Preview: Live preview, Redraw now, Zoom and Fit.", "wide", width=430)}
<ul>
<li><b>Live preview</b> redraws after changes. Turn it off to make several adjustments before clicking <b>Redraw now</b>. If your computer is slow, leave it off: the map is redrawn only when you ask.</li>
<li><b>Zoom</b> enlarges the view in the window and <b>Fit</b> adjusts its width. These actions do not replace the choice of export size.</li>
<li>The preview is computed at a lower resolution than the export. Use it for composition and checking, but also examine the final file.</li>
</ul>
{fig(21, 40, "Below the map: status, notice box and Details, with the Diagnostic box at the end. The example shows points possibly hidden under other symbols.", "side", width=195)}
<p>Open the notices to see rejected rows, missing layers and points outside the area. In <b>Details</b>, find information such as the relief source, the computed grid and the layers read. If you need help, copy the Diagnostic box at the end of Details and send it with a description of the problem.</p>
{box("A figure can be generated even without some requested layer. The absence of a fatal error does not confirm that all the desired datasets were drawn.")}
"""))
P.append(sec("s22", "Exporting: size and format", f"""
{fig(22, 42, "Top of Export: width, file name, format, resolution and the program reference.", "wide", width=240)}
<table class="t2"><colgroup><col style="width:16%"><col></colgroup>
<tr><th>Format</th><th>Use</th></tr>
<tr><td>PNG</td><td>Raster image, practical for checking and many submissions.</td></tr>
<tr><td>TIFF</td><td>Raster image with lossless compression. Useful when requested by the journal.</td></tr>
<tr><td>PDF / SVG</td><td>Keep elements such as text, symbols and lines in vector form. The relief background remains rasterised.</td></tr></table>
<p>Choose the <b>final width</b> according to the destination. 8, 12 or 17 cm are preset options, not universal standards of all journals. There is also a custom width. Check the figure at the size at which it will be published.</p>
<p><b>600 dpi</b> is a starting point for maps with relief. Follow the journal's requirement. More DPI increases the number of pixels but does not create geographic information that is absent from the data. For figures with lines only, 1200 dpi is an option. Maximum quality and 2400 dpi, available in the advanced settings, can greatly increase the time and memory needed.</p>
<p><b>PDF</b> and <b>SVG</b> keep text, symbols and lines as vectors, which preserves their sharpness at any magnification. The relief background remains raster and does not gain resolution by being in a PDF. If a journal specifically requires a raster file (TIFF or PNG) at a given resolution, a PDF does not meet that requirement. In the SVG, each part of the map (relief, rivers, lakes, boundaries, the points of each taxon, legend) forms a named group, which makes editing in Illustrator or Inkscape easier. In the PDF and the SVG the text remains editable.</p>
<p>If the legend or the labels do not fit in the chosen width, Mapará saves a wider figure and shows a notice. The figure record gives the chosen width and the width saved. To keep the width you want, shorten the text or reduce its size and export again.</p>
{box("<b>Memory notice.</b> Before creating a PNG or TIFF, Mapará estimates the memory the export will use. If it is too much for the computer, it warns you and suggests a lower resolution or width, or PDF. It only proceeds if you tick <i>Create it anyway</i>.")}
"""))
P.append(sec("s23", "Creating, checking and archiving", f"""
{fig(23, "c22", "Export: Methods text and references (enlarged extract of the Export tab).", "center", width=265)}
<ol>
<li>Type a name in <b>File name</b>. A new export with the same name may replace the previous copy in exports. Use distinct names for versions you want to keep.</li>
<li>Click <b>Create file</b> and wait. Read the confirmation and any memory or writing notices.</li>
<li>Check the figure and its record in the exports folder. The record carries the name and the format of the figure, for example <b>map_png_record.txt</b> for <b>map.png</b>, so a PNG and a PDF with the same name have separate records. The Download buttons offer copies through the browser.</li>
<li>Open the figure at its final size. Examine points, stars, limits, names and legibility. Also check the recorded sources.</li>
</ol>
<p>If you change the map, generate a new file. The program stops offering as current an export whose settings no longer match the selected ones.</p>
<p>If the copy in the exports folder cannot be saved, the program warns you and the download remains available. Usually the earlier figure and record with the same name are put back as they were. When even that is not possible, the warning says that the folder was not restored (see Common problems). The message about the saved copy appears only when the figure and the record were both written. If the file of a download no longer exists, create the file again.</p>
<h2>The record and the Methods text</h2>
<p>The record documents the area, taxa, point categories and sources actually used, including known versions, credits and references. Distinguish points drawn, outside the frame, filtered, excluded and rejected. The record also holds the checksum (SHA-256) of the figure file, which lets you confirm that figure and record belong to the same export. Review the Methods text before incorporating it into the article.</p>
"""))
P.append(sec("s24", "Saving and opening projects", f"""
<div class="row">
{fig(24, 46, "Save project: name and download of the project.", "inrow")}
{fig(25, 48, "Open project: uploading a .mapara file.", "inrow")}
</div>
<p>A <b>project</b> keeps one particular map with its data, and a <b>style</b> keeps an appearance for reuse. In Save project, choose a name and download the <b>.mapara</b> file. Check where the browser saved it.</p>
<table class="t2"><colgroup><col style="width:50%"><col></colgroup>
<tr><th>Content</th><th>In the project</th></tr>
<tr><td>Point files and table edits</td><td>Included.</td></tr>
<tr><td>Area and map settings</td><td>Included according to the version format.</td></tr>
<tr><td>User-supplied elevation file</td><td>Referenced by name and fingerprint. The content is not embedded.</td></tr>
<tr><td>All datasets and the runtime environment</td><td>Not a complete copy inside the project.</td></tr></table>
<p><b>Open project</b> replaces the current map. Save it first if you want to keep it. If the custom elevation file is not found, supply the matching file in my_relief or by path. The program checks its identity through the <b>fingerprint</b>, a verification code (SHA-256) calculated from the contents of the file. A matching name is not enough. The code must also match. Choosing to return to the default relief is a conscious change of source.</p>
{box("Reopening recovers data and settings, but an identical figure also depends on the datasets, sources and software version. For article revisions, keep the project, figure, record, program version and own files.")}
"""))
P.append(sec("s25", "Styles for other maps", f"""
<div class="row">
{fig(26, 50, "Colour relief.", "inrow")}
{fig(27, 52, "Plain map.", "inrow")}
</div>
{fig(28, 54, "Greyscale for print. The comparison uses the same area and the same records.", "center", width=290)}
<p>The preset styles <b>Colour relief</b>, <b>Plain map</b> and <b>Greyscale for print</b> are starting points. Choose one, adjust the appearance and check how it works for the area and taxa of your map.</p>
<ul>
<li><b>Save:</b> keeps the current appearance under a name for reuse.</li>
<li><b>Delete:</b> removes a custom style.</li>
<li><b>Reset:</b> restores the defaults. It keeps the files, the table edits (including edited names), the legend names, the grouping and filters, the map area and margin, the zoom and the data folder. It restores all other settings (relief, water, boundaries, frame, legend, scale, font, export options and the Advanced settings switch), clears the colours, symbols and sizes chosen manually, and undoes the choice of a custom elevation file.</li>
</ul>
{box("A style does not replace a project. Save a project before making extensive changes if you need to return exactly to the settings of the current work.")}
"""))
