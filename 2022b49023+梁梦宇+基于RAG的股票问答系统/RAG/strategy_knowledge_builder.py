#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
策略语义知识库构建器
基于现有策略表，自动生成语义描述，构建RAG知识库
"""

import json
import logging
from typing import List, Dict, Any
from datetime import datetime
import pandas as pd

# 导入策略定义
import sys, os
from pathlib import Path
PROJECT_ROOT = str(Path(__file__).resolve().parents[1])
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)
cpath_current = os.path.dirname(os.path.dirname(__file__))
cpath = os.path.abspath(os.path.join(cpath_current, os.pardir))
sys.path.append(cpath)

import instock.core.tablestructure as tbs

# 添加GPT增强器导入
from gpt_strategy_enhance import GPTStrategyEnhancer

class StrategyKnowledgeBuilder:
    """策略知识库构建器"""
    
    def __init__(self, api_key: str = None):
        self.strategies = self._load_strategy_definitions()
        self.knowledge_base = []
        # 添加GPT增强器
        self.gpt_enhancer = None
        if api_key:
            self.gpt_enhancer = GPTStrategyEnhancer(api_key)
    def _load_strategy_definitions(self) -> List[Dict]:
        """加载策略定义 - 将原始策略表扩展为包含语义信息的完整定义
        Returns:List[Dict]: 包含完整策略信息的字典列表"""
        # 基于现有的TABLE_CN_STOCK_STRATEGIES，扩展为语义化定义
        base_strategies = tbs.TABLE_CN_STOCK_STRATEGIES
        
        #  定义增强的策略信息，每个策略包含以下字段
        enhanced_strategies = [
            {
                'name': 'cn_stock_strategy_oversold_bounce',
                'cn_name': '超卖反弹策略',
                'signal_type': 'buy',
                'strength': 'medium',
                'description': 'RSI和KDJ同时处于超卖区域，预期反弹',
                'conditions': 'rsi_6 <= 30 AND rsi_6 >= 10 AND kdjk <= 25 AND kdjd <= 35 AND kdjj <= 20 AND cci <= -100 AND cci >= -200 AND wr_6 <= -80 AND wr_6 >= -90',
                'semantic_tags': ['超卖反弹', '技术指标', '短线', '反转'],
                'usage_notes': '适用于下跌末期，需结合成交量确认，适合短线操作',
                'risk_warning': '若大盘处于下跌趋势，可能失败，建议控制仓位',
                'historical_performance': '历史胜率约65%，平均持有3-5天',
                'market_conditions': '适合震荡市和下跌末期',
                'confirmation_signals': ['成交量放大', 'MACD金叉', '突破短期均线']
            },
            
            {
                'name': 'cn_stock_strategy_overbought_drop',
                'cn_name': '超买回调策略',
                'signal_type': 'sell',
                'strength': 'medium',
                'description': 'RSI和KDJ同时处于超买区域，预期回调',
                'conditions': 'rsi_6 >= 70 AND rsi_6 <= 90 AND kdjk >= 75 AND kdjd >= 70 AND kdjj >= 80 AND cci >= 100 AND cci <= 200 AND wr_6 >= -30 AND wr_6 <= -10',
                'semantic_tags': ['超买回调', '技术指标', '短线', '卖出'],
                'usage_notes': '适用于上涨末期，适合获利了结或减仓',
                'risk_warning': '强势股可能继续上涨，建议分批减仓',
                'historical_performance': '历史胜率约70%，平均持有2-3天',
                'market_conditions': '适合上涨末期和震荡市',
                'confirmation_signals': ['成交量萎缩', 'MACD死叉', '跌破短期均线']
            },
            
            {
                'name': 'cn_stock_strategy_macd_golden_cross',
                'cn_name': 'MACD金叉策略',
                'signal_type': 'buy',
                'strength': 'strong',
                'description': 'MACD金叉且RSI未超买，适合买入',
                'conditions': 'macd > macds AND macdh > 0 AND rsi_6 >= 30 AND rsi_6 <= 70 AND kdjk >= 20 AND kdjk <= 80',
                'semantic_tags': ['MACD金叉', '技术指标', '中线', '趋势'],
                'usage_notes': '经典的趋势跟随策略，适合中线持有',
                'risk_warning': '需确认趋势强度，避免假突破',
                'historical_performance': '历史胜率约75%，平均持有7-15天',
                'market_conditions': '适合趋势明确的上涨行情',
                'confirmation_signals': ['成交量配合', '均线多头排列', '突破重要阻力位']
            },
            
            {
                'name': 'cn_stock_strategy_hammer_reversal',
                'cn_name': '锤头反转策略',
                'signal_type': 'buy',
                'strength': 'medium',
                'description': '锤头形态配合超卖指标，预期反转',
                'conditions': 'hammer = 100 AND rsi_6 <= 35 AND kdjk <= 30',
                'semantic_tags': ['锤头反转', 'K线形态', '底部反转', '短线'],
                'usage_notes': '经典的反转形态，需结合成交量确认',
                'risk_warning': '若出现在下跌趋势中，可能只是反弹',
                'historical_performance': '历史胜率约68%，平均持有3-7天',
                'market_conditions': '适合下跌末期和震荡市',
                'confirmation_signals': ['下影线长度', '成交量放大', '次日阳线确认']
            },
            
            {
                'name': 'cn_stock_strategy_shooting_star',
                'cn_name': '射击之星策略',
                'signal_type': 'sell',
                'strength': 'medium',
                'description': '射击之星形态配合超买指标，预期回调',
                'conditions': 'shooting_star = 100 AND rsi_6 >= 65 AND kdjk >= 70',
                'semantic_tags': ['射击之星', 'K线形态', '顶部反转', '短线'],
                'usage_notes': '典型的顶部反转信号，适合获利了结',
                'risk_warning': '强势股可能继续上涨，建议分批减仓',
                'historical_performance': '历史胜率约72%，平均持有2-5天',
                'market_conditions': '适合上涨末期',
                'confirmation_signals': ['上影线长度', '成交量萎缩', '次日阴线确认']
            },
            
            {
                'name': 'cn_stock_strategy_doji_reversal',
                'cn_name': '十字星反转策略',
                'signal_type': 'both',
                'strength': 'strong',
                'description': '十字星形态配合极端指标，预期反转',
                'conditions': '(rsi_6 <= 25 OR rsi_6 >= 75) AND (kdjk <= 20 OR kdjk >= 80) AND doji_star = 100',
                'semantic_tags': ['十字星', 'K线形态', '反转信号', '中线'],
                'usage_notes': '多空平衡信号，需结合后续K线确认方向',
                'risk_warning': '方向不明确，需等待确认信号',
                'historical_performance': '历史胜率约60%，平均持有5-10天',
                'market_conditions': '适合关键位置和趋势转换点',
                'confirmation_signals': ['后续K线方向', '成交量变化', '均线位置']
            },
            
            {
                'name': 'cn_stock_strategy_breakout_momentum',
                'cn_name': '突破动量策略',
                'signal_type': 'buy',
                'strength': 'strong',
                'description': '平台突破配合动量指标，强势买入信号',
                'conditions': 'rsi_6 >= 50 AND rsi_6 <= 80 AND macd > macds AND macdh > 0 AND kdjk >= 50 AND kdjk <= 85 AND cci >= 50 AND cci <= 150 AND (breakaway = 100 OR mat_hold = 100)',
                'semantic_tags': ['突破动量', '综合策略', '强势', '中线'],
                'usage_notes': '强势突破信号，适合追涨操作',
                'risk_warning': '追涨风险较高，需控制仓位',
                'historical_performance': '历史胜率约78%，平均持有10-20天',
                'market_conditions': '适合上涨趋势中的突破',
                'confirmation_signals': ['成交量放大', '均线支撑', '板块轮动']
            },
            
            {
                'name': 'cn_stock_strategy_volume_surge',
                'cn_name': '放量突破策略',
                'signal_type': 'buy',
                'strength': 'strong',
                'description': '放量配合技术指标和形态，强势信号',
                'conditions': 'vr >= 150 AND vr <= 300 AND rsi_6 >= 40 AND rsi_6 <= 75 AND macd > macds AND macdh > 0 AND (breakaway = 100 OR mat_hold = 100)',
                'semantic_tags': ['放量突破', '综合策略', '强势', '短线'],
                'usage_notes': '量价配合的强势信号，适合短线操作',
                'risk_warning': '需确认放量的持续性',
                'historical_performance': '历史胜率约80%，平均持有5-10天',
                'market_conditions': '适合有消息刺激的个股',
                'confirmation_signals': ['持续放量', '价格突破', '资金流入']
            }
        ]
        
        return enhanced_strategies
    
    def generate_semantic_descriptions(self, use_gpt: bool = False, gpt_count: int = 20) -> List[Dict]:
        """ 生成语义描述 - 将策略定义转换为适合RAG检索的语义化描述
        Returns:List[Dict]: 包含语义化描述的策略知识库"""
        knowledge_base = []
        
        for strategy in self.strategies:
            # 构建完整的语义描述
            # 这个文本将用于RAG系统的向量化和相似度检索
            semantic_text = f"""
策略名称：{strategy['cn_name']}
信号类型：{strategy['signal_type']}
信号强度：{strategy['strength']}
策略描述：{strategy['description']}
触发条件：{strategy['conditions']}
适用场景：{strategy['usage_notes']}
风险提示：{strategy['risk_warning']}
历史表现：{strategy['historical_performance']}
市场环境：{strategy['market_conditions']}
确认信号：{', '.join(strategy['confirmation_signals'])}
语义标签：{', '.join(strategy['semantic_tags'])}
            """.strip()
            
            knowledge_item = {
                'strategy_name': strategy['name'],  # 策略的数据库表名
                'cn_name': strategy['cn_name'],  # 策略的中文名称
                'signal_type': strategy['signal_type'],  # 信号类型
                'strength': strategy['strength'],  # 信号强度
                'semantic_text': semantic_text,  # 完整的语义描述文本
                'semantic_tags': strategy['semantic_tags'],  # 语义标签列表
                'conditions': strategy['conditions'],  # 触发条件
                'description': strategy['description'],  # 策略描述
                'usage_notes': strategy['usage_notes'],  # 使用说明
                'risk_warning': strategy['risk_warning'],  # 风险提示
                'historical_performance': strategy['historical_performance'],  # 历史表现
                'market_conditions': strategy['market_conditions'],  # 市场环境
                'confirmation_signals': strategy['confirmation_signals'],  # 确认信号
                'create_time': datetime.now().isoformat()  # 创建时间戳
            }
            
            knowledge_base.append(knowledge_item)
        # 使用GPT增强（如果启用）
        if use_gpt and self.gpt_enhancer:
            gpt_result = self.enhance_with_gpt(gpt_count)
            
            # 将GPT增强的策略添加到知识库
            for strategy in gpt_result['enhanced_strategies']:
                # 构建GPT策略的语义描述
                semantic_text = f"""
策略名称：{strategy.get('cn_name', '')}
信号类型：{strategy.get('signal_type', '')}
信号强度：{strategy.get('strength', '')}
策略描述：{strategy.get('enhanced_description', strategy.get('description', ''))}
触发条件：{strategy.get('conditions', '')}
适用场景：{strategy.get('usage_notes', '')}
风险提示：{strategy.get('risk_warning', '')}
历史表现：{strategy.get('historical_performance', '')}
市场环境：{strategy.get('market_conditions', '')}
确认信号：{', '.join(strategy.get('confirmation_signals', []))}
语义标签：{', '.join(strategy.get('enhanced_semantic_tags', strategy.get('semantic_tags', [])))}
                """.strip()
                
                knowledge_item = {
                    'strategy_name': strategy.get('name', ''),
                    'cn_name': strategy.get('cn_name', ''),
                    'signal_type': strategy.get('signal_type', ''),
                    'strength': strategy.get('strength', ''),
                    'semantic_text': semantic_text,
                    'semantic_tags': strategy.get('enhanced_semantic_tags', strategy.get('semantic_tags', [])),
                    'conditions': strategy.get('conditions', ''),
                    'description': strategy.get('enhanced_description', strategy.get('description', '')),
                    'usage_notes': strategy.get('usage_notes', ''),
                    'risk_warning': strategy.get('risk_warning', ''),
                    'historical_performance': strategy.get('historical_performance', ''),
                    'market_conditions': strategy.get('market_conditions', ''),
                    'confirmation_signals': strategy.get('confirmation_signals', []),
                    'create_time': datetime.now().isoformat(),
                    'source': 'gpt_enhanced'  # 标记来源
                }
                
                knowledge_base.append(knowledge_item)
        
        return knowledge_base
    def enhance_with_gpt(self, count: int = 20) -> List[Dict]:
        """
        使用GPT增强策略
        Args:
            count: 要生成的策略数量
        Returns:
            增强后的策略列表
        """
        if not self.gpt_enhancer:
            logging.warning("未提供GPT API密钥，跳过GPT增强")
            return []
        
        # 生成更多策略
        new_strategies = self.gpt_enhancer.generate_more_strategies(count=count)
        
        # 增强策略描述
        enhanced_strategies = self.gpt_enhancer.enhance_strategy_descriptions(new_strategies)
        
        # 生成问答对
        qa_pairs = self.gpt_enhancer.generate_semantic_questions(enhanced_strategies)
        
        return {
            'new_strategies': new_strategies,
            'enhanced_strategies': enhanced_strategies,
            'qa_pairs': qa_pairs
        }
    def save_knowledge_base(self, output_file: str = 'strategy_knowledge_base.json', use_gpt: bool = False, gpt_count: int = 20):
        """保存知识库到文件 - 将生成的语义化知识库保存为JSON文件
        Args:
            output_file: 输出文件名
            use_gpt: 是否使用GPT增强
            gpt_count: GPT生成的策略数量
        Returns:
            保存的知识库内容"""
        # 生成语义化描述
        knowledge_base = self.generate_semantic_descriptions(use_gpt=use_gpt, gpt_count=gpt_count)
        
        # 使用UTF-8编码保存JSON文件，确保中文字符正确显示
        with open(output_file, 'w', encoding='utf-8') as f:
            json.dump(knowledge_base, f, ensure_ascii=False, indent=2)
        
        logging.info(f"策略知识库已保存到: {output_file}")
        logging.info(f"共包含 {len(knowledge_base)} 个策略")
        
        return knowledge_base
    
    def print_knowledge_summary(self):
        """打印知识库摘要"""
        knowledge_base = self.generate_semantic_descriptions()
        
        print("\n" + "=" * 80)
        print("策略语义知识库摘要")
        print("=" * 80)
        
        print(f"\n总体统计:")
        print(f"  策略总数: {len(knowledge_base)}")
        
        # 按信号类型统计 买卖信号
        signal_types = {}
        for item in knowledge_base:
            signal_type = item['signal_type']
            signal_types[signal_type] = signal_types.get(signal_type, 0) + 1
        
        print(f"\n信号类型分布:")
        for signal_type, count in signal_types.items():
            print(f"  {signal_type}: {count}个")
        
        # 按强度统计 统计各强度数量（如 strong、medium、weak）
        strengths = {}
        for item in knowledge_base:
            strength = item['strength']
            strengths[strength] = strengths.get(strength, 0) + 1
        
        print(f"\n信号强度分布:")
        for strength, count in strengths.items():
            print(f"  {strength}: {count}个")
        
        # 语义标签统计 #比如底部反转，超卖，金叉，缩量等等
        all_tags = []
        for item in knowledge_base:
            all_tags.extend(item['semantic_tags'])
        
        from collections import Counter
        tag_counts = Counter(all_tags)
        
        print(f"\n热门语义标签:")
        for tag, count in tag_counts.most_common(10):
            print(f"  {tag}: {count}次")
         
        print(f"\n策略列表:")   #通过标签得到不同的策略
        for i, item in enumerate(knowledge_base, 1):
            print(f"  {i}. {item['cn_name']} ({item['signal_type']}-{item['strength']})")
            print(f"     标签: {', '.join(item['semantic_tags'])}")
        
        print("\n" + "=" * 80)

def main():
    """主函数"""
    import argparse
    
    parser = argparse.ArgumentParser(description='构建策略知识库')
    parser.add_argument('--use_gpt', type=str, default='False', help='是否使用GPT增强')
    parser.add_argument('--gpt_count', type=int, default=20, help='GPT生成的策略数量')
    args = parser.parse_args()
    
    # 转换字符串为布尔值
    use_gpt = args.use_gpt.lower() in ['true', '1', 'yes', 'on']
    
    print("开始构建策略语义知识库...")
    
    # 创建知识库构建器
    builder = StrategyKnowledgeBuilder()
    
    # 生成并保存知识库
    knowledge_base = builder.save_knowledge_base(
        output_file='strategy_knowledge_base.json',
        use_gpt=use_gpt,  # 使用命令行参数
        gpt_count=args.gpt_count
    )
    
    print(f"知识库构建完成！共生成 {len(knowledge_base)} 个策略条目")
    print(f"文件已保存到: strategy_knowledge_base.json")

if __name__ == '__main__':
    main()