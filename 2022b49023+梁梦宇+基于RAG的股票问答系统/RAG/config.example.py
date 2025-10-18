#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
系统配置文件示例
请复制此文件为 config.py 并修改相应配置
"""

# 管理员用户ID列表
# 请根据实际情况添加管理员用户ID
ADMIN_USER_IDS = [
    "user_202509010001",  # 修改为实际的管理员用户ID
    "admin",
    "administrator"
]

# 系统配置
SYSTEM_CONFIG = {
    # 应用配置
    "APP_NAME": "智能股票策略问答系统",
    "APP_VERSION": "v1.0.0",
    "DEBUG": False,
    
    # 数据库配置 - 请修改为实际的数据库配置
    "MYSQL_HOST": "localhost",
    "MYSQL_PORT": 3306,
    "MYSQL_DATABASE": "stock_rag",
    "MYSQL_USER": "root",
    "MYSQL_PASSWORD": "your_mysql_password_here",  # 修改为实际密码
    
    # ClickHouse配置 - 请修改为实际的配置
    "CLICKHOUSE_HOST": "localhost",
    "CLICKHOUSE_PORT": 8123,
    "CLICKHOUSE_DATABASE": "stock_data",
    
    # Redis配置 - 请修改为实际的配置
    "REDIS_HOST": "localhost",
    "REDIS_PORT": 6379,
    
    # Web服务配置
    "WEB_HOST": "0.0.0.0",
    "WEB_PORT": 7860,
    
    # 安全配置
    "SESSION_TIMEOUT": 3600,  # 会话超时时间（秒）
    "MAX_LOGIN_ATTEMPTS": 5,   # 最大登录尝试次数
    "LOCKOUT_DURATION": 300,   # 锁定持续时间（秒）
}

# 权限配置
PERMISSION_CONFIG = {
    # 普通用户权限
    "user": [
        "ask_question",
        "view_strategies",
        "view_history",
        "export_data"
    ],
    
    # 管理员权限
    "admin": [
        "ask_question",
        "view_strategies", 
        "view_history",
        "export_data",
        "manage_users",        # 用户管理
        "view_system_logs",    # 查看系统日志
        "manage_strategies",   # 策略管理
        "system_settings",     # 系统设置
        "data_management",     # 数据管理
        "monitoring"          # 监控面板
    ]
}

def is_admin_user(user_id: str) -> bool:
    """检查用户是否为管理员"""
    return user_id in ADMIN_USER_IDS

def get_user_permissions(user_id: str) -> list:
    """获取用户权限列表"""
    if is_admin_user(user_id):
        return PERMISSION_CONFIG["admin"]
    else:
        return PERMISSION_CONFIG["user"]

def has_permission(user_id: str, permission: str) -> bool:
    """检查用户是否有指定权限"""
    user_permissions = get_user_permissions(user_id)
    return permission in user_permissions

def get_admin_users() -> list:
    """获取所有管理员用户ID列表"""
    return ADMIN_USER_IDS.copy()

def add_admin_user(user_id: str) -> bool:
    """添加管理员用户"""
    if user_id not in ADMIN_USER_IDS:
        ADMIN_USER_IDS.append(user_id)
        return True
    return False

def remove_admin_user(user_id: str) -> bool:
    """移除管理员用户"""
    if user_id in ADMIN_USER_IDS:
        ADMIN_USER_IDS.remove(user_id)
        return True
    return False

# 环境变量覆盖配置
import os

# 从环境变量读取配置
for key, value in SYSTEM_CONFIG.items():
    env_value = os.getenv(key)
    if env_value is not None:
        if key in ["MYSQL_PORT", "CLICKHOUSE_PORT", "REDIS_PORT", "WEB_PORT", "SESSION_TIMEOUT", "MAX_LOGIN_ATTEMPTS", "LOCKOUT_DURATION"]:
            SYSTEM_CONFIG[key] = int(env_value)
        elif key in ["DEBUG"]:
            SYSTEM_CONFIG[key] = env_value.lower() in ["true", "1", "yes"]
        else:
            SYSTEM_CONFIG[key] = env_value

if __name__ == "__main__":
    # 测试配置
    print("=== 系统配置测试 ===")
    print(f"管理员用户: {get_admin_users()}")
    print(f"用户 'admin' 是否为管理员: {is_admin_user('admin')}")
    print(f"用户 'guest' 是否为管理员: {is_admin_user('guest')}")
    print(f"用户 'admin' 的权限: {get_user_permissions('admin')}")
    print(f"用户 'guest' 的权限: {get_user_permissions('guest')}")
    print(f"用户 'admin' 是否有用户管理权限: {has_permission('admin', 'manage_users')}")
    print(f"用户 'guest' 是否有用户管理权限: {has_permission('guest', 'manage_users')}")

