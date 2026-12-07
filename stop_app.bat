@echo off
title Stop Restaurant POS Server
color 0E

echo =====================================================================
echo           STOPPING INDIAN RESTAURANT POS SERVER
echo =====================================================================
echo.

echo Looking for processes running on port 5000...
for /f "tokens=5" %%a in ('netstat -aon ^| findstr ":5000" ^| findstr "LISTENING"') do (
    echo Terminating process PID %%a...
    taskkill /F /PID %%a >nul 2>&1
)

echo.
echo Server has been stopped successfully.
echo.
ping 127.0.0.1 -n 2 >nul
exit /b 0
