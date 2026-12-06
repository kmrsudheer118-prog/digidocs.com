@echo off
REM Double-click chesthe inbox folder ni chustu applications auto ga fill chestundi
cd /d "%~dp0"
python auto_apply.py --watch
pause
