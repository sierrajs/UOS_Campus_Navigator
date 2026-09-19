@echo off
cd /d "%~dp0project"
start "" http://127.0.0.1:8765
"%USERPROFILE%\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe" map_server.py
if errorlevel 1 pause
