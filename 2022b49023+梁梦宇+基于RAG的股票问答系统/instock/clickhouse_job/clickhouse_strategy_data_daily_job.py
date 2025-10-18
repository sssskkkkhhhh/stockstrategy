#!/usr/local/bin/python3
# -*- coding: utf-8 -*-

"""
ClickHouse策略数据生成作业 - 基于技术指标和K线形态的智能策略引擎
完全基于ClickHouse数据表进行策略分析，为LLM问答提供依据

数据源：
1. cn_stock_indicators - 技术指标表（来自clickhouse_indicators_data_daily_job_mr.py）
2. cn_stock_pattern - K线形态表（来自clickhouse_klinepattern_data_daily_job_optimized.py）

策略类型：
1. 技术指标策略 - 基于RSI、KDJ、MACD等指标
2. K线形态策略 - 基于各种K线形态识别
3. 综合策略 - 技术指标+K线形态组合判断
"""

import logging
import pandas as pd
import os.path
import sys
import datetime
import numpy as np
import time
from collections import defaultdict
from typing import Dict, List, Tuple, Optional

# 禁用代理系统 - 策略作业不需要网络爬虫
import os
os.environ['DISABLE_PROXY'] = '1'

cpath_current = os.path.dirname(os.path.dirname(__file__))
cpath = os.path.abspath(os.path.join(cpath_current, os.pardir))
sys.path.append(cpath)

import instock.lib.run_template as runt
import instock.core.tablestructure as tbs
import instock.lib.database as mdb

__author__ = 'myh '
__date__ = '2023/3/10 '

# 配置常量
PROGRESS_REPORT_INTERVAL = 100  # 进度汇报间隔
MAX_ERROR_DISPLAY = 10  # 最大错误显示数量


class ClickHouseStrategyEngine:
    """基于ClickHouse数据表的智能策略引擎"""
    
    def __init__(self):
        self.strategies = self._define_strategies()
        self.error_count = 0
        
    def _define_strategies(self) -> List[Dict]:
        """
        定义策略规则 - 基于技术指标和K线形态
        
        Returns:
            List[Dict]: 策略定义列表
        """
        strategies = [
            # === 技术指标策略 ===
            {
                'name': 'cn_stock_strategy_oversold_bounce',
                'cn': '超卖反弹策略',
                'type': 'indicator',
                'description': 'RSI和KDJ同时处于超卖区域，预期反弹',
                'conditions': {
                    'indicator': """
                        `rsi_6` <= 30 AND `rsi_6` >= 10 AND
                        `kdjk` <= 25 AND `kdjd` <= 35 AND `kdjj` <= 20 AND
                        `cci` <= -100 AND `cci` >= -200 AND
                        `wr_6` <= -80 AND `wr_6` >= -90
                    """,
                    'pattern': None
                },
                'strength': 'medium',
                'signal_type': 'buy'
            },
            
            {
                'name': 'cn_stock_strategy_overbought_drop',
                'cn': '超买回调策略',
                'type': 'indicator',
                'description': 'RSI和KDJ同时处于超买区域，预期回调',
                'conditions': {
                    'indicator': """
                        `rsi_6` >= 70 AND `rsi_6` <= 90 AND
                        `kdjk` >= 75 AND `kdjd` >= 70 AND `kdjj` >= 80 AND
                        `cci` >= 100 AND `cci` <= 200 AND
                        `wr_6` >= -30 AND `wr_6` <= -10
                    """,
                    'pattern': None
                },
                'strength': 'medium',
                'signal_type': 'sell'
            },
            
            {
                'name': 'cn_stock_strategy_macd_golden_cross',
                'cn': 'MACD金叉策略',
                'type': 'indicator',
                'description': 'MACD金叉且RSI未超买，适合买入',
                'conditions': {
                    'indicator': """
                        `macd` > `macds` AND `macdh` > 0 AND
                        `rsi_6` >= 30 AND `rsi_6` <= 70 AND
                        `kdjk` >= 20 AND `kdjk` <= 80
                    """,
                    'pattern': None
                },
                'strength': 'strong',
                'signal_type': 'buy'
            },
            
            {
                'name': 'cn_stock_strategy_macd_death_cross',
                'cn': 'MACD死叉策略',
                'type': 'indicator',
                'description': 'MACD死叉且RSI未超卖，适合卖出',
                'conditions': {
                    'indicator': """
                        `macd` < `macds` AND `macdh` < 0 AND
                        `rsi_6` >= 30 AND `rsi_6` <= 70 AND
                        `kdjk` >= 20 AND `kdjk` <= 80
                    """,
                    'pattern': None
                },
                'strength': 'strong',
                'signal_type': 'sell'
            },
            
            # === K线形态策略 ===
            {
                'name': 'cn_stock_strategy_hammer_reversal',
                'cn': '锤头反转策略',
                'type': 'pattern',
                'description': '锤头形态配合超卖指标，预期反转',
                'conditions': {
                    'indicator': """
                        `rsi_6` <= 35 AND `kdjk` <= 30
                    """,
                    'pattern': """
                        `hammer` = 100 OR `hanging_man` = 100
                    """
                },
                'strength': 'medium',
                'signal_type': 'buy'
            },
            
            {
                'name': 'cn_stock_strategy_shooting_star',
                'cn': '射击之星策略',
                'type': 'pattern',
                'description': '射击之星形态配合超买指标，预期回调',
                'conditions': {
                    'indicator': """
                        `rsi_6` >= 65 AND `kdjk` >= 70
                    """,
                    'pattern': """
                        `shooting_star` = 100
                    """
                },
                'strength': 'medium',
                'signal_type': 'sell'
            },
            
            {
                'name': 'cn_stock_strategy_doji_reversal',
                'cn': '十字星反转策略',
                'type': 'pattern',
                'description': '十字星形态配合极端指标，预期反转',
                'conditions': {
                    'indicator': """
                        (`rsi_6` <= 25 OR `rsi_6` >= 75) AND
                        (`kdjk` <= 20 OR `kdjk` >= 80)
                    """,
                    'pattern': """
                        `doji_star` = 100 OR `evening_doji_star` = 100
                    """
                },
                'strength': 'strong',
                'signal_type': 'both'
            },
            
            # === 综合策略 ===
            {
                'name': 'cn_stock_strategy_breakout_momentum',
                'cn': '突破动量策略',
                'type': 'comprehensive',
                'description': '平台突破配合动量指标，强势买入信号',
                'conditions': {
                    'indicator': """
                        `rsi_6` >= 50 AND `rsi_6` <= 80 AND
                        `macd` > `macds` AND `macdh` > 0 AND
                        `kdjk` >= 50 AND `kdjk` <= 85 AND
                        `cci` >= 50 AND `cci` <= 150
                    """,
                    'pattern': """
                        `breakaway` = 100 OR `mat_hold` = 100 OR
                        `rising_falling_three` = 100
                    """
                },
                'strength': 'strong',
                'signal_type': 'buy'
            },
            
            {
                'name': 'cn_stock_strategy_consolidation_breakdown',
                'cn': '整理破位策略',
                'type': 'comprehensive',
                'description': '整理形态破位配合弱势指标，卖出信号',
                'conditions': {
                    'indicator': """
                        `rsi_6` <= 50 AND `rsi_6` >= 20 AND
                        `macd` < `macds` AND `macdh` < 0 AND
                        `kdjk` <= 50 AND `kdjk` >= 15 AND
                        `cci` <= -50 AND `cci` >= -150
                    """,
                    'pattern': """
                        `three_black_crows` = 100 OR `dark_cloud_cover` = 100 OR
                        `evening_doji_star` = 100
                    """
                },
                'strength': 'strong',
                'signal_type': 'sell'
            },
            
            {
                'name': 'cn_stock_strategy_volume_surge',
                'cn': '放量突破策略',
                'type': 'comprehensive',
                'description': '放量配合技术指标和形态，强势信号',
                'conditions': {
                    'indicator': """
                        `vr` >= 150 AND `vr` <= 300 AND
                        `rsi_6` >= 40 AND `rsi_6` <= 75 AND
                        `macd` > `macds` AND `macdh` > 0
                    """,
                    'pattern': """
                        `breakaway` = 100 OR `mat_hold` = 100
                    """
                },
                'strength': 'strong',
                'signal_type': 'buy'
            }
        ]
        
        return strategies
    
    def get_available_stocks(self, date: datetime.date) -> List[str]:
        """
        获取指定日期有数据的股票代码
    
    Args:
            date: 目标日期
    
    Returns:
            List[str]: 股票代码列表
        """
        try:
            date_str = date.strftime('%Y-%m-%d')
            
            # 从技术指标表获取有数据的股票
            sql = f"""
            SELECT DISTINCT code 
            FROM cn_stock_indicators 
            WHERE date = '{date_str}'
            ORDER BY code
            """
            
            result = mdb.executeSqlFetch(sql)
            if result:
                stock_codes = [row[0] for row in result]
                logging.info(f"从技术指标表获取到 {len(stock_codes)} 只股票")
                return stock_codes
            else:
                logging.warning(f"技术指标表中没有找到 {date_str} 的数据")
                return []
                
        except Exception as e:
            logging.error(f"获取股票代码失败: {e}")
            return []
    
    def get_stock_indicators(self, stock_codes: List[str], date: datetime.date) -> pd.DataFrame:
        """
        获取股票的技术指标数据
        
        Args:
            stock_codes: 股票代码列表
            date: 目标日期
            
        Returns:
            pd.DataFrame: 技术指标数据
        """
        try:
            date_str = date.strftime('%Y-%m-%d')
            codes_str = "', '".join(stock_codes)
            
            sql = f"""
            SELECT * 
            FROM cn_stock_indicators 
            WHERE date = '{date_str}' 
            AND code IN ('{codes_str}')
            ORDER BY code
            """
            
            result = mdb.executeSqlFetch(sql)
            if result:
                # 获取列名
                columns_sql = f"DESCRIBE cn_stock_indicators"
                columns_result = mdb.executeSqlFetch(columns_sql)
                columns = [row[0] for row in columns_result] if columns_result else []
                
                df = pd.DataFrame(result, columns=columns)
                logging.info(f"获取到 {len(df)} 只股票的技术指标数据")
                return df
            else:
                logging.warning(f"没有获取到技术指标数据")
                return pd.DataFrame()
                
        except Exception as e:
            logging.error(f"获取技术指标数据失败: {e}")
            return pd.DataFrame()
    
    def get_stock_patterns(self, stock_codes: List[str], date: datetime.date) -> pd.DataFrame:
        """
        获取股票的K线形态数据
        
        Args:
            stock_codes: 股票代码列表
            date: 目标日期
            
        Returns:
            pd.DataFrame: K线形态数据
        """
        try:
            date_str = date.strftime('%Y-%m-%d')
            codes_str = "', '".join(stock_codes)
            
            sql = f"""
            SELECT * 
            FROM cn_stock_pattern 
            WHERE date = '{date_str}' 
            AND code IN ('{codes_str}')
            ORDER BY code
            """
            
            result = mdb.executeSqlFetch(sql)
            if result:
                # 获取列名
                columns_sql = f"DESCRIBE cn_stock_pattern"
                columns_result = mdb.executeSqlFetch(columns_sql)
                columns = [row[0] for row in columns_result] if columns_result else []
                
                df = pd.DataFrame(result, columns=columns)
                logging.info(f"获取到 {len(df)} 只股票的K线形态数据")
                return df
            else:
                logging.warning(f"没有获取到K线形态数据")
                return pd.DataFrame()
                            
        except Exception as e:
            logging.error(f"获取K线形态数据失败: {e}")
            return pd.DataFrame()
    
    def evaluate_strategy(self, strategy: Dict, indicators_df: pd.DataFrame, patterns_df: pd.DataFrame) -> List[Dict]:
        """
        评估单个策略
        
        Args:
            strategy: 策略定义
            indicators_df: 技术指标数据
            patterns_df: K线形态数据
            
        Returns:
            List[Dict]: 符合条件的股票列表
        """
        try:
            matching_stocks = []
            
            # 合并数据
            if not indicators_df.empty and not patterns_df.empty:
                merged_df = pd.merge(indicators_df, patterns_df, on=['date', 'code', 'name'], how='inner')
            elif not indicators_df.empty:
                merged_df = indicators_df.copy()
            elif not patterns_df.empty:
                merged_df = patterns_df.copy()
            else:
                logging.warning(f"策略 {strategy['cn']} 没有可用数据")
                return []
            
            if merged_df.empty:
                return []
            
            # 构建条件
            conditions = []
            
            # 技术指标条件
            if strategy['conditions']['indicator']:
                indicator_condition = strategy['conditions']['indicator'].strip()
                if indicator_condition:
                    conditions.append(f"({indicator_condition})")
            
            # K线形态条件
            if strategy['conditions']['pattern']:
                pattern_condition = strategy['conditions']['pattern'].strip()
                if pattern_condition:
                    conditions.append(f"({pattern_condition})")
            
            if not conditions:
                logging.warning(f"策略 {strategy['cn']} 没有有效条件")
                return []
            
            # 组合条件
            full_condition = " AND ".join(conditions)
            
            # 执行筛选
            try:
                # 使用pandas的query方法进行筛选
                filtered_df = merged_df.query(full_condition)
                
                # 转换为结果格式
                for _, row in filtered_df.iterrows():
                    matching_stocks.append({
                        'date': row['date'],
                        'code': row['code'],
                        'name': row['name'],
                        'strategy_name': strategy['name'],
                        'strategy_cn': strategy['cn'],
                        'strategy_type': strategy['type'],
                        'signal_type': strategy['signal_type'],
                        'strength': strategy['strength'],
                        'description': strategy['description']
                    })
                
                logging.info(f"策略 {strategy['cn']}: {len(matching_stocks)}只股票符合条件")
                        
            except Exception as e:
                logging.error(f"策略 {strategy['cn']} 条件执行失败: {e}")
                logging.error(f"条件: {full_condition}")
                return []
            
            return matching_stocks
            
        except Exception as e:
            logging.error(f"评估策略 {strategy['cn']} 失败: {e}")
            return []
    
    def save_strategy_results(self, all_results: List[Dict], date: datetime.date) -> Tuple[int, int]:
        """
        保存策略结果到数据库
        
        Args:
                all_results: 所有策略结果
            date: 日期
        
        Returns:
                Tuple[int, int]: (保存成功的策略数, 总记录数)
        """
        try:
            if not all_results:
                logging.warning("没有策略结果需要保存")
                return 0, 0
            
            # 按策略分组
            strategy_groups = defaultdict(list)
            for result in all_results:
                strategy_groups[result['strategy_name']].append(result)
            
            saved_strategies = 0
            total_records = 0
            
            for strategy_name, results in strategy_groups.items():
                try:
                    # 检查表是否存在
                    if mdb.checkTableIsExist(strategy_name):
                    # 删除当天旧数据
                        del_sql = f"DELETE FROM `{strategy_name}` WHERE `date` = '{date}'"
                        mdb.executeSql(del_sql)
                        cols_type = None
                    else:
                        # 表不存在，设置表结构用于创建表
                        cols_type = tbs.get_field_types(tbs.TABLE_CN_STOCK_STRATEGIES[0]['columns'])
                        logging.info(f"表 {strategy_name} 不存在，将创建新表")
                    
                    # 准备数据
                    data_list = []
                    for result in results:
                        data_list.append({
                                'date': result['date'],
                                'code': result['code'],
                                'name': result['name']
                        })
                    
                        df = pd.DataFrame(data_list)
                
                        # 添加回测数据的空列
                    backtest_columns = tbs.TABLE_CN_STOCK_BACKTEST_DATA['columns']
                    for col in backtest_columns:
                        if 'FLOAT' in str(backtest_columns[col]['type']):
                            df[col] = 0.0
                        else:
                            df[col] = 0
                    
                    # 批量插入
                        mdb.insert_db_from_df(df, strategy_name, cols_type, False, "`date`,`code`")
                        logging.info(f"已保存到表 {strategy_name}")
                    saved_strategies += 1
                    total_records += len(results)
                
                except Exception as e:
                    logging.error(f"保存策略 {strategy_name} 失败: {e}")
    
                return saved_strategies, total_records

        except Exception as e:
            logging.error(f"保存策略结果失败: {e}")
            return 0, 0
    
    def generate_strategy_report(self, all_results: List[Dict], date: datetime.date) -> Dict:
        """
        生成策略分析报告，为LLM问答提供依据
        
        Args:
            all_results: 所有策略结果
            date: 日期
            
        Returns:
            Dict: 策略分析报告
        """
        try:
            if not all_results:
                return {
                    'date': date.strftime('%Y-%m-%d'),
                    'total_signals': 0,
                    'strategy_summary': {},
                    'signal_analysis': {},
                    'market_insights': []
                }
            
            # 按策略类型分组统计
            strategy_summary = defaultdict(lambda: {'count': 0, 'stocks': []})
            signal_analysis = defaultdict(int)
            
            for result in all_results:
                strategy_type = result['strategy_type']
                signal_type = result['signal_type']
                strength = result['strength']
                
                strategy_summary[strategy_type]['count'] += 1
                strategy_summary[strategy_type]['stocks'].append({
                    'code': result['code'],
                    'name': result['name'],
                    'strategy': result['strategy_cn'],
                    'signal': signal_type,
                    'strength': strength
                })
                
                signal_analysis[f"{signal_type}_{strength}"] += 1
            
            # 生成市场洞察
            market_insights = []
            
            # 买入信号分析
            buy_signals = [r for r in all_results if r['signal_type'] in ['buy', 'both']]
            sell_signals = [r for r in all_results if r['signal_type'] in ['sell', 'both']]
            
            if len(buy_signals) > len(sell_signals) * 1.5:
                market_insights.append("市场呈现买入信号占优，可能存在反弹机会")
            elif len(sell_signals) > len(buy_signals) * 1.5:
                market_insights.append("市场呈现卖出信号占优，建议谨慎操作")
            else:
                market_insights.append("市场信号相对均衡，建议精选个股")
            
            # 强势信号分析
            strong_signals = [r for r in all_results if r['strength'] == 'strong']
            if len(strong_signals) > len(all_results) * 0.3:
                market_insights.append("强势信号较多，市场趋势较为明确")
            
            # 技术指标vs形态分析
            indicator_signals = [r for r in all_results if r['strategy_type'] == 'indicator']
            pattern_signals = [r for r in all_results if r['strategy_type'] == 'pattern']
            comprehensive_signals = [r for r in all_results if r['strategy_type'] == 'comprehensive']
            
            if len(comprehensive_signals) > len(indicator_signals) and len(comprehensive_signals) > len(pattern_signals):
                market_insights.append("综合信号占优，技术面与形态面共振")
            
            report = {
                'date': date.strftime('%Y-%m-%d'),
                'total_signals': len(all_results),
                'strategy_summary': dict(strategy_summary),
                'signal_analysis': dict(signal_analysis),
                'market_insights': market_insights,
                'detailed_results': all_results
            }
            
            return report
            
        except Exception as e:
            logging.error(f"生成策略报告失败: {e}")
            return {}
    
    def run_strategies(self, date: Optional[datetime.date] = None, limit_stocks: Optional[int] = None) -> Dict:
        """
        运行策略引擎主函数
    
    Args:
        date: 处理日期，默认为今天
        limit_stocks: 限制处理的股票数量，None表示处理全部
            
        Returns:
            Dict: 策略分析报告
    """
        if date is None:
            date = datetime.date.today()
    
            logging.info("开始运行基于ClickHouse数据表的智能策略引擎")
            start_time = time.time()
    
        try:
            # 1. 获取股票代码列表
            logging.info("获取股票代码列表...")
            stock_codes = self.get_available_stocks(date)
            
            if not stock_codes:
                logging.error("未获取到任何股票代码")
                return {}
            
                # 限制股票数量（如果指定）
            if limit_stocks and limit_stocks > 0:
                stock_codes = stock_codes[:limit_stocks]
                logging.info(f"限制处理股票数量: {len(stock_codes)} 只")
            else:
                logging.info(f"处理全部股票: {len(stock_codes)} 只")
            
                # 2. 获取技术指标和K线形态数据
                logging.info("获取技术指标数据...")
                indicators_df = self.get_stock_indicators(stock_codes, date)
                
                logging.info("获取K线形态数据...")
                patterns_df = self.get_stock_patterns(stock_codes, date)
                
                if indicators_df.empty and patterns_df.empty:
                    logging.error("无法获取技术指标和K线形态数据")
                    return {}
                
                # 3. 执行策略评估
                logging.info(f"开始执行 {len(self.strategies)} 个策略...")
                all_results = []
                
                for i, strategy in enumerate(self.strategies):
                    try:
                        logging.info(f"执行策略 {i+1}/{len(self.strategies)}: {strategy['cn']}")
                        
                        results = self.evaluate_strategy(strategy, indicators_df, patterns_df)
                        all_results.extend(results)
                        
                        # 进度汇报
                        if (i + 1) % PROGRESS_REPORT_INTERVAL == 0 or (i + 1) == len(self.strategies):
                            elapsed = time.time() - start_time
                            logging.info(f"策略执行进度: {i+1}/{len(self.strategies)} "
                                f"({(i+1)/len(self.strategies)*100:.1f}%) "
                                f"耗时: {elapsed:.1f}s")
                        
                    except Exception as e:
                        logging.error(f"执行策略 {strategy['cn']} 失败: {e}")
                    continue
                
                # 4. 保存策略结果
                logging.info("保存策略结果...")
                saved_strategies, total_records = self.save_strategy_results(all_results, date)
                
                # 5. 生成策略分析报告
                logging.info("生成策略分析报告...")
                report = self.generate_strategy_report(all_results, date)
                
                # 6. 最终统计
                elapsed_time = time.time() - start_time
                logging.info("=" * 60)
                logging.info("智能策略引擎运行完成!")
                logging.info(f"处理统计:")
                logging.info(f"  目标股票数: {len(stock_codes)}")
                logging.info(f"  策略总数: {len(self.strategies)}")
                logging.info(f"  生成信号数: {len(all_results)}")
                logging.info(f"  保存策略数: {saved_strategies}")
                logging.info(f"  总耗时: {elapsed_time:.2f}秒")
                logging.info(f"  平均速度: {len(self.strategies)/elapsed_time:.1f}策略/秒" if elapsed_time > 0 else "  平均速度: N/A")
                logging.info("=" * 60)
                
                return report
            
        except Exception as e:
            logging.error(f"策略引擎运行失败: {e}")
            import traceback
            traceback.print_exc()
            return {}


def run_strategies_optimized(date: Optional[datetime.date] = None, limit_stocks: Optional[int] = None) -> Dict:
    """
    优化版策略运行函数 - 基于ClickHouse数据表
    
    Args:
        date: 处理日期，默认为今天
        limit_stocks: 限制处理的股票数量，None表示处理全部
        
    Returns:
        Dict: 策略分析报告
    """
    try:
        engine = ClickHouseStrategyEngine()
        return engine.run_strategies(date, limit_stocks)
    except Exception as e:
        logging.error(f"策略引擎初始化失败: {e}")
        return {}


def print_strategy_report(report: Dict):
    """
    打印策略分析报告
    
    Args:
        report: 策略分析报告
    """
    if not report:
        print("没有策略分析报告")
        return
    
    print("\n" + "=" * 80)
    print(f"📊 策略分析报告 - {report['date']}")
    print("=" * 80)
    
    print(f"\n📈 总体统计:")
    print(f"  总信号数: {report['total_signals']}")
    
    print(f"\n🎯 策略类型分布:")
    for strategy_type, data in report['strategy_summary'].items():
        print(f"  {strategy_type}: {data['count']}个信号")
    
    print(f"\n📊 信号强度分析:")
    for signal_key, count in report['signal_analysis'].items():
        signal_type, strength = signal_key.split('_', 1)
        print(f"  {signal_type}信号({strength}): {count}个")
    
    print(f"\n💡 市场洞察:")
    for insight in report['market_insights']:
        print(f"  • {insight}")
    
    print(f"\n🔍 详细信号列表:")
    if 'detailed_results' in report and report['detailed_results']:
        # 按策略分组显示
        strategy_groups = defaultdict(list)
        for result in report['detailed_results']:
            strategy_groups[result['strategy_cn']].append(result)
        
        for strategy_name, results in strategy_groups.items():
            print(f"\n  📋 {strategy_name} ({len(results)}个信号):")
            for result in results[:5]:  # 只显示前5个
                print(f"    • {result['code']} {result['name']} ({result['signal_type']}-{result['strength']})")
            if len(results) > 5:
                print(f"    ... 还有 {len(results) - 5} 个信号")
    
    print("\n" + "=" * 80)


def main():
    """主函数 - 使用基于ClickHouse数据表的智能策略引擎"""
    logging.basicConfig(
        level=logging.INFO, 
        format='%(asctime)s - %(levelname)s - %(message)s',
        handlers=[
            logging.StreamHandler(),
            logging.FileHandler('clickhouse_strategy.log', encoding='utf-8')
        ]
    )
    
    logging.info("启动基于ClickHouse数据表的智能策略引擎")
    
    report = run_strategies_optimized()
    
    if report:
        print_strategy_report(report)
        logging.info("策略引擎运行成功完成")
        sys.exit(0)
    else:
        logging.error("策略引擎运行失败")
        sys.exit(1)


def test_main():
    """测试模式主函数，处理少量股票进行测试"""
    logging.basicConfig(
        level=logging.INFO, 
        format='%(asctime)s - %(levelname)s - %(message)s'
    )
    
    try:
        test_date = datetime.date.today()
        logging.info(f"开始测试智能策略引擎，日期: {test_date}")
        
        # 限制只处理50只股票进行测试
        report = run_strategies_optimized(date=test_date, limit_stocks=50)
        
        if report:
            print_strategy_report(report)
            logging.info("测试运行成功完成")
        else:
            logging.error("测试运行失败")
            
    except Exception as e:
        logging.error(f"测试运行失败: {e}")
        import traceback
        traceback.print_exc()


def analyze_strategy_performance(date: Optional[datetime.date] = None):
    """
    分析策略性能 - 为LLM提供更详细的分析依据
    
    Args:
        date: 分析日期
    """
    if date is None:
        date = datetime.date.today()
    
    logging.info(f"开始分析策略性能，日期: {date}")
    
    try:
        # 运行策略引擎
        report = run_strategies_optimized(date)
        
        if not report:
            logging.error("无法获取策略分析报告")
            return
        
        # 生成LLM问答依据
        llm_context = {
            'analysis_date': report['date'],
            'market_summary': {
                'total_signals': report['total_signals'],
                'buy_signals': sum(1 for r in report['detailed_results'] if r['signal_type'] in ['buy', 'both']),
                'sell_signals': sum(1 for r in report['detailed_results'] if r['signal_type'] in ['sell', 'both']),
                'strong_signals': sum(1 for r in report['detailed_results'] if r['strength'] == 'strong'),
                'medium_signals': sum(1 for r in report['detailed_results'] if r['strength'] == 'medium'),
                'weak_signals': sum(1 for r in report['detailed_results'] if r['strength'] == 'weak')
            },
            'strategy_breakdown': report['strategy_summary'],
            'market_insights': report['market_insights'],
            'top_stocks': {
                'buy_candidates': [
                    {
                        'code': r['code'],
                        'name': r['name'],
                        'strategy': r['strategy_cn'],
                        'strength': r['strength'],
                        'reason': r['description']
                    }
                    for r in report['detailed_results'] 
                    if r['signal_type'] in ['buy', 'both']
                ][:10],  # 前10个买入候选
                'sell_candidates': [
                    {
                        'code': r['code'],
                        'name': r['name'],
                        'strategy': r['strategy_cn'],
                        'strength': r['strength'],
                        'reason': r['description']
                    }
                    for r in report['detailed_results'] 
                    if r['signal_type'] in ['sell', 'both']
                ][:10]  # 前10个卖出候选
            },
            'technical_analysis': {
                'indicator_signals': len([r for r in report['detailed_results'] if r['strategy_type'] == 'indicator']),
                'pattern_signals': len([r for r in report['detailed_results'] if r['strategy_type'] == 'pattern']),
                'comprehensive_signals': len([r for r in report['detailed_results'] if r['strategy_type'] == 'comprehensive'])
            }
        }
        
        # 保存LLM上下文到文件
        import json
        context_file = f"strategy_analysis_{date.strftime('%Y%m%d')}.json"
        with open(context_file, 'w', encoding='utf-8') as f:
            json.dump(llm_context, f, ensure_ascii=False, indent=2)
        
        logging.info(f"LLM分析上下文已保存到: {context_file}")
        
        # 打印分析摘要
        print("\n" + "=" * 80)
        print(f"🤖 LLM问答分析依据 - {date.strftime('%Y-%m-%d')}")
        print("=" * 80)
        
        print(f"\n📊 市场概况:")
        print(f"  总信号数: {llm_context['market_summary']['total_signals']}")
        print(f"  买入信号: {llm_context['market_summary']['buy_signals']}")
        print(f"  卖出信号: {llm_context['market_summary']['sell_signals']}")
        print(f"  强势信号: {llm_context['market_summary']['strong_signals']}")
        
        print(f"\n🎯 技术分析分布:")
        print(f"  技术指标信号: {llm_context['technical_analysis']['indicator_signals']}")
        print(f"  K线形态信号: {llm_context['technical_analysis']['pattern_signals']}")
        print(f"  综合策略信号: {llm_context['technical_analysis']['comprehensive_signals']}")
        
        print(f"\n💡 市场洞察:")
        for insight in llm_context['market_insights']:
            print(f"  • {insight}")
        
        print(f"\n�� 热门买入候选:")
        for i, stock in enumerate(llm_context['top_stocks']['buy_candidates'][:5], 1):
            print(f"  {i}. {stock['code']} {stock['name']} - {stock['strategy']} ({stock['strength']})")
        
        print(f"\n�� 热门卖出候选:")
        for i, stock in enumerate(llm_context['top_stocks']['sell_candidates'][:5], 1):
            print(f"  {i}. {stock['code']} {stock['name']} - {stock['strategy']} ({stock['strength']})")
        
        print(f"\n📄 详细分析文件: {context_file}")
        print("=" * 80)
        
        return llm_context
        
    except Exception as e:
        logging.error(f"策略性能分析失败: {e}")
        import traceback
        traceback.print_exc()
        return None


def generate_llm_qa_context(date: Optional[datetime.date] = None) -> str:
    """
    生成LLM问答的上下文文本
    
    Args:
        date: 分析日期
        
    Returns:
        str: LLM问答上下文
    """
    if date is None:
        date = datetime.date.today()
    
    try:
        # 运行策略分析
        llm_context = analyze_strategy_performance(date)
        
        if not llm_context:
            return "无法生成策略分析数据"
        
        # 构建问答上下文
        context = f"""
# 股票策略分析报告 - {llm_context['analysis_date']}

## 市场概况
- 总信号数: {llm_context['market_summary']['total_signals']}
- 买入信号: {llm_context['market_summary']['buy_signals']}
- 卖出信号: {llm_context['market_summary']['sell_signals']}
- 强势信号: {llm_context['market_summary']['strong_signals']}
- 中等信号: {llm_context['market_summary']['medium_signals']}
- 弱势信号: {llm_context['market_summary']['weak_signals']}

## 技术分析分布
- 技术指标信号: {llm_context['technical_analysis']['indicator_signals']}
- K线形态信号: {llm_context['technical_analysis']['pattern_signals']}
- 综合策略信号: {llm_context['technical_analysis']['comprehensive_signals']}

## 市场洞察
{chr(10).join(f"- {insight}" for insight in llm_context['market_insights'])}

## 热门买入候选股票
"""
        
        for i, stock in enumerate(llm_context['top_stocks']['buy_candidates'][:10], 1):
            context += f"{i}. {stock['code']} {stock['name']} - {stock['strategy']} ({stock['strength']}强度)\n"
            context += f"   理由: {stock['reason']}\n\n"
        
        context += "\n## 热门卖出候选股票\n"
        for i, stock in enumerate(llm_context['top_stocks']['sell_candidates'][:10], 1):
            context += f"{i}. {stock['code']} {stock['name']} - {stock['strategy']} ({stock['strength']}强度)\n"
            context += f"   理由: {stock['reason']}\n\n"
        
        context += f"""
## 策略类型详细分析
"""
        
        for strategy_type, data in llm_context['strategy_breakdown'].items():
            context += f"\n### {strategy_type}策略 ({data['count']}个信号)\n"
            for stock in data['stocks'][:5]:  # 只显示前5个
                context += f"- {stock['code']} {stock['name']} ({stock['signal']}-{stock['strength']})\n"
        
        context += f"""
---
*本报告基于技术指标表和K线形态表数据生成，为LLM问答提供依据*
*分析时间: {datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}*
"""
        
        return context
        
    except Exception as e:
        logging.error(f"生成LLM问答上下文失败: {e}")
        return f"生成分析报告时出错: {str(e)}"


# main函数入口
if __name__ == '__main__':
    import sys
    import argparse
    
    parser = argparse.ArgumentParser(description='ClickHouse智能策略引擎')
    parser.add_argument('--test', action='store_true', help='测试模式')
    parser.add_argument('--date', type=str, help='指定分析日期 (YYYY-MM-DD)')
    parser.add_argument('--limit', type=int, help='限制股票数量')
    parser.add_argument('--analyze', action='store_true', help='生成LLM分析报告')
    parser.add_argument('--context', action='store_true', help='生成LLM问答上下文')
    
    args = parser.parse_args()
    
    # 设置日期
    if args.date:
        try:
            year, month, day = args.date.split('-')
            target_date = datetime.date(int(year), int(month), int(day))
        except Exception as e:
            logging.error(f"日期格式错误: {e}")
            sys.exit(1)
    else:
        target_date = datetime.date.today()
    
    if args.test:
        test_main()
    elif args.analyze:
        analyze_strategy_performance(target_date)
    elif args.context:
        context = generate_llm_qa_context(target_date)
        print(context)
    else:
        main()