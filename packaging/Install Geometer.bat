@echo off
setlocal
echo.
echo Installing Geometer for the ChatGPT desktop app...
echo.
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0install.ps1"
if errorlevel 1 (
  echo.
  echo Installation failed. Take a photo of this window and send it to the person who built Geometer.
) else (
  echo.
  echo Done. Now restart the ChatGPT desktop app.
)
echo.
pause
