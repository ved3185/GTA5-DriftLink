@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Run Setup-Windows.cmd first.
  pause
  exit /b 1
)
if exist "driftlink-cert.pem" if exist "driftlink-key.pem" (
  ".venv\Scripts\python.exe" companion.py --cert driftlink-cert.pem --key driftlink-key.pem %*
  goto finished
)
".venv\Scripts\python.exe" companion.py %*
:finished
if errorlevel 1 pause
