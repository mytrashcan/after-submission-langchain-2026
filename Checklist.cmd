@echo off
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" (
  ".venv\Scripts\python.exe" -S checklist_demo.py
) else (
  python -S checklist_demo.py
)
if errorlevel 1 echo Open START.html for the browser-only walkthrough.
pause


