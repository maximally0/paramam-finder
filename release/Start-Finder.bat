@echo off
setlocal
title Paramam Finder
pushd "%~dp0" || goto missing
if not exist "runtime\python.exe" goto missing
if not exist "ui\app.js" goto missing
if not exist "maps-engine.exe" goto missing
if not exist "app.py" goto missing
echo Starting Paramam Finder...
if /i "%~1"=="--test" goto test
"runtime\python.exe" -B -u -X utf8 app.py --browser
if errorlevel 1 goto failed
exit /b 0
:test
"runtime\python.exe" -B -u -X utf8 app.py --browser --test
exit /b %errorlevel%
:missing
echo Finder files are missing. Right-click the ZIP, choose Extract All, then run Start-Finder.bat inside the extracted folder.
goto wait
:failed
echo Finder stopped. Please keep the error above for troubleshooting.
:wait
pause
exit /b 1
