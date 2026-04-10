@echo off
chcp 65001 >nul
title MP4转WebP转换器
cd /d "%~dp0"

REM 杀掉已有的实例
for /f "tokens=5" %%a in ('netstat -ano ^| findstr ":5001" ^| findstr "LISTENING"') do (
    echo 关闭旧实例 PID: %%a
    taskkill /F /PID %%a >nul 2>&1
)

echo ================================================
echo   MP4 转 WebP 转换器
echo ================================================
echo.
echo 正在启动服务，请稍等...
echo.
start "" "http://localhost:5001"
python -X utf8 web_app.py
pause
