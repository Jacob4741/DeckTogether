
@echo off
title DeckTogether Server
cd /d "%~dp0"

echo ========================================
echo        Starting DeckTogether
echo ========================================

echo Activating Anaconda environment...
call "%USERPROFILE%\anaconda3\Scripts\activate.bat" decktogether

if errorlevel 1 (
    echo ERROR: Could not activate Anaconda environment.
    pause
    exit /b 1
)

echo Checking Python version...
python --version

echo Opening DeckTogether in your browser...
start "" cmd /c "timeout /t 3 /nobreak >nul & start http://127.0.0.1:8000"

echo Starting DeckTogether server...
python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000

pause
