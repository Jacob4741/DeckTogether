
@echo off
title DeckTogether Server
cd /d "%~dp0"

echo ========================================
echo        Starting DeckTogether
echo ========================================

REM Find Conda installation
set "CONDA_BAT="

for /f "delims=" %%I in ('where conda.bat 2^>nul') do if not defined CONDA_BAT set "CONDA_BAT=%%I"

if not defined CONDA_BAT (
    for %%I in (
        "%USERPROFILE%\anaconda3\condabin\conda.bat"
        "%USERPROFILE%\miniconda3\condabin\conda.bat"
        "%LOCALAPPDATA%\anaconda3\condabin\conda.bat"
        "%LOCALAPPDATA%\miniconda3\condabin\conda.bat"
        "%PROGRAMDATA%\anaconda3\condabin\conda.bat"
        "%PROGRAMDATA%\miniconda3\condabin\conda.bat"
    ) do if exist "%%~I" if not defined CONDA_BAT set "CONDA_BAT=%%~I"
)

if not defined CONDA_BAT (
    echo ERROR: Conda installation not found.
    echo Try launching this file from Anaconda Prompt.
    pause
    exit /b 1
)

REM Activate environment
call "%CONDA_BAT%" activate decktogether

if errorlevel 1 (
    echo ERROR: DeckTogether environment not found.
    echo Run: conda create -n decktogether python=3.12 -y
    pause
    exit /b 1
)

REM Create local configuration if missing
if not exist ".env" copy ".env.example" ".env"

REM Verify Python
python --version

REM Check dependencies
python -c "import uvicorn, fastapi" >nul 2>&1

if errorlevel 1 (
    echo Installing required packages...
    python -m pip install -r requirements.txt
    if errorlevel 1 (
        echo ERROR: Dependency installation failed.
        pause
        exit /b 1
    )
)

echo ========================================
echo DeckTogether is starting!
echo Open http://127.0.0.1:8000
echo ========================================

python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000

pause
