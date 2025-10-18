#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
市场环境判断模块
根据大盘指数和市场整体表现判断当前市场环境，调整买入点标准
"""

import pandas as pd
import numpy as np
import logging
from datetime import datetime, timedelta
import instock.lib.database as mdb
from instock.lib.clickhouse_data_provider import ClickHouseDataProvider

class MarketEnvironmentAnalyzer:
    """市场环境分析器"""
    
    def __init__(self):
        self.logger = logging.getLogger(__name__)
        self.data_provider = None
        
    def analyze_market_environment(self, date_str):
        """
        分析指定日期的市场环境
        
        Args:
            date_str: 分析日期 (YYYY-MM-DD)
            
        Returns:
            dict: {
                'environment': 'bull'|'bear'|'sideways',
                'strength': float (0-1),
                'buy_point_threshold': int,
                'description': str
            }
        """
        try:
            self.logger.info(f"开始分析 {date_str} 的市场环境...")
            
            # 直接使用市场广度数据进行分析（基于技术指标）
            market_breadth = self._analyze_market_breadth(date_str)
            
            # 如果有足够的技术指标数据，直接基于技术指标判断
            if market_breadth['total_stocks'] > 0:
                # 基于技术指标的简化趋势分析
                market_trend = self._analyze_trend_from_indicators(market_breadth)
                
                # 综合判断市场环境
                environment = self._determine_market_environment(market_trend, market_breadth)
                
                self.logger.info(f"市场环境分析完成: {environment}")
                return environment
            else:
                self.logger.warning(f"无法获取 {date_str} 的技术指标数据，使用默认环境")
                return self._get_default_environment()
            
        except Exception as e:
            self.logger.error(f"市场环境分析失败: {e}")
            return self._get_default_environment()
            
    def _analyze_market_breadth(self, date_str):
        """分析市场广度（基于技术指标统计）"""
        try:
            # 从技术指标表统计市场整体状况
            table_name = 'cn_stock_indicators'
            
            # 使用现有技术指标来判断市场广度
            sql = f"""
            SELECT 
                COUNT(*) as total_stocks,
                -- 基于MACD金叉数量
                SUM(CASE WHEN macd10 > 0 AND macds10 > 0 AND macd10 > macds10 THEN 1 ELSE 0 END) as macd_bullish,
                -- 基于RSI超买超卖
                SUM(CASE WHEN rsi_6 > 70 THEN 1 ELSE 0 END) as rsi_overbought,
                SUM(CASE WHEN rsi_6 < 30 THEN 1 ELSE 0 END) as rsi_oversold,
                -- 基于均线多头排列
                SUM(CASE WHEN ma5 > ma10 AND ma10 > ma20 AND ma20 > ma30  THEN 1 ELSE 0 END) as ma_bullish,
                -- 基于KDJ金叉
                SUM(CASE WHEN kdjk > kdjd AND kdjk > 20 AND kdjd > 20 THEN 1 ELSE 0 END) as kdj_bullish,
                -- 基于BOLL位置判断
                SUM(CASE WHEN close > boll_ub THEN 1 ELSE 0 END) as above_boll_upper,
                SUM(CASE WHEN close < boll_lb THEN 1 ELSE 0 END) as below_boll_lower,
                -- 平均RSI值作为市场整体强弱
                AVG(rsi_6) as avg_rsi,
                AVG(rsi_12) as avg_rsi_12
            FROM {table_name} 
            WHERE date = '{date_str}' 
            AND macd10 IS NOT NULL 
            AND rsi_6 IS NOT NULL 
            AND ma5 IS NOT NULL
            """
            
            result = mdb.executeSqlFetch(sql)
            
            if result and result[0][0] > 0:
                (total, macd_bullish, rsi_overbought, rsi_oversold, ma_bullish, 
                 kdj_bullish, above_boll_upper, below_boll_lower, avg_rsi, avg_rsi_12) = result[0]
                
                # 计算各种比率，确保类型转换
                macd_bullish_ratio = float(macd_bullish) / float(total) if total > 0 else 0
                ma_bullish_ratio = float(ma_bullish) / float(total) if total > 0 else 0
                kdj_bullish_ratio = float(kdj_bullish) / float(total) if total > 0 else 0
                
                # 综合判断市场强弱
                bullish_signals = macd_bullish_ratio + ma_bullish_ratio + kdj_bullish_ratio
                market_strength = bullish_signals / 3.0  # 标准化到0-1
                
                # 基于RSI判断市场情绪，确保类型转换
                market_sentiment = 'neutral'
                avg_rsi_float = float(avg_rsi) if avg_rsi is not None else 50
                if avg_rsi_float > 60:
                    market_sentiment = 'bullish'
                elif avg_rsi_float < 40:
                    market_sentiment = 'bearish'
                
                return {
                    'total_stocks': total,
                    'up_ratio': market_strength,  # 用综合强度替代涨跌比例
                    'strong_up_ratio': macd_bullish_ratio,
                    'avg_change': (avg_rsi_float - 50) / 10,  # RSI转换为类似涨跌幅的指标
                    'market_sentiment': market_sentiment,
                    'macd_bullish_ratio': macd_bullish_ratio,
                    'ma_bullish_ratio': ma_bullish_ratio,
                    'kdj_bullish_ratio': kdj_bullish_ratio,
                    'avg_rsi': avg_rsi_float,
                    'rsi_overbought_ratio': float(rsi_overbought) / float(total) if total > 0 else 0,
                    'rsi_oversold_ratio': float(rsi_oversold) / float(total) if total > 0 else 0
                }
            else:
                self.logger.warning(f"无法获取 {date_str} 的市场技术指标数据")
                return self._get_default_market_breadth()
                
        except Exception as e:
            self.logger.error(f"分析市场广度失败: {e}")
            return self._get_default_market_breadth()
    
    def _get_default_market_breadth(self):
        """获取默认市场广度数据"""
        return {
            'total_stocks': 0,
            'up_ratio': 0.5,
            'strong_up_ratio': 0.1,
            'avg_change': 0,
            'market_sentiment': 'neutral',
            'macd_bullish_ratio': 0.3,
            'ma_bullish_ratio': 0.3,
            'kdj_bullish_ratio': 0.3,
            'avg_rsi': 50,
            'rsi_overbought_ratio': 0.1,
            'rsi_oversold_ratio': 0.1
        }
    
    def _analyze_trend_from_indicators(self, market_breadth):
        """基于技术指标分析市场趋势"""
        try:
            # 综合各技术指标判断趋势
            macd_ratio = market_breadth.get('macd_bullish_ratio', 0)
            ma_ratio = market_breadth.get('ma_bullish_ratio', 0) 
            kdj_ratio = market_breadth.get('kdj_bullish_ratio', 0)
            avg_rsi = market_breadth.get('avg_rsi', 50)
            
            # 计算综合得分
            trend_score = 0
            
            # MACD多头比例贡献
            if macd_ratio > 0.6:
                trend_score += 3
            elif macd_ratio > 0.4:
                trend_score += 1
            elif macd_ratio < 0.3:
                trend_score -= 2
                
            # 均线多头比例贡献
            if ma_ratio > 0.6:
                trend_score += 3
            elif ma_ratio > 0.4:
                trend_score += 1
            elif ma_ratio < 0.3:
                trend_score -= 2
                
            # KDJ贡献
            if kdj_ratio > 0.5:
                trend_score += 2
            elif kdj_ratio < 0.3:
                trend_score -= 1
                
            # RSI贡献
            if avg_rsi > 60:
                trend_score += 2
            elif avg_rsi > 50:
                trend_score += 1
            elif avg_rsi < 40:
                trend_score -= 2
            elif avg_rsi < 50:
                trend_score -= 1
            
            # 判断趋势方向
            if trend_score >= 4:
                trend = 'bull'
            elif trend_score <= -4:
                trend = 'bear'
            else:
                trend = 'sideways'
                
            # 计算强度
            strength = min(abs(trend_score) / 8.0, 1.0)
            
            return {
                'trend': trend,
                'strength': strength,
                'trend_score': trend_score,
                'macd_ratio': macd_ratio,
                'ma_ratio': ma_ratio,
                'kdj_ratio': kdj_ratio,
                'avg_rsi': avg_rsi
            }
            
        except Exception as e:
            self.logger.error(f"基于指标分析趋势失败: {e}")
            return {'trend': 'sideways', 'strength': 0.5}
            
    def _determine_market_environment(self, market_trend, market_breadth):
        """综合判断市场环境"""
        try:
            trend = market_trend['trend']
            trend_strength = market_trend['strength']
            up_ratio = market_breadth['up_ratio']
            avg_rsi = market_breadth['avg_rsi']
            market_sentiment = market_breadth['market_sentiment']
            
            # 综合评分 - 使用技术指标优化判断
            if (trend == 'bull' and up_ratio > 0.6 and avg_rsi > 55) or market_sentiment == 'bullish':
                environment = 'bull'
                strength = min(trend_strength + 0.2, 1.0)
                buy_threshold = 70  # 牛市降低买入标准
                description = f"牛市环境，积极买入 (RSI:{avg_rsi:.1f})"
                
            elif (trend == 'bear' and up_ratio < 0.4 and avg_rsi < 45) or market_sentiment == 'bearish':
                environment = 'bear'  
                strength = min(trend_strength + 0.2, 1.0)
                buy_threshold = 110  # 熊市提高买入标准
                description = f"熊市环境，谨慎买入 (RSI:{avg_rsi:.1f})"
                
            else:
                environment = 'sideways'
                strength = 0.5
                buy_threshold = 90  # 震荡市标准买入门槛
                description = f"震荡市环境，精选买入 (RSI:{avg_rsi:.1f})"
                
            return {
                'environment': environment,
                'strength': strength,
                'buy_point_threshold': buy_threshold,
                'description': description,
                'market_trend': market_trend,
                'market_breadth': market_breadth
            }
            
        except Exception as e:
            self.logger.error(f"判断市场环境失败: {e}")
            return self._get_default_environment()
            
    def _get_default_environment(self):
        """获取默认市场环境"""
        return {
            'environment': 'sideways',
            'strength': 0.5,
            'buy_point_threshold': 90,
            'description': "无法判断市场环境，使用默认标准",
            'market_trend': {'trend': 'sideways', 'strength': 0.5},
            'market_breadth': self._get_default_market_breadth()
        }
        
    def __del__(self):
        """析构函数"""
        if hasattr(self, 'data_provider') and self.data_provider:
            try:
                self.data_provider.close()
            except:
                pass
            
