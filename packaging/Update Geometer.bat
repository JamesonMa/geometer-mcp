@echo off
setlocal
echo.
echo Checking for a newer version of Geometer...
echo Close the ChatGPT desktop app before continuing.
echo.
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0update.ps1"
if errorlevel 1 (
  echo.
  echo Update did not finish. Read the message above, then try again.
) else (
  echo.
  echo Done. Open the ChatGPT desktop app to use Geometer.
)
echo.
pause
