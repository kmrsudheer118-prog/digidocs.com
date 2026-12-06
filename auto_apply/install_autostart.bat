@echo off
REM Windows on chesinappudu bot automatic ga start (Start Menu Startup folder lo chinna file)
set "S=%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup\DigiDocs_bot.bat"
> "%S%" echo @echo off
>> "%S%" echo start "DigiDocs bot" /min "%~dp0start_watch.bat"
echo Auto-start set ayyindi: PC on chesthe bot thane start avuthundi.
echo Ippude start chestunnanu...
start "DigiDocs bot" /min "%~dp0start_watch.bat"
timeout /t 3 >nul
