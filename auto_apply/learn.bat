@echo off
REM Nerchukune mode: meeru Chrome lo application chetho nimpandi, bot prathi box note chesukuntundi
REM Vaadakam: learn.bat voter_new   (leda double-click -> voter_new)
cd /d "%~dp0"
set SVC=%1
if "%SVC%"=="" set SVC=voter_new
python learn.py %SVC%
echo.
echo customers\learn folder lo kotha folder ni zip chesi pampandi.
explorer customers\learn
pause
