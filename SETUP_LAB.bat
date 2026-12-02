@echo off
setlocal
cd /d "%~dp0"
where docker >nul 2>nul || (echo Install Docker Desktop with Linux containers, then run this again. & pause & exit /b 1)
set "labDockerOS="
for /f "delims=" %%T in ('docker info --format "{{.OSType}}" 2^>nul') do set "labDockerOS=%%T"
if /i not "%labDockerOS%"=="linux" (echo Start Docker Desktop in Linux container mode. & pause & exit /b 1)
set "labPython=python"
where py >nul 2>nul
if not errorlevel 1 set "labPython=py -3"
set "labImage="
set "legacyLabImage="
for /f "tokens=1,2" %%A in ('%labPython% -B -c "from identity import LAB_IMAGE, LEGACY_LAB_IMAGE; print(LAB_IMAGE, LEGACY_LAB_IMAGE)"') do (
    set "labImage=%%A"
    set "legacyLabImage=%%B"
)
if not defined labImage (echo Could not read the lab image configuration. & pause & exit /b 1)
docker image inspect "%labImage%" >nul 2>nul
if not errorlevel 1 goto ready
docker image inspect "%legacyLabImage%" >nul 2>nul
if errorlevel 1 goto build
docker tag "%legacyLabImage%" "%labImage%"
if errorlevel 1 (echo Could not tag the existing lab image. & pause & exit /b 1)
goto ready
:build
echo Building the scientific Python image. Internet required for this setup only.
docker build -t "%labImage%" lab
if errorlevel 1 (echo Build failed. & pause & exit /b 1)
:ready
echo Lab image ready: %labImage%
pause
exit /b 0
