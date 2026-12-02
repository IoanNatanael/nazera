@echo off
setlocal
cd /d "%~dp0"
where docker >nul 2>nul || (echo Install Docker Desktop with Linux containers, then run this again. & pause & exit /b 1)
set "labDockerOS="
for /f "delims=" %%T in ('docker info --format "{{.OSType}}" 2^>nul') do set "labDockerOS=%%T"
if /i not "%labDockerOS%"=="linux" (echo Start Docker Desktop in Linux container mode. & pause & exit /b 1)
echo Building the scientific Python image. Internet required for this setup only.
docker build -t research-studio-lab:0.5 lab
if errorlevel 1 (echo Build failed. & pause & exit /b 1)
echo Lab image ready. Restart or refresh Research Studio.
pause
