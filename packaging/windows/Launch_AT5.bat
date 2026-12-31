@echo off
setlocal
rem Bundled Python, independent of PATH and system Python.
cd /d "%~dp0app"
set "PYTHONHOME="
set "PYTHONPATH="
set "PYTHONUTF8=1"
set "PYTHONNOUSERSITE=1"
"%~dp0python\python.exe" -s at5_map_builder_ui.py %*
if errorlevel 1 pause
