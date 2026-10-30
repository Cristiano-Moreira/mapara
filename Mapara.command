#!/bin/bash
# Double-click to start Mapara. Close this window to stop it.
cd "$(dirname "$0")"
# Choose the Python to use: a tested version (3.13, 3.12) if present,
# otherwise python3. Installer and launcher use the same rule.
PY=""
for v in 3.13 3.12; do
  if command -v "python$v" >/dev/null 2>&1; then PY="python$v"; break; fi
done
[ -z "$PY" ] && PY="python3"
# another copy already open? (3 = do not start: already shown, or kept)
"$PY" -m mapara.launch
[ $? -eq 3 ] && exit 0
# 127.0.0.1, not "localhost": some computers look up localhost as IPv6 (::1)
# first, and the browser then waits forever on a black page.
echo "Starting Mapara at http://127.0.0.1:8501 ... (close this window to stop it)"
# open the browser only when the program is really ready (up to 2 minutes)
( for i in $(seq 1 120); do
    if curl -s -o /dev/null http://127.0.0.1:8501/_stcore/health; then
      open "http://127.0.0.1:8501"; break
    fi
    sleep 1
  done ) &
if ! "$PY" -m streamlit run app.py --server.port 8501 --server.address 127.0.0.1 \
     --server.headless true --browser.gatherUsageStats false \
     --client.toolbarMode minimal; then
  echo
  echo "Mapara stopped. If the message above says the port is already in use,"
  echo "Mapara is probably open already: look for it in your browser at"
  echo "http://127.0.0.1:8501"
  read -p "Press Enter to close this window."
fi
