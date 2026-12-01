@echo off
setlocal
set "GAME_ROOT=%~dp0"
set "GAME_PYTHON=%GAME_ROOT%runtime\windows-x64\python\python.exe"

if not exist "%GAME_PYTHON%" (
    echo Local Python runtime is missing: "%GAME_PYTHON%"
    pause
    exit /b 1
)

cd /d "%GAME_ROOT%"
"%GAME_PYTHON%" "%GAME_ROOT%prototype\main.py"
if errorlevel 1 (
    echo Game exited with an error.
    pause
    exit /b 1
)
