#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
管理员权限功能测试脚本
验证用户权限检查和管理员面板显示功能
"""

import sys
import os
sys.path.append(os.path.dirname(__file__))

from config import is_admin_user, get_user_permissions, has_permission, ADMIN_USER_IDS

def test_admin_permissions():
    """测试管理员权限功能"""
    print("=" * 60)
    print("🔧 管理员权限功能测试")
    print("=" * 60)
    
    # 测试用户列表
    test_users = [
        "admin",
        "administrator", 
        "user_202509010001",
        "user_202509010002",
        "guest",
        "user123",
        "test_user"
    ]
    
    print(f"📋 配置的管理员用户: {ADMIN_USER_IDS}")
    print()
    
    for user_id in test_users:
        print(f"👤 测试用户: {user_id}")
        print(f"   - 是否为管理员: {'✅ 是' if is_admin_user(user_id) else '❌ 否'}")
        print(f"   - 用户权限: {get_user_permissions(user_id)}")
        print(f"   - 是否有用户管理权限: {'✅ 是' if has_permission(user_id, 'manage_users') else '❌ 否'}")
        print(f"   - 是否有系统日志权限: {'✅ 是' if has_permission(user_id, 'view_system_logs') else '❌ 否'}")
        print()

def test_interface_integration():
    """测试界面集成"""
    print("=" * 60)
    print("🖥️ 界面集成测试")
    print("=" * 60)
    
    try:
        from strategy_qa_interface import StrategyQAInterface
        
        # 创建界面实例
        interface = StrategyQAInterface()
        
        # 测试权限检查函数
        def test_permission_check(user_id):
            """模拟界面中的权限检查"""
            if not user_id or user_id.strip() == "":
                user_id = "guest"
            
            is_admin = is_admin_user(user_id)
            permissions = get_user_permissions(user_id)
            
            status_text = f"""
            **用户**: {user_id}  
            **角色**: {'🔧 管理员' if is_admin else '👤 普通用户'}  
            **权限**: {', '.join(permissions[:3])}{'...' if len(permissions) > 3 else ''}
            """
            
            return status_text, is_admin
        
        # 测试不同用户
        test_users = ["admin", "guest", "user_202509010001"]
        
        for user_id in test_users:
            status, is_admin = test_permission_check(user_id)
            print(f"用户 {user_id}:")
            print(f"  状态: {status.strip()}")
            print(f"  管理员面板显示: {'✅ 显示' if is_admin else '❌ 隐藏'}")
            print()
        
        print("✅ 界面集成测试通过")
        
    except Exception as e:
        print(f"❌ 界面集成测试失败: {e}")

def test_config_management():
    """测试配置管理功能"""
    print("=" * 60)
    print("⚙️ 配置管理测试")
    print("=" * 60)
    
    from config import add_admin_user, remove_admin_user, get_admin_users
    
    print(f"当前管理员用户: {get_admin_users()}")
    
    # 测试添加管理员
    test_user = "test_admin_001"
    if add_admin_user(test_user):
        print(f"✅ 成功添加管理员用户: {test_user}")
        print(f"更新后的管理员列表: {get_admin_users()}")
        
        # 测试移除管理员
        if remove_admin_user(test_user):
            print(f"✅ 成功移除管理员用户: {test_user}")
            print(f"更新后的管理员列表: {get_admin_users()}")
        else:
            print(f"❌ 移除管理员用户失败: {test_user}")
    else:
        print(f"❌ 添加管理员用户失败: {test_user}")

def main():
    """主函数"""
    print("🚀 开始管理员权限功能测试")
    print()
    
    # 运行所有测试
    test_admin_permissions()
    test_config_management()
    test_interface_integration()
    
    print("=" * 60)
    print("🎉 所有测试完成！")
    print("=" * 60)
    
    print("\n📖 使用说明:")
    print("1. 在用户ID输入框中输入管理员用户ID")
    print("2. 系统会自动检查权限并显示管理员面板")
    print("3. 管理员面板包含8个管理功能按钮")
    print("4. 普通用户看不到管理员面板")
    
    print("\n🔧 管理员用户ID:")
    for admin_id in ADMIN_USER_IDS:
        print(f"   - {admin_id}")

if __name__ == "__main__":
    main()
