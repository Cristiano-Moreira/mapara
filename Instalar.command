#!/bin/bash
# Run once (double-click) to install the libraries Mapara needs.
cd "$(dirname "$0")"
# Choose the Python to use: a tested version (3.13, 3.12) if present,
# otherwise python3. Installer and launcher use the same rule.
PY=""
for v in 3.13 3.12; do
  if command -v "python$v" >/dev/null 2>&1; then PY="python$v"; break; fi
done
[ -z "$PY" ] && PY="python3"
echo "Using: $PY ($("$PY" --version 2>&1))"
if "$PY" -m pip install -r requirements.txt; then
  echo "Installed the library versions Mapará is tested with."
else
  echo ""
  echo "The tested library versions could not be installed on this computer"
  echo "(older macOS or Python?). Installing the most recent compatible ones..."
  echo ""
fi
if ! "$PY" -c "import streamlit, rasterio, pyogrio, shapely, matplotlib, scipy" 2>/dev/null && \
   ! "$PY" -m pip install -r requirements-flexible.txt; then
  echo
  echo "The installation did NOT finish - see the messages above."
  echo "Check the internet connection and run Instalar.command again."
  read -p "Press Enter to close this window."
  exit 1
fi
if ! "$PY" -c "import streamlit, rasterio, pyogrio, shapely, matplotlib" 2>/dev/null; then
  echo
  echo "Some libraries could not be loaded - see the messages above."
  read -p "Press Enter to close this window."
  exit 1
fi
echo
echo "Done. Now double-click Mapas.command to start the app."
read -p "Press Enter to close this window."
