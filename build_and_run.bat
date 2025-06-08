@echo off
echo ===================================
echo RedByteAi Builder and Runner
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

:: Install PyInstaller if needed
pip show pyinstaller >nul 2>&1
if %ERRORLEVEL% neq 0 (
    echo Installing PyInstaller...
    pip install pyinstaller
)

:: Build executable in debug mode
echo Building executable in debug mode...
python build_exe_debug.py --onefile --clean

:: Check if build was successful
if %ERRORLEVEL% neq 0 (
    echo Build failed!
    pause
    exit /b 1
)

:: Run the executable with demo mode
echo.
echo ===================================
echo Running RedByteAi in demo mode...
echo ===================================
echo.

cd dist
RedByteAi.exe --demo --log-level DEBUG

:: Return to original directory
cd ..

echo.
echo ===================================
echo RedByteAi session ended
echo ===================================

pause 