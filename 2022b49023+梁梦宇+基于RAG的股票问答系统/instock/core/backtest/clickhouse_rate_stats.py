#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import logging
import numpy as np
import pandas as pd
from datetime import datetime

__author__ = 'myh '
__date__ = '2023/3/10 '


def get_rates_clickhouse(code_name, data, stock_column, threshold=101):
    """
    ClickHouse专用的回测收益率计算函数
    
    Args:
        code_name: 股票标识 (date, code, name)
        data: 股票历史数据DataFrame
        stock_column: 回测列名列表
        threshold: 计算天数阈值
    
    Returns:
        dict: 回测收益率数据，格式匹配策略表结构
    """
    try:
        # 增加空判断
        if data is None or data.empty:
            return None

        start_date = code_name[0]
        code = code_name[1]
        
        # 确保日期类型一致
        if isinstance(start_date, str):
            start_date = datetime.strptime(start_date, '%Y-%m-%d').date()
        
        # 确保data['date']列是日期类型
        # 如果date是索引，重置索引
        if data.index.name == 'date':
            data = data.reset_index()
        
        if 'date' in data.columns:
            # 统一转换为datetime.date类型
            if pd.api.types.is_datetime64_any_dtype(data['date']):
                data['date'] = data['date'].dt.date
            elif data['date'].dtype == 'object':
                data['date'] = pd.to_datetime(data['date']).dt.date
        else:
            logging.error(f"数据缺少date列，列名: {list(data.columns)}")
            return None
        
        # 确保start_date也是date类型
        if isinstance(start_date, str):
            start_date = datetime.strptime(start_date, '%Y-%m-%d').date()
        
        # 过滤数据：从信号日期开始
        mask = (data['date'] >= start_date)
        data = data.loc[mask].copy()
        data = data.head(n=threshold)

        if len(data.index) <= 1:
            return None

        # 计算基准价格（信号日收盘价）
        close1 = data.iloc[0]['close']
        
        # 计算累计收益率
        data.loc[:, 'sum_pct_change'] = np.around(
            100 * (data['close'].values - close1) / close1, 
            decimals=2
        )
        
        # 构建返回结果 - 按照策略表结构
        result = {}
        
        # 添加基础信息（date, code, name）
        result['date'] = start_date.strftime('%Y-%m-%d') if hasattr(start_date, 'strftime') else str(start_date)
        result['code'] = code
        result['name'] = code_name[2] if len(code_name) > 2 else f'股票{code}'
        
        # 添加收益率数据（rate_1 到 rate_100）
        for i, row in data.iterrows():
            if i == 0:  # 跳过信号日
                continue
                
            # 计算天数（从信号日算起）
            days = i
            
            # 添加对应的收益率字段
            if days <= 100:  # 只计算100天内的收益率
                rate_field = f'rate_{days}'
                if rate_field in stock_column:
                    result[rate_field] = row['sum_pct_change']
        
        return result

    except Exception as e:
        logging.error(f"clickhouse_rate_stats.get_rates_clickhouse处理异常：{code}代码{e}")
        return None


def get_rates_clickhouse_legacy(code_name, data, stock_column, threshold=101):
    """
    兼容原有接口的ClickHouse回测函数
    
    Args:
        code_name: 股票标识 (date, code, name)
        data: 股票历史数据DataFrame
        stock_column: 回测列名列表
        threshold: 计算天数阈值
    
    Returns:
        pd.Series: 兼容原有格式的收益率数据
    """
    try:
        # 增加空判断
        if data is None or data.empty:
            return None

        start_date = code_name[0]
        code = code_name[1]
        
        # 设置返回数组
        stock_data_list = [start_date, code]

        # 过滤数据：从信号日期开始
        mask = (data['date'] >= start_date)
        data = data.loc[mask].copy()
        data = data.head(n=threshold)

        if len(data.index) <= 1:
            return None

        close1 = data.iloc[0]['close']
        
        # 计算累计收益率
        data.loc[:, 'sum_pct_change'] = np.around(
            100 * (data['close'].values - close1) / close1, 
            decimals=2
        )

        # 构建返回数组
        first = True
        col_len = len(data.columns)
        for row in data.values:
            if first:
                first = False
            else:
                stock_data_list.append(row[col_len-1])

        # 补齐数组长度
        _l = len(stock_column) - len(stock_data_list)
        for i in range(0, _l):
            stock_data_list.append(None)

        return pd.Series(stock_data_list, index=stock_column)

    except Exception as e:
        logging.error(f"clickhouse_rate_stats.get_rates_clickhouse_legacy处理异常：{code}代码{e}")
        return None 