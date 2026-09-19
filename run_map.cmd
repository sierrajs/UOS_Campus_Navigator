@echo off
setlocal
cd /d "%~dp0project"
set "MAP_PYTHON=%USERPROFILE%\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe"
if exist "%MAP_PYTHON%" (
    "%MAP_PYTHON%" campus_map_gui.py
) else (
    python campus_map_gui.py
)
if errorlevel 1 pause
