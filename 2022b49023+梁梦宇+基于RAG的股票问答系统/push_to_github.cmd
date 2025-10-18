@echo off
chcp 65001
echo ========================================
echo 推送代码到 GitHub
echo ========================================
echo.

echo [步骤 1] 检查 Git 状态...
git status
echo.

echo [步骤 2] 添加所有文件...
git add .
echo.

echo [步骤 3] 查看将要提交的文件...
git status
echo.
echo 请检查上面的文件列表，确认没有敏感文件！
echo 按任意键继续，或 Ctrl+C 取消...
pause

echo.
echo [步骤 4] 提交更改...
git commit -m "feat: 基于RAG的智能股票策略问答系统

- 实现策略知识库构建和向量化
- 集成 LLM 进行自然语言问答  
- 添加用户权限管理功能
- 配置 ClickHouse 历史数据存储
- 完善项目文档和配置指南"

if errorlevel 1 (
    echo 提交失败或没有新的更改
    echo 继续下一步...
)
echo.

echo [步骤 5] 添加远程仓库...
git remote add origin https://github.com/sssskkkkhhhh/stockstrategy.git
if errorlevel 1 (
    echo 远程仓库可能已存在，尝试更新...
    git remote set-url origin https://github.com/sssskkkkhhhh/stockstrategy.git
)
echo.

echo [步骤 6] 查看远程仓库配置...
git remote -v
echo.

echo [步骤 7] 切换到 main 分支...
git branch -M main
echo.

echo [步骤 8] 推送到 GitHub...
echo 开始推送，这可能需要几分钟...
git push -u origin main

if errorlevel 0 (
    echo.
    echo ========================================
    echo 推送成功！
    echo ========================================
    echo.
    echo 你的项目已上传到:
    echo https://github.com/sssskkkkhhhh/stockstrategy
    echo.
) else (
    echo.
    echo ========================================
    echo 推送失败
    echo ========================================
    echo.
    echo 可能的原因:
    echo 1. 需要配置 GitHub 身份验证
    echo 2. 网络连接问题
    echo 3. 仓库权限问题
    echo.
    echo 请检查错误信息并重试
)

echo.
pause

