@echo off
setlocal
cd /d "%~dp0project"

where python >nul 2>nul
if not errorlevel 1 goto use_python
where py >nul 2>nul
if not errorlevel 1 goto use_py

set "LEAFLET_PYTHON=%USERPROFILE%\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe"
if exist "%LEAFLET_PYTHON%" goto use_bundled
echo Python 3.10 or newer was not found. Install Python and try again.
pause
exit /b 1

:use_python
python map_server.py
goto finished

:use_py
py -3 map_server.py
goto finished

:use_bundled
"%LEAFLET_PYTHON%" map_server.py

:finished
if errorlevel 1 pause
