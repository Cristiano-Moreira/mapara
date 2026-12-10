"""MAPARÁ - mapas rápidos de distribuição de peixes.

The interface. Start it with:   python3 -m streamlit run app.py
(or double-click Mapara.command on a Mac / Mapara.bat on Windows).

This file only assembles the pieces; the code lives in the `mapara` package:
  mapara/ui/...   the interface (sidebar tabs, main area, settings, data)
  mapara/...      the map engine
"""
import streamlit as st

from mapara.ui import logo

try:                    # a wider sidebar (400 px) where Streamlit allows it
    st.set_page_config(page_title="MAPARÁ", layout="wide",
                       page_icon=logo.image(logo.ICON_B64),
                       initial_sidebar_state=400)
except Exception:  # noqa: BLE001 - older Streamlit: default width
    st.set_page_config(page_title="MAPARÁ", layout="wide",
                       page_icon=logo.image(logo.ICON_B64))

from mapara.ui import config, data, main_area, state, widgets  # noqa: E402
from mapara.ui import sidebar_map_layout as map_layout  # noqa: E402
from mapara.ui import sidebar_points as points  # noqa: E402
from mapara.ui.texts import T  # noqa: E402

config.ensure_folders()
state.restore_and_defaults()
state.persist_settings()
widgets.inject_css()

save_clicked, new_name = points.header_and_styles()
model = data.Model(status=data.data_status(st.session_state.data_folder))
points.gather_files(model)                       # read files before drawing
model.points_df = data.points_table(model.records)
data.derive(model)

tab_pts, tab_map, tab_lay, tab_data = st.sidebar.tabs(
    [T["tab_points"], T["tab_map"], T["tab_layout"], T["tab_data"]])
with tab_pts:
    points.files_section(model)
    points.grouping_section(model)
data.derive_view(model)
# after derive_view: a project saved before rc11 has just been given its old
# look there, and the Save button must take it on this very run (rc12; drawn
# in the place kept for it under the styles row)
points.project_row(model)
with tab_pts:
    points.taxa_section(model)
    points.star_section()
    points.names_section()
data.remember_auto_extent(model)

with tab_map:
    map_layout.map_tab(model)
with tab_lay:
    map_layout.layout_tab()
with tab_data:
    map_layout.data_tab(model)

if save_clicked:
    main_area.save_style(new_name, model)
main_area.main_area(model)
state.save_memory()
