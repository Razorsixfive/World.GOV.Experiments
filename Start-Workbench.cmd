@echo off
setlocal
cd /d "%~dp0" || exit /b 1
python -B -m workbench
if errorlevel 1 pause
