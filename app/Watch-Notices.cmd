@echo off
cd /d "%~dp0"
echo This sends redacted notice, portfolio status, and local file names to the configured model provider.
echo Monitors runs\inbox\incoming\ (*.notice.json, .eml, .pdf, .html, .txt). Ctrl+C stops monitoring.
powershell.exe -NoProfile -ExecutionPolicy RemoteSigned -File "%~dp0commandcode.ps1" -Watch
pause

