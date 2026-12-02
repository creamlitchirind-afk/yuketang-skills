@echo off
setlocal
cd /d "%~dp0"
".venv\Scripts\python.exe" "tools\yuketang_login.py" --timeout 600
if errorlevel 1 pause
