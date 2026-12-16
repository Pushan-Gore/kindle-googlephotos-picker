@echo off
setlocal
set "TARGET=E:\extensions\kindle-gphotos"
if not exist "E:\" (
  echo ERROR: Kindle E: drive not found. Update TARGET and drive below if needed.
  exit /b 1
)
if not exist "%TARGET%" mkdir "%TARGET%"
if not exist "%TARGET%\photos" mkdir "%TARGET%\photos"
for %%F in (kindle-gphotos.sh start.sh stop.sh config.xml menu.json get_gphoto.py sync_picker.py sync-from-google.sh) do (
  copy /y "%~dp0%%F" "%TARGET%\%%F" >nul || exit /b 1
)
echo Installed KUAL extension to %TARGET%
echo Do not copy client_secret.json or OAuth credentials to your Kindle.
echo Next: run prepare_direct_picker.py on Windows to import directly via Kindle Wi-Fi.
echo Alternatively: run import_picker.py to copy downloaded images to E: over USB.
endlocal
