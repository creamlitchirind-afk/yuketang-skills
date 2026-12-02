@echo off
setlocal
cd /d "%~dp0"
set COURSE_WORKBENCH_YUKETANG_REAL=1
".venv\Scripts\python.exe" "app.py"
if errorlevel 1 pause
