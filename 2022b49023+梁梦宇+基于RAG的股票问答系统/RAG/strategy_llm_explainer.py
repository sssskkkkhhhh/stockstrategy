#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
策略LLM解释系统 - 增强版
结合RAG检索结果、GPT增强和股票数据，生成自然语言解释
整合：
1. strategy_knowledge_builder.py - 策略知识库
2. gpt_strategy_enhance.py - GPT增强
3. strategy_rag_system.py - RAG检索和用户上下文
"""

import json
import logging
from typing import List, Dict, Any, Optional
from datetime import datetime, date, timedelta
import pandas as pd
import openai
import time

# 导入数据库模块
import sys
import os
# 修复路径设置
cpath_current = os.path.dirname(os.path.dirname(__file__))
cpath = os.path.abspath(cpath_current)
sys.path.append(cpath)

try:
    import instock.lib.database as mdb  # MySQL数据库操作
    # 修复数据库连接方法
    if hasattr(mdb, 'get_connection'):
        DBConnection = mdb.get_connection
    elif hasattr(mdb, 'DBConnection'):
        DBConnection = mdb.DBConnection
    else:
        raise AttributeError("未找到数据库连接方法")
except ImportError:
    print("警告: 无法导入instock.lib.database，将使用模拟数据库")
    # 创建一个模拟的数据库类
    class MockDB:
        def __init__(self):
            pass
        def query(self, sql, params=None):
            return []
    DBConnection = lambda: MockDB()
from strategy_rag_system import StrategyRAGSystem  # RAG检索+多用户记忆
from gpt_strategy_enhance import GPTStrategyEnhancer  # GPT策略增强

class EnhancedStrategyLLMExplainer:
    """增强版策略LLM解释系统"""
    
    def __init__(self, rag_system: StrategyRAGSystem, api_key: str = None, model: str = "gpt-4", llm_provider: str = "openai"):
        """
        初始化增强版LLM解释系统
        Args:
            rag_system: RAG检索系统实例
            api_key: API密钥（可选）
            model: 模型名称
            llm_provider: LLM提供商 (openai, ollama, groq, together, deepseek)
        """
        self.rag_system = rag_system  # RAG检索系统
        self.api_key = api_key  # API密钥
        self.model = model  # 模型名称
        self.llm_provider = llm_provider  # LLM提供商
        self.client = None  # 客户端
        
        # 初始化LLM客户端
        self._init_llm_client()
        
        # 加载提示词模板
        self.prompt_templates = self._load_prompt_templates()
    
    def _init_llm_client(self):
        """初始化LLM客户端"""
        try:
            # 导入免费LLM配置
            from free_llm_config import FreeLLMConfig
            config_manager = FreeLLMConfig()
            
            # 根据提供商初始化客户端
            if self.llm_provider == "openai":
                if self.api_key:
                    self.client = openai.OpenAI(api_key=self.api_key)
                    logging.info("OpenAI客户端初始化成功")
                else:
                    logging.warning("未提供OpenAI API密钥")
            
            elif self.llm_provider in ["ollama", "groq", "together", "deepseek"]:
                config = config_manager.get_config(self.llm_provider)
                if config:
                    if self.llm_provider == "ollama":
                        # Ollama不需要API key
                        self.client = openai.OpenAI(
                            base_url=config["base_url"],
                            api_key="ollama"
                        )
                        self.model = config["model"]  # 使用配置中的模型
                    else:
                        # 其他服务需要API key
                        api_key = self.api_key or config["api_key"]
                        if api_key:
                            self.client = openai.OpenAI(
                                base_url=config["base_url"],
                                api_key=api_key
                            )
                            self.model = config["model"]
                        else:
                            logging.warning(f"未提供{self.llm_provider} API密钥")
                    
                    if self.client:
                        logging.info(f"{self.llm_provider}客户端初始化成功")
                else:
                    logging.error(f"不支持的LLM提供商: {self.llm_provider}")
            else:
                logging.error(f"未知的LLM提供商: {self.llm_provider}")
                
        except ImportError:
            logging.error("无法导入free_llm_config模块")
        except Exception as e:
            logging.error(f"LLM客户端初始化失败: {e}")
    
    def _load_prompt_templates(self) -> Dict[str, str]: 
        """加载提示词模板"""
        return {   #'strategy_explanation'  # 策略解释模板#'market_sentiment'     # 市场情绪分析模板
        #'strategy_comparison' # 策略对比模板 #'personalized_advice'   # 个性化建议模板
            'strategy_explanation': """
你是一个专业的股票策略分析师。请根据以下信息，用自然、通俗的语言解释这个策略信号：

用户查询：{user_query}



用户历史上下文：
{user_context_summary}

检索到的策略信息：
{strategy_info}

触发的股票列表：
{stock_signals}

技术指标数据：
{technical_data}

请从以下角度进行解释：
1. 这个策略信号的含义（用通俗语言，避免术语）
2. 为什么现在出现这个信号（结合市场环境）
3. 这些股票的共同特点是什么
4. 预期的收益空间和风险点
5. 具体的操作建议（买入时机、止损位、持有期）
6. 需要特别注意的风险

要求：
- 用自然对话的口吻，就像和朋友聊天一样
- 举例说明，让新手也能理解
- 不要使用过多的专业术语
- 给出具体可操作的建议
- 强调风险提示
            """,
            
            'market_sentiment': """
你是一个专业的市场分析师。请根据以下数据，分析当前市场情绪和趋势：

市场信号统计：
- 总信号数：{total_signals}
- 买入信号：{buy_signals}
- 卖出信号：{sell_signals}
- 强势信号：{strong_signals}

热门策略分布：
{strategy_distribution}

用户关注焦点（基于最近查询）：
{user_focus}

请分析：
1. 当前市场的整体情绪（乐观/悲观/中性）
2. 主要的投资机会在哪里
3. 需要规避的风险点
4. 对不同类型投资者的建议（新手/进阶/保守）

要求：
- 用自然语言，像财经评论员一样
- 结合具体数据支撑观点
- 给出可操作的建议
- 平衡机会和风险
            """,
            
            'strategy_comparison': """    
你是一个投资顾问。请帮助用户比较以下策略：

用户查询：{user_query}

待比较的策略：
{strategies_info}

用户历史偏好（基于历史查询）：
{user_preferences}

请从以下角度比较：
1. 策略的核心差异
2. 适合的投资风格（激进/稳健/保守）
3. 风险收益比
4. 操作难度和资金要求
5. 哪个策略更适合当前市场

最后给出推荐策略和具体理由。

要求：
- 用对话的语气，像私人顾问一样
- 考虑用户的历史偏好
- 给出个性化的建议
- 强调适配性
            """,
            
            'personalized_advice': """
你是一个贴心的投资助手。基于用户的历史查询和当前问题，给出个性化建议：

用户ID：{user_id}

当前问题：{current_query}

用户画像：
- 历史查询次数：{total_queries}
- 关注的策略类型：{preferred_strategies}
- 关注的关键词：{key_topics}
- 风险偏好：{risk_preference}

当前推荐策略：
{recommended_strategies}

请生成个性化的投资建议：
1. 基于用户的历史偏好，这些策略哪个最合适
2. 考虑用户的风险偏好，给出仓位建议
3. 根据用户的操作风格（短线/中线），给出持有期建议
4. 提醒用户需要注意的风险点

要求：
- 体现个性化，不要千篇一律
- 用亲切的语气
- 给出具体的数字建议（仓位、止损等）
- 鼓励但不诱导
            """
        }
    
    def get_stock_signals(self, strategy_name: str, days: int = 3) -> List[Dict]:
        """
        获取策略最近触发的股票信号
        Args:
            strategy_name: 策略名称
            days: 最近几天
        Returns:
            股票信号列表
        """
        try:
            sql = f"""
            SELECT code, name, date
            FROM {strategy_name}
            WHERE date >= DATE_SUB(CURDATE(), INTERVAL {days} DAY)
            ORDER BY date DESC
            LIMIT 20
            """
            
            result = mdb.executeSqlFetch(sql)
            if result:
                signals = []
                for row in result:
                    signals.append({
                        'code': row[0],
                        'name': row[1],
                        'date': str(row[2])
                    })
                return signals
            else:
                return []
                
        except Exception as e:
            logging.error(f"获取股票信号失败: {e}")
            return []
    
    def get_stock_technical_data(self, code: str, date: str) -> Dict:
        """
        获取股票技术数据
        Args:
            code: 股票代码
            date: 日期
        Returns:
            技术指标字典
        """
        try:
            sql = f"""
            SELECT rsi_6, kdjk, kdjd, kdjj, macd, macds, macdh, cci, wr_6, vr, close
            FROM cn_stock_indicators
            WHERE code = '{code}' AND date = '{date}'
            """
            
            result = mdb.executeSqlFetch(sql)
            if result:
                row = result[0]
                return {
                    'rsi_6': float(row[0]) if row[0] else 0,
                    'kdjk': float(row[1]) if row[1] else 0,
                    'kdjd': float(row[2]) if row[2] else 0,
                    'kdjj': float(row[3]) if row[3] else 0,
                    'macd': float(row[4]) if row[4] else 0,
                    'macds': float(row[5]) if row[5] else 0,
                    'macdh': float(row[6]) if row[6] else 0,
                    'cci': float(row[7]) if row[7] else 0,
                    'wr_6': float(row[8]) if row[8] else 0,
                    'vr': float(row[9]) if row[9] else 0,
                    'close': float(row[10]) if row[10] else 0
                }
            else:
                return {}
                
        except Exception as e:
            logging.error(f"获取技术数据失败: {e}")
            return {}
    
    def explain_with_gpt(self, user_id: str, query: str, top_k: int = 3) -> str:
        """使用GPT生成自然语言解释（整合RAG检索和用户上下文）"""
        if not self.client:
            return self.explain_strategy_signal(query, top_k)
    
        try:
            # 1. 使用RAG检索相关策略（带用户上下文）
            rag_result = self.rag_system.search_with_user_context(user_id, query, top_k)
            
            strategies = rag_result['search_results']
            user_context = rag_result['user_context']  # ← 保留
            context_summary = rag_result['context_summary']
            
            if not strategies:
                return "抱歉，没有找到相关的策略信号。"
            
            # 2. 获取策略触发的股票和技术数据
            all_signals = []
            technical_data_list = []  # ← 保留并使用
            
            for strategy in strategies:
                strategy_name = strategy['strategy_name']
                signals = self.get_stock_signals(strategy_name, days=3)
                
                for signal in signals[:3]:
                    tech_data = self.get_stock_technical_data(signal['code'], signal['date'])
                    if tech_data:
                        signal['technical'] = tech_data
                        all_signals.append(signal)
                        technical_data_list.append(tech_data)  # ← 收集数据
            
            # 3. 构建GPT提示词
            user_context_summary = f"""
    最近对话记录：
    """
            # 展示最近3次对话
            for i, conv in enumerate(user_context[-3:] if user_context else [], 1):
                user_context_summary += f"{i}. [{conv.get('timestamp', 'N/A')}] 用户问：{conv.get('user_query', 'N/A')}\n"
            
            user_context_summary += f"""
    关注话题：{', '.join(context_summary.get('key_topics', []))}
    总查询次数：{context_summary.get('conversation_count', 0)}
    """
            
            # 策略信息（保持不变）
            strategy_info = ""
            for i, strategy in enumerate(strategies, 1):
                strategy_info += f"""
    策略{i}：{strategy['cn_name']} (相似度: {strategy['similarity_score']:.2f})
    - 描述：{strategy['description']}
    - 适用场景：{strategy['usage_notes']}
    - 风险提示：{strategy['risk_warning']}
    - 历史表现：{strategy['historical_performance']}
    """
            
            # 股票信号（保持不变）
            stock_signals = ""
            for i, signal in enumerate(all_signals[:5], 1):
                tech = signal.get('technical', {})
                stock_signals += f"""
    {i}. {signal['code']} {signal['name']} ({signal['date']})
    - 价格：{tech.get('close', 'N/A'):.2f}
    - RSI：{tech.get('rsi_6', 'N/A'):.1f}
    - KDJ：{tech.get('kdjk', 'N/A'):.1f}
    - MACD：{tech.get('macd', 'N/A'):.3f}
    """
            
            if technical_data_list:
                # 提取各指标的值
                rsi_values = [d['rsi_6'] for d in technical_data_list if d.get('rsi_6')]
                kdj_values = [d['kdjk'] for d in technical_data_list if d.get('kdjk')]
                macd_values = [d['macd'] for d in technical_data_list if d.get('macd')]
                close_values = [d['close'] for d in technical_data_list if d.get('close')]
                
                # 计算平均值
                avg_rsi = sum(rsi_values) / len(rsi_values) if rsi_values else 0
                avg_kdj = sum(kdj_values) / len(kdj_values) if kdj_values else 0
                avg_macd = sum(macd_values) / len(macd_values) if macd_values else 0
                
                # 统计分布
                rsi_distribution = {
                    '超卖区(0-30)': sum(1 for v in rsi_values if v <= 30),
                    '中性区(30-70)': sum(1 for v in rsi_values if 30 < v <= 70),
                    '超买区(70-100)': sum(1 for v in rsi_values if v > 70)
                }
                
                # 判断趋势
                if rsi_distribution['超卖区(0-30)'] > len(rsi_values) / 2:
                    trend_desc = '多数股票处于超卖区域，存在反弹机会'
                elif rsi_distribution['超买区(70-100)'] > len(rsi_values) / 2:
                    trend_desc = '多数股票处于超买区域，需警惕回调风险'
                else:
                    trend_desc = '市场分化明显，需精选个股'
                
                technical_data = f"""
    平均技术指标：
    - 平均RSI：{avg_rsi:.1f}
    - 平均KDJ：{avg_kdj:.1f}
    - 平均MACD：{avg_macd:.3f}

    RSI分布情况：
    - 超卖区（0-30）：{rsi_distribution['超卖区(0-30)']}只股票（{rsi_distribution['超卖区(0-30)']/max(len(rsi_values),1)*100:.1f}%）
    - 中性区（30-70）：{rsi_distribution['中性区(30-70)']}只股票（{rsi_distribution['中性区(30-70)']/max(len(rsi_values),1)*100:.1f}%）
    - 超买区（70-100）：{rsi_distribution['超买区(70-100)']}只股票（{rsi_distribution['超买区(70-100)']/max(len(rsi_values),1)*100:.1f}%）

    价格分布：
    - 最高价：{max(close_values) if close_values else 0:.2f}
    - 最低价：{min(close_values) if close_values else 0:.2f}
    - 平均价：{sum(close_values)/len(close_values) if close_values else 0:.2f}

    总体趋势：{trend_desc}
                """
            else:
                technical_data = "暂无技术数据"
            
            # 4. 调用GPT生成解释
            prompt = self.prompt_templates['strategy_explanation'].format(
                user_query=query,
                user_context_summary=user_context_summary,
                strategy_info=strategy_info,
                stock_signals=stock_signals,
                technical_data=technical_data
            )
            
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": "你是一个专业但亲切的股票投资顾问，擅长用通俗易懂的语言解释复杂的交易策略。你会考虑用户的历史偏好和风险承受能力。"},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.6,
                max_tokens=1500
            )
            
            gpt_explanation = response.choices[0].message.content
            
            # 5. 添加附加信息
            final_explanation = f"""
    **智能策略分析** - {datetime.now().strftime('%Y-%m-%d %H:%M')}

    {gpt_explanation}

    ---
    **数据来源**：基于{len(strategies)}个相关策略，{len(all_signals)}只触发股票
    **数据时效**：最近3天内的信号
    **个性化**：已考虑您的历史{context_summary['conversation_count']}次查询偏好

    **免责声明**：以上分析仅供参考，不构成投资建议。股市有风险，投资需谨慎！
            """
            
            return final_explanation
        except Exception as e:
            logging.error(f"gpt自然语言解释策略信号失败: {e}")
            return f"gpt自然语言解释策略信号过程中出现错误: {str(e)}"
    
    def explain_strategy_signal(self, query: str, top_k: int = 3) -> str:
        """基础策略信号解释（无GPT）"""
        try:
            # 使用RAG检索相关策略
            strategies = self.rag_system.search_strategies(query, top_k)
            
            if not strategies:
                return "抱歉，没有找到相关的策略信号。"
            
            # 构建策略解释
            explanation_parts = []
            
            for i, strategy in enumerate(strategies, 1):
                strategy_name = strategy['strategy_name']
                
                # 尝试获取股票信号，但不依赖它
                signals = self.get_stock_signals(strategy_name, days=3)
                
                strategy_explanation = f"""
**{i}. {strategy['cn_name']}**
**策略原理**: {strategy['description']}
**信号类型**: {strategy['signal_type']} | **信号强度**: {strategy['strength']}
**适用场景**: {strategy['usage_notes']}
**风险提示**: {strategy['risk_warning']}
**历史表现**: {strategy['historical_performance']}
**市场环境**: {strategy['market_conditions']}
**确认信号**: {', '.join(strategy.get('confirmation_signals', []))}
**标签**: {', '.join(strategy['semantic_tags'])}
"""
                
                # 如果有股票信号，显示它们
                if signals:
                    strategy_explanation += f"**最近触发的股票** (最近3天):\n"
                    for signal in signals[:5]:
                        technical_data = self.get_stock_technical_data(signal['code'], signal['date'])
                        if technical_data:
                            tech_info = f"RSI:{technical_data.get('rsi_6', 0):.1f}, KDJ:{technical_data.get('kdjk', 0):.1f}, 价格:{technical_data.get('close', 0):.2f}"
                        else:
                            tech_info = "技术数据暂无"
                        strategy_explanation += f"  • {signal['code']} {signal['name']} ({signal['date']}) - {tech_info}\n"
                else:
                    strategy_explanation += "**最近触发的股票**: 暂无最近3天的触发信号\n"
                
                explanation_parts.append(strategy_explanation)
            
            final_explanation = f"""
**策略信号分析报告** - {datetime.now().strftime('%Y-%m-%d %H:%M')}

基于您的查询「{query}」，我找到了以下相关策略：

{chr(10).join(explanation_parts)}

**投资建议**:
1. 以上信号仅供参考，不构成投资建议
2. 请结合大盘走势和个股基本面进行综合判断
3. 建议控制仓位，设置止损位
4. 短线操作需密切关注市场变化

**风险提示**: 股市有风险，投资需谨慎！
            """
            
            return final_explanation
            
        except Exception as e:
            logging.error(f"解释策略信号失败: {e}")
            return f"解释过程中出现错误: {str(e)}"
    
    def analyze_market_with_gpt(self, user_id: str = None, days: int = 3) -> str:
        """
        使用GPT分析市场情绪
        Args:
            user_id: 用户ID（可选）
            days: 分析最近几天
        Returns:
            市场分析报告
        """
        if not self.client:
            # 如果没有GPT，使用基础分析
            return self.analyze_market_sentiment(days)
        
        try:
            # 1. 获取市场信号统计
            strategy_stats = {}
            total_signals = 0
            buy_signals = 0
            sell_signals = 0
            strong_signals = 0
            
            for strategy in self.rag_system.knowledge_base:
                strategy_name = strategy['strategy_name']
                signals = self.get_stock_signals(strategy_name, days)
                
                if signals:
                    count = len(signals)
                    strategy_stats[strategy['cn_name']] = count
                    total_signals += count
                    
                    if strategy['signal_type'] == 'buy':
                        buy_signals += count
                    elif strategy['signal_type'] == 'sell':
                        sell_signals += count
                    
                    if strategy['strength'] == 'strong':
                        strong_signals += count
            
            # 2. 构建策略分布
            sorted_strategies = sorted(strategy_stats.items(), key=lambda x: x[1], reverse=True)
            strategy_distribution = "\n".join([f"- {name}: {count}个信号" for name, count in sorted_strategies[:10]])
            
            # 3. 获取用户关注焦点（如果提供了用户ID）
            user_focus = "暂无用户历史"
            if user_id:
                user_context = self.rag_system.memory_manager.get_user_context(user_id, days=7)
                if user_context:
                    key_topics = []
                    for conv in user_context:
                        key_topics.extend(conv['user_query'].split()[:2])
                    from collections import Counter
                    top_topics = Counter(key_topics).most_common(5)
                    user_focus = "、".join([topic for topic, count in top_topics])
            
            # 4. 调用GPT生成市场分析
            prompt = self.prompt_templates['market_sentiment'].format(
                total_signals=total_signals,
                buy_signals=buy_signals,
                sell_signals=sell_signals,
                strong_signals=strong_signals,
                strategy_distribution=strategy_distribution,
                user_focus=user_focus
            )
            
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": "你是一个资深的市场分析师，擅长解读市场情绪和趋势，用通俗易懂的语言为投资者提供分析。"},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.5,
                max_tokens=1500
            )
            
            gpt_analysis = response.choices[0].message.content
            
            # 5. 添加数据来源
            final_analysis = f"""
**市场情绪分析报告** - {datetime.now().strftime('%Y-%m-%d')}

{gpt_analysis}

---
**数据统计**：
- 分析周期：最近{days}天
- 信号总数：{total_signals}
- 买入/卖出比：{buy_signals}/{sell_signals}
- 强势信号占比：{strong_signals/max(total_signals,1)*100:.1f}%

**更新时间**：{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
            """
            
            return final_analysis
            
        except Exception as e:
            logging.error(f"GPT市场分析失败: {e}")
            return self.analyze_market_sentiment(days)
    
    def analyze_market_sentiment(self, days: int = 3) -> str:
        """基础市场情绪分析（无GPT）"""
        try:
            strategy_stats = {}
            total_signals = 0
            buy_signals = 0
            sell_signals = 0
            strong_signals = 0
            
            for strategy in self.rag_system.knowledge_base:
                strategy_name = strategy['strategy_name']
                signals = self.get_stock_signals(strategy_name, days)
                
                if signals:
                    count = len(signals)
                    strategy_stats[strategy['cn_name']] = count
                    total_signals += count
                    
                    if strategy['signal_type'] == 'buy':
                        buy_signals += count
                    elif strategy['signal_type'] == 'sell':
                        sell_signals += count
                    
                    if strategy['strength'] == 'strong':
                        strong_signals += count
            
            market_analysis = f"""
**市场情绪分析报告** ({days}天内)

**信号统计**:
- 总信号数: {total_signals}
- 买入信号: {buy_signals}
- 卖出信号: {sell_signals}
- 强势信号: {strong_signals}

**热门策略**:
"""
            
            sorted_strategies = sorted(strategy_stats.items(), key=lambda x: x[1], reverse=True)
            for strategy_name, count in sorted_strategies[:5]:
                market_analysis += f"- {strategy_name}: {count}个信号\n"
            
            # 市场判断
            if buy_signals > sell_signals * 1.5:
                market_analysis += "\n**市场情绪**: 偏乐观，买入信号占优"
            elif sell_signals > buy_signals * 1.5:
                market_analysis += "\n**市场情绪**: 偏悲观，卖出信号占优"
            else:
                market_analysis += "\n**市场情绪**: 相对均衡，多空分歧"
            
            if strong_signals > total_signals * 0.3:
                market_analysis += "\n**信号质量**: 强势信号较多，趋势较为明确"
            else:
                market_analysis += "\n**信号质量**: 强势信号较少，趋势不够明确"
            
            market_analysis += f"""

**投资建议**:
1. 关注强势信号较多的策略
2. 结合大盘走势进行判断
3. 控制仓位，分散风险
4. 及时止盈止损

**风险提示**: 市场情绪变化较快，请谨慎操作！
            """
            
            return market_analysis
            
        except Exception as e:
            logging.error(f"分析市场情绪失败: {e}")
            return f"市场分析过程中出现错误: {str(e)}"
    
    def compare_strategies_with_gpt(self, user_id: str, strategy_names: List[str]) -> str:
        """
        使用GPT比较策略优劣
        Args:
            user_id: 用户ID
            strategy_names: 策略名称列表
        Returns:
            策略对比分析
        """
        if not self.client:
            return self.compare_strategies(strategy_names)
        
        try:
            # 1. 获取策略信息
            strategies_info = []
            for strategy_name in strategy_names:
                strategy = self.rag_system.get_strategy_by_name(strategy_name) # 从知识库获取策略
                if strategy:
                    signals = self.get_stock_signals(strategy_name, days=7) # 获取策略最近触发的股票
                    strategies_info.append({
                        'name': strategy['cn_name'], # 策略名称
                        'description': strategy['description'], # 策略描述
                        'signal_type': strategy['signal_type'], # 策略类型
                        'strength': strategy['strength'], # 策略强度
                        'performance': strategy['historical_performance'], # 策略历史表现
                        'risk': strategy['risk_warning'], # 策略风险提示
                        'recent_signals': len(signals) # 最近触发的信号数量
                    })
            
            if not strategies_info:
                return "未找到相关策略信息。"
            
            # 2. 获取用户偏好
            user_context = self.rag_system.memory_manager.get_user_context(user_id, days=7) # 获取用户历史对话
            user_preferences = self._analyze_user_preferences(user_context) # 分析用户偏好
            
            # 3. 构建GPT提示词
            strategies_info_text = json.dumps(strategies_info, ensure_ascii=False, indent=2)
            user_preferences_text = f"""
用户偏好分析：
- 查询次数：{user_preferences['total_queries']}
- 偏好策略类型：{user_preferences['preferred_type']}
- 风险偏好：{user_preferences['risk_preference']}
- 操作周期：{user_preferences['time_horizon']}
            """
            
            prompt = self.prompt_templates['strategy_comparison'].format(
                user_query="策略对比",
                strategies_info=strategies_info_text,
                user_preferences=user_preferences_text
            )
            
            # 4. 调用GPT
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": "你是一个专业的投资顾问，擅长根据用户的风险偏好和投资风格推荐合适的策略。"},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.5,
                max_tokens=1500
            )
            
            return response.choices[0].message.content
            
        except Exception as e:
            logging.error(f"GPT策略比较失败: {e}")
            return self.compare_strategies(strategy_names)
    
    def compare_strategies(self, strategy_names: List[str]) -> str:
        """基础策略比较（无GPT）"""
        try:
            strategies_info = []
            
            for strategy_name in strategy_names:
                strategy = self.rag_system.get_strategy_by_name(strategy_name)
                if strategy:
                    signals = self.get_stock_signals(strategy_name, days=7)
                    signal_count = len(signals)
                    
                    strategies_info.append({
                        'name': strategy['cn_name'],
                        'description': strategy['description'],
                        'signal_type': strategy['signal_type'],
                        'strength': strategy['strength'],
                        'performance': strategy['historical_performance'],
                        'recent_signals': signal_count
                    })
            
            if not strategies_info:
                return "未找到相关策略信息。"
            
            comparison = f"""
**策略对比分析**

"""
            
            for i, strategy in enumerate(strategies_info, 1):
                comparison += f"""
**{i}. {strategy['name']}**
- 信号类型: {strategy['signal_type']}
- 信号强度: {strategy['strength']}
- 策略描述: {strategy['description']}
- 历史表现: {strategy['performance']}
- 近期信号: {strategy['recent_signals']}个
"""
            
            best_strategy = max(strategies_info, key=lambda x: x['recent_signals'])
            comparison += f"""

**推荐策略**: {best_strategy['name']}
- 理由: 近期信号较多，市场活跃度高
- 建议: 可重点关注，但需结合市场环境

**选择建议**:
1. 新手投资者: 选择信号强度为"medium"的策略
2. 经验投资者: 可选择"strong"策略，但需控制风险
3. 保守投资者: 重点关注"buy"信号，避免"sell"信号

**风险提示**: 策略选择需结合个人风险承受能力！
            """
            
            return comparison
            
        except Exception as e:
            logging.error(f"比较策略失败: {e}")
            return f"策略比较过程中出现错误: {str(e)}"
    
    def _analyze_user_preferences(self, user_context: List[Dict]) -> Dict:
        """
        分析用户偏好
        Args:
            user_context: 用户历史对话
        Returns:
            用户偏好字典
        """
        if not user_context:
            return {
                'total_queries': 0,
                'preferred_type': 'unknown',
                'risk_preference': 'unknown',
                'time_horizon': 'unknown'
            }
        
        # 统计关键词
        buy_count = sum(1 for conv in user_context if '买入' in conv['user_query'] or 'buy' in conv['user_query'].lower())
        sell_count = sum(1 for conv in user_context if '卖出' in conv['user_query'] or 'sell' in conv['user_query'].lower())
        short_count = sum(1 for conv in user_context if '短线' in conv['user_query'])
        mid_count = sum(1 for conv in user_context if '中线' in conv['user_query'])
        
        # 判断偏好
        preferred_type = 'buy' if buy_count > sell_count else 'sell' if sell_count > buy_count else 'balanced'
        time_horizon = 'short' if short_count > mid_count else 'mid' if mid_count > short_count else 'flexible'
        risk_preference = 'conservative' if sell_count > buy_count else 'moderate'
        
        return {
            'total_queries': len(user_context),
            'preferred_type': preferred_type,
            'risk_preference': risk_preference,
            'time_horizon': time_horizon
        }
    
    def get_personalized_advice(self, user_id: str, query: str) -> str:
        """
        生成个性化投资建议
        Args:
            user_id: 用户ID
            query: 用户查询
        Returns:
            个性化建议
        """
        if not self.client:
            return self.explain_with_gpt(user_id, query, top_k=3)
        
        try:
            # 1. 获取用户画像
            user_context = self.rag_system.memory_manager.get_user_context(user_id, days=14)
            user_preferences = self._analyze_user_preferences(user_context)
            
            # 2. 获取推荐策略
            rag_result = self.rag_system.search_with_user_context(user_id, query, top_k=5)
            recommended_strategies = rag_result['search_results']
            
            # 3. 构建策略信息
            strategies_text = ""
            for strategy in recommended_strategies:
                strategies_text += f"- {strategy['cn_name']} ({strategy['signal_type']}-{strategy['strength']})\n"
            
            # 4. 调用GPT生成个性化建议
            prompt = self.prompt_templates['personalized_advice'].format(
                user_id=user_id,
                current_query=query,
                total_queries=user_preferences['total_queries'],
                preferred_strategies=user_preferences['preferred_type'],
                key_topics=', '.join(rag_result['context_summary'].get('key_topics', [])),
                risk_preference=user_preferences['risk_preference'],
                recommended_strategies=strategies_text
            )
            
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": "你是一个贴心的私人投资助手，擅长根据用户的投资风格和历史偏好给出个性化建议。"},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.6,
                max_tokens=1500
            )
            
            return response.choices[0].message.content
            
        except Exception as e:
            logging.error(f"生成个性化建议失败: {e}")
            return self.explain_with_gpt(user_id, query, top_k=3)


def main():
    """主函数 - 测试增强版LLM解释系统"""
    logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
    
    print("初始化增强版策略LLM解释系统...")
    
    try:
        # 初始化RAG系统
        rag_system = StrategyRAGSystem()
        
        # 初始化增强版LLM解释系统
        api_key = "your-openai-api-key"  # 替换为您的API密钥，或设为None使用基础功能
        explainer = EnhancedStrategyLLMExplainer(rag_system, api_key=api_key)
        
        # 测试用户ID
        test_user_id = "test_user_001"
        
        # 测试策略解释
        test_queries = [
            "底部反转形态",
            "MACD金叉策略",
            "超卖反弹"
        ]
        
        print("\n测试GPT增强策略解释功能...")
        for query in test_queries:
            print(f"\n{'='*80}")
            if api_key and api_key != "your-openai-api-key":
                explanation = explainer.explain_with_gpt(test_user_id, query)
            else:
                explanation = explainer.explain_strategy_signal(query)
            print(explanation)
        
        # 测试市场分析
        print(f"\n{'='*80}")
        print("测试市场情绪分析...")
        if api_key and api_key != "your-openai-api-key":
            market_analysis = explainer.analyze_market_with_gpt(test_user_id)
        else:
            market_analysis = explainer.analyze_market_sentiment()
        print(market_analysis)
        
        # 测试个性化建议
        print(f"\n{'='*80}")
        print("测试个性化建议...")
        if api_key and api_key != "your-openai-api-key":
            advice = explainer.get_personalized_advice(test_user_id, "推荐一个稳健的策略")
            print(advice)
        
        # 获取系统统计
        stats = rag_system.get_system_stats()
        print(f"\n系统统计: {stats}")
        
        print("\n增强版LLM解释系统测试完成！")
        print("下一步: 构建Gradio交互界面")
        
    except Exception as e:
        logging.error(f"LLM解释系统初始化失败: {e}")
        import traceback
        traceback.print_exc()


if __name__ == '__main__':
    main()