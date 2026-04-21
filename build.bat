@echo off
setlocal

REM ============================================================
REM  SnipDesk build script
REM  Produces:  dist\SnipDesk.exe
REM
REM  Requirements:
REM    - Python 3.10+ in PATH
REM    - Run from the SnipDesk\ directory
REM
REM  Optional: add --uac-admin to the pyinstaller command below
REM  if you need expansion to work inside UAC-elevated windows
REM  (e.g. apps launched as Administrator).  This causes Windows
REM  to prompt for admin rights every time SnipDesk launches.
REM ============================================================

echo.
echo [SnipDesk] Installing / updating dependencies...
pip install -r requirements.txt
if errorlevel 1 (
    echo [SnipDesk] ERROR: pip install failed. Aborting.
    pause
    exit /b 1
)

echo.
echo [SnipDesk] Cleaning previous build artefacts...
if exist build   rmdir /s /q build
if exist dist    rmdir /s /q dist
if exist SnipDesk.spec  del SnipDesk.spec

echo.
echo [SnipDesk] Running PyInstaller...
pyinstaller ^
    --onefile ^
    --windowed ^
    --name SnipDesk ^
    --hidden-import pynput.keyboard ^
    --hidden-import pynput.mouse ^
    --hidden-import PIL._tkinter_finder ^
    main.py

if errorlevel 1 (
    echo.
    echo [SnipDesk] ERROR: PyInstaller failed. See output above.
    pause
    exit /b 1
)

echo.
echo ============================================================
echo  Build complete!
echo  Output: dist\SnipDesk.exe
echo.
echo  Copy dist\SnipDesk.exe to any folder and double-click to run.
echo  snippets.json will be created next to the .exe on first launch.
echo ============================================================
echo.
pause
endlocal
