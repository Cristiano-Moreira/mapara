"""Mapará: mapas rápidos para distribuição de peixes neotropicais.

Package layout
  meta       name, version and citation
  geo        grids, small caches, downloads and Natural Earth layers
  elevation  Copernicus / ETOPO relief data, cached in tiles
  relief     colours and hillshading
  points     reading point files (CSV, KML), names and type localities
  water      rivers, lakes and basins (HydroSHEDS)
  layout     frame, borders, inset, legend corners, scale bar, north arrow,
             point names
  render     draws a whole map from a set of options
  cli        command-line options (relief_map.py) and styles
"""
from .meta import APP_NAME, APP_TITLE, CITATION, CITATION_EN, VERSION

__all__ = ["APP_NAME", "APP_TITLE", "CITATION", "CITATION_EN", "VERSION"]
