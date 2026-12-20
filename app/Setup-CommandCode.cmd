@echo off
powershell.exe -NoProfile -ExecutionPolicy RemoteSigned -File "%~dp0commandcode.ps1" -Setup
pause

