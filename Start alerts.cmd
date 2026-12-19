@echo off
cd /d "%~dp0"
python alerts.py --watch
pause
