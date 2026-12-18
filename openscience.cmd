@echo off
REM ---------------------------------------------------------------------------
REM  openscience - the OpenScience open access journal, running locally.
REM
REM      openscience            start it (stops an older copy first) and open the browser
REM      openscience --reset    wipe the demo database and reseed
REM      openscience --port 9000
REM
REM  Same thing as Perry's OpenScience bubble or "Perry, open science".
REM ---------------------------------------------------------------------------

setlocal

set "PY="
where python >nul 2>nul && set "PY=python"
if not defined PY where py >nul 2>nul && set "PY=py"

if not defined PY (
    echo.
    echo [OpenScience] I can't find Python on your PATH. Install it from
    echo               https://www.python.org/downloads/ and tick
    echo               "Add python.exe to PATH".
    echo.
    exit /b 1
)

cd /d "%~dp0openscience"
%PY% run.py %*

endlocal
