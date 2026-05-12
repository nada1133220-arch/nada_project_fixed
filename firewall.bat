@echo off
title Open Port 5000 - AUST Server
echo.
echo  Opening port 5000 for AUST Attendance Server...
echo.

netsh advfirewall firewall show rule name="AUST Attendance Server" >nul 2>&1
if %errorlevel% equ 0 (
    echo  [OK] Rule already exists - nothing to do.
) else (
    netsh advfirewall firewall add rule name="AUST Attendance Server" dir=in action=allow protocol=TCP localport=5000
    if %errorlevel% equ 0 (
        echo.
        echo  [OK] Port 5000 is now open!
    ) else (
        echo.
        echo  [ERROR] Failed - make sure you ran this as Administrator.
    )
)

echo.
echo  Press any key to close...
pause >nul
