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

import instock.core.pattern.buy_point_recognitions as bpr

# 导入公共ClickHouse数据提供者
from instock.lib.clickhouse_data_provider import ClickHouseDataProvider

# 全局变量存储进程级数据提供者
process_buy_point_provider = None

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

def init_buy_point_process_pool():
    """进程池初始化函数 - 买入点专用"""
    global process_buy_point_provider
    try:
        process_buy_point_provider = ClickHouseDataProvider()
        if process_buy_point_provider and process_buy_point_provider.client:
            logging.info(f"买入点进程 {os.getpid()} 数据库连接初始化成功")
        else:
            logging.error(f"买入点进程 {os.getpid()} 数据库连接初始化失败")
    except Exception as e:
        logging.error(f"买入点进程 {os.getpid()} 初始化异常: {e}")
        process_buy_point_provider = None

def process_buy_point_batch(stock_codes, date):
    """处理买入点批次"""
    try:
        global process_buy_point_provider
        
        # 连接健康检查
        if not process_buy_point_provider or not process_buy_point_provider.client:
            logging.warning(f"买入点进程 {os.getpid()} 检测到连接异常，正在重新创建...")
            process_buy_point_provider = ClickHouseDataProvider()
            
            if not process_buy_point_provider or not process_buy_point_provider.client:
                logging.error(f"买入点进程 {os.getpid()} 连接重创建失败")
                return {}
        
        # 获取K线数据 - 买入点分析需要较少的历史数据
        stocks_data = None
        
        # 尝试1: 优先获取100天数据
        try:
            stocks_data = process_buy_point_provider.get_data(
                date=date, 
                limit_stocks=stock_codes,
                limit_days=30,
                min_data_days=25
            )
        except Exception as e:
            logging.warning(f"进程 {os.getpid()} 获取100天数据失败: {e}")
        
        # 尝试2: 如果失败，降低到60天
        if not stocks_data:
            try:
                stocks_data = process_buy_point_provider.get_data(
                    date=date, 
                    limit_stocks=stock_codes,
                    limit_days=25,
                    min_data_days=20
                )
                logging.info(f"进程 {os.getpid()} 使用60天数据获取成功")
            except Exception as e:
                logging.warning(f"进程 {os.getpid()} 获取60天数据失败: {e}")
        
        if stocks_data:
            logging.debug(f"买入点进程 {os.getpid()} 批次处理完成: {len(stock_codes)} -> {len(stocks_data)}")
            return stocks_data
        
        return {}
        
    except Exception as e:
        logging.error(f"买入点进程 {os.getpid()} 处理批次失败: {e}")
        return {}

def get_future_price_data(stock_code, buy_point_date, days=5):
    """获取买入点后N天的价格数据"""
    try:
        global process_buy_point_provider
        
        if not process_buy_point_provider or not process_buy_point_provider.client:
            return None
        
        # 计算查询的结束日期
        if isinstance(buy_point_date, str):
            start_date = datetime.datetime.strptime(buy_point_date, "%Y-%m-%d").date()
        else:
            start_date = buy_point_date
        
        end_date = start_date + datetime.timedelta(days=days)
        
        # 查询买入点后的价格数据
        query = f"""
        SELECT date, close, high, low, open, volume
        FROM stock_kline_data 
        WHERE code = '{stock_code}' 
        AND date > '{start_date}' 
        AND date <= '{end_date}'
        ORDER BY date ASC
        """
        
        result = process_buy_point_provider.client.execute(query)
        
        if result:
            columns = ['date', 'close', 'high', 'low', 'open', 'volume']
            df = pd.DataFrame(result, columns=columns)
            df['date'] = pd.to_datetime(df['date'])
            return df
        
        return None
        
    except Exception as e:
        logging.error(f"获取股票 {stock_code} 未来价格数据失败: {e}")
        return None

def analyze_price_trend(future_data, buy_point_price):
    """分析价格趋势"""
    try:
        logging.info(f"开始分析趋势，买入价格: {buy_point_price}, 数据行数: {len(future_data) if future_data is not None else 0}")
        
        if future_data is None or future_data.empty:
            logging.warning("未来数据为空，返回unknown")
            return {
                'trend_direction': 'unknown',
                'max_gain': 0.0,
                'max_loss': 0.0,
                'final_change': 0.0,
                'trend_strength': 0.0,
                'price_sequence': []
            }
        
        if buy_point_price <= 0:
            logging.warning(f"买入价格无效: {buy_point_price}，返回unknown")
            return {
                'trend_direction': 'unknown',
                'max_gain': 0.0,
                'max_loss': 0.0,
                'final_change': 0.0,
                'trend_strength': 0.0,
                'price_sequence': []
            }
        
        # 确保数据类型一致 - 将所有价格转换为float
        future_data['close'] = future_data['close'].astype(float)
        buy_point_price = float(buy_point_price)
        
        # 计算每日价格变化
        future_data['price_change'] = (future_data['close'] - buy_point_price) / buy_point_price * 100
        logging.info(f"价格变化计算完成，价格序列: {future_data['close'].tolist()}")
        logging.info(f"变化百分比: {future_data['price_change'].tolist()}")
        
        # 计算最大涨幅和最大跌幅
        max_gain = float(future_data['price_change'].max())
        max_loss = float(future_data['price_change'].min())
        final_change = float(future_data['price_change'].iloc[-1]) if len(future_data) > 0 else 0.0
        
        logging.info(f"最大涨幅: {max_gain}, 最大跌幅: {max_loss}, 最终变化: {final_change}")
        
        # 判断趋势方向
        if final_change > 2.0:  # 最终涨幅超过2%
            trend_direction = 'upward'
        elif final_change < -2.0:  # 最终跌幅超过2%
            trend_direction = 'downward'
        else:  # 涨幅在-2%到2%之间
            trend_direction = 'sideways'
        
        logging.info(f"趋势方向判断: {trend_direction}")
        
        # 计算趋势强度（基于价格变化的波动性）
        trend_strength = abs(final_change) + (max_gain - max_loss) / 2
        
        # 价格序列
        price_sequence = future_data['close'].tolist()
        
        result = {
            'trend_direction': trend_direction,
            'max_gain': max_gain,
            'max_loss': max_loss,
            'final_change': final_change,
            'trend_strength': trend_strength,
            'price_sequence': price_sequence
        }
        
        logging.info(f"趋势分析结果: {result}")
        return result
        
    except Exception as e:
        logging.error(f"分析价格趋势失败: {e}")
        import traceback
        traceback.print_exc()
        return {
            'trend_direction': 'unknown',
            'max_gain': 0.0,
            'max_loss': 0.0,
            'final_change': 0.0,
            'trend_strength': 0.0,
            'price_sequence': []
        }

def prepare_buy_point_multiprocess(date, test_mode=False):
    """多进程买入点识别"""
    try:
        logging.info(f"开始多进程买入点识别，日期: {date}")
        
        # 创建主进程的数据提供者
        data_provider = ClickHouseDataProvider()
        
        # 如果传入了指定日期，优先使用指定日期
        if date:
            logging.info(f"使用指定日期进行买入点分析: {date}")
            data_date = date
        else:
            # 如果没有指定日期，才获取ClickHouse中的最新数据日期
            from instock.lib.clickhouse_history_db import ClickHouseHistoryDB
            ch_db = ClickHouseHistoryDB()
            actual_date = ch_db.get_latest_date()
            ch_db.close()

            if actual_date:
                    logging.info(f"ClickHouse最新数据日期: {actual_date}")
                    # 买入点识别逻辑：基于前一天的数据来判断当天的买入点
                    if isinstance(actual_date, str):
                        analysis_date = datetime.datetime.strptime(actual_date, "%Y-%m-%d").date()
                    else:
                        analysis_date = actual_date
                    
                    # 计算分析日期（前一天）
                    analysis_date = analysis_date - datetime.timedelta(days=1)
                    data_date = analysis_date
                    logging.info(f"买入点分析日期（前一天）: {data_date}")
            else:
                logging.warning("无法获取ClickHouse最新数据日期，使用当前日期")
                data_date = datetime.date.today()
        if test_mode:
            # 测试模式：只处理少量股票，使用较低的数据要求
            logging.info("买入点测试模式：处理1000只股票")
            stocks_data = data_provider.get_data(
                date=data_date, 
                limit_stocks=1000,   # 测试模式随机选择1000只股票
                limit_days=30,      # 测试模式使用30天历史数据
                min_data_days=25   # 测试模式最少需要25天数据
            )
            
            logging.info(f"测试模式获取到 {len(stocks_data)} 只股票的数据")
            
        else:
            # 生产模式：分批处理所有股票
            total_stocks = data_provider.get_total_stock_count()
            logging.info(f"买入点生产模式：总股票数量 {total_stocks}")
            
            # 买入点批次可以较大，因为数据量相对较小
            batch_size = 100  # 较大批次，因为买入点数据量相对较小
            total_batches = (total_stocks + batch_size - 1) // batch_size
            
            logging.info(f"买入点分批策略：每批 {batch_size} 只股票，共 {total_batches} 批")
            
            # 动态计算进程数 - 减少并发数避免资源竞争
            cpu_cores = mp.cpu_count()
            optimal_workers = min(
                max(1, cpu_cores // 2),  # 使用一半CPU核心，避免过度并发
                4,                       # 最多4个进程，减少ClickHouse连接压力
                total_batches            # 不超过总批次数
            )
            
            logging.info(f"买入点使用 {optimal_workers} 个进程（CPU核心数: {cpu_cores}）")
            
            all_stocks_data = {}
            
            # 使用进程池处理买入点
            with concurrent.futures.ProcessPoolExecutor(
                max_workers=optimal_workers,
                initializer=init_buy_point_process_pool
            ) as executor:
                
                futures = []
                
                # 提交所有批次任务
                for batch_idx in range(total_batches):
                    offset = batch_idx * batch_size
                    stock_codes = data_provider.get_stock_codes_batch(batch_size, offset)
                    
                    if stock_codes:
                        logging.info(f"提交买入点批次 {batch_idx + 1}/{total_batches}，包含 {len(stock_codes)} 只股票")
                        
                        future = executor.submit(
                            process_buy_point_batch, 
                            stock_codes, 
                            data_date
                        )
                        futures.append((future, batch_idx + 1))
                
                # 收集处理结果
                completed_batches = 0
                future_to_batch = {f[0]: f[1] for f in futures}
                
                for future in concurrent.futures.as_completed(
                    [f[0] for f in futures], 
                    timeout=900  # 增加到15分钟超时，给足够时间处理
                ):
                    batch_num = future_to_batch[future]
                    try:
                        batch_result = future.result()
                        
                        if batch_result:
                            all_stocks_data.update(batch_result)
                            completed_batches += 1
                            
                            progress = completed_batches / total_batches * 100
                            logging.info(
                                f"买入点批次完成: {completed_batches}/{total_batches} "
                                f"({progress:.1f}%)，当前股票数: {len(all_stocks_data)}"
                            )
                        else:
                            logging.warning(f"买入点批次 {batch_num} 返回空数据")
                            
                    except concurrent.futures.TimeoutError:
                        logging.error(f"买入点批次 {batch_num} 处理超时，可能需要增加超时时间或减少批次大小")
                    except Exception as e:
                        logging.error(f"买入点批次 {batch_num} 处理异常: {e}")
                        import traceback
                        traceback.print_exc()
            
            stocks_data = all_stocks_data
        
        # 关闭主进程连接
        data_provider.close()
        
        # 验证数据获取结果
        if not stocks_data:
            logging.error("无法获取买入点数据，流程终止")
            return
        
        logging.info(f"买入点数据获取完成，共获得 {len(stocks_data)} 只股票的数据")
        
        # 向量化计算买入点
        logging.info("开始计算买入点...")
        results = run_buy_point_vectorized_optimized(stocks_data, date=data_date)
        
        if results is None:
            logging.error("买入点识别失败")
            return
        
        logging.info(f"买入点识别完成，处理了 {len(results)} 只股票")
        
        # 存储结果
        logging.info("开始存储买入点结果...")
        store_buy_point_patterns_optimized(results, data_date)
        logging.info("买入点识别流程完成！")
        
    except Exception as e:
        logging.error(f"多进程买入点识别失败: {e}")
        import traceback
        traceback.print_exc()

def run_buy_point_vectorized_optimized(stocks, date=None):
    """优化版买入点向量化计算"""
    data = {}
    columns = {}  # 买入点分析不需要特定的列定义
    
    stock_count = len(stocks)
    cpu_count = mp.cpu_count()
    
    # 买入点计算线程数较多，因为计算相对简单
    if stock_count <= 50:
        optimal_workers = min(stock_count, cpu_count)
    elif stock_count <= 200:
        optimal_workers = min(32, cpu_count * 2)
    else:
        optimal_workers = min(64, cpu_count * 3)
    
    logging.info(
        f"买入点计算配置：{optimal_workers} 个线程处理 {stock_count} 只股票 "
        f"(CPU: {cpu_count}核)"
    )
    
    try:
        start_time = datetime.datetime.now()
        
        with concurrent.futures.ThreadPoolExecutor(max_workers=optimal_workers) as executor:
            future_to_data = {}
            for k in stocks:
                # 计算买入点
                future = executor.submit(
                    process_stock_buy_points, 
                    k,              # 股票标识
                    stocks[k],      # K线历史数据
                    columns,        # 列定义（买入点不需要）
                    date=date      # 计算日期
                )
                future_to_data[future] = k
            
            # 收集结果
            completed_count = 0
            error_count = 0
            total_count = len(future_to_data)
            buy_point_count = 0
            
            logging.info(f"开始并行计算 {total_count} 只股票的买入点...")
            
            for future in concurrent.futures.as_completed(
                future_to_data, 
                timeout=720  # 增加到12分钟超时，买入点计算可能较耗时
            ):
                stock = future_to_data[future]
                try:
                    _data_ = future.result()
                    if _data_ is not None:
                        data[stock] = _data_
                        
                        # 检查是否发现买入点
                        if isinstance(_data_, dict) and stock in _data_:
                            stock_df = _data_[stock]
                            if isinstance(stock_df, pd.DataFrame) and 'is_buy_point' in stock_df.columns:
                                if stock_df['is_buy_point'].iloc[0]:
                                    buy_point_count += 1
                                    buy_score = stock_df['buy_point_score'].iloc[0]
                                    buy_level = stock_df['buy_level'].iloc[0]
                                    logging.info(f"发现买入点: {stock[1]} ({stock[2]}) - {buy_level} ({buy_score}分)")
                    
                    completed_count += 1
                    
                    # 进度报告：每处理100只股票报告一次
                    if completed_count % 100 == 0:
                        progress = completed_count / total_count * 100
                        elapsed = (datetime.datetime.now() - start_time).total_seconds()
                        avg_time = elapsed / completed_count
                        eta = (total_count - completed_count) * avg_time
                        
                        logging.info(
                            f"买入点计算进度: {completed_count}/{total_count} "
                            f"({progress:.1f}%)，发现买入点: {buy_point_count}只，"
                            f"平均用时: {avg_time:.2f}s/只，预计剩余: {eta/60:.1f}分钟"
                        )
                        
                except concurrent.futures.TimeoutError:
                    error_count += 1
                    logging.error(f"股票 {stock[1]} 买入点计算超时")
                except Exception as e:
                    error_count += 1
                    logging.error(f"股票 {stock[1]} 买入点计算异常: {e}")
                    
        # 计算完成统计
        total_time = (datetime.datetime.now() - start_time).total_seconds()
        success_rate = (len(data) / total_count * 100) if total_count > 0 else 0
        
        logging.info(
            f"买入点计算完成！"
            f"成功: {len(data)}只，失败: {error_count}只，"
            f"成功率: {success_rate:.1f}%，发现买入点: {buy_point_count}只，"
            f"总用时: {total_time/60:.1f}分钟"
        )
        
    except Exception as e:
        logging.error(f"买入点计算整体异常: {e}")
        import traceback
        traceback.print_exc()
    
    return data if data else None

def process_stock_buy_points(stock_key, stock_data, columns, date=None):
    """处理单只股票的买入点识别"""
    try:
        # 计算买入点
        buy_point_result = bpr.get_buy_point_recognition(stock_key, stock_data, columns, date)
        
        return buy_point_result
        
    except Exception as e:
        logging.error(f"处理股票 {stock_key[1]} 买入点时出错: {e}")
        return None

def store_buy_point_patterns_optimized(results, date):
    """优化版批量存储买入点结果 - 包含未来5天价格趋势分析"""
    data_provider = ClickHouseDataProvider()
    try:
        if not results:
            logging.warning("没有买入点数据需要存储")
            return
        
        buy_point_table_name = 'buy_point_pattern_data'  # 使用小写表名
        
        # 处理买入点数据
        buy_point_data_rows = []
        
        # 统计趋势分布
        trend_stats = {'upward': 0, 'sideways': 0, 'downward': 0, 'unknown': 0}
        
        for stock_key, stock_data in results.items():
            try:
                # 买入点存储逻辑：存储到分析日期的下一天
                # 例如：基于2025-09-02的数据分析，买入点数据存储到2025-09-03
                if date:
                    if isinstance(date, str):
                        analysis_date = datetime.datetime.strptime(date, "%Y-%m-%d").date()
                    else:
                        analysis_date = date
                    
                    # 存储日期 = 分析日期 + 1天
                    storage_date = analysis_date + datetime.timedelta(days=1)
                    date_str = storage_date.strftime('%Y-%m-%d')
                    logging.debug(f"买入点存储日期: {date_str} (基于分析日期 {date})")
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
                
                # 检查是否为买入点，如果是则添加到买入点表
                if 'is_buy_point' in stock_data.columns and stock_data['is_buy_point'].iloc[0]:
                    buy_point_row = base_row.copy()
                    
                    # 买入点相关字段
                    buy_point_fields = {
                        'buy_point_score', 'ma_score', 'ma_desc', 'macd_score', 
                        'macd_desc', 'volume_score', 'volume_desc', 'price_score', 
                        'price_desc', 'tech_score', 'tech_desc', 'change_5', 
                        'change_10', 'change_20', 'current_price', 'high_60', 
                        'low_60', 'is_buy_point', 'buy_level'
                    }
                    
                    # 只添加买入点相关字段
                    for col in buy_point_fields:
                        if col in stock_data.columns:
                            value = stock_data[col].iloc[0]
                            buy_point_row[col] = value
                        else:
                            buy_point_row[col] = None
                    
                    # 获取买入点价格
                    buy_point_price = buy_point_row.get('current_price', 0)

                    # 如果current_price为0，尝试从其他字段获取价格
                    if buy_point_price <= 0:
                        # 尝试从stock_data中直接获取最新收盘价
                        if 'close' in stock_data.columns:
                            buy_point_price = stock_data['close'].iloc[-1]  # 最新收盘价
                        elif 'current_price' in stock_data.columns:
                            buy_point_price = stock_data['current_price'].iloc[0]

                    logging.info(f"股票 {stock_key[1]} 买入点价格: {buy_point_price}")
                    
                    # 获取未来5天价格数据并分析趋势
                    future_data = data_provider.get_future_price_data(stock_key[1], analysis_date.strftime('%Y-%m-%d'), days=5)
                    trend_analysis = analyze_price_trend(future_data, buy_point_price)
                    
                    # 添加趋势分析字段
                    buy_point_row.update({
                        'trend_direction': trend_analysis['trend_direction'],
                        'max_gain_5d': trend_analysis['max_gain'],
                        'max_loss_5d': trend_analysis['max_loss'],
                        'final_change_5d': trend_analysis['final_change'],
                        'trend_strength_5d': trend_analysis['trend_strength'],
                        'price_sequence_5d': ','.join([str(p) for p in trend_analysis['price_sequence']])
                    })
                    
                    # 统计趋势分布
                    trend_stats[trend_analysis['trend_direction']] += 1
                    
                    buy_point_data_rows.append(buy_point_row)
                    
                    if 'buy_level' in buy_point_row:
                        logging.info(f"发现买入点: {stock_key[1]} ({stock_key[2]}) - {buy_point_row['buy_level']} ({buy_point_row.get('buy_point_score', 0)}分) - 趋势: {trend_analysis['trend_direction']}")
                
            except Exception as e:
                logging.error(f"处理股票 {stock_key} 数据时出错: {e}")
                continue
        
        # 存储买入点数据
        if buy_point_data_rows:
            try:
                buy_point_data = pd.DataFrame(buy_point_data_rows)
        
                if mdb.checkTableIsExist(buy_point_table_name):
                    # 删除旧数据 - 使用与数据行相同的日期
                    delete_sql = f"DELETE FROM {buy_point_table_name} WHERE date = '{date_str}'"
                    mdb.executeSql(delete_sql)
                    logging.info(f"已删除日期 {date_str} 的旧买入点数据")
                    
                    # 插入新数据
                    buy_point_data.to_sql(
                        buy_point_table_name,
                        con=mdb.engine(),
                        if_exists='append',
                        index=False,
                        method='multi',
                        chunksize=1000
                    )
                    logging.info(f"买入点数据存储完成：{len(buy_point_data)} 条")
                else:
                    logging.error(f"买入点表 {buy_point_table_name} 不存在")
            except Exception as e:
                logging.error(f"买入点数据存储失败: {e}")

        data_provider.close()
        
        # 输出趋势统计
        total_buy_points = len(buy_point_data_rows)
        if total_buy_points > 0:
            logging.info("=== 买入点后5天趋势分析统计 ===")
            logging.info(f"总买入点数量: {total_buy_points}")
            logging.info(f"向上趋势: {trend_stats['upward']} ({trend_stats['upward']/total_buy_points*100:.1f}%)")
            logging.info(f"横向趋势: {trend_stats['sideways']} ({trend_stats['sideways']/total_buy_points*100:.1f}%)")
            logging.info(f"向下趋势: {trend_stats['downward']} ({trend_stats['downward']/total_buy_points*100:.1f}%)")
            logging.info(f"未知趋势: {trend_stats['unknown']} ({trend_stats['unknown']/total_buy_points*100:.1f}%)")
        
        logging.info(f"买入点数据存储完成！买入点: {len(buy_point_data_rows)} 条")
            
    except Exception as e:
        logging.error(f"批量存储买入点数据失败: {e}")
        import traceback
        traceback.print_exc()

def main_buy_point():
    """买入点识别主函数"""
    import argparse
    
    parser = argparse.ArgumentParser(description='买入点识别 - 独立版本')
    parser.add_argument('--test', action='store_true', help='测试模式')
    parser.add_argument('--date', type=str, help='指定计算日期 (YYYY-MM-DD)')
    args = parser.parse_args()
    
    # 配置日志
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(levelname)s - %(message)s'
    )
    
    if args.test:
        logging.info("启动买入点测试模式")
        if args.date:
            try:
                year, month, day = args.date.split('-')
                test_date = datetime.date(int(year), int(month), int(day))
                logging.info(f"测试模式使用指定日期: {test_date}")
            except Exception as e:
                logging.error(f"测试模式日期格式错误: {e}")
                test_date = datetime.date.today()
        else:
            test_date = datetime.date.today()
            logging.info(f"测试模式使用当前日期: {test_date}")
        prepare_buy_point_multiprocess(test_date, test_mode=True)
    else:
        logging.info("启动买入点生产模式")
        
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
        prepare_buy_point_multiprocess(target_date, test_mode=False)

if __name__ == "__main__":
    main_buy_point() 