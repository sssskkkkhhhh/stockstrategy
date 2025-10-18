#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import logging
import pandas as pd
import numpy as np
import logging
import datetime


__author__ = 'myh '
__date__ = '2023/3/24 '


def get_pattern_recognitions(data, stock_column, end_date=None, threshold=120, calc_threshold=None):
    """获取K线形态识别结果 - 简化版本"""
    try:
        logging.debug(f"开始形态识别，数据形状: {data.shape}, 目标列数: {len(stock_column)}")
        
        # 1. 日期过滤 - 修复日期类型比较问题
        if end_date is not None:
            # 确保end_date是datetime.date类型
            if isinstance(end_date, str):
                end_date = datetime.datetime.strptime(end_date, "%Y-%m-%d").date()
            elif isinstance(end_date, datetime.datetime):
                end_date = end_date.date()
            
            # 确保data['date']列是datetime.date类型
            if 'date' in data.columns:
                if data['date'].dtype == 'object':
                    data['date'] = pd.to_datetime(data['date']).dt.date
                elif data['date'].dtype == 'datetime64[ns]':
                    data['date'] = data['date'].dt.date
            
            # 现在可以安全比较
            data = data[data['date'] <= end_date]
            logging.debug(f"日期过滤后数据形状: {data.shape}")
        
        # 2. 阈值过滤
        if calc_threshold is not None:
            data = data.tail(n=calc_threshold)
            logging.debug(f"阈值过滤后数据形状: {data.shape}")
        
        # 3. 数据验证
        if data is None or len(data.index) < 5:
            logging.warning("数据不足，无法进行形态识别")
            return None

        # 4. 形态识别计算
        for k in stock_column:
            try:
                if 'func' not in stock_column[k]:
                    continue
                    
                # 获取OHLC数据
                open_data = data['open'].values
                high_data = data['high'].values
                low_data = data['low'].values
                close_data = data['close'].values
                
                # 调用形态识别函数
                result = stock_column[k]['func'](open_data, high_data, low_data, close_data)
                
                if result is not None and len(result) > 0:
                    data.loc[:, k] = result
                    # 检查是否有非零值
                    non_zero_count = np.sum(result != 0)
                    if non_zero_count > 0:
                        logging.info(f"列 {k} 识别到 {non_zero_count} 个形态")
                else:
                    data.loc[:, k] = 0
                    
            except Exception as e:
                logging.error(f"列 {k} 形态识别异常: {e}")
                data.loc[:, k] = 0

        # 5. 最终过滤
        if threshold is not None:
            data = data.tail(n=threshold)

        return data
        
    except Exception as e:
        logging.error(f"get_pattern_recognitions 异常: {e}")
        return None


def get_pattern_recognition(code_name, data, stock_column, date=None, calc_threshold=12):
    """获取单只股票的K线形态识别 - 简化版本"""
    try:
        logging.debug(f"开始处理股票: {code_name}")
        
        # 1. 日期处理 - 修复日期类型问题
        if date is None:
            end_date = code_name[0]
            # 确保end_date是字符串格式
            if isinstance(end_date, datetime.date):
                end_date = end_date.strftime("%Y-%m-%d")
        else:
            # 如果date是datetime对象，转换为字符串
            if isinstance(date, datetime.date):
                end_date = date.strftime("%Y-%m-%d")
            else:
                end_date = str(date)
        
        code = code_name[1]
        logging.debug(f"目标日期: {end_date}, 股票代码: {code}")

        # 2. 数据验证
        if data is None or len(data.index) <= 1:
            logging.warning(f"股票 {code} 数据不足")
            return None

        # 3. 调用形态识别函数
        stockStat = get_pattern_recognitions(
            data, stock_column, 
            end_date=end_date, 
            threshold=1, 
            calc_threshold=calc_threshold
        )

        if stockStat is None:
            logging.warning(f"股票 {code} 形态识别返回None")
            return None

        # 4. 添加代码列并返回
        stockStat.loc[:, 'code'] = code
        result = {code_name: stockStat.copy()}
        
        # 5. 检查形态识别结果
        pattern_count = 0
        for k in stock_column:
            if k in stockStat.columns and stockStat.iloc[0][k] != 0:
                pattern_count += 1
                logging.info(f"股票 {code} 识别到形态: {k} = {stockStat.iloc[0][k]}")
        
        logging.info(f"股票 {code} 总共识别到 {pattern_count} 个形态")
        return result

    except Exception as e:
        logging.error(f"pattern_recognitions.get_pattern_recognition处理异常：{code}代码{e}")
        return None