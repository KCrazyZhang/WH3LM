@echo off
cd /d "%~dp0"
if exist "dist\WH3LM.exe" (
 start "" "dist\WH3LM.exe"
 exit /b 0
)
if exist "dist\WH3LM\WH3LM.exe" (
 start "" "dist\WH3LM\WH3LM.exe"
 exit /b 0
)
if exist ".venv\Scripts\python.exe" (
 .venv\Scripts\python.exe web_main.py
) else (
 py -3 web_main.py
)
if errorlevel 1 (
 echo Please run Install_Web_Dependencies.bat and check Edge WebView2 Runtime.
 pause
)
