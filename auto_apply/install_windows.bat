@echo off
REM Okkasari matrame run cheyyandi (Python 3.10+ install ayyi undali)
cd /d "%~dp0"
python -m pip install -r requirements.txt
python -m playwright install chromium
echo.
echo Install ayyindi. Ippudu start_watch.bat double-click cheyyandi.
pause
