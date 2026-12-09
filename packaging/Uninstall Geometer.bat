@echo off
setlocal
echo.
echo Removing Geometer from the ChatGPT desktop app...
echo.
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0install.ps1" -Uninstall
echo.
pause
