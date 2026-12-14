@echo off
setlocal
cd /d "%~dp0"
set "PYTHONUTF8=1"
python tools\importer\transfer.py %*
set "result=%errorlevel%"
if "%~1"=="" pause
exit /b %result%
