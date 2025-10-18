#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
策略RAG检索系统
基于策略语义知识库，构建向量索引，实现语义检索
"""

import json
import logging
import numpy as np
from typing import List, Dict, Any, Tuple
import pickle
import sqlite3
import threading
import time
from datetime import timedelta
import hashlib
from datetime import datetime

# 向量模型和检索
try:
    from sentence_transformers import SentenceTransformer
    import faiss
    HAS_FAISS = True
except ImportError:
    print("请安装: pip install sentence-transformers faiss-cpu")
    HAS_FAISS = False
class MultiUserMemoryManager:
    """多用户记忆管理器"""
    def __init__(self, db_path: str = "user_memory.db", max_users: int = 1000, max_days: int = 14):
        """
        初始化多用户记忆管理器
        Args:db_path: SQLite数据库路径 max_users: 最大用户数
        """
        self.db_path = db_path
        self.max_users = max_users
        self.user_sessions = {} # 用户会话缓存
        self.session_lock = threading.Lock() # 线程锁
        self.max_days = max_days # 最大天数
        # 初始化数据库
        self._init_database()

        # 启动清理线程（可选）
        try:
            self._start_cleanup_thread()
        except Exception as e:
            logging.warning(f"清理线程启动失败: {e}")  
    
    def _init_database(self):
        """初始化SQLite数据库"""
        conn = sqlite3.connect(self.db_path)  # 连接数据库
        cursor = conn.cursor()  # 创建游标
        
        # 创建用户表
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS users (
                user_id TEXT PRIMARY KEY,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                last_active TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                total_conversations INTEGER DEFAULT 0
            )
        ''')  # 创建用户表
        
        # 创建对话表
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS conversations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id TEXT,
                timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                user_query TEXT,
                system_response TEXT,
                retrieved_strategies TEXT,
                session_id TEXT,
                FOREIGN KEY (user_id) REFERENCES users (user_id)
            )
        ''')  # 创建对话表
        
        # 创建索引
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_user_timestamp ON conversations (user_id, timestamp)')  # 创建索引
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_user_session ON conversations (user_id, session_id)')  # 创建索引
        
        conn.commit()  # 提交事务
        conn.close()  # 关闭连接
        
        logging.info("多用户记忆数据库初始化完成")  # 记录信息

    def _start_cleanup_thread(self):
        """启动清理线程"""
        def cleanup_worker():
            while True:
                try:
                    time.sleep(3600)
                    self._cleanup_old_data()
                except Exception as e:
                    logging.error(f"清理线程错误: {e}")

        cleanup_thread = threading.Thread(target=cleanup_worker, daemon=True)
        cleanup_thread.start()
        logging.info("清理线程已启动")  

    def _cleanup_old_data(self):
        """清理过期数据"""
        cutoff_date = datetime.now() - timedelta(days=14)
        cutoff_str = cutoff_date.strftime('%Y-%m-%d %H:%M:%S')
        
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        # 删除旧对话
        cursor.execute('DELETE FROM conversations WHERE timestamp < ?', (cutoff_str,))
        
        # 删除不活跃用户
        cursor.execute('DELETE FROM users WHERE last_active < ?', (cutoff_str,))
        
        conn.commit()
        conn.close()
        
        logging.info(f"清理完成: 删除14天前的数据")
        
    def add_conversation(self, user_id: str, user_query: str, system_response: str, 
                        retrieved_strategies: List[Dict], session_id: str = None):
        """
        添加用户对话记录
        Args:
            user_id: 用户ID
            user_query: 用户查询
            system_response: 系统响应
            retrieved_strategies: 检索到的策略
            session_id: 会话ID
        """
        if not session_id:  # 如果没有会话ID
            session_id = self._generate_session_id(user_id)  # 生成会话ID
        
        self._update_user_activity(user_id)  # 更新用户活跃时间

        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        # 插入对话记录
        cursor.execute('''
            INSERT INTO conversations (user_id, user_query, system_response, retrieved_strategies, session_id)
            VALUES (?, ?, ?, ?, ?)
        ''', (user_id, user_query, system_response, json.dumps(retrieved_strategies), session_id))  # 插入对话
        
        conn.commit()  # 提交事务
        conn.close()  # 关闭连接

        # 更新用户会话缓存
        with self.session_lock: #获取锁
            if user_id not in self.user_sessions:
                self.user_sessions[user_id] = []
            self.user_sessions[user_id].append({
                'timestamp': datetime.now().isoformat(),
                'user_query': user_query,
                'system_response': system_response,
                'session_id': session_id  # 会话ID
            })
                    # 限制内存中的会话数量
            if len(self.user_sessions[user_id]) > 50:  # 如果超过50条
                self.user_sessions[user_id] = self.user_sessions[user_id][-50:]  # 只保留最近50条
   
    def get_user_context(self, user_id: str, days: int = 7) -> List[Dict]:  
        """获取用户会话上下文         
        Args:user_id: 用户ID days: 获取最近几天的对话
        Returns:用户对话历史"""
        # 先从内存缓存获取
        with self.session_lock:  # 获取锁
            if user_id in self.user_sessions:  # 如果用户存在
                recent_sessions = self.user_sessions[user_id][-20:]  # 获取最近20条
                if recent_sessions:  # 如果有会话
                    return recent_sessions  # 返回会话

        # 从数据库获取
        cutoff_date = datetime.now() - timedelta(days=days)  # 计算截止日期
        cutoff_str = cutoff_date.strftime('%Y-%m-%d %H:%M:%S')  # 转换为字符串
        
        conn = sqlite3.connect(self.db_path)  # 连接数据库
        cursor = conn.cursor()  # 创建游标
        
        cursor.execute('''
            SELECT timestamp, user_query, system_response, session_id
            FROM conversations
            WHERE user_id = ? AND timestamp >= ?
            ORDER BY timestamp DESC
            LIMIT 20
        ''', (user_id, cutoff_str))  # 查询对话
        
        results = cursor.fetchall()  # 获取结果
        conn.close()  # 关闭连接
        
        # 转换为字典格式
        conversations = []  # 对话列表
        for row in results:  # 遍历结果
            conversations.append({
                'timestamp': row[0],  # 时间戳
                'user_query': row[1],  # 用户查询
                'system_response': row[2],  # 系统响应
                'session_id': row[3]  # 会话ID
            })  # 添加到列表
        
        return conversations  # 返回对话

    def _generate_session_id(self,user_id:str) -> str:
        """生成会话ID"""
        timestamp = datetime.now().strftime('%Y%m%d%H%M%S')  # 时间戳
        return f"{user_id}_{timestamp}"  # 返回会话ID
    
    def _update_user_activity(self, user_id: str):
        """更新用户活跃时间"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        # 插入或更新用户
        cursor.execute('''
            INSERT OR REPLACE INTO users (user_id, last_active, total_conversations)
            VALUES (?, CURRENT_TIMESTAMP, COALESCE((SELECT total_conversations FROM users WHERE user_id = ?), 0) + 1)
        ''', (user_id, user_id))  # 插入或更新用户

        conn.commit()  # 提交事务
        conn.close()  # 关闭连接

    def get_system_stats(self) -> Dict:
        """获取系统统计信息"""
        conn = sqlite3.connect(self.db_path)  # 连接数据库
        cursor = conn.cursor()  # 创建游标
        
        # 统计用户数
        cursor.execute('SELECT COUNT(*) FROM users')  # 查询用户数
        user_count = cursor.fetchone()[0]  # 获取结果
        
        # 统计对话数
        cursor.execute('SELECT COUNT(*) FROM conversations')  # 查询对话数
        conversation_count = cursor.fetchone()[0]  # 获取结果
        
        # 统计活跃用户
        cursor.execute('SELECT COUNT(*) FROM users WHERE last_active >= datetime("now", "-7 days")')  # 查询活跃用户
        active_users = cursor.fetchone()[0]  # 获取结果
        
        conn.close()  # 关闭连接
        
        return {
            'total_users': user_count,  # 总用户数
            'total_conversations': conversation_count,  # 总对话数
            'active_users_7d': active_users,  # 7天活跃用户
            'memory_cache_size': len(self.user_sessions),  # 内存缓存大小
        }
class StrategyRAGSystem:
    """策略RAG检索系统"""
    
    def __init__(self, knowledge_base_file: str = 'strategy_knowledge_base.json'):
        self.knowledge_base_file = knowledge_base_file
        self.knowledge_base = []
        self.model = None
        self.index = None
        self.strategy_mapping = {}
        # 添加多用户记忆管理器
        self.memory_manager = MultiUserMemoryManager()
        
        if HAS_FAISS:
            self._initialize_model()
            self._load_knowledge_base()
            self._build_index()
        else:
            logging.error("缺少必要的依赖包，请安装 sentence-transformers 和 faiss-cpu")
    
    def _initialize_model(self):
        """初始化向量模型"""
        try:
            # 使用中文向量模型
            self.model = SentenceTransformer("shibing624/text2vec-base-chinese")
            logging.info("向量模型初始化成功")
        except Exception as e:
            logging.error(f"向量模型初始化失败: {e}")
            # 备用模型
            try:
                self.model = SentenceTransformer("paraphrase-multilingual-MiniLM-L12-v2")
                logging.info("使用备用向量模型")
            except Exception as e2:
                logging.error(f"备用模型也失败: {e2}")
                raise
    
    def _load_knowledge_base(self):
        """加载策略知识库"""
        try:
            with open(self.knowledge_base_file, 'r', encoding='utf-8') as f:
                self.knowledge_base = json.load(f)
            logging.info(f"加载策略知识库成功，共 {len(self.knowledge_base)} 个策略")
        except FileNotFoundError:
            logging.error(f"知识库文件不存在: {self.knowledge_base_file}")
            raise
        except Exception as e:
            logging.error(f"加载知识库失败: {e}")
            raise
    
    def _build_index(self):
        """构建向量索引"""
        try:
            # 准备文本数据
            texts = []
            for item in self.knowledge_base:
                # 组合多个字段作为检索文本
                text = f"{item['cn_name']} {item['description']} {' '.join(item['semantic_tags'])} {item['usage_notes']}"
                texts.append(text)
            
            # 生成向量
            logging.info("正在生成向量嵌入...")
            embeddings = self.model.encode(texts, show_progress_bar=True) # show_progress_bar显示进度条
            
            # 构建FAISS索引 使用L2距离的平面索引
            dimension = embeddings.shape[1]  # 获取向量维度
            self.index = faiss.IndexFlatL2(dimension) # 创建L2距离的平面索引
            self.index.add(embeddings.astype('float32')) # 添加向量到索引
            
            # 构建策略映射
            for i, item in enumerate(self.knowledge_base):
                self.strategy_mapping[i] = item
            
            logging.info(f"向量索引构建成功，维度: {dimension}, 向量数: {len(embeddings)}")
            
            # 保存索引
            self._save_index()
            
        except Exception as e:
            logging.error(f"构建向量索引失败: {e}")
            raise
    
    def _save_index(self):
        """保存索引到文件"""
        try:
            # 保存FAISS索引
            faiss.write_index(self.index, "strategy_index.faiss")
            
            # 保存策略映射
            with open("strategy_mapping.pkl", "wb") as f:
                pickle.dump(self.strategy_mapping, f)
            
            logging.info("索引文件保存成功")
        except Exception as e:
            logging.error(f"保存索引失败: {e}")
    
    def _load_index(self):
        """从文件加载索引"""
        try:
            # 加载FAISS索引
            self.index = faiss.read_index("strategy_index.faiss")
            
            # 加载策略映射
            with open("strategy_mapping.pkl", "rb") as f:
                self.strategy_mapping = pickle.load(f)
            
            logging.info("索引文件加载成功")
        except Exception as e:
            logging.error(f"加载索引失败: {e}")
            raise
    
    def search_strategies(self, query: str, top_k: int = 5) -> List[Dict]:
        """
        搜索相关策略
        
        Args:
            query: 查询文本
            top_k: 返回前k个结果
            
        Returns:
            List[Dict]: 相关策略列表
        """
        if not HAS_FAISS or self.index is None:
            logging.error("RAG系统未初始化")
            return []
        
        try:
            # 生成查询向量
            query_embedding = self.model.encode([query])
            
            # 搜索相似向量
            distances, indices = self.index.search(query_embedding.astype('float32'), top_k)
            
            # 构建结果
            results = []
            for i, (distance, idx) in enumerate(zip(distances[0], indices[0])):
                if idx in self.strategy_mapping:
                    strategy = self.strategy_mapping[idx].copy()
                    strategy['similarity_score'] = float(1 / (1 + distance))  # 转换为相似度分数
                    strategy['rank'] = i + 1
                    results.append(strategy)
            
            return results
            
        except Exception as e:
            logging.error(f"搜索策略失败: {e}")
            return []
    
    def get_strategy_by_name(self, strategy_name: str) -> Dict:
        """根据策略名称获取策略信息"""
        for item in self.knowledge_base:
            if item['strategy_name'] == strategy_name:
                return item
        return {}
    
    def get_strategies_by_tags(self, tags: List[str]) -> List[Dict]:
        """根据标签获取策略"""
        results = []
        for item in self.knowledge_base:
            if any(tag in item['semantic_tags'] for tag in tags):
                results.append(item)
        return results
    
    def get_strategies_by_signal_type(self, signal_type: str) -> List[Dict]:
        """根据信号类型获取策略"""
        return [item for item in self.knowledge_base if item['signal_type'] == signal_type]
    
    def get_strategies_by_strength(self, strength: str) -> List[Dict]:
        """根据信号强度获取策略"""
        return [item for item in self.knowledge_base if item['strength'] == strength]
    
    def print_search_results(self, query: str, results: List[Dict]):
        """打印搜索结果"""
        print(f"\n查询: {query}")
        print("=" * 80)
        
        if not results:
            print("未找到相关策略")
            return
        
        for result in results:
            print(f"\n 策略 {result['rank']}: {result['cn_name']}")
            print(f"   相似度: {result['similarity_score']:.3f}")
            print(f"   信号类型: {result['signal_type']}")
            print(f"   信号强度: {result['strength']}")
            print(f"   描述: {result['description']}")
            print(f"   标签: {', '.join(result['semantic_tags'])}")
            print(f"   适用场景: {result['usage_notes']}")
            print(f"   风险提示: {result['risk_warning']}")

    def search_with_user_context(self, user_id: str, query: str, top_k: int = 5) -> Dict:
        """
        带用户上下文的搜索
        Args:
            user_id: 用户ID
            query: 查询文本
            top_k: 返回前k个结果
        Returns:
            搜索结果和用户上下文
        """
        # 执行搜索
        search_results = self.search_strategies(query, top_k)
        
        # 获取用户上下文
        user_context = self.memory_manager.get_user_context(user_id, days=7)
        
        # 构建上下文摘要
        context_summary = self._build_user_context_summary(user_context)
        
        # 保存到记忆
        self.memory_manager.add_conversation(
            user_id, query, str(search_results), search_results
        )
        
        return {
            'user_id': user_id,
            'query': query,
            'search_results': search_results,
            'user_context': user_context,
            'context_summary': context_summary,
            'timestamp': datetime.now().isoformat()
        }
    
    def _build_user_context_summary(self, user_context: List[Dict]) -> Dict:
        """构建用户上下文摘要"""
        if not user_context:
            return {'summary': '无最近对话记录', 'key_topics': []}
        
        # 提取关键话题
        key_topics = []
        for conv in user_context:
            query_words = conv['user_query'].split()
            key_topics.extend(query_words[:3])
        
        # 统计话题频率
        topic_counts = {}
        for topic in key_topics:
            topic_counts[topic] = topic_counts.get(topic, 0) + 1
        
        # 排序并取前5个
        top_topics = sorted(topic_counts.items(), key=lambda x: x[1], reverse=True)[:5]
        
        return {
            'summary': f"最近 {len(user_context)} 条对话记录",
            'key_topics': [topic for topic, count in top_topics],
            'conversation_count': len(user_context)
        }
    
    def get_user_stats(self, user_id: str) -> Dict:
        """获取用户统计信息"""
        user_context = self.memory_manager.get_user_context(user_id, days=30)
        
        return {
            'user_id': user_id,
            'total_conversations': len(user_context),
            'recent_conversations': len(self.memory_manager.get_user_context(user_id, days=7)),
            'last_active': user_context[0]['timestamp'] if user_context else None
        }
    
    def get_system_stats(self) -> Dict:
        """获取系统统计信息"""
        return self.memory_manager.get_system_stats()

def main():
    """主函数 - 测试多用户RAG系统"""
    logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
    
    if not HAS_FAISS:
        print("缺少必要依赖，请先安装:")
        print("pip install sentence-transformers faiss-cpu")
        return
    
    print("初始化多用户策略RAG系统...")
    
    try:
        # 初始化RAG系统
        rag_system = StrategyRAGSystem()
        
        # 模拟多用户查询
        test_users = ["user_001", "user_002", "user_003"]
        test_queries = [
            "底部反转形态",
            "MACD金叉",
            "超卖反弹"
        ]
        
        print("\n测试多用户RAG检索功能...")
        for user_id, query in zip(test_users, test_queries):
            result = rag_system.search_with_user_context(user_id, query, top_k=3)
            print(f"\n用户 {user_id}: {query}")
            print(f"  搜索结果: {len(result['search_results'])} 个")
            print(f"  上下文: {result['context_summary']['summary']}")
        
        # 获取系统统计
        stats = rag_system.get_system_stats()
        print(f"\n系统统计: {stats}")
        
        print("\n多用户RAG系统测试完成！")
        print("数据库文件: user_memory.db")
        print("索引文件: strategy_index.faiss")
        print("映射文件: strategy_mapping.pkl")
        
    except Exception as e:
        logging.error(f"RAG系统初始化失败: {e}")
        import traceback
        traceback.print_exc()