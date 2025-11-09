@echo off
echo Starting Kiro - AI Stream Twin...

REM --- Set the path to your Python executable ---
REM If python is in your PATH, you can just use "python".
REM Otherwise, specify the full path, e.g., "C:\Python310\python.exe"
set PYTHON_EXE=python

echo Checking for virtual environment...
if not exist "venv" (
    echo Creating virtual environment...
    %PYTHON_EXE% -m venv venv
    if %errorlevel% neq 0 (
        echo Failed to create virtual environment. Please check your Python installation.
        pause
        exit /b
    )
)

echo Activating virtual environment...
call venv\Scripts\activate

echo Installing dependencies from requirements.txt...
pip install -r requirements.txt
if %errorlevel% neq 0 (
    echo Failed to install dependencies. Please check requirements.txt and your internet connection.
    pause
    exit /b
)

echo All dependencies are installed.
echo Launching main application...

%PYTHON_EXE% main.py

echo Application finished.
pause
