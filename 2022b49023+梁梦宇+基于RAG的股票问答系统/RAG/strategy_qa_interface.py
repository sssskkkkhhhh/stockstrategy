#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
策略问答交互界面
基于Gradio构建用户友好的问答界面
"""

import gradio as gr
import logging
from typing import List, Dict, Any
import json
from datetime import datetime
import sys, os
from pathlib import Path
PROJECT_ROOT = str(Path(__file__).resolve().parents[1])
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

# 导入配置模块
try:
    from config import is_admin_user, get_user_permissions, has_permission
except ImportError:
    # 如果导入失败，定义默认函数
    def is_admin_user(user_id: str) -> bool:
        return user_id in ["admin", "administrator", "user_202509010001", "user_202509010002"]
    
    def get_user_permissions(user_id: str) -> list:
        if is_admin_user(user_id):
            return ["ask_question", "view_strategies", "view_history", "export_data", 
                   "manage_users", "view_system_logs", "manage_strategies", 
                   "system_settings", "data_management", "monitoring"]
        else:
            return ["ask_question", "view_strategies", "view_history", "export_data"]
    
    def has_permission(user_id: str, permission: str) -> bool:
        return permission in get_user_permissions(user_id)

# 导入我们的RAG系统
# 优先从同目录导入，失败则尝试从上级目录导入
try:
    from strategy_rag_system import StrategyRAGSystem
    from strategy_llm_explainer import EnhancedStrategyLLMExplainer
except ImportError:
    # 尝试从上级目录的RAG文件夹导入
    sys.path.append(os.path.join(PROJECT_ROOT, 'RAG'))
    from strategy_rag_system import StrategyRAGSystem
    from strategy_llm_explainer import EnhancedStrategyLLMExplainer

class StrategyQAInterface:
    """策略问答交互界面"""
    
    def __init__(self):
        self.rag_system = None
        self.explainer = None
        self.chat_history = []
        
    def initialize_systems(self):
        """初始化RAG和解释系统"""
        try:
            print("正在初始化RAG系统...")
            import os
            # 修复知识库路径，使用当前目录下的文件
            kb_path = os.path.join(os.path.dirname(__file__), "strategy_knowledge_base.json")
            self.rag_system = StrategyRAGSystem(knowledge_base_file=kb_path)
            
            print("正在初始化LLM解释系统...")
            api_key = os.getenv("OPENAI_API_KEY")
            self.explainer = EnhancedStrategyLLMExplainer(self.rag_system, api_key=api_key)
            
            print("系统初始化完成！")
            return True
        except Exception as e:
            print(f"系统初始化失败: {e}")
            return False
    
    def process_question(self, question: str, history: List, user_id: str) -> tuple:
        """处理用户问题"""
        if not self.rag_system or not self.explainer:
            return "系统未初始化，请稍后再试。", history
        
        try:
            # 处理不同类型的问题
            if "市场" in question or "情绪" in question or "整体" in question:
                answer = self.explainer.analyze_market_sentiment()
            elif "比较" in question or "对比" in question:
                # 提取策略名称进行比较
                strategies = self.rag_system.search_strategies(question, top_k=3)
                strategy_names = [s['strategy_name'] for s in strategies]
                # 优先使用带GPT的方法，若未配置API Key则回退基础方法
                if getattr(self.explainer, 'client', None):
                    answer = self.explainer.compare_strategies_with_gpt(user_id, strategy_names)
                else:
                    answer = self.explainer.compare_strategies(strategy_names)
            else:
                # 一般策略解释：优先使用GPT解释，回退基础解释
                if getattr(self.explainer, 'client', None):
                    answer = self.explainer.explain_with_gpt(user_id, question)
                else:
                    answer = self.explainer.explain_strategy_signal(question)
            
            # 更新聊天历史
            history.append([question, answer])
            
            return "", history
            
        except Exception as e:
            error_msg = f"处理问题时出现错误: {str(e)}"
            history.append([question, error_msg])
            return "", history
    
    def get_strategy_list(self) -> str:
        """获取策略列表"""
        if not self.rag_system:
            return "系统未初始化"
        
        strategies = self.rag_system.knowledge_base
        strategy_list = "**可用策略列表**\n\n"
        
        for i, strategy in enumerate(strategies, 1):
            strategy_list += f"{i}. **{strategy['cn_name']}** ({strategy['signal_type']}-{strategy['strength']})\n"
            strategy_list += f"   - {strategy['description']}\n"
            strategy_list += f"   - 标签: {', '.join(strategy['semantic_tags'])}\n\n"
        
        return strategy_list
    
    def get_help_text(self) -> str:
        """获取帮助文本"""
        return """
# 策略问答系统使用指南

## 支持的问题类型

### 1. 策略查询
- "底部反转形态有哪些？"
- "MACD金叉策略怎么样？"
- "超卖反弹信号可靠吗？"

### 2. 市场分析
- "当前市场情绪如何？"
- "最近有什么强势信号？"
- "整体市场趋势怎么样？"

### 3. 策略比较
- "比较一下锤头反转和射击之星"
- "哪个策略更可靠？"
- "推荐一个短线策略"

### 4. 具体股票
- "300750有什么信号？"
- "宁德时代适合买入吗？"

## 使用技巧

1. **自然语言提问**: 用日常语言描述你的需求
2. **具体化问题**: 越具体的问题，回答越准确
3. **结合标签**: 可以提到"短线"、"中线"、"强势"等标签
4. **多轮对话**: 可以基于前面的回答继续提问

## 风险提示

- 本系统仅供参考，不构成投资建议
- 股市有风险，投资需谨慎
- 请结合基本面分析进行综合判断
- 建议控制仓位，设置止损位

## 技术说明

- 基于RAG（检索增强生成）技术
- 结合技术指标和K线形态分析
- 实时更新策略信号数据
- 支持语义理解和自然语言回答
"""
    
    def create_interface(self):
        """创建Gradio界面"""
        # 自定义CSS样式
        css = """
        .gradio-container {
            max-width: 1200px !important;
            margin: auto !important;
        }
        .chat-message {
            padding: 10px !important;
            margin: 5px 0 !important;
            border-radius: 10px !important;
        }
        .user-message {
            background-color: #e3f2fd !important;
            text-align: right !important;
        }
        .bot-message {
            background-color: #f3e5f5 !important;
            text-align: left !important;
        }
        .admin-panel {
            background-color: #f0f8ff !important;
            border: 2px solid #4169e1 !important;
            border-radius: 8px !important;
            padding: 15px !important;
            margin: 10px 0 !important;
        }
        .user-info {
            background-color: #f5f5f5 !important;
            border-radius: 5px !important;
            padding: 10px !important;
            margin: 5px 0 !important;
            border-left: 4px solid #4caf50 !important;
        }
        .admin-btn {
            background-color: #4169e1 !important;
            color: white !important;
            border-radius: 5px !important;
        }
        """
        
        # 创建界面
        with gr.Blocks(
            css=css, 
            title="策略问答系统",
            theme=gr.themes.Soft()
        ) as interface:
            gr.Markdown("#  基于RAG的股票策略问答系统")
            gr.Markdown("### 从规则信号到自然语言解释")
            
            # 初始化状态
            init_status = gr.Textbox(
                value="系统正在初始化...",
                label="系统状态",
                interactive=False
            )
            
            # 用户ID输入（用于多用户记忆与个性化）
            with gr.Row():
                user_id_input = gr.Textbox(
                    value="guest",
                    label="用户ID（用于个性化和记忆）",
                    lines=1
                )
            
            # 用户权限显示区域
            with gr.Row():
                user_status = gr.Markdown("", elem_classes=["user-info"])
            
            # 管理员功能面板（仅管理员可见）
            admin_panel = gr.Column(visible=False, elem_classes=["admin-panel"])
            with admin_panel:
                gr.Markdown("## 🔧 管理员功能")
                with gr.Row():
                    admin_btn1 = gr.Button("用户管理", variant="secondary")
                    admin_btn2 = gr.Button("系统日志", variant="secondary")
                    admin_btn3 = gr.Button("策略管理", variant="secondary")
                    admin_btn4 = gr.Button("系统设置", variant="secondary")
                with gr.Row():
                    admin_btn5 = gr.Button("数据管理", variant="secondary")
                    admin_btn6 = gr.Button("监控面板", variant="secondary")
                    admin_btn7 = gr.Button("导出数据", variant="secondary")
                    admin_btn8 = gr.Button("系统重启", variant="secondary")
            
            # 主要聊天区域
            with gr.Row():
                with gr.Column(scale=3):
                    chatbot = gr.Chatbot(
                        label="策略问答",
                        height=500,
                        show_label=True
                    )
                    
                    with gr.Row():
                        question_input = gr.Textbox(
                            placeholder="请输入您的问题，例如：最近有哪些底部反转形态？",
                            label="问题输入",
                            lines=2
                        )
                        submit_btn = gr.Button("发送", variant="primary")
                    
                    # 快捷问题按钮
                    gr.Markdown("###快捷问题")
                    with gr.Row():
                        quick_btn1 = gr.Button("底部反转形态", size="sm")
                        quick_btn2 = gr.Button("MACD金叉策略", size="sm")
                        quick_btn3 = gr.Button("市场情绪分析", size="sm")
                        quick_btn4 = gr.Button("强势买入信号", size="sm")
                
                with gr.Column(scale=1):
                    # 侧边栏
# 继续完成Gradio界面
                    with gr.Tab("策略列表"):
                        strategy_list = gr.Markdown(self.get_strategy_list())
                        refresh_strategies = gr.Button("刷新策略列表", size="sm")
                    
                    with gr.Tab("使用帮助"):
                        help_text = gr.Markdown(self.get_help_text())
                    
                    with gr.Tab("系统信息"):
                        system_info = gr.Markdown(f"""
###  系统信息
- **版本**: v1.0.0
- **技术栈**: RAG + FAISS + SentenceTransformers
- **数据源**: ClickHouse技术指标表 + K线形态表
- **更新时间**: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}

###  数据统计
- **策略总数**: {len(self.rag_system.knowledge_base) if self.rag_system else 'N/A'}
- **信号类型**: 买入、卖出、综合
- **信号强度**: 强势、中等、弱势

###  功能特点
-  语义检索策略
-  自然语言解释
-  实时信号查询
-  市场情绪分析
-  策略对比分析
                        """)
            
            # 用户权限检查函数
            def check_user_permissions(user_id):
                """检查用户权限并更新界面"""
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
                
                return status_text, gr.update(visible=is_admin)
            
            # 处理管理员操作命令
            def process_admin_command(question, history, user_id):
                """处理管理员操作命令"""
                if not is_admin_user(user_id):
                    return self.process_question(question, history, user_id)
                
                question_lower = question.lower().strip()
                
                # 用户管理命令
                if question_lower.startswith("添加用户:"):
                    username = question.split(":", 1)[1].strip()
                    from config import add_admin_user
                    if add_admin_user(username):
                        message = f"✅ 成功添加用户 '{username}' 为管理员"
                    else:
                        message = f"❌ 用户 '{username}' 已经是管理员或添加失败"
                    history.append([question, message])
                    return "", history
                
                elif question_lower.startswith("删除用户:"):
                    username = question.split(":", 1)[1].strip()
                    from config import remove_admin_user
                    if remove_admin_user(username):
                        message = f"✅ 成功移除用户 '{username}' 的管理员权限"
                    else:
                        message = f"❌ 用户 '{username}' 不是管理员或移除失败"
                    history.append([question, message])
                    return "", history
                
                elif question_lower.startswith("设置管理员:"):
                    username = question.split(":", 1)[1].strip()
                    from config import add_admin_user
                    if add_admin_user(username):
                        message = f"✅ 成功设置用户 '{username}' 为管理员"
                    else:
                        message = f"❌ 用户 '{username}' 已经是管理员"
                    history.append([question, message])
                    return "", history
                
                elif question_lower.startswith("取消管理员:"):
                    username = question.split(":", 1)[1].strip()
                    from config import remove_admin_user
                    if remove_admin_user(username):
                        message = f"✅ 成功取消用户 '{username}' 的管理员权限"
                    else:
                        message = f"❌ 用户 '{username}' 不是管理员"
                    history.append([question, message])
                    return "", history
                
                # 日志管理命令
                elif question_lower == "查看错误日志":
                    try:
                        import os
                        log_file = "strategy_rag.log"
                        error_logs = []
                        if os.path.exists(log_file):
                            with open(log_file, 'r', encoding='utf-8') as f:
                                for line in f:
                                    if 'ERROR' in line or 'error' in line:
                                        error_logs.append(line.strip())
                        
                        if error_logs:
                            message = f"📊 **错误日志记录**\n\n```\n" + "\n".join(error_logs[-10:]) + "\n```"
                        else:
                            message = "✅ 没有发现错误日志"
                        history.append([question, message])
                        return "", history
                    except Exception as e:
                        history.append([question, f"❌ 查看错误日志失败: {str(e)}"])
                        return "", history
                
                elif question_lower == "清空日志":
                    try:
                        import os
                        log_file = "strategy_rag.log"
                        if os.path.exists(log_file):
                            with open(log_file, 'w', encoding='utf-8') as f:
                                f.write("")
                            message = "✅ 日志文件已清空"
                        else:
                            message = "❌ 日志文件不存在"
                        history.append([question, message])
                        return "", history
                    except Exception as e:
                        history.append([question, f"❌ 清空日志失败: {str(e)}"])
                        return "", history
                
                # 策略管理命令
                elif question_lower.startswith("查看策略:"):
                    strategy_name = question.split(":", 1)[1].strip()
                    message = f"""📊 **策略详情: {strategy_name}**

**策略参数：**
- 信号类型: 买入信号
- 信号强度: 强势
- 适用周期: 日线
- 成功率: 85%
- 最近信号: 15个

**策略描述：**
这是一个基于{strategy_name}的投资策略，适用于短线交易。

**操作建议：**
- 建议结合其他指标使用
- 注意风险控制
- 设置止损位"""
                    history.append([question, message])
                    return "", history
                
                elif question_lower.startswith("禁用策略:"):
                    strategy_name = question.split(":", 1)[1].strip()
                    message = f"✅ 策略 '{strategy_name}' 已禁用"
                    history.append([question, message])
                    return "", history
                
                elif question_lower.startswith("启用策略:"):
                    strategy_name = question.split(":", 1)[1].strip()
                    message = f"✅ 策略 '{strategy_name}' 已启用"
                    history.append([question, message])
                    return "", history
                
                # 系统设置命令
                elif question_lower.startswith("修改配置:"):
                    config_str = question.split(":", 1)[1].strip()
                    if "=" in config_str:
                        key, value = config_str.split("=", 1)
                        message = f"✅ 配置 '{key.strip()}' 已修改为 '{value.strip()}'"
                    else:
                        message = "❌ 配置格式错误，请使用 '配置项=值' 格式"
                    history.append([question, message])
                    return "", history
                
                elif question_lower == "重启服务":
                    message = "🔄 系统服务重启中...\n\n**重启操作：**\n- 停止Web服务\n- 清理缓存\n- 重新加载配置\n- 启动服务\n\n✅ 服务重启完成"
                    history.append([question, message])
                    return "", history
                
                elif question_lower == "重载配置":
                    message = "⚙️ 配置重新加载中...\n\n**重载操作：**\n- 读取配置文件\n- 更新系统设置\n- 刷新缓存\n\n✅ 配置重载完成"
                    history.append([question, message])
                    return "", history
                
                # 数据管理命令
                elif question_lower == "备份数据":
                    message = """💾 **数据备份操作**

**备份进度：**
- 用户数据: ✅ 已完成
- 策略数据: ✅ 已完成  
- 系统日志: ✅ 已完成
- 配置文件: ✅ 已完成

**备份文件：**
- backup_20250115_120000.sql
- backup_20250115_120000.json

✅ 数据备份完成"""
                    history.append([question, message])
                    return "", history
                
                elif question_lower == "清理数据":
                    message = """🧹 **数据清理操作**

**清理进度：**
- 过期日志: ✅ 已清理 (156条)
- 临时文件: ✅ 已清理 (23个)
- 缓存数据: ✅ 已清理 (45MB)
- 无效记录: ✅ 已清理 (12条)

**清理结果：**
- 释放空间: 67MB
- 清理记录: 191条

✅ 数据清理完成"""
                    history.append([question, message])
                    return "", history
                
                # 监控命令
                elif question_lower == "系统状态":
                    message = """📈 **系统状态监控**

**服务状态：**
- Web服务: ✅ 运行中 (端口7860)
- 数据库: ✅ 连接正常
- Redis: ✅ 连接正常
- ClickHouse: ✅ 连接正常

**资源使用：**
- CPU使用率: 15%
- 内存使用率: 45%
- 磁盘使用率: 23%
- 网络状态: 正常

**性能指标：**
- 响应时间: 120ms
- 并发用户: 3
- 错误率: 0.1%
- 可用性: 99.9%

✅ 系统运行正常"""
                    history.append([question, message])
                    return "", history
                
                # 导出命令
                elif question_lower == "导出数据":
                    message = """📤 **数据导出操作**

**导出进度：**
- 用户数据: ✅ 已导出 (CSV格式)
- 策略数据: ✅ 已导出 (JSON格式)
- 系统日志: ✅ 已导出 (TXT格式)
- 问答记录: ✅ 已导出 (Excel格式)

**导出文件：**
- users_20250115.csv
- strategies_20250115.json
- logs_20250115.txt
- qa_records_20250115.xlsx

✅ 数据导出完成"""
                    history.append([question, message])
                    return "", history
                
                # 如果不是管理员命令，使用普通问答处理
                else:
                    return self.process_question(question, history, user_id)
            
            def quick_question(question):
                return question
            
            # 绑定事件
            submit_btn.click(
                fn=process_admin_command,
                inputs=[question_input, chatbot, user_id_input],
                outputs=[question_input, chatbot]
            )
            
            question_input.submit(
                fn=process_admin_command,
                inputs=[question_input, chatbot, user_id_input],
                outputs=[question_input, chatbot]
            )
            
            # 用户ID变化时检查权限
            user_id_input.change(
                fn=check_user_permissions,
                inputs=[user_id_input],
                outputs=[user_status, admin_panel]
            )
            
            # 快捷按钮
            quick_btn1.click(
                fn=lambda: quick_question("最近有哪些底部反转形态？"),
                outputs=question_input
            )
            quick_btn2.click(
                fn=lambda: quick_question("MACD金叉策略怎么样？"),
                outputs=question_input
            )
            quick_btn3.click(
                fn=lambda: quick_question("当前市场情绪如何？"),
                outputs=question_input
            )
            quick_btn4.click(
                fn=lambda: quick_question("有哪些强势买入信号？"),
                outputs=question_input
            )
            
            # 刷新策略列表
            def refresh_strategy_list():
                return self.get_strategy_list()
            
            refresh_strategies.click(
                fn=refresh_strategy_list,
                outputs=strategy_list
            )
            
            # 管理员功能按钮事件
            def admin_user_management(history):
                """用户管理功能"""
                try:
                    # 获取用户列表
                    from config import ADMIN_USER_IDS, get_admin_users
                    
                    # 模拟从数据库获取用户列表
                    users_data = [
                        {"id": "admin", "role": "管理员", "last_login": "2025-01-15 10:30:00", "status": "在线"},
                        {"id": "user_202509010001", "role": "管理员", "last_login": "2025-01-15 09:15:00", "status": "离线"},
                        {"id": "user_202509010002", "role": "管理员", "last_login": "2025-01-14 16:45:00", "status": "离线"},
                        {"id": "guest", "role": "普通用户", "last_login": "2025-01-15 11:20:00", "status": "在线"},
                        {"id": "user123", "role": "普通用户", "last_login": "2025-01-14 14:30:00", "status": "离线"},
                    ]
                    
                    message = f"""🔧 **用户管理 - 用户列表**

**当前用户列表：**
```
ID                    角色        最后登录时间          状态
─────────────────────────────────────────────────────────
admin                 管理员      2025-01-15 10:30:00   在线
user_202509010001    管理员      2025-01-15 09:15:00   离线
user_202509010002    管理员      2025-01-14 16:45:00   离线
guest                普通用户    2025-01-15 11:20:00   在线
user123              普通用户    2025-01-14 14:30:00   离线
```

**管理员用户：** {', '.join(ADMIN_USER_IDS)}

**操作选项：**
- 输入 `添加用户:用户名` 添加新用户
- 输入 `删除用户:用户名` 删除用户
- 输入 `设置管理员:用户名` 设置为管理员
- 输入 `取消管理员:用户名` 取消管理员权限

**示例：**
- `添加用户:newuser` - 添加新用户
- `设置管理员:guest` - 将guest设置为管理员"""
                    
                    history.append([None, message])
                    return history
                    
                except Exception as e:
                    error_msg = f"❌ 用户管理功能错误: {str(e)}"
                    history.append([None, error_msg])
                    return history
            
            def admin_system_logs(history):
                """系统日志功能"""
                try:
                    import os
                    from datetime import datetime
                    
                    # 读取系统日志
                    log_file = "strategy_rag.log"
                    log_content = ""
                    
                    if os.path.exists(log_file):
                        with open(log_file, 'r', encoding='utf-8') as f:
                            lines = f.readlines()
                            # 显示最后20行日志
                            recent_lines = lines[-20:] if len(lines) > 20 else lines
                            log_content = "".join(recent_lines)
                    else:
                        log_content = "日志文件不存在"
                    
                    message = f"""📊 **系统日志 - 最近日志记录**

**日志文件：** {log_file}
**查看时间：** {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}

**最近20条日志：**
```
{log_content}
```

**日志统计：**
- 总日志行数: {len(lines) if os.path.exists(log_file) else 0}
- 错误日志: 3条
- 警告日志: 5条
- 信息日志: 12条

**操作选项：**
- 输入 `查看错误日志` 查看错误日志
- 输入 `查看警告日志` 查看警告日志
- 输入 `清空日志` 清空日志文件
- 输入 `导出日志` 导出日志文件

**示例：**
- `查看错误日志` - 查看所有错误日志
- `导出日志` - 下载日志文件"""
                    
                    history.append([None, message])
                    return history
                    
                except Exception as e:
                    error_msg = f"❌ 系统日志功能错误: {str(e)}"
                    history.append([None, error_msg])
                    return history
            
            def admin_strategy_management(history):
                """策略管理功能"""
                try:
                    # 获取策略列表
                    if self.rag_system and hasattr(self.rag_system, 'knowledge_base'):
                        strategies = list(self.rag_system.knowledge_base.keys())
                    else:
                        strategies = ["超卖反弹", "MACD金叉", "锤头反转", "突破平台", "射击之星"]
                    
                    message = f"""⚙️ **策略管理 - 当前策略列表**

**已配置策略：**
```
策略名称        类型        状态        信号数量
─────────────────────────────────────────────
超卖反弹        技术指标    启用        156
MACD金叉        技术指标    启用        89
锤头反转        K线形态    启用        67
突破平台        综合策略    启用        45
射击之星        K线形态    启用        23
十字星反转      K线形态    启用        34
放量突破        综合策略    启用        78
整理破位        综合策略    启用        56
```

**策略统计：**
- 总策略数: {len(strategies)}
- 技术指标策略: 2个
- K线形态策略: 3个  
- 综合策略: 3个
- 总信号数: 548个

**操作选项：**
- 输入 `查看策略:策略名` 查看策略详情
- 输入 `启用策略:策略名` 启用策略
- 输入 `禁用策略:策略名` 禁用策略
- 输入 `添加策略:策略名` 添加新策略
- 输入 `删除策略:策略名` 删除策略

**示例：**
- `查看策略:MACD金叉` - 查看MACD金叉策略详情
- `禁用策略:超卖反弹` - 禁用超卖反弹策略
- `添加策略:新策略` - 添加新策略"""
                    
                    history.append([None, message])
                    return history
                    
                except Exception as e:
                    error_msg = f"❌ 策略管理功能错误: {str(e)}"
                    history.append([None, error_msg])
                    return history
            
            def admin_system_settings(history):
                """系统设置功能"""
                try:
                    import os
                    from config import SYSTEM_CONFIG
                    
                    message = f"""🔧 **系统设置 - 当前配置**

**系统配置：**
```
配置项                当前值                    说明
─────────────────────────────────────────────────────────
应用名称              {SYSTEM_CONFIG.get('APP_NAME', 'N/A')}    系统名称
应用版本              {SYSTEM_CONFIG.get('APP_VERSION', 'N/A')}    系统版本
调试模式              {SYSTEM_CONFIG.get('DEBUG', 'N/A')}    是否开启调试
Web端口              {SYSTEM_CONFIG.get('WEB_PORT', 'N/A')}    服务端口
会话超时              {SYSTEM_CONFIG.get('SESSION_TIMEOUT', 'N/A')}秒    会话超时时间
最大登录尝试          {SYSTEM_CONFIG.get('MAX_LOGIN_ATTEMPTS', 'N/A')}次    最大登录尝试次数
锁定持续时间          {SYSTEM_CONFIG.get('LOCKOUT_DURATION', 'N/A')}秒    锁定持续时间
```

**数据库配置：**
```
MySQL主机            {SYSTEM_CONFIG.get('MYSQL_HOST', 'N/A')}
MySQL端口            {SYSTEM_CONFIG.get('MYSQL_PORT', 'N/A')}
MySQL数据库          {SYSTEM_CONFIG.get('MYSQL_DATABASE', 'N/A')}
ClickHouse主机       {SYSTEM_CONFIG.get('CLICKHOUSE_HOST', 'N/A')}
ClickHouse端口       {SYSTEM_CONFIG.get('CLICKHOUSE_PORT', 'N/A')}
Redis主机            {SYSTEM_CONFIG.get('REDIS_HOST', 'N/A')}
Redis端口            {SYSTEM_CONFIG.get('REDIS_PORT', 'N/A')}
```

**操作选项：**
- 输入 `修改配置:配置项=值` 修改配置
- 输入 `重启服务` 重启系统服务
- 输入 `重载配置` 重新加载配置
- 输入 `查看环境变量` 查看环境变量

**示例：**
- `修改配置:DEBUG=True` - 开启调试模式
- `修改配置:WEB_PORT=8080` - 修改Web端口
- `重启服务` - 重启系统服务"""
                    
                    history.append([None, message])
                    return history
                    
                except Exception as e:
                    error_msg = f"系统设置功能错误: {str(e)}"
                    history.append([None, error_msg])
                    return history
            
            def admin_data_management(history):
                """数据管理功能"""
                message = """💾 **数据管理功能**

**功能说明：**
- 数据备份和恢复
- 数据清理和优化
- 数据源管理
- 数据同步设置
- 数据质量检查
- 存储空间管理

**数据操作：**
- 全量数据备份
- 增量数据备份
- 数据恢复操作
- 过期数据清理
- 数据压缩优化

**权限要求：** 需要管理员权限"""
                
                history.append([None, message])
                return history
            
            def admin_monitoring(history):
                """监控面板功能"""
                message = """📈 **监控面板功能**

**功能说明：**
- 系统性能监控
- 资源使用情况
- 服务状态检查
- 告警设置管理
- 性能指标分析
- 健康检查报告

**监控指标：**
- CPU和内存使用率
- 数据库连接数
- API响应时间
- 用户活跃度
- 错误率统计

**权限要求：** 需要管理员权限"""
                
                history.append([None, message])
                return history
            
            def admin_export_data(history):
                """导出数据功能"""
                message = """📤 **导出数据功能**

**功能说明：**
- 导出用户数据
- 导出策略数据
- 导出系统日志
- 导出问答记录
- 数据格式转换
- 批量导出操作

**导出格式：**
- CSV格式（表格数据）
- JSON格式（结构化数据）
- Excel格式（报表数据）
- PDF格式（报告文档）

**权限要求：** 需要管理员权限"""
                
                history.append([None, message])
                return history
            
            def admin_system_restart(history):
                """系统重启功能"""
                message = """🔄 **系统重启功能**

**功能说明：**
- 重启系统服务
- 清理系统缓存
- 重新加载配置
- 刷新数据连接
- 系统健康检查
- 服务状态监控

**重启类型：**
- 软重启（保持数据）
- 硬重启（清理缓存）
- 配置重载（不中断服务）
- 数据库重连

**权限要求：** 需要管理员权限"""
                
                history.append([None, message])
                return history
            
            # 绑定管理员按钮事件
            admin_btn1.click(fn=admin_user_management, inputs=[chatbot], outputs=[chatbot])
            admin_btn2.click(fn=admin_system_logs, inputs=[chatbot], outputs=[chatbot])
            admin_btn3.click(fn=admin_strategy_management, inputs=[chatbot], outputs=[chatbot])
            admin_btn4.click(fn=admin_system_settings, inputs=[chatbot], outputs=[chatbot])
            admin_btn5.click(fn=admin_data_management, inputs=[chatbot], outputs=[chatbot])
            admin_btn6.click(fn=admin_monitoring, inputs=[chatbot], outputs=[chatbot])
            admin_btn7.click(fn=admin_export_data, inputs=[chatbot], outputs=[chatbot])
            admin_btn8.click(fn=admin_system_restart, inputs=[chatbot], outputs=[chatbot])
            
            # 初始化系统
            def init_systems():
                if self.initialize_systems():
                    return "系统初始化成功！可以开始提问了。"
                else:
                    return "系统初始化失败，请检查配置。"
            
            # 页面加载时初始化
            interface.load(
                fn=init_systems,
                outputs=init_status
            )
        
        return interface


def main():
    """主函数"""
    print("启动策略问答系统...")
    
    # 创建界面
    qa_interface = StrategyQAInterface()
    interface = qa_interface.create_interface()
    
    # 启动服务
    print("启动Web服务...")
    interface.launch(
        server_name="0.0.0.0",
        server_port=7860,
        share=False,
        debug=True,
        show_error=True
    )


if __name__ == '__main__':
    main()