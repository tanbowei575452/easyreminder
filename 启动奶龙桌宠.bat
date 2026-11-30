@echo off
chcp 65001 >nul
title 奶龙桌宠
cd /d "%~dp0"
pythonw src\nailong_pet.py
if errorlevel 1 (
    echo 启动失败，请检查 Python 环境
    pause
)
