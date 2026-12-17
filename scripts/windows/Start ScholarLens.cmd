@echo off
setlocal
cd /d "%~dp0"
set "NODE_PATH="
set "NODE_OPTIONS="
set "PYTHONHOME="
set "PYTHONPATH="
set "RUN="
if /i "%~1"=="--check" set "RUN=--check"
if /i "%~1"=="--no-open" set "RUN=--no-open"
echo Opening ScholarLens on this computer...
"%~dp0runtime\python.exe" -I -B -X utf8 -m scripts.reviewer %RUN%
if not errorlevel 1 exit /b 0
echo.
echo ScholarLens could not start.
echo Extract the entire folder to a writable location and check Chrome or Edge.
if not defined RUN pause
exit /b 1
