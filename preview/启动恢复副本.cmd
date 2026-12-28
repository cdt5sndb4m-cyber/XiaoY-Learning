@echo off
setlocal
chcp 65001 >nul
cd /d "%~dp0"
python -B -X utf8 "%~dp0launch.py" --recovery
if errorlevel 1 pause
exit /b
