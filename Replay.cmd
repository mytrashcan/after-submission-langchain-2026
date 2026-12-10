@echo off
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" (
  ".venv\Scripts\python.exe" -S story.py
) else (
  python -S story.py
)
if errorlevel 1 echo Open START.html for the browser-only walkthrough.
pause

