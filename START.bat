@echo off
setlocal
cd /d "%~dp0"
chcp 65001 >nul
set "PYTHONUTF8=1"
set "PYTHONIOENCODING=utf-8"
set "appPython=python"
where py >nul 2>nul
if not errorlevel 1 set "appPython=py -3"
title NAZERA - Current startup check
%appPython% -I -S -B -X utf8 app.py --check-ready-only
set "checkExit=%errorlevel%"
pause
exit /b %checkExit%
