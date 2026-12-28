@echo off
setlocal enabledelayedexpansion
cd /d "%~dp0"

rem Build WH3LM for Windows x64.
rem   Build_Windows_EXE.bat          -> single-file dist\WH3LM.exe (default)
rem   Build_Windows_EXE.bat onedir   -> folder build dist\WH3LM\ (ship the whole folder)

set "MODE=%~1"
if "%MODE%"=="" set "MODE=onefile"

where py >nul 2>nul
if not errorlevel 1 (
    py -3 -m venv .buildvenv
) else (
    python -m venv .buildvenv
)
if errorlevel 1 goto fail
set "PY=%CD%\.buildvenv\Scripts\python.exe"

"%PY%" -m pip install --disable-pip-version-check -r requirements-build.txt
if errorlevel 1 goto fail

set "ICONARG="
if exist "app.ico" set "ICONARG=--icon app.ico"

if /i "%MODE%"=="onedir" (
    "%PY%" -m PyInstaller --noconfirm --clean --windowed --onedir --name WH3LM !ICONARG! ^
        --collect-all zstandard --collect-all lz4 --collect-all PIL ^
        --add-data "frontend;frontend" --collect-all webview web_main.py
) else (
    "%PY%" -m PyInstaller --noconfirm --clean --windowed --onefile --name WH3LM !ICONARG! ^
        --collect-all zstandard --collect-all lz4 --collect-all PIL ^
        --add-data "frontend;frontend" --collect-all webview web_main.py
)
if errorlevel 1 goto fail

if /i "%MODE%"=="onedir" (
    copy /y LICENSE-Wyccc.txt "dist\WH3LM\LICENSE-Wyccc.txt" >nul
    copy /y LICENSE "dist\WH3LM\LICENSE" >nul
    copy /y README.md "dist\WH3LM\README.md" >nul
    copy /y README_EN.md "dist\WH3LM\README_EN.md" >nul
    copy /y Start_Diagnostics.bat "dist\WH3LM\Start_Diagnostics.bat" >nul
    copy /y TEST_REPORT.md "dist\WH3LM\TEST_REPORT.md" >nul
    copy /y THIRD_PARTY_NOTICES.md "dist\WH3LM\THIRD_PARTY_NOTICES.md" >nul
    echo Build complete: dist\WH3LM\WH3LM.exe  (ship the entire dist\WH3LM folder)
) else (
    copy /y LICENSE-Wyccc.txt "dist\LICENSE-Wyccc.txt" >nul
    copy /y LICENSE "dist\LICENSE" >nul
    copy /y README.md "dist\README.md" >nul
    copy /y README_EN.md "dist\README_EN.md" >nul
    copy /y Start_Diagnostics.bat "dist\Start_Diagnostics.bat" >nul
    copy /y TEST_REPORT.md "dist\TEST_REPORT.md" >nul
    copy /y THIRD_PARTY_NOTICES.md "dist\THIRD_PARTY_NOTICES.md" >nul
    echo Build complete: dist\WH3LM.exe
)
pause
exit /b 0

:fail
echo Build failed. Python 3.11/3.12 (64-bit) and internet access for dependencies are required.
pause
exit /b 1
