@echo off
rem Backup first, then the signed in-place update to 4.0.0, then the clean-state audit. Dry only. Nothing here starts at boot.
cd /d "%~dp0"
for /f %%i in ('powershell -NoProfile -Command "Get-Date -Format yyyyMMdd-HHmmss"') do set STAMP=%%i
set /p OLDV=<VERSION
set DEST=backups\%STAMP%-v%OLDV%
mkdir "%DEST%" 2>nul
xcopy /E /I /Y /Q fbshare "%DEST%\fbshare" >nul
xcopy /E /I /Y /Q tests "%DEST%\tests" >nul 2>nul
for %%f in (VERSION README.md config.example.json .gitignore config.json calibration.json fbshare.sqlite) do if exist %%f copy /Y %%f "%DEST%\" >nul
if not exist "%DEST%\fbshare\main.py" (
  echo BACKUP FAILED, update not started
  exit /b 1
)
echo backup done: %DEST%
py -m fbshare.main update
py -m fbshare.main remove-startup
py -m fbshare.main audit
