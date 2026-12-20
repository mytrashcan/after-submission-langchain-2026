@echo off
cd /d "%~dp0"
".venv\Scripts\python.exe" packcheck.py
if errorlevel 1 pause

