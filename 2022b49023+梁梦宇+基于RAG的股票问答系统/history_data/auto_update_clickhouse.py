#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import os
import sys
import logging
import pandas as pd
import datetime
from datetime import date, timedelta
import clickhouse_connect
import baostock as bs
import glob
import re

# 添加项目路径
current_dir = os.path.dirname(os.path.abspath(__file__))
sys.path.append(current_dir)

from db_engine import create_clickhouse_client, create_stock_history_table_clickhouse, CODE_MAP_CSV

class ClickHouseAutoUpdater:
    """ClickHouse自动更新器 - 支持AData、baostock、akshare多数据源"""
    
    def __init__(self):
        self.client = None
        self.current_year = datetime.datetime.now().year
        self.table_name = "cn_stock_history"  # 使用单表设计
        
        # 数据源优先级配置
        self.data_sources = {
            'adata': {'priority': 1, 'available': False},
            'baostock': {'priority': 2, 'available': False}, 
            'akshare': {'priority': 3, 'available': False}
        }
        
        self._check_data_sources()
        
    def _check_data_sources(self):
        """检查各数据源可用性"""
        # 检查AData
        try:
            import adata
            self.data_sources['adata']['available'] = True
            logging.info("AData数据源可用")
        except ImportError:
            logging.warning("AData未安装: pip install adata")
            
        # 检查baostock
        try:
            import baostock as bs
            self.data_sources['baostock']['available'] = True
            logging.info("Baostock数据源可用")
        except ImportError:
            logging.warning("Baostock未安装")
            
        # 检查akshare
        try:
            import akshare as ak
            self.data_sources['akshare']['available'] = True
            logging.info("Akshare数据源可用")
        except ImportError:
            logging.warning("Akshare未安装")
    
    def connect(self):
        """连接到ClickHouse"""
        try:
            self.client = create_clickhouse_client()
            if self.client:
                logging.info("ClickHouse连接成功")
                return True
            else:
                logging.error("ClickHouse连接失败")
                return False
        except Exception as e:
            logging.error(f"连接ClickHouse失败: {e}")
            return False
    
    def ensure_table_exists(self):
        """确保表存在，如果不存在则创建"""
        try:
            # 检查表是否存在
            result = self.client.query(f"SELECT 1 FROM {self.table_name} LIMIT 1")
            logging.info(f"表 {self.table_name} 已存在")
            return True
        except Exception:
            logging.info(f"表 {self.table_name} 不存在，开始创建...")
            return create_stock_history_table_clickhouse(self.client)
    def get_stock_codes_from_excel(self, excel_file_path):
        """从Excel文件中获取股票代码"""
        try:
            stock_codes = []
            
            # 尝试读取Excel文件
            try:
                df = pd.read_excel(excel_file_path)
            except:
                # 如果Excel读取失败，尝试作为HTML读取
                df = pd.read_html(excel_file_path)[0]
            
            logging.info(f"从Excel文件读取到 {len(df)} 行数据")
            logging.info(f"列名: {list(df.columns)}")
            
            # 查找股票代码列（通常是第一列或包含'代码'的列）
            code_column = None
            for i, col in enumerate(df.columns):
                if '代码' in str(col) or i == 0:  # 第一列或包含'代码'的列
                    code_column = col
                    break
            
            if code_column is None:
                logging.error("未找到股票代码列")
                return []
            
            logging.info(f"使用列 '{code_column}' 作为股票代码列")
            
            # 提取股票代码
            for _, row in df.iterrows():
                code = str(row[code_column]).strip()
                
                # 跳过表头行
                if '代码' in code or code == 'nan':
                    continue
                
                # 标准化股票代码格式 - 转换为数据库格式
                if '.' in code:
                    # 已经是 market.code 格式，需要转换为 sh.600050 格式
                    parts = code.split('.')
                    if len(parts) == 2:
                        stock_code = parts[0]
                        market = parts[1].lower()
                        converted_code = f'{market}.{stock_code}'
                        stock_codes.append(converted_code)
                    else:
                        logging.warning(f'无法解析股票代码格式: {code}')
                        continue
                else:
                    # 需要添加市场前缀
                    if code.startswith('6'):
                        stock_codes.append(f'sh.{code}')
                    elif code.startswith(('0', '3')):
                        stock_codes.append(f'sz.{code}')
                    elif code.startswith(('43', '83', '87')):
                        stock_codes.append(f'bj.{code}')
                    else:
                        logging.warning(f'无法识别股票代码 {code} 的市场')
                        continue

            
            # 去重
            stock_codes = list(set(stock_codes))
            
            logging.info(f"从Excel文件提取到 {len(stock_codes)} 只股票代码")
            logging.info(f"前10个股票代码: {stock_codes[:10]}")
            
            return stock_codes
            
        except Exception as e:
            logging.error(f"从Excel文件获取股票代码失败: {e}")
            import traceback
            logging.debug(f"详细错误信息: {traceback.format_exc()}")
            return []

    def update_excel_stocks(self, excel_file_path):
        """更新Excel文件中指定的股票数据"""
        try:
            if not self.connect():
                return False
            
            if not self.ensure_table_exists():
                logging.error("无法确保表存在")
                return False
            
            # 从Excel文件获取股票代码
            stock_codes = self.get_stock_codes_from_excel(excel_file_path)
            if not stock_codes:
                logging.error("没有找到股票代码")
                return False
            
            logging.info(f"开始更新Excel文件中的 {len(stock_codes)} 只股票数据")
            
            success_count = 0
            failed_count = 0
            
            for i, stock_code in enumerate(stock_codes):
                try:
                    logging.info(f"更新股票 {stock_code} ({i+1}/{len(stock_codes)})")
                    
                    # 获取该股票最新数据的日期
                    latest_date = self.get_latest_date_for_stock(stock_code)
                    
                    if latest_date:
                        # 增量更新：从最新日期后一天开始
                        if isinstance(latest_date, datetime.date):
                            start_date = latest_date + timedelta(days=1)
                        else:
                            start_date = latest_date.date() + timedelta(days=1)
                        
                        if start_date >= datetime.datetime.now().date():
                            logging.info(f"股票 {stock_code} 数据已是最新")
                            success_count += 1
                            continue
                    else:
                        # 全量更新
                        start_date = None
                    
                    # 更新数据
                    if self.update_stock_data(stock_code, start_date=start_date):
                        success_count += 1
                    else:
                        failed_count += 1
                        
                except Exception as e:
                    logging.error(f"更新股票 {stock_code} 时出错: {e}")
                    import traceback
                    logging.debug(f"详细错误信息: {traceback.format_exc()}")
                    failed_count += 1
                    continue
            
            logging.info(f"Excel股票更新完成！成功: {success_count}, 失败: {failed_count}")
            return True
            
        except Exception as e:
            logging.error(f"更新Excel股票失败: {e}")
            return False
        finally:
            if self.client:
                self.client.close()
    def get_stock_codes(self, shard=None, include_bj=True):
        """获取所有股票代码，支持分片处理和北交所股票"""
        try:
            stock_codes = []
            
            # 方法1: 从code_map.csv获取sh/sz股票代码
            code_map_path = os.path.join(current_dir, 'code_map.csv')
            if os.path.exists(code_map_path):
                df = pd.read_csv(code_map_path)
                
                # 过滤flag=True的股票（SH/SZ股票）
                if 'flag' in df.columns:
                    df = df[df['flag'] == True]
                    logging.info(f"从code_map.csv筛选出 {len(df)} 只待更新的sh/sz股票")
                
                # 应用分片逻辑（如果指定）
                if shard is not None:
                    df = df[df.index % 3 == shard]
                    logging.info(f"分片 {shard}: 处理 {len(df)} 只股票")
                
                for _, row in df.iterrows():
                    market = row['market'].lower()
                    code = row['code']
                    stock_codes.append(f"{market}.{code}")
                
                logging.info(f"从code_map.csv获取到 {len(stock_codes)} 只sh/sz股票")
            else:
                logging.warning("code_map.csv 文件不存在，跳过sh/sz股票")
            
            # 方法2: 如果需要包含北交所股票，动态获取
            if include_bj and self.data_sources['akshare']['available']:
                try:
                    import akshare as ak
                    logging.info("正在获取北交所股票列表...")
                    
                    # 获取北交所股票
                    bj_stock_info = ak.stock_info_bj_name_code()
                    if not bj_stock_info.empty and '证券代码' in bj_stock_info.columns:
                        bj_stocks = []
                        for _, row in bj_stock_info.iterrows():
                            code = str(row['证券代码']).strip()
                            bj_stocks.append(f"bj.{code}")
                        
                        stock_codes.extend(bj_stocks)
                        logging.info(f"动态获取到 {len(bj_stocks)} 只北交所股票")
                    else:
                        logging.warning("未能获取北交所股票列表")
                        
                except Exception as e:
                    logging.warning(f"获取北交所股票失败: {e}")
            
            logging.info(f"总共获取到 {len(stock_codes)} 只股票（包含所有市场）")
            return stock_codes
            
        except Exception as e:
            logging.error(f"获取股票代码失败: {e}")
            return []
    
    def extract_market_from_code(self, code):
        """从股票代码中提取市场信息 - 支持前后格式，包含北交所"""
        code = str(code).strip().lower()
        
        # 包含sh的（前后都支持）
        if 'sh' in code:
            return 'sh'
        elif 'sz' in code:
            return 'sz'
        elif 'bj' in code:
            return 'bj'
        else:
            # 根据数字代码推断市场
            clean_code = re.sub(r'[^\d]', '', code)
            if clean_code.startswith('6'):
                return 'sh'  # 6开头通常是上交所
            elif clean_code.startswith(('0', '3')):
                return 'sz'  # 0和3开头通常是深交所
            elif clean_code.startswith(('43', '83', '87')):
                return 'bj'  # 43、83、87开头是北交所
            else:
                return 'unknown'
    
    def clean_stock_code(self, code):
        """清理股票代码，去掉市场前缀/后缀，只保留数字"""
        code = str(code).strip()
        
        # 去掉前缀格式：sh.600000 -> 600000
        code = re.sub(r'^(sh\.|sz\.|bj\.)', '', code)
        
        # 去掉后缀格式：600000.sh -> 600000  
        code = re.sub(r'\.(sh|sz|bj)$', '', code)
        
        return code
    
    def get_latest_date_for_stock(self, code):
        """获取指定股票的最新数据日期"""
        try:
            clean_code = self.clean_stock_code(code)
            sql = f"SELECT max(date) FROM {self.table_name} WHERE code = '{clean_code}'"
            result = self.client.query(sql)
            if result.result_rows and result.result_rows[0][0]:
                return result.result_rows[0][0]
            return None
        except Exception as e:
            logging.error(f"获取股票 {code} 最新日期失败: {e}")
            return None
    
    def normalize_stock_code(self, code):
        """标准化股票代码为baostock格式 (market.code)"""
        market = self.extract_market_from_code(code)
        clean_code = self.clean_stock_code(code)
        return f"{market}.{clean_code}"

    def update_stock_data_adata(self, stock_code, start_date=None, end_date=None):
        """使用AData更新股票数据（支持所有市场）"""
        try:
            import adata
            
            # 提取纯数字代码
            clean_code = self.clean_stock_code(stock_code)
            logging.debug(f"开始使用AData更新股票 {stock_code} -> {clean_code}，start_date: {start_date}, end_date: {end_date}")
            
            # 确定日期范围
            start_date_str = start_date.strftime('%Y-%m-%d') if start_date else '2000-01-01'
            end_date_str = end_date.strftime('%Y-%m-%d') if end_date else datetime.datetime.now().strftime('%Y-%m-%d')
            
            # 使用AData获取股票历史数据
            df = adata.stock.market.get_market(
                stock_code=clean_code,
                start_date=start_date_str,
                end_date=end_date_str,
                k_type=1  # 日K线
            )
            
            if df.empty:
                logging.warning(f"股票 {stock_code} 通过AData没有获取到数据")
                return False
            
            # 数据格式转换，适配统一格式
            df_converted = pd.DataFrame()
            df_converted['date'] = df['trade_date'] if 'trade_date' in df.columns else df['trade_time']
            df_converted['code'] = stock_code  # 保持原格式
            df_converted['open'] = df['open']
            df_converted['high'] = df['high'] 
            df_converted['low'] = df['low']
            df_converted['close'] = df['close']
            df_converted['preclose'] = df.get('pre_close', df['close'].shift(1))
            df_converted['volume'] = df['volume']
            df_converted['amount'] = df.get('amount', df.get('money', 0))
            df_converted['adjustflag'] = 3  # 前复权
            df_converted['turn'] = df.get('turn', 0)
            df_converted['tradestatus'] = 1  # 正常交易
            df_converted['pctChg'] = df.get('pct_change', df.get('p_change', 0))
            df_converted['isST'] = 0  # 默认非ST
            
            # 处理第一行的preclose
            if len(df_converted) > 0 and pd.isna(df_converted.loc[0, 'preclose']):
                df_converted.loc[0, 'preclose'] = df_converted.loc[0, 'close']
            
            logging.info(f"股票 {stock_code} 通过AData获取到 {len(df_converted)} 条记录")
            return self.process_and_insert_data(df_converted, stock_code)
            
        except ImportError:
            logging.error("需要安装AData: pip install adata")
            return False
        except Exception as e:
            logging.error(f"使用AData更新股票 {stock_code} 数据失败: {e}")
            import traceback
            logging.debug(f"详细错误信息: {traceback.format_exc()}")
            return False

    def update_stock_data_baostock(self, stock_code, start_date=None, end_date=None):
        """使用baostock更新股票数据（仅支持sh/sz）"""
        try:
            # 标准化股票代码
            normalized_code = self.normalize_stock_code(stock_code)
            
            # 登录baostock
            lg = bs.login()
            if lg.error_code != '0':
                logging.error(f"baostock登录失败: {lg.error_msg}")
                return False
            
            logging.debug(f"开始使用Baostock更新股票 {stock_code} -> {normalized_code}，start_date: {start_date}, end_date: {end_date}")
            
            try:
                # 获取历史数据
                start_date_str = start_date.strftime('%Y-%m-%d') if start_date else '2000-01-01'
                end_date_str = end_date.strftime('%Y-%m-%d') if end_date else datetime.datetime.now().strftime('%Y-%m-%d')
                
                rs = bs.query_history_k_data_plus(
                    normalized_code,
                    "date,code,open,high,low,close,preclose,volume,amount,adjustflag,turn,tradestatus,pctChg,isST",
                    start_date=start_date_str,
                    end_date=end_date_str,
                    frequency="d",
                    adjustflag="3"
                )
                
                if rs.error_code != '0':
                    logging.error(f"获取股票 {stock_code} 数据失败: {rs.error_msg}")
                    return False
                
                # 收集数据
                data_list = []
                while (rs.error_code == '0') & rs.next():
                    data_list.append(rs.get_row_data())
                
                if not data_list:
                    logging.warning(f"股票 {stock_code} 没有数据")
                    return False
                
                # 转换为DataFrame
                df = pd.DataFrame(data_list, columns=rs.fields)
                
                return self.process_and_insert_data(df, stock_code)
                
            finally:
                bs.logout()
                
        except Exception as e:
            logging.error(f"使用Baostock更新股票 {stock_code} 数据失败: {e}")
            import traceback
            logging.debug(f"详细错误信息: {traceback.format_exc()}")
            return False

    def update_stock_data_akshare(self, stock_code, start_date=None, end_date=None):
        """使用akshare更新北交所股票数据"""
        try:
            import akshare as ak
            
            # 提取纯数字代码
            clean_code = self.clean_stock_code(stock_code)
            logging.debug(f"开始使用Akshare更新北交所股票 {stock_code} -> {clean_code}，start_date: {start_date}, end_date: {end_date}")
            
            # 确定日期范围
            start_date_str = start_date.strftime('%Y%m%d') if start_date else '20210101'  # 北交所2021年成立
            end_date_str = end_date.strftime('%Y%m%d') if end_date else datetime.datetime.now().strftime('%Y%m%d')
            
            # 使用akshare获取北交所股票历史数据
            df = ak.stock_zh_a_hist(
                symbol=clean_code,
                period="daily",
                start_date=start_date_str,
                end_date=end_date_str,
                adjust="qfq"  # 前复权
            )
            
            if df.empty:
                logging.warning(f"股票 {stock_code} 没有数据")
                return False
            
            # 数据格式转换，适配baostock格式
            df_converted = pd.DataFrame()
            df_converted['date'] = df['日期']
            df_converted['code'] = stock_code  # 保持原格式
            df_converted['open'] = df['开盘']
            df_converted['high'] = df['最高']
            df_converted['low'] = df['最低']
            df_converted['close'] = df['收盘']
            df_converted['preclose'] = df['收盘'].shift(1)  # 前一日收盘价
            df_converted['volume'] = df['成交量']
            df_converted['amount'] = df['成交额']
            df_converted['adjustflag'] = 3  # 前复权
            df_converted['turn'] = df.get('换手率', 0)
            df_converted['tradestatus'] = 1  # 正常交易
            df_converted['pctChg'] = df.get('涨跌幅', 0)
            df_converted['isST'] = 0  # 默认非ST
            
            # 处理第一行的preclose
            if len(df_converted) > 0:
                df_converted.loc[0, 'preclose'] = df_converted.loc[0, 'close']
            
            logging.info(f"股票 {stock_code} 通过akshare获取到 {len(df_converted)} 条记录")
            return self.process_and_insert_data(df_converted, stock_code)
            
        except ImportError:
            logging.error("需要安装akshare: pip install akshare")
            return False
        except Exception as e:
            logging.error(f"使用akshare更新股票 {stock_code} 数据失败: {e}")
            import traceback
            logging.debug(f"详细错误信息: {traceback.format_exc()}")
            return False

    def update_stock_data(self, stock_code, start_date=None, end_date=None):
        """更新单只股票的数据 - 智能选择最佳数据源"""
        market = self.extract_market_from_code(stock_code)
        
        # 获取可用数据源列表，按优先级排序
        available_sources = []
        for source, config in sorted(self.data_sources.items(), key=lambda x: x[1]['priority']):
            if config['available']:
                available_sources.append(source)
        
        if not available_sources:
            logging.error("没有可用的数据源")
            return False
        
        logging.debug(f"股票 {stock_code} ({market}市场) 可用数据源: {available_sources}")
        
        # 按优先级尝试各数据源
        for source in available_sources:
            try:
                logging.debug(f"尝试使用 {source} 更新股票 {stock_code}")
                
                if source == 'adata':
                    # AData支持所有市场
                    result = self.update_stock_data_adata(stock_code, start_date, end_date)
                elif source == 'baostock' and market in ['sh', 'sz']:
                    # Baostock仅支持sh/sz
                    result = self.update_stock_data_baostock(stock_code, start_date, end_date)
                elif source == 'akshare':
                    # Akshare支持所有市场，但主要用于北交所
                    result = self.update_stock_data_akshare(stock_code, start_date, end_date)
                else:
                    continue  # 跳过不支持的数据源
                
                if result:
                    logging.info(f"✅ 股票 {stock_code} 使用 {source} 更新成功")
                    return True
                else:
                    logging.warning(f"⚠️ 股票 {stock_code} 使用 {source} 更新失败，尝试下一个数据源")
                    
            except Exception as e:
                logging.warning(f"⚠️ 股票 {stock_code} 使用 {source} 更新异常: {e}，尝试下一个数据源")
                continue
        
        logging.error(f"❌ 股票 {stock_code} 所有数据源都失败")
        return False

    def process_and_insert_data(self, df, stock_code):
        """处理和插入数据的通用方法"""
        try:
            # 数据清洗和转换（按照deal_clickhouse_data.py的逻辑）
            df['date'] = pd.to_datetime(df['date'])
            df['market'] = df['code'].apply(self.extract_market_from_code)
            df['code'] = df['code'].apply(self.clean_stock_code)
            
            # 将日期转换为date类型（pandas timestamp 转 python date）
            df['date'] = df['date'].dt.date
            
            # 删除不需要的列
            if 'time' in df.columns:
                df.drop(columns=['time'], inplace=True)
            
            # 重命名列以保持一致性
            if 'pctChg' in df.columns:
                df.rename(columns={'pctChg': 'p_change'}, inplace=True)
            
            # 处理空值和数据类型
            numeric_columns = ['open', 'high', 'low', 'close', 'preclose', 'volume', 'amount', 
                              'adjustflag', 'turn', 'tradestatus', 'p_change', 'isST']
            
            for col in numeric_columns:
                if col in df.columns:
                    df[col] = pd.to_numeric(df[col], errors='coerce').fillna(0)
            
            # 确保列顺序符合ClickHouse表结构
            expected_columns = [
                'date', 'code', 'market', 'open', 'high', 'low', 'close', 'preclose',
                'volume', 'amount', 'adjustflag', 'turn', 'tradestatus', 'p_change', 'isST'
            ]
            
            # 添加缺失的列
            for col in expected_columns:
                if col not in df.columns:
                    if col == 'market':
                        df[col] = self.extract_market_from_code(stock_code)
                    else:
                        df[col] = 0
            
            # 重新排序列
            df = df[expected_columns]
            
            # 检查数据是否已存在，避免重复插入
            existing_dates = set()
            if len(df) > 0:
                clean_code = self.clean_stock_code(stock_code)
                existing_result = self.client.query(f"SELECT date FROM {self.table_name} WHERE code = '{clean_code}'")
                existing_dates = {row[0] for row in existing_result.result_rows}
            
            # 过滤新数据
            new_data = df[~df['date'].isin(existing_dates)]
            
            if len(new_data) == 0:
                logging.info(f"股票 {stock_code} 没有新数据需要更新")
                return True
            
            # 插入新数据到ClickHouse
            logging.info(f"开始插入股票 {stock_code} 的 {len(new_data)} 条新数据...")
            start_time = datetime.datetime.now()
            
            # 使用clickhouse_connect的insert_df方法批量插入
            # 分批插入数据以避免分区过多问题
            batch_size = 1000  # 每批1000条记录
            total_records = len(new_data)
            success_count = 0
            
            logging.info(f'开始分批插入股票 {stock_code} 的 {total_records} 条新数据...')
            
            for j in range(0, total_records, batch_size):
                batch_data = new_data.iloc[j:j+batch_size]
                batch_num = j // batch_size + 1
                total_batches = (total_records + batch_size - 1) // batch_size
                
                try:
                    logging.info(f'插入第 {batch_num}/{total_batches} 批数据 ({len(batch_data)} 条记录)')
                    self.client.insert_df(self.table_name, batch_data)
                    success_count += len(batch_data)
                except Exception as e:
                    logging.error(f'第 {batch_num} 批数据插入失败: {e}')
                    continue
            
            logging.info(f'股票 {stock_code} 数据更新完成，成功插入 {success_count}/{total_records} 条记录')
            return success_count > 0
            
            end_time = datetime.datetime.now()
            duration = (end_time - start_time).total_seconds()
            
            logging.info(f"股票 {stock_code} 数据更新完成，插入 {len(new_data)} 条记录，耗时: {duration:.2f} 秒")
            return True
            
        except Exception as e:
            logging.error(f"处理和插入股票 {stock_code} 数据失败: {e}")
            import traceback
            logging.debug(f"详细错误信息: {traceback.format_exc()}")
            return False
    
    def incremental_update(self, shard=None, include_bj=True):
        """增量更新所有股票数据"""
        try:
            if not self.connect():
                return False
            
            if not self.ensure_table_exists():
                logging.error("无法确保表存在")
                return False
            
            stock_codes = self.get_stock_codes(shard=shard, include_bj=include_bj)
            if not stock_codes:
                logging.error("没有找到股票代码")
                return False
            
            logging.info(f"开始增量更新 {len(stock_codes)} 只股票的数据")
            
            success_count = 0
            failed_count = 0
            
            for i, stock_code in enumerate(stock_codes):
                try:
                    logging.info(f"更新股票 {stock_code} ({i+1}/{len(stock_codes)})")
                    
                    # 获取该股票最新数据的日期
                    latest_date = self.get_latest_date_for_stock(stock_code)
                    
                    if latest_date:
                        # 增量更新：从最新日期后一天开始
                        if isinstance(latest_date, datetime.date):
                            start_date = latest_date + timedelta(days=1)
                        else:
                            start_date = latest_date.date() + timedelta(days=1)
                        
                        if start_date >= datetime.datetime.now().date():
                            logging.info(f"股票 {stock_code} 数据已是最新")
                            success_count += 1
                            continue
                    else:
                        # 全量更新
                        start_date = None
                    
                    # 更新数据
                    if self.update_stock_data(stock_code, start_date=start_date):
                        success_count += 1
                    else:
                        failed_count += 1
                        
                except Exception as e:
                    logging.error(f"更新股票 {stock_code} 时出错: {e}")
                    import traceback
                    logging.debug(f"详细错误信息: {traceback.format_exc()}")
                    failed_count += 1
                    continue
            
            logging.info(f"增量更新完成！成功: {success_count}, 失败: {failed_count}")
            return True
            
        except Exception as e:
            logging.error(f"增量更新失败: {e}")
            return False
        finally:
            if self.client:
                self.client.close()
    
    def full_update(self, shard=None, include_bj=True):
        """全量更新所有股票数据"""
        try:
            if not self.connect():
                return False
            
            if not self.ensure_table_exists():
                logging.error("无法确保表存在")
                return False
            
            stock_codes = self.get_stock_codes(shard=shard, include_bj=include_bj)
            if not stock_codes:
                logging.error("没有找到股票代码")
                return False
            
            logging.info(f"开始全量更新 {len(stock_codes)} 只股票的数据")
            
            success_count = 0
            failed_count = 0
            
            for i, stock_code in enumerate(stock_codes):
                try:
                    logging.info(f"更新股票 {stock_code} ({i+1}/{len(stock_codes)})")
                    
                    if self.update_stock_data(stock_code):
                        success_count += 1
                    else:
                        failed_count += 1
                        
                except Exception as e:
                    logging.error(f"更新股票 {stock_code} 时出错: {e}")
                    failed_count += 1
                    continue
            
            logging.info(f"全量更新完成！成功: {success_count}, 失败: {failed_count}")
            return True
            
        except Exception as e:
            logging.error(f"全量更新失败: {e}")
            return False
        finally:
            if self.client:
                self.client.close()
    
    def check_data_stats(self):
        """检查数据统计"""
        try:
            if not self.connect():
                return
            
            logging.info(f"\n检查ClickHouse数据统计...")
            
            # 总记录数
            total_count = self.client.query(f"SELECT count() FROM {self.table_name}").result_rows[0][0]
            logging.info(f"总记录数: {total_count:,}")
            
            # 按市场统计
            market_stats = self.client.query(f"""
                SELECT market, count() as count, 
                       min(date) as min_date, 
                       max(date) as max_date,
                       count(DISTINCT code) as unique_stocks
                FROM {self.table_name}
                GROUP BY market 
                ORDER BY market
            """)
            
            logging.info(f"\n按市场统计:")
            logging.info("-" * 70)
            logging.info(f"{'市场':<10} {'记录数':<15} {'股票数':<10} {'起始日期':<12} {'结束日期':<12}")
            logging.info("-" * 70)
            
            market_names = {'sh': '上交所', 'sz': '深交所', 'bj': '北交所', 'unknown': '未知'}
            
            for row in market_stats.result_rows:
                market, count, min_date, max_date, unique_stocks = row
                market_display = f"{market_names.get(market, market)}({market})"
                logging.info(f"{market_display:<10} {count:<15,} {unique_stocks:<10} {min_date:<12} {max_date:<12}")
            
            # 按年份统计
            yearly_stats = self.client.query(f"""
                SELECT toYear(date) as year, count() as count
                FROM {self.table_name}
                GROUP BY year 
                ORDER BY year
            """)
            
            logging.info(f"\n按年份统计:")
            logging.info("-" * 30)
            logging.info(f"{'年份':<10} {'记录数':<15}")
            logging.info("-" * 30)
            
            for row in yearly_stats.result_rows:
                year, count = row
                logging.info(f"{year:<10} {count:<15,}")
            
            # 表大小统计
            table_size = self.client.query(f"""
                SELECT 
                    formatReadableSize(sum(bytes_on_disk)) as size_on_disk,
                    formatReadableSize(sum(data_uncompressed_bytes)) as uncompressed_size,
                    round(sum(data_compressed_bytes) / sum(data_uncompressed_bytes) * 100, 2) as compression_ratio
                FROM system.parts 
                WHERE table = '{self.table_name}' AND active = 1
            """)
            
            if table_size.result_rows:
                size_on_disk, uncompressed_size, compression_ratio = table_size.result_rows[0]
                logging.info(f"\n存储统计:")
                logging.info(f"磁盘大小: {size_on_disk}")
                logging.info(f"未压缩大小: {uncompressed_size}")
                logging.info(f"压缩率: {compression_ratio}%")
                
        except Exception as e:
            logging.error(f"检查数据统计时发生错误: {str(e)}")
        finally:
            if self.client:
                self.client.close()

def main():
    """主函数"""
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(levelname)s - %(message)s'
    )
    
    import argparse
    parser = argparse.ArgumentParser(description='ClickHouse历史数据自动更新工具 - 支持多数据源')
    parser.add_argument('--mode', choices=['incremental', 'full', 'stats', 'excel'], default='incremental',
                       help='模式：incremental(增量更新) / full(全量更新) / stats(查看统计) / excel(更新Excel文件中的股票)')
    parser.add_argument('--excel-file', type=str, default='instock/clickhouse_job/2025-09-19.xls',
                       help='Excel文件路径（仅在excel模式下使用）')
    parser.add_argument('--shard', type=int, choices=[0, 1, 2], default=None,
                       help='分片编号：0, 1, 2 (仅对sh/sz股票有效)')
    parser.add_argument('--include-bj', action='store_true', default=True,
                       help='包含北交所股票（默认包含）')
    parser.add_argument('--exclude-bj', action='store_true', default=False,
                       help='排除北交所股票')
    parser.add_argument('--data-source', choices=['auto', 'adata', 'baostock', 'akshare'], default='auto',
                       help='指定数据源：auto(自动选择) / adata(优先) / baostock / akshare')
    parser.add_argument('--install-adata', action='store_true', 
                       help='安装AData数据源')
    
    args = parser.parse_args()
    
    # 安装AData选项
    if args.install_adata:
        logging.info("正在安装AData...")
        import subprocess
        try:
            subprocess.check_call(['pip', 'install', 'adata'])
            logging.info("AData安装成功！")
        except subprocess.CalledProcessError as e:
            logging.error(f"AData安装失败: {e}")
        return
    
    updater = ClickHouseAutoUpdater()
    
    # 显示数据源状态
    logging.info("=" * 60)
    logging.info("数据源状态检查:")
    logging.info("=" * 60)
    for source, config in sorted(updater.data_sources.items(), key=lambda x: x[1]['priority']):
        status = "可用" if config['available'] else "不可用"
        priority = config['priority']
        logging.info(f"{source.upper():<10} - 优先级: {priority} - {status}")
    
    # 根据用户指定调整数据源优先级
    if args.data_source != 'auto':
        if args.data_source in updater.data_sources and updater.data_sources[args.data_source]['available']:
            # 将指定的数据源设为最高优先级
            updater.data_sources[args.data_source]['priority'] = 0
            logging.info(f"用户指定数据源: {args.data_source.upper()}")
        else:
            logging.warning(f"指定的数据源 {args.data_source} 不可用，使用自动模式")
    
    # 处理北交所包含逻辑
    include_bj = args.include_bj and not args.exclude_bj
    
    # 显示运行配置
    logging.info("=" * 60)
    logging.info(" 运行配置:")
    logging.info("=" * 60)
    if args.shard is not None:
        logging.info(f"分片模式: 处理分片 {args.shard}")
    if include_bj:
        logging.info("包含北交所股票")
    else:
        logging.info("仅处理sh/sz股票")
    
    # 显示数据源使用策略
    available_sources = [s for s, c in sorted(updater.data_sources.items(), key=lambda x: x[1]['priority']) if c['available']]
    if available_sources:
        logging.info(f"数据源使用顺序: {' -> '.join(s.upper() for s in available_sources)}")
    else:
        logging.error("没有可用的数据源！请安装 AData: pip install adata")
        return
    
    logging.info("=" * 60)
    
    if args.mode == 'incremental':
        logging.info("开始增量更新...")
        updater.incremental_update(shard=args.shard, include_bj=include_bj)
    elif args.mode == 'full':
        logging.info("开始全量更新...")
        updater.full_update(shard=args.shard, include_bj=include_bj)
    elif args.mode == 'stats':
        logging.info("查看数据统计...")
        updater.check_data_stats()
    elif args.mode == 'excel':
        logging.info(f"开始更新Excel文件中的股票: {args.excel_file}")
        updater.update_excel_stocks(args.excel_file)

if __name__ == '__main__':
    main()
