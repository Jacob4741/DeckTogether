
@echo off
title DeckTogether Multiplayer Server
cd /d "%~dp0"

call "%USERPROFILE%\anaconda3\Scripts\activate.bat" decktogether

if errorlevel 1 (
    echo Failed to activate Anaconda.
    pause
    exit /b 1
)

set "FRONTEND_ORIGINS=http://localhost:8000,http://127.0.0.1:8000,http://10.150.166.104:8000"

echo ========================================
echo DeckTogether Multiplayer Server
echo ========================================
echo Local: http://127.0.0.1:8000
echo Multiplayer: http://10.150.166.104:8000
echo ========================================

python -m uvicorn backend.main:app --host 0.0.0.0 --port 8000

pause
