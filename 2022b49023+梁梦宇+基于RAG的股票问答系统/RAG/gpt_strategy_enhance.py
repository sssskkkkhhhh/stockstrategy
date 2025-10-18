"""
GPT增强策略生成器
使用GPT自动生成更多策略和语义描述
"""
import openai
import json
import logging
from typing import List, Dict, Any
import time

class GPTStrategyEnhancer:
    """GPT策略增强器"""
    
    def __init__(self, api_key: str, model: str = "gpt-4"):
        """
        初始化GPT增强器
        Args:
            api_key: OpenAI API密钥
            model: 使用的GPT模型
        """
        self.client = openai.OpenAI(api_key=api_key)
        self.model = model
        self.base_strategies = self._load_base_strategies()

    def _load_base_strategies(self) -> List[Dict]:
        """加载基础策略作为种子"""
        return [
            {
                'name': 'cn_stock_strategy_oversold_bounce',
                'cn_name': '超卖反弹策略',
                'signal_type': 'buy',
                'strength': 'medium',
                'description': 'RSI和KDJ同时处于超卖区域，预期反弹',
                'conditions': 'rsi_6 <= 30 AND rsi_6 >= 10 AND kdjk <= 25 AND kdjd <= 35 AND kdjj <= 20 AND cci <= -100 AND cci >= -200 AND wr_6 <= -80 AND wr_6 >= -90',
                'semantic_tags': ['超卖反弹', '技术指标', '短线', '反转']
            }
        ]

    def generate_more_strategies(self, count: int = 20) -> List[Dict]:
        """
        使用GPT生成更多策略
        Args:
            count: 要生成的策略数量
        Returns:
            生成的策略列表
        """
        prompt = f"""
        基于以下基础策略，生成{count}个新的股票交易策略。
        
        基础策略示例：
        {json.dumps(self.base_strategies[0], ensure_ascii=False, indent=2)}
        
        要求：
        1. 每个策略包含：name, cn_name, signal_type, strength, description, conditions, semantic_tags
        2. 策略类型要多样化：技术指标、K线形态、组合策略、市场环境策略
        3. 信号类型：buy, sell, both
        4. 强度：strong, medium, weak
        5. 语义标签要丰富，包含：技术分析、市场情绪、时间周期、风险等级等
        6. 触发条件要具体，使用技术指标字段名
        7. 描述要详细，包含适用场景和风险提示
        
        请以JSON数组格式返回，确保中文字符正确显示。
        """
        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": "你是一个专业的股票技术分析专家，擅长设计各种交易策略。"},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.7,
                max_tokens=4000
            )
            
            # 解析GPT返回的JSON
            content = response.choices[0].message.content
            strategies = json.loads(content)
            
            logging.info(f"GPT生成了 {len(strategies)} 个策略")
            return strategies
            
        except Exception as e:
            logging.error(f"GPT生成策略失败: {e}")
            return []
    
    def enhance_strategy_descriptions(self, strategies: List[Dict]) -> List[Dict]:
        """
        使用GPT增强策略描述
        Args:strategies: 原始策略列表
        Returns:增强后的策略列表
        """
        enhanced_strategies = []
        for strategy in strategies:
            prompt = f"""
            基于以下策略，生成更详细的描述。
            
            策略示例：
            {json.dumps(strategy, ensure_ascii=False, indent=2)}
            
            要求：
            要求生成：
            1. 详细的策略描述（200-300字）
            2. 适用场景说明
            3. 风险提示
            4. 历史表现预期
            5. 市场环境要求
            6. 确认信号列表
            7. 丰富的语义标签（至少8个）
            
            请以JSON格式返回，包含以下字段：
            - enhanced_description: 详细描述
            - usage_notes: 适用场景
            - risk_warning: 风险提示
            - historical_performance: 历史表现
            - market_conditions: 市场环境
            - confirmation_signals: 确认信号列表
            - enhanced_semantic_tags: 增强的语义标签
            """
            
            try:
                response = self.client.chat.completions.create(
                    model=self.model,
                    messages=[
                        {"role": "system", "content": "你是一个专业的股票技术分析专家，擅长详细解释交易策略。"},
                        {"role": "user", "content": prompt}
                    ],
                    temperature=0.5,
                    max_tokens=1000
                )
                
                content = response.choices[0].message.content
                enhancement = json.loads(content)
                
                # 合并原始策略和增强信息
                enhanced_strategy = {**strategy, **enhancement}
                enhanced_strategies.append(enhanced_strategy)
                
                # 避免API限制
                time.sleep(1)
                
            except Exception as e:
                logging.error(f"增强策略 {strategy.get('name', 'unknown')} 失败: {e}")
                enhanced_strategies.append(strategy)
        
        return enhanced_strategies

def generate_semantic_questions(self, strategies: List[Dict]) -> List[Dict]:
    """
    生成语义问答对（增强版）
    Args:
        strategies: 增强后的策略列表
    Returns:
        问答对列表
    """
    # 先让GPT理解策略结构
    structure_prompt = f"""
    请分析以下策略的结构和特点：
    
    策略示例：
    {json.dumps(strategies[0], ensure_ascii=False, indent=2)}
    
    请总结：
    1. 策略的基本结构
    2. 关键字段的含义
    3. 策略类型和特点
    """
    
    try:
        # 让GPT理解策略结构
        structure_response = self.client.chat.completions.create(
            model=self.model,
            messages=[
                {"role": "system", "content": "你是一个专业的股票技术分析专家，擅长分析策略结构。"},
                {"role": "user", "content": structure_prompt}
            ],
            temperature=0.3,
            max_tokens=500
        )
        
        structure_analysis = structure_response.choices[0].message.content
        
        # 基于理解生成问答对
        qa_prompt = f"""
        基于以下策略结构分析和策略列表，生成50个用户可能问的问题和对应的答案：
        
        策略结构分析：
        {structure_analysis}
        
        策略列表：
        {json.dumps(strategies, ensure_ascii=False, indent=2)}
        
        问题类型包括：
        1. 策略解释类
        2. 适用场景类
        3. 风险提示类
        4. 对比分析类
        5. 市场环境类
        6. 技术指标类
        7. K线形态类
        
        请以JSON数组格式返回，每个问答对包含：
        - question: 问题
        - answer: 答案
        - strategy_name: 相关策略名称
        - question_type: 问题类型
        - confidence: 答案置信度(1-10)
        """
        
        qa_response = self.client.chat.completions.create(
            model=self.model,
            messages=[
                {"role": "system", "content": "你是一个专业的股票投资顾问，擅长回答各种交易策略相关问题。"},
                {"role": "user", "content": qa_prompt}
            ],
            temperature=0.7,
            max_tokens=3000
        )
        
        content = qa_response.choices[0].message.content
        qa_pairs = json.loads(content)
        
        logging.info(f"生成了 {len(qa_pairs)} 个问答对")
        return qa_pairs
        
    except Exception as e:
        logging.error(f"生成问答对失败: {e}")
        return []
def main():
    """主函数"""
    logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
    
    # 配置GPT API
    api_key = "your-openai-api-key"  # 替换为您的API密钥
    enhancer = GPTStrategyEnhancer(api_key)
    
    print("开始使用GPT增强策略生成...")
    
    # 生成更多策略
    new_strategies = enhancer.generate_more_strategies(count=20)
    
    # 增强策略描述
    enhanced_strategies = enhancer.enhance_strategy_descriptions(new_strategies)
    
    # 生成问答对 （使用enhanced_strategies）
    qa_pairs = enhancer.generate_semantic_questions(enhanced_strategies)
    
    # 保存结果
    with open('gpt_enhanced_strategies.json', 'w', encoding='utf-8') as f:
        json.dump(enhanced_strategies, f, ensure_ascii=False, indent=2)
    
    with open('strategy_qa_pairs.json', 'w', encoding='utf-8') as f:
        json.dump(qa_pairs, f, ensure_ascii=False, indent=2)
    
    print(f"GPT增强完成！")
    print(f"生成了 {len(enhanced_strategies)} 个策略")
    print(f"生成了 {len(qa_pairs)} 个问答对")

if __name__ == '__main__':
    main()