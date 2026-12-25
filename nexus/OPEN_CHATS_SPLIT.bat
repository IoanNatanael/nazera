@echo off
cd /d "%~dp0"
where pythonw >nul 2>nul
if not errorlevel 1 (
    start "" pythonw -B open_split_chats.py %*
    exit /b 0
)
python -B open_split_chats.py %*
