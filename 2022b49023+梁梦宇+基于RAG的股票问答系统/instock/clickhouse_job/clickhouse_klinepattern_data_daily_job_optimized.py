#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import logging
import concurrent.futures
import pandas as pd
import os.path
import sys
import datetime
import numpy as np
import multiprocessing as mp
logging.basicConfig(level=logging.INFO)

cpath_current = os.path.dirname(os.path.dirname(__file__))
cpath = os.path.abspath(os.path.join(cpath_current, os.pardir))
sys.path.append(cpath)
# 禁用代理系统 - 必须在任何导入之前
import os
os.environ['DISABLE_PROXY'] = '1'

import instock.lib.run_template as runt
import instock.core.tablestructure as tbs
import instock.lib.database as mdb

import instock.core.pattern.pattern_recognitions as kpr

# 导入公共ClickHouse数据提供者
from instock.lib.clickhouse_data_provider import ClickHouseDataProvider

# 全局变量存储进程级数据提供者
process_kline_provider = None

def disable_proxy():
    try:
        import sys
        
        # 禁用所有可能的代理相关模块
        proxy_modules = [
            'instock.core.singleton_proxy',
            'instock.core.singleton_stock',
            'instock.core.stockfetch',
            'instock.core.crawling.stock_hist_em',
            'instock.core.crawling.stock_hist_em',
            'instock.core.crawling.stock_hist_em'
        ]
        
        for module in proxy_modules:
            if module in sys.modules:
                del sys.modules[module]
                logging.info(f"已卸载模块: {module}")
        
        # 清理可能的全局变量
        for name in list(globals().keys()):
            if 'proxy' in name.lower() or 'proxys' in name.lower():
                del globals()[name]
                logging.info(f"已清理全局变量: {name}")
                
    except Exception as e:
        logging.warning(f"禁用代理模块时出错: {e}")

disable_proxy()

def init_kline_process_pool():
    """进程池初始化函数 - K线形态专用"""
    global process_kline_provider
    try:
        process_kline_provider = ClickHouseDataProvider()
        if process_kline_provider and process_kline_provider.client:
            logging.info(f"K线形态进程 {os.getpid()} 数据库连接初始化成功")
        else:
            logging.error(f"K线形态进程 {os.getpid()} 数据库连接初始化失败")
    except Exception as e:
        logging.error(f"K线形态进程 {os.getpid()} 初始化异常: {e}")
        process_kline_provider = None

def process_kline_batch(stock_codes, date):
    """处理K线形态批次"""
    try:
        global process_kline_provider
        
        # 连接健康检查
        if not process_kline_provider or not process_kline_provider.client:
            logging.warning(f"K线进程 {os.getpid()} 检测到连接异常，正在重新创建...")
            process_kline_provider = ClickHouseDataProvider()
            
            if not process_kline_provider or not process_kline_provider.client:
                logging.error(f"K线进程 {os.getpid()} 连接重创建失败")
                return {}
        
        # 获取K线数据 - 分层次尝试获取数据
        stocks_data = None
        
        # 尝试1: 优先获取365天数据
        try:
            stocks_data = process_kline_provider.get_data(
                date=date, 
                limit_stocks=stock_codes,
                limit_days=365,
                min_data_days=300
            )
        except Exception as e:
            logging.warning(f"进程 {os.getpid()} 获取365天数据失败: {e}")
        
        # 尝试2: 如果失败，降低到250天
        if not stocks_data:
            try:
                stocks_data = process_kline_provider.get_data(
                    date=date, 
                    limit_stocks=stock_codes,
                    limit_days=250,
                    min_data_days=200
                )
                logging.info(f"进程 {os.getpid()} 使用250天数据获取成功")
            except Exception as e:
                logging.warning(f"进程 {os.getpid()} 获取250天数据失败: {e}")
        
        # 尝试3: 最后降低到100天（最低要求）
        if not stocks_data:
            try:
                stocks_data = process_kline_provider.get_data(
                    date=date, 
                    limit_stocks=stock_codes,
                    limit_days=100,
                    min_data_days=60
                )
                logging.info(f"进程 {os.getpid()} 使用100天数据获取成功")
            except Exception as e:
                logging.error(f"进程 {os.getpid()} 所有数据获取尝试都失败: {e}")
        
        if stocks_data:
            logging.debug(f"K线进程 {os.getpid()} 批次处理完成: {len(stock_codes)} -> {len(stocks_data)}")
            return stocks_data
        
        return {}
        
    except Exception as e:
        logging.error(f"K线进程 {os.getpid()} 处理批次失败: {e}")
        return {}

def prepare_kline_multiprocess(date, test_mode=False):
    """多进程K线形态识别"""
    try:
        logging.info(f"开始多进程K线形态识别，日期: {date}")
        
        # 创建主进程的数据提供者
        data_provider = ClickHouseDataProvider()
        
        # 获取ClickHouse中的最新数据日期
        from instock.lib.clickhouse_history_db import ClickHouseHistoryDB
        ch_db = ClickHouseHistoryDB()
        actual_date = ch_db.get_latest_date()
        ch_db.close()
        
        if actual_date:
            logging.info(f"ClickHouse最新数据日期: {actual_date}")
            # 使用实际的数据日期，而不是传入的日期
            data_date = actual_date
        else:
            logging.warning("无法获取ClickHouse最新数据日期，使用传入的日期")
            data_date = date
        
        if test_mode:
            # 测试模式：只处理少量股票，使用较低的数据要求
            logging.info("K线形态测试模式：处理100只股票")
            stocks_data = data_provider.get_data(
                date=data_date, 
                limit_stocks=100,   # 测试模式处理100只股票
                limit_days=200,   # 测试模式使用较少天数
                min_data_days=100 # 测试模式降低最小要求
            )
            
            logging.info(f"测试模式获取到 {len(stocks_data)} 只股票的数据")
            
        else:
            # 生产模式：分批处理所有股票
            total_stocks = data_provider.get_total_stock_count()
            logging.info(f"K线形态生产模式：总股票数量 {total_stocks}")
            
            # K线形态批次较小，因为数据量大(365天)
            batch_size = 50  # 较小批次，因为K线数据量大
            total_batches = (total_stocks + batch_size - 1) // batch_size
            
            logging.info(f"K线形态分批策略：每批 {batch_size} 只股票，共 {total_batches} 批")
            
            # 动态计算进程数 - K线形态较少进程避免内存问题
            cpu_cores = mp.cpu_count()
            optimal_workers = min(
                cpu_cores // 2,     # K线形态用一半CPU，因为内存消耗大
                4,                  # 最多4个进程
                total_batches       # 不超过总批次数
            )
            
            logging.info(f"K线形态使用 {optimal_workers} 个进程（CPU核心数: {cpu_cores}）")
            
            all_stocks_data = {}
            
            # 使用进程池处理K线形态
            with concurrent.futures.ProcessPoolExecutor(
                max_workers=optimal_workers,
                initializer=init_kline_process_pool
            ) as executor:
                
                futures = []
                
                # 提交所有批次任务
                for batch_idx in range(total_batches):
                    offset = batch_idx * batch_size
                    stock_codes = data_provider.get_stock_codes_batch(batch_size, offset)
                    
                    if stock_codes:
                        logging.info(f"提交K线批次 {batch_idx + 1}/{total_batches}，包含 {len(stock_codes)} 只股票")
                        
                        future = executor.submit(
                            process_kline_batch, 
                            stock_codes, 
                            data_date
                        )
                        futures.append((future, batch_idx + 1))
                
                # 收集处理结果
                completed_batches = 0
                future_to_batch = {f[0]: f[1] for f in futures}
                
                for future in concurrent.futures.as_completed(
                    [f[0] for f in futures], 
                    timeout=600  # K线形态处理时间较长，10分钟超时
                ):
                    batch_num = future_to_batch[future]
                    try:
                        batch_result = future.result()
                        
                        if batch_result:
                            all_stocks_data.update(batch_result)
                            completed_batches += 1
                            
                            progress = completed_batches / total_batches * 100
                            logging.info(
                                f"K线批次完成: {completed_batches}/{total_batches} "
                                f"({progress:.1f}%)，当前股票数: {len(all_stocks_data)}"
                            )
                        else:
                            logging.warning(f"K线批次 {batch_num} 返回空数据")
                            
                    except concurrent.futures.TimeoutError:
                        logging.error(f"K线批次 {batch_num} 处理超时")
                    except Exception as e:
                        logging.error(f"K线批次 {batch_num} 处理异常: {e}")
            
            stocks_data = all_stocks_data
        
        # 关闭主进程连接
        data_provider.close()
        
        # 验证数据获取结果
        if not stocks_data:
            logging.error("无法获取K线数据，流程终止")
            return
        
        logging.info(f"K线数据获取完成，共获得 {len(stocks_data)} 只股票的数据")
        
        # 向量化计算K线形态
        logging.info("开始计算K线形态...")
        results = run_check_vectorized_optimized(stocks_data, date=data_date)
        
        if results is None:
            logging.error("K线形态识别失败")
            return
        
        logging.info(f"K线形态识别完成，处理了 {len(results)} 只股票")
        
        # 存储结果
        logging.info("开始存储K线形态结果...")
        store_patterns_optimized(results, data_date)
        logging.info("K线形态识别流程完成！")
        
    except Exception as e:
        logging.error(f"多进程K线形态识别失败: {e}")
        import traceback
        traceback.print_exc()

def run_check_vectorized_optimized(stocks, date=None):
    """优化版K线形态向量化计算"""
    data = {}
    columns = tbs.STOCK_KLINE_PATTERN_DATA['columns']
    
    stock_count = len(stocks)
    cpu_count = mp.cpu_count()
    
    # K线形态计算线程数较少，避免内存问题
    if stock_count <= 50:
        optimal_workers = min(stock_count, cpu_count)
    elif stock_count <= 200:
        optimal_workers = min(16, cpu_count * 2)
    else:
        optimal_workers = min(32, cpu_count * 3)
    
    logging.info(
        f"K线形态计算配置：{optimal_workers} 个线程处理 {stock_count} 只股票 "
        f"(CPU: {cpu_count}核)"
    )
    
    try:
        start_time = datetime.datetime.now()
        
        with concurrent.futures.ThreadPoolExecutor(max_workers=optimal_workers) as executor:
            future_to_data = {}
            for k in stocks:
                # 计算K线形态
                future = executor.submit(
                    process_stock_patterns, 
                    k,              # 股票标识
                    stocks[k],      # K线历史数据
                    columns,        # 形态识别列
                    date=date      # 计算日期
                )
                future_to_data[future] = k
            
            # 收集结果
            completed_count = 0
            error_count = 0
            total_count = len(future_to_data)
            
            logging.info(f"开始并行计算 {total_count} 只股票的K线形态...")
            
            for future in concurrent.futures.as_completed(
                future_to_data, 
                timeout=1200  # K线形态计算耗时较长，20分钟超时
            ):
                stock = future_to_data[future]
                try:
                    _data_ = future.result()
                    if _data_ is not None:
                        data[stock] = _data_
                    
                    completed_count += 1
                    
                    # 进度报告：每处理50只股票报告一次
                    if completed_count % 50 == 0:
                        progress = completed_count / total_count * 100
                        elapsed = (datetime.datetime.now() - start_time).total_seconds()
                        avg_time = elapsed / completed_count
                        eta = (total_count - completed_count) * avg_time
                        
                        logging.info(
                            f"K线形态计算进度: {completed_count}/{total_count} "
                            f"({progress:.1f}%)，"
                            f"平均用时: {avg_time:.2f}s/只，预计剩余: {eta/60:.1f}分钟"
                        )
                        
                except concurrent.futures.TimeoutError:
                    error_count += 1
                    logging.error(f"股票 {stock[1]} K线形态计算超时")
                except Exception as e:
                    error_count += 1
                    logging.error(f"股票 {stock[1]} K线形态计算异常: {e}")
                    
        # 计算完成统计
        total_time = (datetime.datetime.now() - start_time).total_seconds()
        success_rate = (len(data) / total_count * 100) if total_count > 0 else 0
        
        logging.info(
            f"K线形态计算完成！"
            f"成功: {len(data)}只，失败: {error_count}只，"
            f"成功率: {success_rate:.1f}%，"
            f"总用时: {total_time/60:.1f}分钟"
        )
        
    except Exception as e:
        logging.error(f"K线形态计算整体异常: {e}")
        import traceback
        traceback.print_exc()
    
    return data if data else None

def process_stock_patterns(stock_key, stock_data, columns, date=None):
    """处理单只股票的K线形态识别"""
    try:
        # 计算K线形态
        kline_result = kpr.get_pattern_recognition(stock_key, stock_data, columns, date)
        
        return kline_result
        
    except Exception as e:
        logging.error(f"处理股票 {stock_key[1]} K线形态时出错: {e}")
        return None

def store_patterns_optimized(results, date):
    """优化版批量存储K线形态结果"""
    try:
        if not results:
            logging.warning("没有K线形态数据需要存储")
            return
        
        table_name = tbs.TABLE_CN_STOCK_KLINE_PATTERN['name']
        
        # 处理K线形态数据
        kline_data_rows = []
        
        for stock_key, stock_data in results.items():
            try:
                # 使用传入的日期参数，如果没有则使用当前日期
                if date:
                    date_str = date.strftime('%Y-%m-%d') if hasattr(date, 'strftime') else str(date)
                else:
                    date_str = datetime.date.today().strftime('%Y-%m-%d')
                
                # 处理stock_data格式
                if isinstance(stock_data, dict):
                    if stock_data:
                        first_key = list(stock_data.keys())[0]
                        first_value = stock_data[first_key]
                        if isinstance(first_value, pd.DataFrame):
                            stock_data = first_value
                        else:
                            continue
                    else:
                        continue
                
                if not isinstance(stock_data, pd.DataFrame):
                    continue
                
                # 基础行数据
                base_row = {
                    'date': date_str,
                    'code': stock_key[1], 
                    'name': stock_key[2]
                }
                
                # 处理K线形态数据 
                kline_row = base_row.copy()
                exclude_columns = {
                    'open', 'high', 'low', 'close', 'prev_close', 'volume', 'amount',
                    'adjustflag', 'tradestatus', 'pctChg', 'isST', 'market', 'turn'
                }
                
                for col in stock_data.columns:
                    if col in exclude_columns:
                        continue
                        
                    if pd.api.types.is_numeric_dtype(stock_data[col].dtype):
                        non_zero_values = stock_data[stock_data[col] != 0][col]
                        if len(non_zero_values) > 0:
                            value = non_zero_values.iloc[0]
                        else:
                            value = 0
                        kline_row[col] = value
                    elif pd.api.types.is_string_dtype(stock_data[col].dtype):
                        # 处理字符串类型的字段
                        non_empty_values = stock_data[stock_data[col].notna() & (stock_data[col] != '')][col]
                        if len(non_empty_values) > 0:
                            value = non_empty_values.iloc[0]
                        else:
                            value = ''
                        kline_row[col] = value
                
                kline_data_rows.append(kline_row)
                
            except Exception as e:
                logging.error(f"处理股票 {stock_key} 数据时出错: {e}")
                continue
        
        # 存储K线形态数据
        if kline_data_rows:
            try:
                kline_data = pd.DataFrame(kline_data_rows)
        
                if mdb.checkTableIsExist(table_name):
                    # 删除旧数据 - 使用与数据行相同的日期
                    delete_sql = f"DELETE FROM {table_name} WHERE date = '{date_str}'"
                    mdb.executeSql(delete_sql)
                    logging.info(f"已删除日期 {date_str} 的旧K线形态数据")
                    
                    # 插入新数据 - 使用INSERT INTO，因为表没有create_time和update_time字段
                    success_count = 0
                    error_count = 0
                    for _, row in kline_data.iterrows():
                        try:
                            # 构建INSERT INTO语句，只包含表中实际存在的字段
                            columns = list(row.index)
                            values = list(row.values)
                            placeholders = ', '.join(['%s'] * len(values))
                            column_names = ', '.join([f'`{col}`' for col in columns])
                            
                            insert_sql = f"INSERT INTO {table_name} ({column_names}) VALUES ({placeholders})"
                            mdb.executeSql(insert_sql, values)
                            success_count += 1
                        except Exception as e:
                            error_count += 1
                            logging.error(f"插入K线形态数据失败 (第{error_count}个错误): {e}")
                            logging.error(f"失败的数据: code={row.get('code', 'N/A')}, name={row.get('name', 'N/A')}")
                            logging.error(f"SQL: {insert_sql}")
                            logging.error(f"参数: {values}")
                            continue
                    
                    logging.info(f"K线形态数据存储完成：成功 {success_count} 条，失败 {error_count} 条")
                    if error_count > 0:
                        logging.warning(f"有 {error_count} 条K线形态数据插入失败，请检查错误日志")
                else:
                    cols_type = tbs.get_field_types(tbs.TABLE_CN_STOCK_KLINE_PATTERN['columns'])
                    mdb.insert_db_from_df(kline_data, table_name, cols_type, False, "`date`,`code`")
            except Exception as e:
                logging.error(f"K线形态数据存储失败: {e}")
        
        logging.info(f"K线形态数据存储完成！K线形态: {len(kline_data_rows)} 条")
            
    except Exception as e:
        logging.error(f"批量存储K线形态数据失败: {e}")
        import traceback
        traceback.print_exc()

def main_optimized():
    """优化版主函数"""
    import argparse
    
    parser = argparse.ArgumentParser(description='K线形态识别 - 优化版本')
    parser.add_argument('--test', action='store_true', help='测试模式')
    parser.add_argument('--date', type=str, help='指定计算日期 (YYYY-MM-DD)')
    args = parser.parse_args()
    
    # 配置日志
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(levelname)s - %(message)s'
    )
    
    if args.test:
        logging.info("启动K线形态测试模式")
        test_date = datetime.date.today()
        prepare_kline_multiprocess(test_date, test_mode=True)
    else:
        logging.info("启动K线形态生产模式")
        
        # 修改：直接使用指定日期或当前日期，避免触发交易日历爬取
        if args.date:
            # 使用指定日期
            try:
                year, month, day = args.date.split('-')
                target_date = datetime.date(int(year), int(month), int(day))
                logging.info(f"使用指定日期: {target_date}")
            except Exception as e:
                logging.error(f"日期格式错误: {e}")
                return
        else:
            # 使用当前日期，避免调用run_with_args
            target_date = datetime.date.today()
            logging.info(f"使用当前日期: {target_date}")
        
        # 直接调用处理函数，不使用run_with_args避免交易日历爬取
        prepare_kline_multiprocess(target_date, test_mode=False)

if __name__ == "__main__":
    main_optimized() 