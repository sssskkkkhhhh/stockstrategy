#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import logging
import concurrent.futures
import pandas as pd
import os.path
import sys
import datetime
import numpy as np
import time
import multiprocessing as mp

cpath_current = os.path.dirname(os.path.dirname(__file__))
cpath = os.path.abspath(os.path.join(cpath_current, os.pardir))
sys.path.append(cpath)
import instock.core.tablestructure as tbs
import instock.lib.database as mdb
import instock.core.backtest.clickhouse_rate_stats as ch_rate

# 导入ClickHouse数据提供者
from instock.lib.clickhouse_data_provider import ClickHouseDataProvider

__author__ = 'myh '
__date__ = '2023/3/10 '

def prepare_clickhouse_optimized():
    """优化版ClickHouse回测数据计算 - 处理真正的策略表"""
    try:
        logging.info("开始ClickHouse优化版回测数据计算 - 策略表版本")
        
        # 获取真正的策略表列表
        strategy_tables = tbs.TABLE_CN_STOCK_STRATEGIES
        
        logging.info(f"找到 {len(strategy_tables)} 个策略表")
        for strategy in strategy_tables:
            logging.info(f"  - {strategy['cn']} ({strategy['name']})")
        
        # 处理每个策略表
        total_processed = 0
        for strategy in strategy_tables:
            table_name = strategy['name']
            table_cn = strategy['cn']
            
            if not mdb.checkTableIsExist(table_name):
                logging.warning(f"策略表 {table_cn} ({table_name}) 不存在，跳过")
                continue
            
            logging.info(f"开始处理策略表: {table_cn} ({table_name})")
            processed_count = process_strategy_table_clickhouse(table_name, table_cn)
            total_processed += processed_count
            
        logging.info(f"所有策略表处理完成！总计处理了 {total_processed} 条记录")
        
    except Exception as e:
        logging.error(f"优化版策略表回测处理失败: {e}")
        import traceback
        traceback.print_exc()

def process_strategy_table_clickhouse(table_name, table_cn):
    """处理单个策略表的回测计算"""
    try:

        # 1. 查询需要回测的记录
        sql = f"SELECT date, code, name FROM {table_name} WHERE rate_100 IS NULL"
        need_backtest_df = pd.read_sql(sql, con=mdb.engine())
        
        if need_backtest_df.empty:
            logging.info(f"策略表 {table_cn} 没有需要回测的记录")
            return 0
        
        logging.info(f"策略表 {table_cn} 需要回测 {len(need_backtest_df)} 条记录")
        
        # 2. 提取唯一的股票代码
        unique_stocks = need_backtest_df['code'].unique().tolist()
        logging.info(f"涉及 {len(unique_stocks)} 只不同的股票")
        
        # 3. 创建ClickHouse数据提供者
        clickhouse_provider = ClickHouseDataProvider()
        
        # 4. 获取这些股票的历史数据
        logging.info("从ClickHouse获取股票历史数据...")
        stocks_data = clickhouse_provider.get_data(
            limit_stocks=unique_stocks,
            limit_days=200,  # 获取200天数据，确保有足够的未来数据用于回测
            min_data_days=101  # 至少需要101天数据
        )
        
        if not stocks_data:
            logging.warning(f"未能从ClickHouse获取到任何股票数据")
            return 0
        
        logging.info(f"成功获取 {len(stocks_data)} 只股票的历史数据")
        
        # 5. 获取回测列结构 - 使用策略表定义的回测字段
        backtest_columns = list(tbs.TABLE_CN_STOCK_BACKTEST_DATA['columns'].keys())
        
        # 6. 批量计算回测数据
        logging.info("开始批量计算回测收益率...")
        results = {}

        
        for _, row in need_backtest_df.iterrows():
            stock_key = (row['date'], row['code'], row['name'])
            
            # 查找对应的股票历史数据
            stock_data_key = None
            for key in stocks_data.keys():
                if key[1] == row['code']:  # key格式: (date, code, name)
                    stock_data_key = key
                    break
            
            if stock_data_key is None:
                logging.warning(f"未找到股票 {row['code']} 的历史数据")
                continue
            
            try:
                # 使用ClickHouse专用的收益率计算函数
                stock_hist_data = stocks_data[stock_data_key]
                _data_ = ch_rate.get_rates_clickhouse(
                    stock_key, 
                    stock_hist_data, 
                    backtest_columns,
                    101  # threshold = 101天
                )
                
                if _data_ is not None:
                    results[stock_key] = _data_
                    
            except Exception as e:
                logging.error(f"计算股票 {row['code']} 收益率失败: {e}")
                continue
        
        # 7. 批量更新回测结果
        if results:
            logging.info(f"成功计算了 {len(results)} 条回测数据，开始更新数据库...")
            update_backtest_results(table_name, results)
            logging.info(f"策略表 {table_cn} 回测数据更新完成")
        else:
            logging.warning(f"策略表 {table_cn} 没有成功计算出任何回测数据")
        
        # 8. 关闭ClickHouse连接
        clickhouse_provider.close()
        
        return len(results)
        
    except Exception as e:
        logging.error(f"处理策略表 {table_cn} 时出错: {e}")
        import traceback
        traceback.print_exc()
        return 0

def update_backtest_results(table_name, results):
    """批量更新回测结果到策略表"""
    try:

        updated_count = 0
        for stock_key, data in results.items():
            date, code, name = stock_key
            
            # 构建更新SQL - 只更新回测字段
            update_fields = []
            for field, value in data.items():
                if field.startswith('rate_') and value is not None:
                    update_fields.append(f"`{field}` = {value}")
            
            if update_fields:
                update_sql = f"""
                UPDATE {table_name} 
                SET {', '.join(update_fields)}
                WHERE date = '{date}' AND code = '{code}'
                """
                mdb.executeSql(update_sql)
                updated_count += 1
        
        logging.info(f"成功更新了 {updated_count} 条记录到表 {table_name}")
        
    except Exception as e:
        logging.error(f"更新回测结果到表 {table_name} 失败: {e}")

def main():
    """主函数"""
    import argparse
    
    parser = argparse.ArgumentParser(description='策略表ClickHouse回测计算')
    parser.add_argument('--table', type=str, help='指定单个策略表名称')
    parser.add_argument('--date', type=str, help='指定处理日期 (YYYY-MM-DD)')
    args = parser.parse_args()
    
    # 配置日志
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(levelname)s - %(message)s'
    )
    
    if args.table:
        # 处理单个指定的策略表
        table_found = False
        for strategy in tbs.TABLE_CN_STOCK_STRATEGIES:
            if strategy['name'] == args.table:
                logging.info(f"处理指定策略表: {strategy['cn']} ({args.table})")
                if mdb.checkTableIsExist(args.table):
                    process_strategy_table_clickhouse(args.table, strategy['cn'])
                else:
                    logging.error(f"指定的策略表 {args.table} 不存在")
                table_found = True
                break
        
        if not table_found:
            logging.error(f"未找到策略表定义: {args.table}")
    else:
        # 处理所有策略表
        prepare_clickhouse_optimized()

if __name__ == "__main__":
    main() 