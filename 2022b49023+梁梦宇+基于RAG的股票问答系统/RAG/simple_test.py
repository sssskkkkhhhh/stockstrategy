#!/usr/bin/env python3
# -*- coding: utf-8 -*-

# 测试管理员功能的数据格式
history = []

def admin_user_management(history):
    message = "用户管理功能：查看、添加、删除用户，修改用户权限"
    history.append([None, message])
    return history

result = admin_user_management(history.copy())
print("管理员功能返回格式:", type(result))
print("历史长度:", len(result))
print("最后一条消息格式:", type(result[-1]))
print("消息长度:", len(result[-1]))
print("用户部分:", result[-1][0])
print("助手部分:", result[-1][1])
print("格式验证: 通过" if isinstance(result, list) and len(result[-1]) == 2 else "格式验证: 失败")
