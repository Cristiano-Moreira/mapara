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
fail() {
  echo
  echo "$1"
  read -p "Press Enter to close this window."
  exit 1
}
"$PY" -m pip install --upgrade pip
# 1) the exact versions Mapara is tested with, from ready-made packages only
#    (so a computer that cannot use them fails quickly instead of compiling)
if "$PY" -m pip install --only-binary :all: -r requirements.txt; then
  echo "Installed the library versions Mapara is tested with."
else
  # 2) otherwise compatible versions, also from ready-made packages only
  #    (e.g. on an older macOS). Versions already installed that fit are kept.
  echo
  echo "The tested library versions could not be installed on this computer"
  echo "(older macOS or Python?). Installing compatible ones..."
  echo
  "$PY" -m pip install --only-binary :all: -r requirements-flexible.txt || \
    fail "The installation did NOT finish. See the messages above. Check the internet connection and run Instalar.command again."
  echo "Installed compatible library versions (not the exact tested ones)."
fi
"$PY" -c "import streamlit, rasterio, pyogrio, shapely, matplotlib, scipy, numpy, pandas, PIL" || \
  fail "Some libraries could not be loaded. See the messages above."
echo
echo "Done. Now double-click Mapara.command to start the app."
read -p "Press Enter to close this window."
