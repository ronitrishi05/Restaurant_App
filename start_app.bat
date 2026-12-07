@echo off
title Indian Restaurant POS Server
color 0A

echo =====================================================================
echo           INDIAN RESTAURANT - POS & ACCOUNTS APPLICATION
echo                         C.T. Road, Puri-2
echo =====================================================================
echo.

cd /d "%~dp0"

:: Check if Python is installed
python --version >nul 2>&1
if errorlevel 1 (
    color 0C
    echo [ERROR] Python is not installed or not in PATH!
    echo Please install Python 3.10 or newer from https://www.python.org/
    echo Make sure to check "Add Python to PATH" during installation.
    echo.
    pause
    exit /b 1
)

echo [1/3] Checking dependencies...
python -c "import flask, openpyxl, PIL" >nul 2>&1
if errorlevel 1 (
    echo Installing required packages...
    python -m pip install -r requirements.txt
)

echo [2/3] Initializing Database and Menu...
python -c "import database; database.init_db(); database.seed_menu_from_excel()"

echo [3/3] Opening Restaurant POS in your web browser...
start "" "http://localhost:5000"

echo.
echo =====================================================================
echo  SERVER RUNNING! KEEP THIS WINDOW OPEN WHILE USING THE APP.
echo.
echo  * On This Laptop: Open http://localhost:5000
echo  * On Android Phones: Connect to the same Wi-Fi and open the link
echo    shown inside the Settings tab of the application.
echo.
echo  To STOP the server, close this window or run stop_app.bat
echo =====================================================================
echo.

python app.py
pause
