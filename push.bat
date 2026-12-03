@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo ==========================================
echo   轻记 - 推送到 GitHub
echo   仓库: tanbowel575452/easyreminder
echo ==========================================
echo.

git rev-parse --git-dir >nul 2>&1
if errorlevel 1 (
    echo [X] 当前目录不是 git 仓库。
    pause
    exit /b 1
)

echo 正在推送 main 分支（首次会弹出 GitHub 登录窗口）...
echo.
git push -u origin main
if errorlevel 1 (
    echo.
    echo [X] 推送失败。常见原因：
    echo     1. 仓库还没创建 -^> 先在 GitHub 点 Create repository
    echo     2. 没登录 -^> 浏览器会弹授权窗口，登录后重跑本脚本
    echo     3. 仓库里已有 README -^> 先执行: git pull origin main --allow-unrelated-histories
    pause
    exit /b 1
)

echo.
echo [OK] 推送完成: https://github.com/tanbowel575452/easyreminder
echo.
pause
