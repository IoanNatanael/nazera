@echo off
cd /d "%~dp0"
rem Provider-specific startup belongs to BackendAdapter. Do not start a second service here.
python nexus_v10_app.py %*
if errorlevel 1 (
    echo.
    echo [NEXUS v0.11.0 RC2] Eroare la pornire. Verifica instalarea PySide6 si psutil:
    echo   pip install PySide6 psutil
    pause
)
