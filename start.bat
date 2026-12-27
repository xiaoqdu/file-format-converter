@echo off
chcp 936 >nul
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo [ERROR] Missing .venv - run setup first.
  pause
  exit /b 1
)
title 文件格式转换器
echo Starting aconvert local server ...
".venv\Scripts\python.exe" "app\server.py"
echo.
echo Server stopped.
pause
