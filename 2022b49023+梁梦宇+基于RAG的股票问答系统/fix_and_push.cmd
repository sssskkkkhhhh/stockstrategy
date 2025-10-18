@echo off
echo Step 1: Configure Git user
git config --global user.name "liangmengyu"
git config --global user.email "2780411639@qq.com"
echo.

echo Step 2: Add files
git add .
echo.

echo Step 3: Commit
git commit -m "Initial commit: RAG-based Stock Strategy QA System"
echo.

echo Step 4: Push to GitHub
git push -u origin master
if errorlevel 1 (
    echo Trying main branch...
    git branch -M main
    git push -u origin main
)
echo.

echo Done! Visit: https://github.com/sssskkkkhhhh/stockstrategy
pause

