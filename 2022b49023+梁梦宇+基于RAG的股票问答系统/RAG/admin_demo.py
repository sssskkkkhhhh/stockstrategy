#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
管理员权限功能演示
展示如何实现管理员权限检查和管理员面板显示
"""

# 管理员用户ID配置
ADMIN_USER_IDS = [
    "user_202509010001",
    "user_202509010002", 
    "admin",
    "administrator"
]

def is_admin_user(user_id: str) -> bool:
    """检查用户是否为管理员"""
    return user_id in ADMIN_USER_IDS

def get_user_permissions(user_id: str) -> list:
    """获取用户权限列表"""
    if is_admin_user(user_id):
        return ["ask_question", "view_strategies", "view_history", "export_data", 
               "manage_users", "view_system_logs", "manage_strategies", 
               "system_settings", "data_management", "monitoring"]
    else:
        return ["ask_question", "view_strategies", "view_history", "export_data"]

def has_permission(user_id: str, permission: str) -> bool:
    """检查用户是否有指定权限"""
    return permission in get_user_permissions(user_id)

def check_user_permissions(user_id):
    """检查用户权限并返回状态信息"""
    if not user_id or user_id.strip() == "":
        user_id = "guest"
    
    is_admin = is_admin_user(user_id)
    permissions = get_user_permissions(user_id)
    
    # 更新用户状态显示
    status_text = f"""
    **用户**: {user_id}  
    **角色**: {'🔧 管理员' if is_admin else '👤 普通用户'}  
    **权限**: {', '.join(permissions[:3])}{'...' if len(permissions) > 3 else ''}
    """
    
    return status_text, is_admin

def main():
    """主函数 - 演示管理员权限功能"""
    print("=" * 80)
    print("🔧 管理员权限功能演示")
    print("=" * 80)
    
    print(f"📋 配置的管理员用户: {ADMIN_USER_IDS}")
    print()
    
    # 测试不同用户
    test_users = [
        "admin",
        "user_202509010001", 
        "guest",
        "user123"
    ]
    
    for user_id in test_users:
        print(f"👤 测试用户: {user_id}")
        status_text, is_admin = check_user_permissions(user_id)
        print(f"   状态: {status_text.strip()}")
        print(f"   管理员面板显示: {'✅ 显示' if is_admin else '❌ 隐藏'}")
        print(f"   是否有用户管理权限: {'✅ 是' if has_permission(user_id, 'manage_users') else '❌ 否'}")
        print()
    
    print("=" * 80)
    print("📖 实现说明")
    print("=" * 80)
    print("""
1. 配置文件 (config.py):
   - ADMIN_USER_IDS: 管理员用户ID列表
   - is_admin_user(): 检查用户是否为管理员
   - get_user_permissions(): 获取用户权限
   - has_permission(): 检查特定权限

2. 界面集成 (strategy_qa_interface.py):
   - 用户ID输入框变化时触发权限检查
   - 动态显示/隐藏管理员面板
   - 管理员面板包含8个管理功能按钮

3. 使用方式:
   - 在用户ID输入框中输入管理员用户ID
   - 系统自动检查权限并显示管理员面板
   - 普通用户看不到管理员面板

4. 管理员功能:
   - 用户管理: 查看、添加、删除用户
   - 系统日志: 查看系统运行日志
   - 策略管理: 管理投资策略
   - 系统设置: 修改系统配置
   - 数据管理: 数据备份和恢复
   - 监控面板: 系统性能监控
   - 导出数据: 导出各种数据
   - 系统重启: 重启服务
    """)

if __name__ == "__main__":
    main()
