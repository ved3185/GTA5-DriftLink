@echo off
setlocal
cd /d "%~dp0"
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0Allow-Private-Network.ps1" -VpnOnly
if errorlevel 1 pause
