@echo off
setlocal
cd /d "%~dp0project"

where python >nul 2>nul
if not errorlevel 1 (
    python app.py
    exit /b %errorlevel%
)

set "CODEX_PYTHON=%USERPROFILE%\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe"
if exist "%CODEX_PYTHON%" (
    "%CODEX_PYTHON%" app.py
    exit /b %errorlevel%
)

echo Python 3.10 or newer was not found.
echo Install Python from https://www.python.org/downloads/ and try again.
pause
exit /b 1
