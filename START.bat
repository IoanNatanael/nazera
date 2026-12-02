@echo off
setlocal
cd /d "%~dp0"
chcp 65001 >nul
set "PYTHONUTF8=1"
set "PYTHONIOENCODING=utf-8"
set "appPython=python"
where py >nul 2>nul
if not errorlevel 1 set "appPython=py -3"
for /f "delims=" %%A in ('%appPython% -B -X utf8 -c "from identity import STARTUP_TITLE; print(STARTUP_TITLE)"') do title %%A
%appPython% -B -X utf8 app.py
pause
