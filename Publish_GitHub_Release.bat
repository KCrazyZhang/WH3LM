@echo off
cd /d "%~dp0"
where py >nul 2>nul
if errorlevel 1 (
  python publish_release.py
) else (
  py -3 publish_release.py
)
pause
