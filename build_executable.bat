@echo off
echo ===================================
echo RedByteAi Executable Builder
echo ===================================

:: Check if Python is installed
where python >nul 2>&1
if %ERRORLEVEL% neq 0 (
    echo Python is not installed or not in the PATH
    echo Please install Python 3.8 or higher
    pause
    exit /b 1
)

:: Check Python version
python --version

:: Create virtual environment if it doesn't exist
if not exist venv (
    echo Creating virtual environment...
    python -m venv venv
)

:: Activate virtual environment
echo Activating virtual environment...
call venv\Scripts\activate

:: Install required packages
echo Installing dependencies...
pip install -r build_requirements.txt

:: Build executable
echo Building executable...
python build_exe.py --onefile

:: Check if build was successful
if %ERRORLEVEL% neq 0 (
    echo Build failed!
    pause
    exit /b 1
)

echo.
echo ===================================
echo Build completed successfully!
echo The executable is available in the dist folder.
echo ===================================

pause 