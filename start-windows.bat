@echo off
rem Farm Alert - double-click this file on Windows to set up and start the website.
cd /d "%~dp0"
where py >/dev/null 2>nul
if %errorlevel%==0 (
    py -3 start.py
) else (
    python start.py
)
echo.
pause
