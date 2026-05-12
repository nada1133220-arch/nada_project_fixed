@echo off
chcp 65001 >nul
title Find Server IP for NodeMCU
echo.
echo  ========================================================
echo    عنوان IP الذي يجب وضعه في كود Arduino (SERVER_IP)
echo  ========================================================
echo.
echo  IP الكمبيوتر على كل الشبكات المتصلة:
echo.
ipconfig | findstr /R "IPv4.*: "
echo.
echo  ────────────────────────────────────────────────────────
echo  انسخ الـ IP الذي يطابق الشبكة التي عليها NodeMCU
echo  (تجاهل 169.254.* و 127.0.0.1)
echo  ────────────────────────────────────────────────────────
echo.
echo  للتحقق من أن السيرفر يستمع:
netstat -ano | findstr ":5000" | findstr "LISTENING"
echo.
echo  للتحقق من Firewall:
netsh advfirewall firewall show rule name="AUST Attendance Server" | findstr "Enabled:"
echo.
pause
