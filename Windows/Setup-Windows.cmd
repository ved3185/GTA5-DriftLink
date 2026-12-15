@echo off
setlocal
cd /d "%~dp0"
where py >nul 2>nul
if not errorlevel 1 (
  py -3 -m venv .venv
) else (
  python -m venv .venv
)
if errorlevel 1 goto failed
set "VGAMEPAD_SKIP_VIGEMBUS_INSTALL=true"
".venv\Scripts\python.exe" -m pip install vgamepad==0.2.0 qrcode==8.2 "cryptography>=44" websockets==16.0
if errorlevel 1 goto failed
echo.
echo Setup finished. Run Start-Driftlink.cmd.
pause
exit /b 0
:failed
echo.
echo Setup did not finish. Check that Python 3.11 or 3.12 is installed and read README.md.
pause
exit /b 1
