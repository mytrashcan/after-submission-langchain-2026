@echo off
cd /d "%~dp0"
if not exist "runs\inbox\review.db" (
 echo Process a notice first. See README.md.
 pause
 exit /b 1
)
".venv\Scripts\python.exe" desk.py runs\inbox
pause

