@echo off
setlocal
chcp 65001 >nul
cd /d "%~dp0"
echo 仅在可信的私人 Wi-Fi 下使用。此连接使用明文 HTTP，账号和作答在传输中未加密。
echo 如需继续，按 Y。在手机浏览器输入本窗口稍后显示的地址，使用普通学员账号登录。
choice /C YN /N /M "确认开启手机访问吗？[Y/N] "
if errorlevel 2 exit /b
if not errorlevel 1 exit /b
python -B -X utf8 "%~dp0launch.py" --lan-auto --port 8878
if errorlevel 1 pause
exit /b
