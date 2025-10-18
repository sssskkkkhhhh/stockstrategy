#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
买入点识别模块 - 均线纠缠突破回调策略 + 自适应市场环境
重点识别：前期均线纠缠 + 涨停突破 + 回调买入机会
根据市场环境自动调整买入点标准
"""

import pandas as pd
import numpy as np
import logging
import instock.lib.database as mdb
from instock.core.pattern.market_environment import MarketEnvironmentAnalyzer

def get_technical_indicators_from_db(code, date):
    """
    从数据库获取技术指标数据
    
    Args:
        code: 股票代码
        date: 计算日期
    
    Returns:
        dict: 技术指标数据
    """
    try:
        table_name = 'cn_stock_indicators'
        
        # 查询技术指标数据
        sql = f"""
        SELECT * FROM {table_name} 
        WHERE code = '{code}' AND date = '{date}'
        """
        
        result = mdb.executeSqlFetch(sql)
        
        if result:
            # 获取列名
            columns_sql = f"DESCRIBE {table_name}"
            columns_result = mdb.executeSqlFetch(columns_sql)
            column_names = [col[0] for col in columns_result]
            
            # 转换为字典
            indicators = {}
            for i, col_name in enumerate(column_names):
                if i < len(result[0]):
                    indicators[col_name] = result[0][i]
            
            # 字段映射：将数据库中的字段映射到标准字段名
            field_mapping = {
                # MACD字段映射 - 使用实际存在的字段
                'macd': ['macd', 'macd10', 'macd5', 'macd20', 'macd30'],
                'macds': ['macds', 'macds10', 'macds5', 'macds20', 'macds30'],
                'macdh': ['macdh', 'macdh10', 'macdh5', 'macdh20', 'macdh30'],
                
                # KDJ字段映射
                'kdjk': ['kdjk', 'kdj_k', 'k'],
                'kdjd': ['kdjd', 'kdj_d', 'd'],
                'kdjj': ['kdjj', 'kdj_j', 'j'],
                
                # RSI字段映射
                'rsi': ['rsi', 'rsi_14', 'rsi14', 'rsi_6', 'rsi_12', 'rsi_24'],
                
                # 布林带字段映射
                'boll_ub': ['boll_ub', 'boll_upper', 'upper'],
                'boll_lb': ['boll_lb', 'boll_lower', 'lower'],
                'boll': ['boll', 'boll_mid', 'middle'],
                
                # ROC字段映射
                'roc': ['roc', 'roc_5'],
                'rocma': ['rocma', 'roc_10'],
                'rocema': ['rocema', 'roc_20'],
                
                # MA字段映射 - 添加MA字段映射
                'ma5': ['ma5'],
                'ma10': ['ma10'], 
                'ma20': ['ma20'],
                'ma30': ['ma30'],
                'ma60': ['ma60']
            }
            
            # 应用字段映射
            mapped_indicators = {}
            for standard_name, possible_names in field_mapping.items():
                value = None
                for possible_name in possible_names:
                    if possible_name in indicators and indicators[possible_name] is not None:
                        value = indicators[possible_name]
                        break
                mapped_indicators[standard_name] = value
            
            # 保留原有字段
            mapped_indicators.update(indicators)
            
            return mapped_indicators
        
        return None
        
    except Exception as e:
        logging.error(f"获取技术指标失败: {e}")
        return None

def analyze_buy_point_patterns_with_code(stock_data, stock_code, columns, date=None):
    """
    分析买入点形态 - 均线纠缠突破回调策略 + 自适应市场环境
    
    Args:
        stock_data: 股票历史数据DataFrame
        stock_code: 股票代码
        columns: 形态识别列定义
        date: 计算日期
    
    Returns:
        DataFrame: 买入点分析结果
    """
    try:
        if stock_data is None or stock_code is None:
            return None
        
        # 1. 分析市场环境并获取动态买入标准
        market_analyzer = MarketEnvironmentAnalyzer()
        market_env = market_analyzer.analyze_market_environment(date)
        adaptive_threshold = market_env['buy_point_threshold']
        
        logging.info(f"市场环境: {market_env['description']}, 买入标准: {adaptive_threshold}分")
        
        # 2. 从数据库获取技术指标
        indicators = get_technical_indicators_from_db(stock_code, date)
        
        if not indicators:
            logging.warning(f"股票 {stock_code} 没有技术指标数据")
            return None
        
        # 获取最新K线数据
        if len(stock_data) == 0:
            return None
        latest = stock_data.iloc[-1]
        current_price = latest.get('close', 0)
        
        # ========== 1. 前期均线纠缠分析 (35分) ==========
        ma_tangle_score = 0
        ma_tangle_desc = ""
        
        # 获取MA数据
        ma5 = indicators.get('ma5')
        ma10 = indicators.get('ma10')
        ma20 = indicators.get('ma20')
        ma30 = indicators.get('ma30')
        ma60 = indicators.get('ma60')
        
        if all(v is not None for v in [ma5, ma10, ma20, ma30, ma60, current_price]):
            # 计算均线纠缠度（标准差/均值）
            ma_values = [ma5, ma10, ma20, ma30, ma60]
            ma_mean = sum(ma_values) / len(ma_values)
            ma_std = (sum((x - ma_mean) ** 2 for x in ma_values) / len(ma_values)) ** 0.5
            
            # 更严格的均线纠缠判断：需要真正的密集纠缠
            if ma_mean > 0:
                tangle_ratio = ma_std / ma_mean
                
                # 计算均线间最大差异
                ma_max_diff = (max(ma_values) - min(ma_values)) / ma_mean
                
                # 更严格的纠缠标准：不仅要标准差小，还要均线间差异小
                if tangle_ratio <= 0.015 and ma_max_diff <= 0.05:  # 真正的极度纠缠
                    ma_tangle_score += 35
                    ma_tangle_desc = f"均线极度纠缠(差异{ma_max_diff:.1%})"
                elif tangle_ratio <= 0.025 and ma_max_diff <= 0.08:  # 明显纠缠
                    ma_tangle_score += 25
                    ma_tangle_desc = f"均线明显纠缠(差异{ma_max_diff:.1%})"
                elif tangle_ratio <= 0.04 and ma_max_diff <= 0.12:  # 轻微纠缠
                    ma_tangle_score += 15
                    ma_tangle_desc = f"均线轻微纠缠(差异{ma_max_diff:.1%})"
                else:
                    ma_tangle_score += 0  # 不符合纠缠条件，不给分
                    ma_tangle_desc = f"均线发散(差异{ma_max_diff:.1%})"
        
        # ========== 2. 突破信号分析 (30分) ==========
        breakout_score = 0
        breakout_desc = ""
        
        # 检查是否突破均线纠缠区域
        if len(stock_data) >= 10:
            # 获取最近10天数据分析突破
            recent_data = stock_data.tail(10).copy()
            recent_data['pct_change'] = recent_data['close'].pct_change() * 100
            
            # 当日涨幅
            today_change = recent_data['pct_change'].iloc[-1] if not recent_data['pct_change'].empty else 0
            
            # 更严格的突破判断：需要真正有效的突破
            if today_change >= 9.8:  # 涨停突破
                # 检查是否真正突破均线束缚
                if current_price > max(ma5, ma10, ma20, ma30):  # 突破所有主要均线
                    breakout_score += 30
                    breakout_desc = f"涨停有效突破{today_change:.1f}%"
                else:
                    breakout_score += 15  # 涨停但未有效突破
                    breakout_desc = f"涨停未突破均线{today_change:.1f}%"
                    
            elif today_change >= 7.0:  # 大涨突破
                if current_price > max(ma10, ma20, ma30):  # 突破主要均线
                    breakout_score += 25
                    breakout_desc = f"大涨有效突破{today_change:.1f}%"
                else:
                    breakout_score += 10
                    breakout_desc = f"大涨未突破{today_change:.1f}%"
                    
            elif today_change >= 5.0:  # 中等突破
                if current_price > ma20:  # 至少突破20日均线
                    breakout_score += 15
                    breakout_desc = f"中等突破{today_change:.1f}%"
                else:
                    breakout_score += 5
                    breakout_desc = f"小幅上涨{today_change:.1f}%"
                    
            else:
                breakout_score += 0
                breakout_desc = "无明显突破"
        
        # ========== 3. 回调与买入时机分析 (25分) ==========
        pullback_score = 0
        pullback_desc = ""

        # 优先判断是否为突破日买入点
        if breakout_score >= 20:  # A strong breakout occurred today
            pullback_score += 25
            pullback_desc = "突破日当天买入"
        else:
            # 如果今天不是突破日，则判断是否为回调买入点
            if len(stock_data) >= 5:
                recent_5_data = stock_data.tail(5).copy()
                recent_5_data['pct_change'] = recent_5_data['pct_change'] if 'pct_change' in recent_5_data.columns else recent_5_data['close'].pct_change() * 100
                
                # 获取最近几天的涨跌幅
                recent_changes = recent_5_data['pct_change'].dropna().tolist()
                
                if len(recent_changes) >= 3:
                    today_change = recent_changes[-1]
                    
                    # 理想的回调买入信号
                    if -3.0 <= today_change <= 1.0:  # 今天小幅回调或横盘
                        if any(change >= 5.0 for change in recent_changes[:-1]):  # 前几天有大涨
                            pullback_score += 25
                            pullback_desc = "突破后回调买入"
                        elif any(change >= 2.0 for change in recent_changes[:-1]):  # 前几天有上涨
                            pullback_score += 15
                            pullback_desc = "上涨后回调整理"
                        else:
                            pullback_score += 5
                            pullback_desc = "横盘整理"
                            
                    elif -5.0 <= today_change < -3.0:  # 稍大幅回调
                        if any(change >= 7.0 for change in recent_changes[:-1]):  # 前几天有大涨
                            pullback_score += 20
                            pullback_desc = "大涨后深度回调"
                        else:
                            pullback_score += 10
                            pullback_desc = "深度回调"
                            
                    elif today_change > 1.0:  # 今天继续上涨 (但不是突破日)
                        pullback_score += 5
                        pullback_desc = "继续上涨中"
                        
                    else:  # 大幅下跌
                        pullback_score += 0
                        pullback_desc = "回调过度"
        
        # ========== 4. 技术指标确认 (30分) ==========
        tech_confirm_score = 0
        tech_confirm_desc = ""
        
        # MACD确认 - 通过字段映射自动获取
        macd = indicators.get('macd')
        macds = indicators.get('macds') 
        macdh = indicators.get('macdh')
        
        if all(v is not None for v in [macd, macds, macdh]):
            if macd > macds and macdh > 0:  # MACD金叉且柱状线为正
                tech_confirm_score += 10
                tech_confirm_desc = "MACD金叉确认"
            elif macd > macds:  # MACD金叉
                tech_confirm_score += 8
                tech_confirm_desc = "MACD金叉"
            elif macdh > 0:  # 柱状线转正
                tech_confirm_score += 5
                tech_confirm_desc = "MACD柱状线转正"
        
        # KDJ确认 - 鼓励在低位金叉买入
        kdjk = indicators.get('kdjk')
        kdjd = indicators.get('kdjd')
        if kdjk is not None and kdjd is not None:
            if kdjk > kdjd:  # KDJ金叉
                if kdjk < 30:  # 低位金叉
                    tech_confirm_score += 10
                    tech_confirm_desc += "+KDJ低位金叉"
                elif kdjk < 50:  # 中低位金叉
                    tech_confirm_score += 8
                    tech_confirm_desc += "+KDJ中低位金叉"
                elif kdjk < 80:  # 中高位金叉
                    tech_confirm_score += 5
                    tech_confirm_desc += "+KDJ中高位金叉"
                else:  # 超买区金叉
                    tech_confirm_score += 0  # 超买区金叉风险高，不加分
                    tech_confirm_desc += "+KDJ超买"

        # RSI确认 - 鼓励在回调时买入
        rsi = indicators.get('rsi')
        if rsi is not None:
            if rsi < 30:  # RSI进入超卖区
                tech_confirm_score += 10
                tech_confirm_desc += "+RSI超卖"
            elif rsi < 50:  # RSI处于弱势区
                tech_confirm_score += 5
                tech_confirm_desc += "+RSI弱势"
            elif rsi > 70:  # RSI超买
                tech_confirm_score -= 5  # 超买区回调风险大，减分
                tech_confirm_desc += "+RSI超买(风险)"
        
        # ========== 5. 成交量分析 (15分) - 上下文感知 ==========
        volume_score = 0
        volume_desc = ""
        
        # 直接从传入的股票数据中分析成交量
        if 'volume' in stock_data.columns and len(stock_data) >= 20:
            try:
                current_volume = stock_data['volume'].iloc[-1]  # 最新成交量
                volume_20 = stock_data['volume'].tail(20).mean()  # 20日平均成交量
                volume_ratio = current_volume / volume_20 if volume_20 > 0 else 1
                
                # 如果是突破日，奖励放量
                if breakout_score >= 15:
                    if volume_ratio >= 2.0:
                        volume_score += 15
                        volume_desc = f"放量突破(成交量{volume_ratio:.1f}倍)"
                    elif volume_ratio >= 1.5:
                        volume_score += 10
                        volume_desc = f"温和放量(成交量{volume_ratio:.1f}倍)"
                    else:
                        volume_desc = f"突破量不足(成交量{volume_ratio:.1f}倍)"
                # 否则，奖励缩量（回调）
                else:
                    if volume_ratio <= 0.5:  # 成交量萎缩至20日均量50%以下
                        volume_score += 15
                        volume_desc = f"成交量极度萎缩{volume_ratio:.1f}倍"
                    elif volume_ratio <= 0.7:  # 成交量萎缩至70%以下
                        volume_score += 12
                        volume_desc = f"成交量明显萎缩{volume_ratio:.1f}倍"
                    elif volume_ratio <= 0.9:  # 成交量萎缩至90%以下
                        volume_score += 8
                        volume_desc = f"成交量轻微萎缩{volume_ratio:.1f}倍"
                    else:
                        volume_desc = "成交量正常"
            except Exception as e:
                volume_desc = f"成交量分析失败: {str(e)}"
        else:
            volume_desc = "成交量数据不足"
                
        
        # ========== 6. 特殊加分项 ==========
        special_score = 0
        special_desc = ""
        
        # 如果同时满足多个条件，给予额外加分
        if ma_tangle_score >= 25 and breakout_score >= 20 and pullback_score >= 15:
            special_score += 15
            special_desc = "完美均线纠缠突破回调形态"
        elif ma_tangle_score >= 20 and breakout_score >= 15:
            special_score += 10
            special_desc = "较好的突破形态"
        elif pullback_score >= 20:
            special_score += 5
            special_desc = "良好回调时机"
        
        # ========== 7. 计算综合评分 ==========
        total_score = ma_tangle_score + breakout_score + pullback_score + tech_confirm_score + volume_score + special_score
        
        # 创建结果DataFrame
        result_df = pd.DataFrame({
            'buy_point_score': [total_score],
            'ma_tangle_score': [ma_tangle_score],
            'ma_tangle_desc': [ma_tangle_desc],
            'breakout_score': [breakout_score],
            'breakout_desc': [breakout_desc],
            'pullback_score': [pullback_score],
            'pullback_desc': [pullback_desc],
            'tech_confirm_score': [tech_confirm_score],
            'tech_confirm_desc': [tech_confirm_desc],
            'volume_score': [volume_score],
            'volume_desc': [volume_desc],
            'special_score': [special_score],
            'special_desc': [special_desc],
            'change_5': [indicators.get('roc', 0)],
            'change_10': [indicators.get('rocma', 0)],
            'change_20': [indicators.get('rocema', 0)],
            'current_price': [current_price],
            'high_60': [indicators.get('boll_ub', current_price)],
            'low_60': [indicators.get('boll_lb', current_price)],
            'is_buy_point': [total_score >= adaptive_threshold]  # 根据市场环境自适应买入点标准
        })
        
        # 买入级别判断 - 根据市场环境调整
        market_env_name = market_env['environment']
        if market_env_name == 'bull':  # 牛市环境
            if total_score >= 110:
                buy_level = f"完美买入时机({market_env_name})"
            elif total_score >= 90:
                buy_level = f"优秀买入时机({market_env_name})"
            elif total_score >= 80:
                buy_level = f"良好买入时机({market_env_name})"
            elif total_score >= 70:
                buy_level = f"可考虑买入({market_env_name})"
            else:
                buy_level = f"继续观察({market_env_name})"
        elif market_env_name == 'bear':  # 熊市环境
            if total_score >= 140:
                buy_level = f"完美买入时机({market_env_name})"
            elif total_score >= 130:
                buy_level = f"优秀买入时机({market_env_name})"
            elif total_score >= 120:
                buy_level = f"良好买入时机({market_env_name})"
            elif total_score >= 110:
                buy_level = f"可考虑买入({market_env_name})"
            else:
                buy_level = f"继续观察({market_env_name})"
        else:  # 震荡市环境
            if total_score >= 130:
                buy_level = f"完美买入时机({market_env_name})"
            elif total_score >= 110:
                buy_level = f"优秀买入时机({market_env_name})"
            elif total_score >= 100:
                buy_level = f"良好买入时机({market_env_name})"
            elif total_score >= 90:
                buy_level = f"可考虑买入({market_env_name})"
            else:
                buy_level = f"继续观察({market_env_name})"
        
        result_df['buy_level'] = [buy_level]
        
        return result_df
        
    except Exception as e:
        logging.error(f"买入点形态分析失败: {e}")
        return None

def get_buy_point_recognition(stock_key, stock_data, columns, date=None):
    """
    获取买入点识别结果 - 与现有K线形态识别系统兼容
    
    Args:
        stock_key: 股票标识 (market, code, name)
        stock_data: 股票历史数据
        columns: 形态识别列定义
        date: 计算日期
    
    Returns:
        dict: 包含买入点分析结果的字典
    """
    try:
        # 提取股票代码
        stock_code = stock_key[1] if len(stock_key) > 1 else None
        if not stock_code:
            logging.error("无法从stock_key中提取股票代码")
            return None
        
        # 确保stock_data是DataFrame格式
        if isinstance(stock_data, dict):
            if stock_data:
                first_key = list(stock_data.keys())[0]
                first_value = stock_data[first_key]
                if isinstance(first_value, pd.DataFrame):
                    stock_data = first_value
                else:
                    return None
            else:
                return None
        
        if not isinstance(stock_data, pd.DataFrame):
            return None
        
        # 分析买入点形态 - 传入股票代码
        buy_point_result = analyze_buy_point_patterns_with_code(stock_data, stock_code, columns, date)
        
        if buy_point_result is not None:
            # 只返回买入点分析结果，不包含原始股票数据
            return {stock_key: buy_point_result}
        
        return None
        
    except Exception as e:
        logging.error(f"获取买入点识别结果失败: {e}")
        return None 