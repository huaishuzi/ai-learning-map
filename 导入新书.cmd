@echo off
setlocal
cd /d "%~dp0"
set "PYTHONUTF8=1"
set "PYTHONPATH=%CD%\.book-tools"
python tools\importer\import_books.py %*
if "%errorlevel%"=="42" (
  python -m pip install --target ".book-tools" "pymupdf==2.2"
  if errorlevel 1 goto fail
  python tools\importer\import_books.py %*
)
if errorlevel 1 goto fail
echo Refresh the Studio bookshelf to see imported books.
if "%~1"=="" pause
exit /b 0
:fail
echo Import incomplete. Check the messages above.
pause
exit /b 1
