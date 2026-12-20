@echo off
cd /d "%~dp0"
setlocal
set "PYTHONPATH=%~dp0src;%PYTHONPATH%"
REM Build script for creating EXE with Nuitka (standalone mode for PyQt6)
echo Building executable with Nuitka in standalone mode...
echo.
REM Run Nuitka compilation
python -m nuitka %* ^
    --standalone ^
    --windows-icon-from-ico=icon.ico ^
    --output-dir=dist ^
    --enable-plugin=pyqt6 ^
    --windows-console-mode=disable ^
    --include-data-file=data.json=data.json ^
    --include-data-file=index.html=index.html ^
    --include-data-file=site.json=site.json ^
    --include-data-dir=web=web ^
    --include-data-dir=icons=icons ^
    --include-module=site_editor ^
    --include-module=update_index ^
    main.py
echo.
if errorlevel 1 exit /b 1
move /Y "dist\main.dist\main.exe" "dist\main.dist\Postup.exe" || exit /b 1
echo Build completed! Check the dist/main.dist folder for the executable and all dependencies.
if not defined GITHUB_ACTIONS pause
