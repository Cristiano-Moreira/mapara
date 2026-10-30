@echo off
REM Double-click to start Mapara. Close this window to stop it.
chcp 65001 >nul
set PYTHONUTF8=1
cd /d "%~dp0"
REM Choose the Python to use: a tested version (3.13, 3.12) if present,
REM otherwise the newest one. Installer and launcher use the same rule.
set "PY="
for %%V in (3.13 3.12) do (
  if not defined PY (
    py -%%V --version >nul 2>nul && set "PY=py -%%V"
  )
)
if not defined PY (
  where py >nul 2>nul && set "PY=py -3"
)
if not defined PY set "PY=python"
REM another copy already open? (3 = do not start: already shown, or kept)
%PY% -m mapara.launch
if errorlevel 3 if not errorlevel 4 goto :eof
REM 127.0.0.1, not "localhost": some computers look up localhost as IPv6 (::1)
REM first, and the browser then waits forever on a black page. The welcome
REM message is hidden because this window would show its colour codes as text.
echo Starting Mapara at http://127.0.0.1:8501 ... (close this window to stop it)
REM open the browser only when the program is really ready (up to 2 minutes).
REM The helper gets its own (hidden) window: with "start /b" it would share
REM this window, and hiding the helper would hide this window too.
start "" /min powershell -NoProfile -WindowStyle Hidden -Command "for($i=0;$i -lt 120;$i++){try{Invoke-WebRequest -UseBasicParsing http://127.0.0.1:8501/_stcore/health -TimeoutSec 2 | Out-Null; Start-Process 'http://127.0.0.1:8501'; break}catch{Start-Sleep 1}}"
%PY% -m streamlit run app.py --server.port 8501 --server.address 127.0.0.1 --server.headless true --browser.gatherUsageStats false --client.toolbarMode minimal --logger.hideWelcomeMessage true
if errorlevel 1 (
  echo.
  echo Mapara stopped. If the message above says the port is already in use,
  echo Mapara is probably open already: look for it in your browser at
  echo http://127.0.0.1:8501
  pause
)
