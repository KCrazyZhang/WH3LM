@echo off
setlocal
cd /d "%~dp0"
if exist "WH3LM.exe" (
 start /wait "" "%~dp0WH3LM.exe" --diagnose
) else if exist "dist\WH3LM.exe" (
 start /wait "" "%~dp0dist\WH3LM.exe" --diagnose
) else if exist "dist\WH3LM\WH3LM.exe" (
 start /wait "" "%~dp0dist\WH3LM\WH3LM.exe" --diagnose
) else if exist ".venv\Scripts\python.exe" (
 ".venv\Scripts\python.exe" web_main.py --diagnose
) else (
 py -3 web_main.py --diagnose
)
echo Diagnostic exit code: %ERRORLEVEL%
set "LOG=%LOCALAPPDATA%\WH3LM\logs\startup_error.log"
if not exist "%LOG%" set "LOG=%TEMP%\WH3LM\logs\startup_error.log"
echo Log: %LOG%
if exist "%LOG%" notepad "%LOG%"
if not exist "%LOG%" echo No log: EXE may have failed before Python startup. Check Windows Security protection history and EXE integrity.
pause
