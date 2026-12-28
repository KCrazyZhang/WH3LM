@echo off
setlocal
cd /d "%~dp0"
set "VERSIONED="
set /a COUNT=0
for %%F in ("WH3LM_V*_Windows_x64.exe") do if exist "%%~fF" (
 set "VERSIONED=%%~fF"
 set /a COUNT+=1
)
if %COUNT% GTR 1 (
 echo Multiple WH3LM versions found. Run the desired EXE with --diagnose.
 pause
 exit /b 2
)
if %COUNT% EQU 1 (
 start /wait "" "%VERSIONED%" --diagnose
 goto report
)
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
:report
echo Diagnostic exit code: %ERRORLEVEL%
set "LOG=%LOCALAPPDATA%\WH3LM\logs\startup_error.log"
if not exist "%LOG%" set "LOG=%TEMP%\WH3LM\logs\startup_error.log"
echo Log: %LOG%
if exist "%LOG%" notepad "%LOG%"
if not exist "%LOG%" echo No log: EXE may have failed before Python startup. Check Windows Security protection history and EXE integrity.
pause
