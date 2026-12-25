@echo off
cd /d "%~dp0"
.venv\Scripts\python.exe -m scripts.recorder %*
if errorlevel 1 pause
