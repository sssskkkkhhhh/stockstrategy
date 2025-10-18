#!/bin/bash

# 智能股票策略问答系统部署脚本
# 作者: [您的姓名]
# 日期: 2025-09-01

set -e  # 遇到错误立即退出

# 颜色定义
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# 日志函数
log_info() {
    echo -e "${BLUE}[INFO]${NC} $1"
}

log_success() {
    echo -e "${GREEN}[SUCCESS]${NC} $1"
}

log_warning() {
    echo -e "${YELLOW}[WARNING]${NC} $1"
}

log_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

# 检查依赖
check_dependencies() {
    log_info "检查系统依赖..."
    
    # 检查Docker
    if ! command -v docker &> /dev/null; then
        log_error "Docker未安装，请先安装Docker"
        exit 1
    fi
    
    # 检查Docker Compose
    if ! command -v docker-compose &> /dev/null; then
        log_error "Docker Compose未安装，请先安装Docker Compose"
        exit 1
    fi
    
    # 检查Python
    if ! command -v python3 &> /dev/null; then
        log_warning "Python3未安装，将使用Docker环境"
    fi
    
    log_success "依赖检查完成"
}

# 创建必要的目录
create_directories() {
    log_info "创建必要的目录..."
    
    mkdir -p data logs cache
    mkdir -p nginx/ssl
    mkdir -p monitoring
    mkdir -p sql
    mkdir -p clickhouse/init
    
    log_success "目录创建完成"
}

# 设置环境变量
setup_environment() {
    log_info "设置环境变量..."
    
    if [ ! -f .env ]; then
        cat > .env << EOF
# 数据库配置
MYSQL_ROOT_PASSWORD=password
MYSQL_DATABASE=stock_rag
MYSQL_USER=stock_user
MYSQL_PASSWORD=stock_password

# ClickHouse配置
CLICKHOUSE_DB=stock_data
CLICKHOUSE_USER=default
CLICKHOUSE_PASSWORD=

# Redis配置
REDIS_PASSWORD=

# 应用配置
APP_HOST=0.0.0.0
APP_PORT=7860
DEBUG=False

# 安全配置
SECRET_KEY=$(openssl rand -hex 32)
JWT_SECRET_KEY=$(openssl rand -hex 32)
EOF
        log_success "环境变量文件创建完成"
    else
        log_warning "环境变量文件已存在，跳过创建"
    fi
}

# 构建Docker镜像
build_images() {
    log_info "构建Docker镜像..."
    
    docker-compose build --no-cache
    
    log_success "Docker镜像构建完成"
}

# 启动服务
start_services() {
    log_info "启动服务..."
    
    # 先启动数据库服务
    docker-compose up -d mysql clickhouse redis
    
    # 等待数据库启动
    log_info "等待数据库启动..."
    sleep 30
    
    # 启动应用服务
    docker-compose up -d stock-rag-app
    
    # 启动监控服务
    docker-compose up -d prometheus grafana nginx
    
    log_success "所有服务启动完成"
}

# 初始化数据库
init_database() {
    log_info "初始化数据库..."
    
    # 等待MySQL完全启动
    sleep 10
    
    # 执行数据库初始化脚本
    docker-compose exec -T mysql mysql -uroot -ppassword stock_rag < sql/init.sql
    
    log_success "数据库初始化完成"
}

# 健康检查
health_check() {
    log_info "执行健康检查..."
    
    # 检查应用服务
    if curl -f http://localhost:7860/health &> /dev/null; then
        log_success "应用服务健康检查通过"
    else
        log_warning "应用服务健康检查失败，请检查日志"
    fi
    
    # 检查数据库连接
    if docker-compose exec -T mysql mysql -uroot -ppassword -e "SELECT 1;" &> /dev/null; then
        log_success "MySQL数据库连接正常"
    else
        log_warning "MySQL数据库连接失败"
    fi
    
    # 检查ClickHouse连接
    if curl -f http://localhost:8123/ping &> /dev/null; then
        log_success "ClickHouse数据库连接正常"
    else
        log_warning "ClickHouse数据库连接失败"
    fi
}

# 显示访问信息
show_access_info() {
    log_success "部署完成！"
    echo ""
    echo "=== 访问信息 ==="
    echo "Web界面: http://localhost:7860"
    echo "管理后台: http://localhost:3000 (Grafana)"
    echo "监控面板: http://localhost:9090 (Prometheus)"
    echo "Nginx代理: http://localhost:80"
    echo ""
    echo "=== 默认账户 ==="
    echo "Grafana: admin/admin"
    echo "MySQL: root/password"
    echo ""
    echo "=== 常用命令 ==="
    echo "查看日志: docker-compose logs -f"
    echo "停止服务: docker-compose down"
    echo "重启服务: docker-compose restart"
    echo "更新服务: docker-compose pull && docker-compose up -d"
}

# 主函数
main() {
    echo "=========================================="
    echo "  智能股票策略问答系统部署脚本"
    echo "=========================================="
    echo ""
    
    check_dependencies
    create_directories
    setup_environment
    build_images
    start_services
    init_database
    health_check
    show_access_info
    
    echo ""
    log_success "部署脚本执行完成！"
}

# 错误处理
trap 'log_error "部署过程中发生错误，请检查日志"; exit 1' ERR

# 执行主函数
main "$@"
