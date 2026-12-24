@echo off
REM Builds dist\ExtractorX.exe: one file, no console window.
setlocal
cd /d "%~dp0"
set "PYTHON=python"
if exist "venv\Scripts\python.exe" set "PYTHON=venv\Scripts\python.exe"

"%PYTHON%" -m PyInstaller --version >nul 2>&1
if errorlevel 1 (
    echo PyInstaller is missing. Run: "%PYTHON%" -m pip install -r requirements-dev.txt
    exit /b 1
)

"%PYTHON%" -m PyInstaller --noconfirm --clean --onefile --windowed ^
    --name ExtractorX ^
    --icon "resources\icons\extractorx.ico" ^
    --add-data "resources;resources" ^
    --add-data "gui\qml;gui\qml" ^
    --add-data "packaging\licenses;licenses" ^
    --add-data "LICENSE;licenses" ^
    --add-data "THIRD_PARTY.md;licenses" ^
    --copy-metadata pillow ^
    --copy-metadata openpyxl ^
    --copy-metadata et_xmlfile ^
    --copy-metadata winrt-runtime ^
    --exclude-module tkinter ^
    --collect-submodules winrt ^
    main.py
if errorlevel 1 exit /b 1

echo.
echo Ready: dist\ExtractorX.exe
endlocal
