@echo off
chcp 936 >nul
title 文件格式转换器
cd /d "%~dp0"
if exist "dist\文件格式转换器\文件格式转换器.exe" (
  start "" "dist\文件格式转换器\文件格式转换器.exe"
) else if exist ".venv\Scripts\pythonw.exe" (
  start "" ".venv\Scripts\pythonw.exe" "app\machine_app.py"
) else (
  echo 没找到 .venv 也没找到打包版 exe，请先安装运行环境。
  pause
)