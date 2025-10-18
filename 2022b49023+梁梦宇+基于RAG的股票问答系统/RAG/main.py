#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
策略RAG问答系统主启动脚本
整合所有模块，提供完整的问答服务
"""

import os
import sys
import logging
import argparse
from datetime import datetime

# 添加项目路径
cpath_current = os.path.dirname(os.path.dirname(__file__))
cpath = os.path.abspath(os.path.join(cpath_current, os.pardir))
sys.path.append(cpath)

def setup_logging():
    """设置日志"""
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(levelname)s - %(message)s',
        handlers=[
            logging.StreamHandler(),
            logging.FileHandler('strategy_rag.log', encoding='utf-8')
        ]
    )

def check_dependencies():
    """检查依赖包"""
    required_packages = [
        ('sentence_transformers', 'sentence_transformers'),
        ('faiss-cpu', 'faiss'),
        ('gradio', 'gradio'),
        ('pandas', 'pandas'),
        ('numpy', 'numpy')
    ]
    
    missing_packages = []
    for package_name, import_name in required_packages:
        try:
            __import__(import_name)
        except ImportError:
            missing_packages.append(package_name)
    
    if missing_packages:
        print("缺少以下依赖包:")
        for package in missing_packages:
            print(f"   - {package}")
        print("\n请运行以下命令安装:")
        print(f"pip install {' '.join(missing_packages)}")
        return False
    
    print("所有依赖包已安装")
    return True

def build_knowledge_base():
    """构建知识库"""
    print("构建策略知识库...")
    
    try:
        from strategy_knowledge_builder import StrategyKnowledgeBuilder
        
        builder = StrategyKnowledgeBuilder()
        knowledge_base = builder.save_knowledge_base()
        
        print(f"知识库构建完成，包含 {len(knowledge_base)} 个策略")
        return True
        
    except Exception as e:
        print(f"知识库构建失败: {e}")
        return False

def test_rag_system():
    """测试RAG系统"""
    print("🔍 测试RAG检索系统...")
    
    try:
        from strategy_rag_system import StrategyRAGSystem
        
        rag_system = StrategyRAGSystem()
        
        # 测试查询
        test_queries = [
            "底部反转形态",
            "MACD金叉",
            "超卖反弹"
        ]
        
        for query in test_queries:
            results = rag_system.search_strategies(query, top_k=2)
            print(f"查询 '{query}': 找到 {len(results)} 个相关策略")
        
        print("RAG系统测试通过")
        return True
        
    except Exception as e:
        print(f"RAG系统测试失败: {e}")
        return False

def test_llm_explainer():
    """测试LLM解释系统"""
    print("测试LLM解释系统...")
    
    try:
        from strategy_rag_system import StrategyRAGSystem
        from strategy_llm_explainer import EnhancedStrategyLLMExplainer
        
        rag_system = StrategyRAGSystem()
        explainer = EnhancedStrategyLLMExplainer(rag_system)
        
        # 测试解释
        explanation = explainer.explain_strategy_signal("底部反转形态")
        if explanation and len(explanation) > 100:
            print("LLM解释系统测试通过")
            return True
        else:
            print("LLM解释系统返回结果异常")
            return False
        
    except Exception as e:
        print(f"LLM解释系统测试失败: {e}")
        return False

def start_web_interface():
    """启动Web界面"""
    print("启动Web界面...")
    
    try:
        from strategy_qa_interface import StrategyQAInterface
        
        qa_interface = StrategyQAInterface()
        interface = qa_interface.create_interface()
        
        print("启动Gradio服务...")
        interface.launch(
            server_name="0.0.0.0",
            server_port=7860,
            share=False,
            debug=False,
            show_error=True
        )
        
    except Exception as e:
        print(f"Web界面启动失败: {e}")
        return False

def main():
    """主函数"""
    parser = argparse.ArgumentParser(description='策略RAG问答系统')
    parser.add_argument('--mode', choices=['build', 'test', 'web', 'all'], 
                       default='all', help='运行模式')
    parser.add_argument('--port', type=int, default=7860, help='Web服务端口')
    parser.add_argument('--debug', action='store_true', help='调试模式')
    
    args = parser.parse_args()
    
    # 设置日志
    setup_logging()
    
    print("=" * 80)
    print("基于RAG的股票策略问答系统")
    print("=" * 80)
    print(f"启动时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"运行模式: {args.mode}")
    print(f"Web端口: {args.port}")
    print("=" * 80)
    
    # 检查依赖
    if not check_dependencies():
        return
    
    # 根据模式执行
    if args.mode == 'build':
        build_knowledge_base()
    
    elif args.mode == 'test':
        if build_knowledge_base():
            test_rag_system()
            test_llm_explainer()
    
    elif args.mode == 'web':
        start_web_interface()
    
    elif args.mode == 'all':
        # 完整流程
        if build_knowledge_base():
            if test_rag_system():
                if test_llm_explainer():
                    start_web_interface()
    
    print("\n程序执行完成")

if __name__ == '__main__':
    main()