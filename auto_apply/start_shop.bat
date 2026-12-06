@echo off
REM Okkate double-click: entry form (phone nunchi kuda) + auto apply rendu start avutayi
cd /d "%~dp0"
start "DigiDocs Entry Form" python entry_form.py --lan
python auto_apply.py --watch
pause
