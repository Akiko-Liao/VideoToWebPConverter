@echo off
chcp 65001 >nul
title MP4转WebP转换器
cd /d "%~dp0"
echo ================================================
echo   MP4 转 WebP 转换器
echo ================================================
echo.
echo 正在启动服务...
echo.
python -X utf8 web_app.py
pause
