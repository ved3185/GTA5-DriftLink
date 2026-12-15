@echo off
setlocal
cd /d "%~dp0"
where py >nul 2>nul
if not errorlevel 1 (
  py -3 -c "import sys" >nul 2>nul
  if not errorlevel 1 goto launcher
)
where python >nul 2>nul
if not errorlevel 1 (
  python -c "import sys" >nul 2>nul
  if not errorlevel 1 goto pathpython
)
if exist ".venv\Scripts\python.exe" goto existing
echo No Python found. Install 64-bit Python 3.12 with Tcl/Tk and pip.
echo https://www.python.org/downloads/windows/
pause
exit /b 1
:launcher
py -3 bootstrap.py setup
goto finish
:pathpython
python bootstrap.py setup
goto finish
:existing
".venv\Scripts\python.exe" bootstrap.py setup
:finish
set "result=%errorlevel%"
pause
exit /b %result%
