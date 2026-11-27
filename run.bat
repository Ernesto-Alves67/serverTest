@echo off
cd /d "%~dp0"

set "PYTHONPATH=%~dp0src"

.venv\Scripts\python.exe -m http_tester

pause