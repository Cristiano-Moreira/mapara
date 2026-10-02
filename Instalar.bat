@echo off
REM Run once (double-click) to install the libraries Mapara needs.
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
echo Using: %PY%
%PY% --version
if errorlevel 1 (
  echo.
  echo Python was not found. Install it from python.org and tick
  echo "Add python.exe to PATH" in the first screen of the installer.
  pause
  exit /b 1
)
%PY% -m pip install --upgrade pip
%PY% -m pip install -r requirements.txt
if errorlevel 1 (
  echo.
  echo The tested library versions could not be installed on this computer.
  echo Installing the most recent compatible ones...
  echo.
  %PY% -m pip install -r requirements-flexible.txt
)
if errorlevel 1 (
  echo.
  echo The installation did NOT finish - see the messages above.
  echo Check the internet connection and run Instalar.bat again.
  pause
  exit /b 1
)
%PY% -c "import streamlit, rasterio, pyogrio, shapely, matplotlib" 2>nul
if errorlevel 1 (
  echo.
  echo Some libraries could not be loaded - see the messages above.
  pause
  exit /b 1
)
echo.
echo Done. Now double-click Mapas.bat to start the app.
pause
