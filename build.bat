@echo off
rem Build photo-organizer.exe (single file, no console) with PyInstaller.
rem Usage: build.bat          -> dist\photo-organizer.exe
rem Before building: Get-Process photo-organizer (do not overwrite an exe the user has open),
rem and keep dist\settings.json (it holds the user's undo log path).
rem HEIC is read with pi-heif (read-only, no HEVC encoder, so no x265/GPLv2 in the exe);
rem pillow-heif is only for writing HEIC test samples (requirements-dev.txt) and is kept out of the exe on purpose.
rem numpy is left out: Pillow and pi-heif only use it for array conversions this tool never does.
rem LICENSE, THIRD_PARTY_LICENSES.md and licenses\ travel inside the exe (LGPL-3.0 libheif/libde265 notice).
setlocal
cd /d "%~dp0"

python -m PyInstaller --version >nul 2>&1 || python -m pip install pyinstaller
python -m pip install -r requirements.txt

python -m PyInstaller --noconfirm --clean --onefile --windowed ^
  --name photo-organizer ^
  --icon "assets\icon.ico" ^
  --splash "assets\splash.png" ^
  --add-data "assets\icon.png;assets" ^
  --add-data "lang;lang" ^
  --collect-data tkinterdnd2 ^
  --collect-data sv_ttk ^
  --add-data "LICENSE;." ^
  --add-data "THIRD_PARTY_LICENSES.md;." ^
  --add-data "licenses;licenses" ^
  --collect-all pi_heif ^
  --copy-metadata pi_heif ^
  --exclude-module pillow_heif ^
  --exclude-module numpy ^
  main.py

if errorlevel 1 (
  echo Build failed.
  exit /b 1
)
echo.
echo Done: dist\photo-organizer.exe
endlocal
