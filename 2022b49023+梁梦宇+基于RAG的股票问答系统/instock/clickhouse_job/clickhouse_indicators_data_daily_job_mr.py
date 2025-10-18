#!/usr/bin/env python3
# -*- coding: utf-8 -*-

# 必须在任何导入之前禁用代理
import os
os.environ['DISABLE_PROXY'] = '1'

import logging
import concurrent.futures
import pandas as pd
import sys
import datetime
import numpy as np
import multiprocessing as mp
from functools import partial
# 添加项目路径
cpath_current = os.path.dirname(os.path.dirname(__file__))
cpath = os.path.abspath(os.path.join(cpath_current, os.pardir))
sys.path.append(cpath)

import instock.lib.run_template as runt
import instock.core.tablestructure as tbs
import instock.lib.database as mdb
import instock.core.indicator.calculate_indicator as idr

# 导入公共ClickHouse数据提供者
from instock.lib.clickhouse_data_provider import ClickHouseDataProvider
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
process_data_provider = None

def ensure_preclose_columns(df: pd.DataFrame) -> pd.DataFrame:
    # 如果上游已经提供了类似字段，优先映射为 preclose
    if 'preclose' not in df.columns:
        for cand in ['prev_close', 'pre_close', 'pre_close_price']:
            if cand in df.columns:
                df['preclose'] = df[cand]
                break

    # 若仍不存在，则用前一日收盘价构造（按 code 分组，确保多标的安全）
    if 'preclose' not in df.columns:
        if 'close' not in df.columns:
            raise ValueError("原始数据缺少 close，无法构造 preclose")
        # 若 df 不含 code 列（单标的场景），也做降级处理
        if 'code' in df.columns:
            df = df.sort_values(['code', 'date'])
            df['preclose'] = df.groupby('code')['close'].shift(1)
        else:
            df = df.sort_values(['date'])
            df['preclose'] = df['close'].shift(1)

    # 对首行或断档导致的 NaN 兜底，避免 talib 报错
    na_mask = df['preclose'].isna()
    if na_mask.any():
        df.loc[na_mask, 'preclose'] = df.loc[na_mask, 'close']

    return df

def ensure_core_numeric(df: pd.DataFrame) -> pd.DataFrame:
    # 确保核心列存在
    num_cols = ['open','high','low','close','preclose','volume','amount','pctChg']
    if 'pctChg' not in df.columns:
        for cand in ['pctChg', 'p_change', 'pct_change']:
            if cand in df.columns:
                df['pctChg'] = df[cand]
                break
    # 计算 pctChg 若缺失或几乎全为 0
    if ('pctChg' not in df.columns) or (pd.to_numeric(df['pctChg'], errors='coerce').abs().sum(skipna=True) == 0):
        with np.errstate(divide='ignore', invalid='ignore'):
            df['pctChg'] = (pd.to_numeric(df['close'], errors='coerce') /
                            pd.to_numeric(df['preclose'], errors='coerce') - 1.0) * 100.0

    # 强制数值化并简单清洗
    for c in num_cols:
        df[c] = pd.to_numeric(df[c], errors='coerce')
    df.sort_values(['date'], inplace=True)
    df[num_cols] = df[num_cols].fillna(method='ffill').fillna(method='bfill')
    return df

def init_process_pool():
    """
    进程池初始化函数
    作用：每个进程启动时调用一次，创建该进程专用的数据库连接
    """
    global process_data_provider
    try:
        # 为当前进程创建专用的ClickHouse连接
        process_data_provider = ClickHouseDataProvider()
        
        # 验证连接是否成功
        if process_data_provider and process_data_provider.client:
            logging.info(f"进程 {os.getpid()} 数据库连接初始化成功")
        else:
            logging.error(f"进程 {os.getpid()} 数据库连接初始化失败")
            
    except Exception as e:
        logging.error(f"进程 {os.getpid()} 初始化异常: {e}")
        process_data_provider = None

def process_stock_batch_vectorized_v2(stock_codes, date):
    """
    优化版股票批次处理函数
    
    参数:
        stock_codes: 当前批次的股票代码列表
        date: 数据日期
    
    优化点:
    1. 复用进程级的数据库连接，避免重复创建
    2. 添加连接健康检查和自动恢复机制
    3. 优化错误处理和日志记录
    
    返回:
        dict: 过滤后的股票数据字典
    """
    try:
        global process_data_provider
        
        #连接健康检查：如果连接不存在或已断开，则重新创建
        if not process_data_provider or not process_data_provider.client:
            logging.warning(f"进程 {os.getpid()} 检测到连接异常，正在重新创建...")
            process_data_provider = ClickHouseDataProvider()
            
            # 再次验证连接
            if not process_data_provider or not process_data_provider.client:
                logging.error(f"进程 {os.getpid()} 连接重创建失败")
                return {}
        
        # 数据库一次查询
        stocks_data = process_data_provider.get_data(
            date=date, 
            limit_stocks=stock_codes,  # 获取所有股票数据
            limit_days=60,      # 60天历史数据用于计算技术指标
            min_data_days=45   # 至少需要45天数据才有效
        )
        
        # 内存过滤
        if stocks_data:
            filtered_data = {}
            for key, value in stocks_data.items():
                # key的格式通常是 (date, code, name)
                if key[1] in stock_codes:
                    filtered_data[key] = value
            
            logging.debug(f"进程 {os.getpid()} 批次处理完成: {len(stock_codes)} -> {len(filtered_data)}")
            return filtered_data
        
        return {}
        
    except Exception as e:
        logging.error(f"进程 {os.getpid()} 处理股票批次失败: {e}")
        return {}

def prepare_multiprocess_vectorized_v2(date, test_mode=False):
    """
    多进程数据准备和指标计算主函数
    
    param:date: 计算日期
    param:test_mode: 是否为测试模式
    
    """
    try:
        logging.info(f"开始多进程指标计算，日期: {date}")
        
        #创建主进程的数据提供者（用于获取股票列表）
        data_provider = ClickHouseDataProvider()
        
        if test_mode:
            # 测试模式：只处理少量股票进行验证
            logging.info("测试模式：处理500只股票")
            stock_codes = data_provider.get_stock_codes_batch(1, 0)
            
            # 测试模式直接获取数据，不使用多进程
            stocks_data = data_provider.get_data(
                date=date, 
                limit_stocks=6000, 
                limit_days=60, 
                min_data_days=45
            )
            
        else:
            # 生产模式：处理所有股票
            total_stocks = data_provider.get_total_stock_count()
            logging.info(f"生产模式：总股票数量 {total_stocks}")
            
            # 批次大小
            batch_size = 200  # 经验值：200只股票一批，平衡内存和性能
            total_batches = (total_stocks + batch_size - 1) // batch_size
            
            logging.info(f"分批处理策略：每批 {batch_size} 只股票，共 {total_batches} 批")
            
            # 动态计算最优进程数
            cpu_cores = mp.cpu_count()
            optimal_workers = min(
                cpu_cores,          # 不超过CPU核心数
                6,                  # 不超过6个进程（避免过多进程竞争）
                total_batches       # 不超过总批次数
            )
            
            logging.info(f"使用 {optimal_workers} 个进程（CPU核心数: {cpu_cores}）")
            
            all_stocks_data = {}
            
            # 核心优化：使用进程池初始化器
            with concurrent.futures.ProcessPoolExecutor(
                max_workers=optimal_workers,
                initializer=init_process_pool  # 关键：进程启动时初始化连接
            ) as executor:
                
                futures = []
                
                # 提交所有批次任务
                for batch_idx in range(total_batches):
                    offset = batch_idx * batch_size
                    stock_codes = data_provider.get_stock_codes_batch(batch_size, offset)
                    
                    if stock_codes:
                        logging.info(f"提交批次 {batch_idx + 1}/{total_batches}，包含 {len(stock_codes)} 只股票")
                        
                        # 使用优化后的处理函数
                        future = executor.submit(
                            process_stock_batch_vectorized_v2, 
                            stock_codes, 
                            date
                        )
                        futures.append((future, batch_idx + 1))
                
                # 收集处理结果
                # 增加超时时间，因为技术指标计算比较耗时
                completed_batches = 0
                
                # 创建future到batch_num的映射
                future_to_batch = {f[0]: f[1] for f in futures}
                
                for future in concurrent.futures.as_completed(
                    [f[0] for f in futures], 
                    timeout=900 # 15分钟超时
                ):
                    batch_num = future_to_batch[future]
                    try:
                        batch_result = future.result()
                        
                        if batch_result:
                            all_stocks_data.update(batch_result)
                            completed_batches += 1
                            
                            # 进度报告
                            progress = completed_batches / total_batches * 100
                            logging.info(
                                f"批次完成: {completed_batches}/{total_batches} "
                                f"({progress:.1f}%)，当前股票数: {len(all_stocks_data)}"
                            )
                        else:
                            logging.warning(f"批次 {batch_num} 返回空数据")
                            
                    except concurrent.futures.TimeoutError:
                        logging.error(f"批次 {batch_num} 处理超时")
                    except Exception as e:
                        logging.error(f"批次 {batch_num} 处理异常: {e}")
            
            stocks_data = all_stocks_data
        
        # 关闭主进程的数据连接
        data_provider.close()
        
        # 验证数据获取结果
        if not stocks_data:
            logging.error("无法获取股票数据，流程终止")
            return
        
        logging.info(f"数据获取完成，共获得 {len(stocks_data)} 只股票的数据")
        
        # 向量化计算技术指标
        logging.info("开始计算技术指标...")
        results = run_check_vectorized_optimized(stocks_data, date=date)
        
        if results is None:
            logging.error("技术指标计算失败")
            return
        
        logging.info(f"技术指标计算完成，处理了 {len(results)} 只股票")
        
        # 流式存储结果
        logging.info("开始存储计算结果...")
        store_all_results_optimized(results, date)
        logging.info("所有处理流程完成！")
        
    except Exception as e:
        logging.error(f"优化版多进程处理失败: {e}")
        import traceback
        traceback.print_exc()

def run_check_vectorized_optimized(stocks, date=None):
    """
    优化版技术指标向量化计算
    
    param:stocks: 股票数据
    param:date: 计算日期
    return:dict: 计算结果
    """
    data = {}
    columns = list(tbs.STOCK_STATS_DATA['columns'])
    columns.insert(0, 'code')
    columns.insert(0, 'date')
    data_column = columns
    
    # 动态计算最优线程数
    stock_count = len(stocks)
    cpu_count = mp.cpu_count()
    
    # 根据股票数量和CPU资源动态调整线程数
    if stock_count <= 100:
        optimal_workers = min(stock_count, cpu_count * 2)
    elif stock_count <= 1000:
        optimal_workers = min(32, cpu_count * 4)
    else:
        optimal_workers = min(64, cpu_count * 6)
    
    logging.info(
        f"技术指标计算配置：{optimal_workers} 个线程处理 {stock_count} 只股票 "
        f"(CPU: {cpu_count}核)"
    )
    
    try:
        start_time = datetime.datetime.now()
        
        with concurrent.futures.ThreadPoolExecutor(max_workers=optimal_workers) as executor:
        # 批量提交所有计算任务
            future_to_data = {}
            for k in stocks:
                # 先兜底补齐 preclose，再提交计算
                clean_df = ensure_preclose_columns(stocks[k])
                clean_df = ensure_core_numeric(clean_df)

                future = executor.submit(
                    idr.get_indicator, 
                    k,                  # 股票标识 (date, code, name)
                    clean_df,           # 清洗后的历史数据（确保包含 preclose）
                    data_column,        # 需要计算的指标列
                    date=date           # 计算日期
                )
                future_to_data[future] = k
            
            # 收集计算结果，添加进度监控
            completed_count = 0
            error_count = 0
            total_count = len(future_to_data)
            
            logging.info(f"开始并行计算 {total_count} 只股票的技术指标...")
            
            for future in concurrent.futures.as_completed(
                future_to_data, 
                timeout=900  # 15分钟超时（技术指标计算比较耗时）
            ):
                stock = future_to_data[future]
                try:
                    _data_ = future.result()
                    if _data_ is not None:
                        data[stock] = _data_
                    
                    completed_count += 1
                    
                    # 进度报告：每处理200只股票报告一次
                    if completed_count % 200 == 0:
                        progress = completed_count / total_count * 100
                        elapsed = (datetime.datetime.now() - start_time).total_seconds()
                        avg_time = elapsed / completed_count
                        eta = (total_count - completed_count) * avg_time
                        
                        logging.info(
                            f"计算进度: {completed_count}/{total_count} "
                            f"({progress:.1f}%)，平均用时: {avg_time:.2f}s/只，"
                            f"预计剩余: {eta/60:.1f}分钟"
                        )
                        
                except concurrent.futures.TimeoutError:
                    error_count += 1
                    logging.error(f"股票 {stock[1]} 指标计算超时")
                except Exception as e:
                    error_count += 1
                    logging.error(f"股票 {stock[1]} 指标计算异常: {e}")
                    
        # 计算完成统计
        total_time = (datetime.datetime.now() - start_time).total_seconds()
        success_rate = (len(data) / total_count * 100) if total_count > 0 else 0
        
        logging.info(
            f"技术指标计算完成！"
            f"成功: {len(data)}只，失败: {error_count}只，"
            f"成功率: {success_rate:.1f}%，总用时: {total_time/60:.1f}分钟"
        )
        
    except Exception as e:
        logging.error(f"技术指标计算整体异常: {e}")
        import traceback
        traceback.print_exc()
    
    return data if data else None

def store_indicators_batch_optimized_fixed(results, date_str):
    """    
    批量优化存储技术指标
    param:results: 计算结果
    param:date_str: 计算日期"""
    table_name = tbs.TABLE_CN_STOCK_INDICATORS['name']
    try:
        # 修复：直接构建完整数据，不使用有问题的merge
        data_rows = []
        seen_stocks = set()
        for key, value in results.items():
            stock_identifier = (key[0], key[1])
            if stock_identifier not in seen_stocks:
            # 构建一行完整数据
                row = {
                    'date': key[0],
                    'code': key[1], 
                    'name': key[2]
                }
            
                for col, val in value.items():
                    if col not in ['date', 'code', 'name']:  # 避免重复
                        row[col] = val
                data_rows.append(row)
                seen_stocks.add(stock_identifier)
        
        # 转换为DataFrame
        data = pd.DataFrame(data_rows)
        data = data.drop_duplicates(subset=['date', 'code'], keep='last')
        data['date'] = date_str  # 统一设置日期
        
        if mdb.checkTableIsExist(table_name):
            delete_sql = f"DELETE FROM {table_name} WHERE date = '{date_str}'"
            mdb.executeSql(delete_sql)
            logging.info(f"已删除日期 {date_str} 的旧数据")
            
            # --- 最终调试步骤：在写入数据库前，打印DataFrame信息 ---
            logging.info(f"即将写入数据库的DataFrame信息:\n")
            logging.info(f"列名: {data.columns.tolist()}\n")
            logging.info(f"前5行数据:\n{data.head().to_string()}\n")
            # -----------------------------------------------------

            data.to_sql(
                table_name.replace('`', ''),
                con=mdb.engine(),
                if_exists='append',           # 使用append保留历史数据
                index=False,
                method='multi',
                chunksize=2000
            )
            logging.info(f"批量存储技术指标完成：{len(data)} 条")
        else:
            cols_type = tbs.get_field_types(tbs.TABLE_CN_STOCK_INDICATORS['columns'])
            mdb.insert_db_from_df(data, table_name, cols_type, False, "`date`,`code`")
            
    except Exception as e:
        logging.error(f"批量存储技术指标失败: {e}")
        import traceback
        traceback.print_exc()


def generate_signals_batch_optimized(date_str, signal_type='buy'):
    """批量优化信号生成"""
    try:
        # 根据信号类型设置不同的表名和条件
        if signal_type == 'buy':
            table_name = tbs.TABLE_CN_STOCK_INDICATORS_BUY['name']
            # 买入信号条件：多个技术指标都达到超买状态
            conditions = """
                `kdjk` >= 80 and `kdjd` >= 70 and `kdjj` >= 100 and`rsi_6` >= 80 and
                `cci` >= 100 and`cr` >= 300 and`wr_6` >= -20 and`vr` >= 160
            """
        else:  # sell
            table_name = tbs.TABLE_CN_STOCK_INDICATORS_SELL['name']
            # 卖出信号条件：多个技术指标都达到超卖状态
            conditions = """
                `kdjk` < 80 and `kdjd` < 70 and `kdjj` < 100 and `rsi_6` < 80 and 
                `cci` < 100 and `cr` < 300 and `wr_6` < -20 and `vr` < 160
            """
        
        # 获取源表信息（技术指标表）
        _table_name = tbs.TABLE_CN_STOCK_INDICATORS['name']
        _columns = tuple(tbs.TABLE_CN_STOCK_FOREIGN_KEY['columns'])
        _selcol = '`,`'.join(_columns)  # 拼接列名："date,code,name"
        
        # 获取回测数据的所有字段
        _columns_backtest = tuple(tbs.TABLE_CN_STOCK_BACKTEST_DATA['columns'])
        backtest_fields = ', '.join([f'NULL as `{col}`' for col in _columns_backtest])
        
        sql = f"""
        REPLACE INTO {table_name} 
        SELECT DISTINCT`{_selcol}`, {backtest_fields}
        FROM `{_table_name}` 
        WHERE `date` = '{date_str}' AND {conditions}
        """
        
        # 执行SQL
        result = mdb.executeSql(sql)
        
        # 获取影响的行数（插入的记录数）
        # ROW_COUNT()返回上一条INSERT/UPDATE/DELETE影响的行数
        count_result = mdb.executeSqlFetch(f"SELECT COUNT(*) FROM {table_name} WHERE date = '{date_str}'")
        affected_rows = count_result[0][0] if count_result else 0
        
        logging.info(f"{signal_type}信号批量生成完成：{affected_rows} 条")
        
    except Exception as e:
        logging.error(f"{signal_type}信号批量生成失败: {e}")

def store_all_results_optimized(results, date):
    """优化版本：批量流式存储"""
    try:
        # 日期格式转换，确保是字符串格式
        date_str = date.strftime("%Y-%m-%d") if isinstance(date, datetime.date) else str(date)
        logging.info(f"开始批量优化存储，日期: {date_str}")
        
        
        # 优化流程：并行执行三个存储步骤
        with concurrent.futures.ThreadPoolExecutor(max_workers=3) as executor:
            # 同时提交三个独立的存储任务到线程池
            futures = [
                # 任务1：存储技术指标数据（依赖results参数）
                executor.submit(store_indicators_batch_optimized_fixed, results, date_str),
                # 任务2：生成买入信号（依赖任务1完成，但可以并行开始）
                #executor.submit(generate_signals_batch_optimized, date_str, 'buy'),
                # 任务3：生成卖出信号（依赖任务1完成，但可以并行开始）
                #executor.submit(generate_signals_batch_optimized, date_str, 'sell')
            ]
            
            # 等待所有任务完成，设置5分钟超时
            for i, future in enumerate(concurrent.futures.as_completed(futures, timeout=300)):
                try:
                    future.result()  # 获取任务结果，如果有异常会在这里抛出
                    logging.info(f"存储任务 {i+1} 完成")
                except Exception as e:
                    logging.error(f"存储任务 {i+1} 失败: {e}")
                    # 注意：这里不会中断其他任务，允许部分成功
        
        logging.info("批量优化存储完成")
        
    except Exception as e:
        logging.error(f"批量优化存储异常: {e}")

def main_optimized():
    """完整优化版本的主函数"""
    import argparse
    
    parser = argparse.ArgumentParser(description='股票指标计算 - 优化版本')
    parser.add_argument('--test', action='store_true', help='测试模式')
    parser.add_argument('--date', type=str, help='指定计算日期 (格式: YYYY-MM-DD)')
    args = parser.parse_args()
    
    if args.test:
        logging.info(f"启动测试模式")
        if args.date:
            y, m, d = args.date.split('-')
            test_date = datetime.date(int(y), int(m), int(d))
        else:
            test_date = datetime.date.today()
        prepare_multiprocess_vectorized_v2(test_date, test_mode=True)
    else:
        logging.info(f"启动生产模式")
        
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
        prepare_multiprocess_vectorized_v2(target_date, test_mode=False)

if __name__ == "__main__":
    main_optimized()