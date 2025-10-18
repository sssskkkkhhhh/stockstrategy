@echo off
chcp 65001
echo ========================================
echo Git 配置和推送到 GitHub
echo ========================================
echo.

echo [步骤 1] 配置 Git 用户信息...
git config --global user.name "liangmengyu"
git config --global user.email "sssskkkkhhhh@github.com"
echo 已配置 Git 用户信息
echo.

echo [步骤 2] 查看当前配置...
git config --global user.name
git config --global user.email
echo.

echo [步骤 3] 检查 Git 状态...
git status
echo.

echo [步骤 4] 添加所有文件...
git add .
echo.

echo [步骤 5] 查看将要提交的文件...
git status
echo.
echo 请检查上面的文件列表，确认没有敏感文件！
pause

echo.
echo [步骤 6] 提交更改...
git commit -m "Initial commit: Stock Strategy QA System with RAG"
echo.

echo [步骤 7] 查看远程仓库配置...
git remote -v
echo.

echo [步骤 8] 确认主分支...
git branch
echo.

echo [步骤 9] 推送到 GitHub...
echo 开始推送...
git push -u origin master

if errorlevel 1 (
    echo.
    echo 尝试推送到 main 分支...
    git branch -M main
    git push -u origin main
)

if errorlevel 0 (
    echo.
    echo ========================================
    echo 推送成功！
    echo ========================================
    echo.
    echo 访问你的项目:
    echo https://github.com/sssskkkkhhhh/stockstrategy
    echo.
) else (
    echo.
    echo ========================================
    echo 推送失败
    echo ========================================
    echo 请检查错误信息
)

echo.
pause

