@echo off
chcp 65001 >nul
setlocal enabledelayedexpansion

REM 智能股票策略问答系统部署脚本 (Windows版本)
REM 作者: [您的姓名]
REM 日期: 2025-09-01

echo ==========================================
echo   智能股票策略问答系统部署脚本
echo ==========================================
echo.

REM 检查Docker是否安装
echo [INFO] 检查系统依赖...
docker --version >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Docker未安装，请先安装Docker Desktop
    pause
    exit /b 1
)

docker-compose --version >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Docker Compose未安装，请先安装Docker Compose
    pause
    exit /b 1
)

echo [SUCCESS] 依赖检查完成

REM 创建必要的目录
echo [INFO] 创建必要的目录...
if not exist "data" mkdir data
if not exist "logs" mkdir logs
if not exist "cache" mkdir cache
if not exist "nginx\ssl" mkdir nginx\ssl
if not exist "monitoring" mkdir monitoring
if not exist "sql" mkdir sql
if not exist "clickhouse\init" mkdir clickhouse\init
echo [SUCCESS] 目录创建完成

REM 设置环境变量
echo [INFO] 设置环境变量...
if not exist ".env" (
    echo # 数据库配置 > .env
    echo MYSQL_ROOT_PASSWORD=password >> .env
    echo MYSQL_DATABASE=stock_rag >> .env
    echo MYSQL_USER=stock_user >> .env
    echo MYSQL_PASSWORD=stock_password >> .env
    echo. >> .env
    echo # ClickHouse配置 >> .env
    echo CLICKHOUSE_DB=stock_data >> .env
    echo CLICKHOUSE_USER=default >> .env
    echo CLICKHOUSE_PASSWORD= >> .env
    echo. >> .env
    echo # Redis配置 >> .env
    echo REDIS_PASSWORD= >> .env
    echo. >> .env
    echo # 应用配置 >> .env
    echo APP_HOST=0.0.0.0 >> .env
    echo APP_PORT=7860 >> .env
    echo DEBUG=False >> .env
    echo. >> .env
    echo # 安全配置 >> .env
    echo SECRET_KEY=your-secret-key-here >> .env
    echo JWT_SECRET_KEY=your-jwt-secret-key-here >> .env
    echo [SUCCESS] 环境变量文件创建完成
) else (
    echo [WARNING] 环境变量文件已存在，跳过创建
)

REM 构建Docker镜像
echo [INFO] 构建Docker镜像...
docker-compose build --no-cache
if errorlevel 1 (
    echo [ERROR] Docker镜像构建失败
    pause
    exit /b 1
)
echo [SUCCESS] Docker镜像构建完成

REM 启动服务
echo [INFO] 启动服务...

REM 先启动数据库服务
docker-compose up -d mysql clickhouse redis
if errorlevel 1 (
    echo [ERROR] 数据库服务启动失败
    pause
    exit /b 1
)

REM 等待数据库启动
echo [INFO] 等待数据库启动...
timeout /t 30 /nobreak >nul

REM 启动应用服务
docker-compose up -d stock-rag-app
if errorlevel 1 (
    echo [ERROR] 应用服务启动失败
    pause
    exit /b 1
)

REM 启动监控服务
docker-compose up -d prometheus grafana nginx
if errorlevel 1 (
    echo [WARNING] 监控服务启动失败，但不影响主要功能
)

echo [SUCCESS] 所有服务启动完成

REM 初始化数据库
echo [INFO] 初始化数据库...
timeout /t 10 /nobreak >nul
docker-compose exec -T mysql mysql -uroot -ppassword stock_rag < sql\init.sql
if errorlevel 1 (
    echo [WARNING] 数据库初始化失败，请手动执行SQL脚本
) else (
    echo [SUCCESS] 数据库初始化完成
)

REM 健康检查
echo [INFO] 执行健康检查...

REM 检查应用服务
curl -f http://localhost:7860/health >nul 2>&1
if errorlevel 1 (
    echo [WARNING] 应用服务健康检查失败，请检查日志
) else (
    echo [SUCCESS] 应用服务健康检查通过
)

REM 检查数据库连接
docker-compose exec -T mysql mysql -uroot -ppassword -e "SELECT 1;" >nul 2>&1
if errorlevel 1 (
    echo [WARNING] MySQL数据库连接失败
) else (
    echo [SUCCESS] MySQL数据库连接正常
)

REM 检查ClickHouse连接
curl -f http://localhost:8123/ping >nul 2>&1
if errorlevel 1 (
    echo [WARNING] ClickHouse数据库连接失败
) else (
    echo [SUCCESS] ClickHouse数据库连接正常
)

REM 显示访问信息
echo.
echo [SUCCESS] 部署完成！
echo.
echo === 访问信息 ===
echo Web界面: http://localhost:7860
echo 管理后台: http://localhost:3000 (Grafana)
echo 监控面板: http://localhost:9090 (Prometheus)
echo Nginx代理: http://localhost:80
echo.
echo === 默认账户 ===
echo Grafana: admin/admin
echo MySQL: root/password
echo.
echo === 常用命令 ===
echo 查看日志: docker-compose logs -f
echo 停止服务: docker-compose down
echo 重启服务: docker-compose restart
echo 更新服务: docker-compose pull ^&^& docker-compose up -d
echo.
echo [SUCCESS] 部署脚本执行完成！
echo.
pause
