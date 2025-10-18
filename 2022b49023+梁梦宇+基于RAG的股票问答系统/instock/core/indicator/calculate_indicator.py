#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import logging
import pandas as pd
import numpy as np
import talib as tl

__author__ = 'myh '
__date__ = '2023/3/10 '


def get_indicators(data, end_date=None, threshold=1, calc_threshold=90):
    try:
        # --- 决定性修复：V3 ---
        # 1. 定义talib计算所需的所有核心数值列
        core_numeric_cols = ['open', 'high', 'low', 'close', 'preclose', 'volume', 'amount', 'pctChg']

        # 2. 严格验证数据完整性，符合用户"不全则报错"的要求
        missing_cols = [col for col in core_numeric_cols if col not in data.columns]
        if missing_cols:
            logging.error(f"DataFrame缺少talib计算所需的核心列: {', '.join(missing_cols)}")
            return None # 数据不全，无法计算，直接返回

        # 3. 强制进行数据类型转换和清洗
        for col in core_numeric_cols:
            # 首先使用pd.to_numeric强制转换为数字，无法转换的变为NaN
            data[col] = pd.to_numeric(data[col], errors='coerce')
            # 然后，也是最关键的一步，将列的数据类型强制设为float64
            data[col] = data[col].astype(np.float64)

        # 使用前向填充和后向填充处理NaN
        data.fillna(method='ffill', inplace=True)
        data.fillna(method='bfill', inplace=True)
        # --- 修复结束 ---

        if end_date is None:
            end_date = data.iloc[0]['date']
        
        # 修正：确保end_date是字符串格式
        if not isinstance(end_date, str):
            end_date = end_date.strftime("%Y-%m-%d")

        # 为了计算一些长周期指标，截取结束日期前N天的数据
        # 同时确保date列是字符串格式以便比较
        data['date'] = pd.to_datetime(data['date']).dt.strftime('%Y-%m-%d')
        data = data[data['date'] <= end_date]

        # 如果数据量少于阀值，返回空。
        if len(data.index) < calc_threshold:
            return None

        isCopy = False
        if end_date is not None:
            mask = (data['date'] <= end_date)
            data = data.loc[mask]
            isCopy = True
        if calc_threshold is not None:
            data = data.tail(n=calc_threshold)
            isCopy = True

        if isCopy:
            data = data.copy()

        with np.errstate(divide='ignore', invalid='ignore'):

            # macd
            data.loc[:, 'macd'], data.loc[:, 'macds'], data.loc[:, 'macdh'] = tl.MACD(
                data['close'].values, fastperiod=12, slowperiod=26, signalperiod=9)


            # MACD五条指标计算
            # MACD5: 快线5，慢线10，信号线5
            data.loc[:, 'macd5'], data.loc[:, 'macds5'], data.loc[:, 'macdh5'] = tl.MACD(
                data['close'].values, fastperiod=5, slowperiod=10, signalperiod=5)

            
            # MACD10: 快线10，慢线20，信号线10
            data.loc[:, 'macd10'], data.loc[:, 'macds10'], data.loc[:, 'macdh10'] = tl.MACD(
                data['close'].values, fastperiod=10, slowperiod=20, signalperiod=10)

            
            # MACD15: 快线15，慢线30，信号线15
            data.loc[:, 'macd15'], data.loc[:, 'macds15'], data.loc[:, 'macdh15'] = tl.MACD(
                data['close'].values, fastperiod=15, slowperiod=30, signalperiod=15)

            
            # MACD20: 快线20，慢线40，信号线20
            data.loc[:, 'macd20'], data.loc[:, 'macds20'], data.loc[:, 'macdh20'] = tl.MACD(
                data['close'].values, fastperiod=20, slowperiod=40, signalperiod=20)

            
            # MACD30: 快线30，慢线60，信号线30
            data.loc[:, 'macd30'], data.loc[:, 'macds30'], data.loc[:, 'macdh30'] = tl.MACD(
                data['close'].values, fastperiod=30, slowperiod=60, signalperiod=30)


            # kdjk
            data.loc[:, 'kdjk'], data.loc[:, 'kdjd'] = tl.STOCH(
                data['high'].values, data['low'].values, data['close'].values, fastk_period=9,
                slowk_period=5, slowk_matype=1, slowd_period=5, slowd_matype=1)

            data.loc[:, 'kdjj'] = 3 * data['kdjk'].values - 2 * data['kdjd'].values

            # boll 计算结果和stockstats不同boll_ub,boll_lb
            data.loc[:, 'boll_ub'], data.loc[:, 'boll'], data.loc[:, 'boll_lb'] = tl.BBANDS \
                (data['close'].values, timeperiod=20, nbdevup=2, nbdevdn=2, matype=0)


            # trix
            data.loc[:, 'trix'] = tl.TRIX(data['close'].values, timeperiod=12)
            data.loc[:, 'trix_20_sma'] = tl.MA(data['trix'].values, timeperiod=20)


            # cr
            data.loc[:, 'm_price'] = data['amount'].values / data['volume'].values
            data.loc[:, 'm_price_sf1'] = data['m_price'].shift(1, fill_value=0.0).values
            data.loc[:, 'h_m'] = data['high'].values - data[['m_price_sf1', 'high']].values.min(axis=1)
            data.loc[:, 'm_l'] = data['m_price_sf1'].values - data[['m_price_sf1', 'low']].values.min(axis=1)
            data.loc[:, 'h_m_sum'] = tl.SUM(data['h_m'].values, timeperiod=26)
            data.loc[:, 'm_l_sum'] = tl.SUM(data['m_l'].values, timeperiod=26)
            data.loc[:, 'cr'] = data['h_m_sum'].values / data['m_l_sum'].values
            data.loc[np.isinf(data['cr'].values), 'cr'] = np.nan
            data['cr'] = data['cr'].values * 100
            data.loc[:, 'cr-ma1'] = tl.MA(data['cr'].values, timeperiod=5)
            data.loc[:, 'cr-ma2'] = tl.MA(data['cr'].values, timeperiod=10)
            data.loc[:, 'cr-ma3'] = tl.MA(data['cr'].values, timeperiod=20)
        

            # rsi
            data.loc[:, 'rsi'] = tl.RSI(data['close'].values, timeperiod=14)

            data.loc[:, 'rsi_6'] = tl.RSI(data['close'].values, timeperiod=6)

            data.loc[:, 'rsi_12'] = tl.RSI(data['close'].values, timeperiod=12)

            data.loc[:, 'rsi_24'] = tl.RSI(data['close'].values, timeperiod=24)


            # vr
            data.loc[:, 'av'] = np.where(data['pctChg'].values > 0, data['volume'].values, 0)
            data.loc[:, 'avs'] = tl.SUM(data['av'].values, timeperiod=26)
            data.loc[:, 'bv'] = np.where(data['pctChg'].values < 0, data['volume'].values, 0)
            data.loc[:, 'bvs'] = tl.SUM(data['bv'].values, timeperiod=26)
            data.loc[:, 'cv'] = np.where(data['pctChg'].values == 0, data['volume'].values, 0)
            data.loc[:, 'cvs'] = tl.SUM(data['cv'].values, timeperiod=26)
            data.loc[:, 'vr'] = (data['avs'].values + data['cvs'].values / 2) / (data['bvs'].values + data['cvs'].values / 2)
            data.loc[np.isinf(data['vr'].values), 'vr'] = np.nan
            data['vr'] = data['vr'].values * 100
            data.loc[:, 'vr_6_sma'] = tl.MA(data['vr'].values, timeperiod=6)


            # atr
            data.loc[:, 'prev_close'] = data['close'].shift(1, fill_value=0.0).values
            data.loc[:, 'h_l'] = data['high'].values - data['low'].values
            data.loc[:, 'h_cy'] = data['high'].values - data['prev_close'].values
            data.loc[:, 'cy_l'] = data['prev_close'].values - data['low'].values
            data.loc[:, 'h_cy_a'] = abs(data['h_cy'].values)
            data.loc[:, 'cy_l_a'] = abs(data['cy_l'].values)
            data.loc[:, 'tr'] = data.loc[:, ['h_l', 'h_cy_a', 'cy_l_a']].T.max().values
            data.loc[:, 'atr'] = tl.ATR(data['high'].values, data['low'].values, data['close'].values, timeperiod=14)


            # DMI
            data.loc[:, 'high_delta'] = np.insert(np.diff(data['high'].values), 0, 0.0)
            data.loc[:, 'high_m'] = (data['high_delta'].values + abs(data['high_delta'].values)) / 2
            data.loc[:, 'low_delta'] = np.insert(-np.diff(data['low'].values), 0, 0.0)
            data.loc[:, 'low_m'] = (data['low_delta'].values + abs(data['low_delta'].values)) / 2
            data.loc[:, 'pdm'] = tl.EMA(np.where(data['high_m'].values > data['low_m'].values, data['high_m'].values, 0), timeperiod=14)
            data.loc[:, 'pdi'] = data['pdm'].values / data['atr'].values
            data.loc[np.isinf(data['pdi'].values), 'pdi'] = np.nan
            data['pdi'] = data['pdi'].values * 100
            data.loc[:, 'mdm'] = tl.EMA(np.where(data['low_m'].values > data['high_m'].values, data['low_m'].values, 0), timeperiod=14)
            data.loc[:, 'mdi'] = data['mdm'].values / data['atr'].values
            data.loc[np.isinf(data['mdi'].values), 'mdi'] = np.nan
            data['mdi'] = data['mdi'].values * 100
            data.loc[:, 'dx'] = abs(data['pdi'].values - data['mdi'].values) / (data['pdi'].values + data['mdi'].values)
            data.loc[np.isinf(data['dx'].values), 'dx'] = np.nan
            data['dx'] = data['dx'].values * 100
            data.loc[:, 'adx'] = tl.EMA(data['dx'].values, timeperiod=6)
            data.loc[:, 'adxr'] = tl.EMA(data['adx'].values, timeperiod=6)

            # wr
            data.loc[:, 'wr_6'] = tl.WILLR(data['high'].values, data['low'].values, data['close'].values, timeperiod=6)

            data.loc[:, 'wr_10'] = tl.WILLR(data['high'].values, data['low'].values, data['close'].values, timeperiod=10)

            data.loc[:, 'wr_14'] = tl.WILLR(data['high'].values, data['low'].values, data['close'].values, timeperiod=14)


            # cci 计算方法和结果和stockstats不同，stockstats典型价采用均价(总额/成交量)计算
            data.loc[:, 'cci'] = tl.CCI(data['high'].values, data['low'].values, data['close'].values, timeperiod=14)

            data.loc[:, 'cci_84'] = tl.CCI(data['high'].values, data['low'].values, data['close'].values, timeperiod=84)

            # dma
            data.loc[:, 'ma10'] = tl.MA(data['close'].values, timeperiod=10)

            data.loc[:, 'ma50'] = tl.MA(data['close'].values, timeperiod=50)

            data.loc[:, 'dma'] = data['ma10'].values - data['ma50'].values
            data.loc[:, 'dma_10_sma'] = tl.MA(data['dma'].values, timeperiod=10)


            # tema
            data.loc[:, 'tema'] = tl.TEMA(data['close'].values, timeperiod=14)


            # mfi 计算方法和结果和stockstats不同，stockstats典型价采用均价(总额/成交量)计算
            data.loc[:, 'mfi'] = tl.MFI(data['high'].values, data['low'].values, data['close'].values, data['volume'].values, timeperiod=14)

            data.loc[:, 'mfisma'] = tl.MA(data['mfi'].values, timeperiod=6)
          

            # vwma
            data.loc[:, 'tpv_14'] = tl.SUM(data['amount'].values, timeperiod=14)
            data.loc[:, 'vol_14'] = tl.SUM(data['volume'].values, timeperiod=14)
            data.loc[:, 'vwma'] = data['tpv_14'].values / data['vol_14'].values
            data.loc[np.isinf(data['vwma'].values), 'vwma'] = np.nan
            data.loc[:, 'mvwma'] = tl.MA(data['vwma'].values, timeperiod=6)
            

            # ppo
            data.loc[:, 'ppo'] = tl.PPO(data['close'].values, fastperiod=12, slowperiod=26, matype=1)
            
            data.loc[:, 'ppos'] = tl.EMA(data['ppo'].values, timeperiod=9)
            
            data.loc[:, 'ppoh'] = data['ppo'].values - data['ppos'].values

            # stochrsi
            data.loc[:, 'rsi_min'] = tl.MIN(data['rsi'].values, timeperiod=14)
            data.loc[:, 'rsi_max'] = tl.MAX(data['rsi'].values, timeperiod=14)
            data.loc[:, 'stochrsi_k'] = (data['rsi'].values - data['rsi_min'].values) / (data['rsi_max'].values - data['rsi_min'].values)
            data.loc[np.isinf(data['stochrsi_k'].values), 'stochrsi_k'] = np.nan
            data['stochrsi_k'] = data['stochrsi_k'].values * 100
            data.loc[:, 'stochrsi_d'] = tl.MA(data['stochrsi_k'].values, timeperiod=3)
            

            # wt
            data.loc[:, 'esa'] = tl.EMA(data['m_price'].values, timeperiod=10)
            data.loc[:, 'esa_d'] = tl.EMA(abs(data['m_price'].values - data['esa'].values), timeperiod=10)
            data.loc[:, 'esa_ci'] = (data['m_price'].values - data['esa'].values) / (0.015 * data['esa_d'].values)
            data.loc[np.isinf(data['esa_ci'].values), 'esa_ci'] = np.nan
            data.loc[:, 'wt1'] = tl.EMA(data['esa_ci'].values, timeperiod=21)
            
            data.loc[:, 'wt2'] = tl.MA(data['wt1'].values, timeperiod=4)
            

            # Supertrend
            data.loc[:, 'm_atr'] = data['atr'].values * 3
            data.loc[np.isnan(data['m_atr'].values), 'm_atr'] = 0.0  # 添加NaN处理
            data.loc[:, 'hl_avg'] = (data['high'].values + data['low'].values) / 2.0
            data.loc[:, 'b_ub'] = data['hl_avg'].values + data['m_atr'].values
            data.loc[:, 'b_lb'] = data['hl_avg'].values - data['m_atr'].values
            size = len(data.index)
            ub = np.empty(size, dtype=np.float64)
            lb = np.empty(size, dtype=np.float64)
            st = np.empty(size, dtype=np.float64)
            for i in range(size):
                if i == 0:
                    ub[i] = data['b_ub'].iloc[i]
                    lb[i] = data['b_lb'].iloc[i]
                    if data['close'].iloc[i] <= ub[i]:
                        st[i] = ub[i]
                    else:
                        st[i] = lb[i]
                    continue

                last_close = data['close'].iloc[i - 1]
                curr_close = data['close'].iloc[i]
                last_ub = ub[i - 1]
                last_lb = lb[i - 1]
                last_st = st[i - 1]
                curr_b_ub = data['b_ub'].iloc[i]
                curr_b_lb = data['b_lb'].iloc[i]

                # calculate current upper band
                if curr_b_ub < last_ub or last_close > last_ub:
                    ub[i] = curr_b_ub
                else:
                    ub[i] = last_ub

                # calculate current lower band
                if curr_b_lb > last_lb or last_close < last_lb:
                    lb[i] = curr_b_lb
                else:
                    lb[i] = last_lb

                # calculate supertrend
                if last_st == last_ub:
                    if curr_close <= ub[i]:
                        st[i] = ub[i]
                    else:
                        st[i] = lb[i]
                elif last_st == last_lb:
                    if curr_close > lb[i]:
                        st[i] = lb[i]
                    else:
                        st[i] = ub[i]

            data.loc[:, 'supertrend_ub'] = ub
            data.loc[:, 'supertrend_lb'] = lb
            data.loc[:, 'supertrend'] = st
            data = data.copy()
            # ----------stockstats没有以下指标-----------------
            # roc
            data.loc[:, 'roc'] = tl.ROC(data['close'].values, timeperiod=12)
            
            data.loc[:, 'rocma'] = tl.MA(data['roc'].values, timeperiod=6)
            
            data.loc[:, 'rocema'] = tl.EMA(data['roc'].values, timeperiod=9)
            

            # obv
            data.loc[:, 'obv'] = tl.OBV(data['close'].values, data['volume'].values)
            

            # sar
            data.loc[:, 'sar'] = tl.SAR(data['high'].values, data['low'].values)
            

            # psy
            data.loc[:, 'price_up'] = np.where(data['close'].values > data['prev_close'].values, 1.0, 0.0)
            data.loc[:, 'price_up_sum'] = tl.SUM(data['price_up'].values, timeperiod=12)
            data.loc[np.isnan(data['price_up_sum'].values), 'price_up_sum'] = 0.0  # 添加NaN处理
            data.loc[:, 'psy'] = data['price_up_sum'].values / 12.0
            data['psy'] = data['psy'].values * 100
            data.loc[:, 'psyma'] = tl.MA(data['psy'].values, timeperiod=6)

            # BRAR
            data.loc[:, 'h_o'] = data['high'].values - data['open'].values
            data.loc[:, 'o_l'] = data['open'].values - data['low'].values
            data.loc[:, 'h_o_sum'] = tl.SUM(data['h_o'].values, timeperiod=26)
            data.loc[:, 'o_l_sum'] = tl.SUM(data['o_l'].values, timeperiod=26)
            data.loc[:, 'ar'] = data['h_o_sum'] .values / data['o_l_sum'].values
            data.loc[np.isinf(data['ar'].values), 'ar'] = np.nan
            data['ar'] = data['ar'].values * 100
            data.loc[:, 'h_cy_sum'] = tl.SUM(data['h_cy'].values, timeperiod=26)
            data.loc[:, 'cy_l_sum'] = tl.SUM(data['cy_l'].values, timeperiod=26)
            data.loc[:, 'br'] = data['h_cy_sum'].values / data['cy_l_sum'].values
            data.loc[np.isinf(data['br'].values), 'br'] = np.nan
            data['br'] = data['br'].values * 100

            # EMV
            data.loc[:, 'prev_high'] = data['high'].shift(1, fill_value=0.0).values
            data.loc[:, 'prev_low'] = data['low'].shift(1, fill_value=0.0).values
            data.loc[:, 'phl_avg'] = (data['prev_high'].values + data['prev_low'].values) / 2.0
            data.loc[:, 'emva_em'] = (data['hl_avg'].values - data['phl_avg'].values) * data['h_l'].values / data['amount'].values
            data.loc[:, 'emv'] = tl.SUM(data['emva_em'].values, timeperiod=14)
            
            data.loc[:, 'emva'] = tl.MA(data['emv'].values, timeperiod=9)
            

            # BIAS
            data.loc[:, 'ma6'] = tl.MA(data['close'].values, timeperiod=6)
            
            data.loc[:, 'ma12'] = tl.MA(data['close'].values, timeperiod=12)
            
            data.loc[:, 'ma24'] = tl.MA(data['close'].values, timeperiod=24)
            
            data.loc[:, 'bias'] = ((data['close'].values - data['ma6'].values) / data['ma6'].values)
            data.loc[np.isinf(data['bias'].values), 'bias'] = np.nan
            data['bias'] = data['bias'].values * 100
            data.loc[:, 'bias_12'] = (data['close'].values - data['ma12'].values) / data['ma12'].values
            data.loc[np.isinf(data['bias_12'].values), 'bias_12'] = np.nan
            data['bias_12'] = data['bias_12'].values * 100
            data.loc[:, 'bias_24'] = (data['close'].values - data['ma24'].values) / data['ma24'].values
            data.loc[np.isinf(data['bias_24'].values), 'bias_24'] = np.nan
            data['bias_24'] = data['bias_24'].values * 100

            # DPO
            data.loc[:, 'c_m_11'] = tl.MA(data['close'].values, timeperiod=11)
            data.loc[:, 'dpo'] = data['close'].values - data['c_m_11'].shift(1, fill_value=0.0).values
            data.loc[np.isnan(data['dpo'].values), 'dpo'] = 0.0  # 添加NaN处理
            data.loc[:, 'madpo'] = tl.MA(data['dpo'].values, timeperiod=6)
            

            # VHF
            data.loc[:, 'hcp_lcp'] = tl.MAX(data['close'].values, timeperiod=28) - tl.MIN(data['close'].values, timeperiod=28)
            
            data.loc[:, 'vhf'] = np.divide(data['hcp_lcp'].values, tl.SUM(abs(data['close'].values - data['prev_close'].values), timeperiod=28))
            
            # RVI
            data.loc[:, 'rvi_x'] = ((data['close'].values - data['open'].values) +
                                    2 * (data['prev_close'].values - data['open'].shift(1, fill_value=0.0).values) +
                                    2 * (data['close'].shift(2, fill_value=0.0).values - data['open'].shift(2, fill_value=0.0).values) +
                                    (data['close'].shift(3, fill_value=0.0).values - data['open'].shift(3, fill_value=0.0).values)) / 6
            data.loc[:, 'rvi_y'] = ((data['high'].values - data['low'].values) +
                                    2 * (data['prev_high'].values - data['prev_low'].values) +
                                    2 * (data['high'].shift(2, fill_value=0.0).values - data['low'].shift(2, fill_value=0.0).values) +
                                    (data['high'].shift(3, fill_value=0.0).values - data['low'].shift(3, fill_value=0.0).values)) / 6
            data.loc[:, 'rvi'] = tl.MA(data['rvi_x'].values, timeperiod=10) / tl.MA(data['rvi_y'].values, timeperiod=10)
            data.loc[np.isinf(data['rvi'].values), 'rvi'] = np.nan
            data.loc[:, 'rvis'] = (data['rvi'].values +
                                   2 * data['rvi'].shift(1, fill_value=0.0).values +
                                   2 * data['rvi'].shift(2, fill_value=0.0).values +
                                   data['rvi'].shift(3, fill_value=0.0).values) / 6

            # FI
            data.loc[:, 'fi'] = np.insert(np.diff(data['close'].values), 0, 0.0) * data['volume'].values
            data.loc[:, 'force_2'] = tl.EMA(data['fi'].values, timeperiod=2)
            
            data.loc[:, 'force_13'] = tl.EMA(data['fi'].values, timeperiod=13)
            

            # ENE
            data.loc[:, 'ene_ue'] = (1 + 11 / 100) * data['ma10'].values
            data.loc[:, 'ene_le'] = (1 - 9 / 100) * data['ma10'].values
            data.loc[:, 'ene'] = (data['ene_ue'].values + data['ene_le'].values) / 2

            # VOL
            data.loc[:, 'vol_5'] = tl.MA(data['volume'].values, timeperiod=5)
            
            data.loc[:, 'vol_10'] = tl.MA(data['volume'].values, timeperiod=10)
            

            # MA
            data.loc[:, 'ma5'] = tl.MA(data['close'].values, timeperiod=5)
            
            data.loc[:, 'ma10'] = tl.MA(data['close'].values, timeperiod=10)
            
            data.loc[:, 'ma15'] = tl.MA(data['close'].values, timeperiod=15)
           
            data.loc[:, 'ma20'] = tl.MA(data['close'].values, timeperiod=20)
            
            data.loc[:, 'ma30'] = tl.MA(data['close'].values, timeperiod=30)
            
            data.loc[:, 'ma60'] = tl.MA(data['close'].values, timeperiod=60)
            
            data.loc[:, 'ma200'] = tl.MA(data['close'].values, timeperiod=200)
            

        if threshold is not None:
            data = data.tail(n=threshold).copy()
        return data
    except Exception as e:
        logging.error(f"calculate_indicator.get_indicators处理异常：代码{e}")
    return None


def get_indicator(stock, data, columns, date=None):
    """
    计算并获取单个股票的技术指标。

    :param stock: 股票元组 (date, code, name)。
    :param data: 包含历史行情数据的DataFrame。
    :param columns: 需要返回的指标列名列表。
    :param date: 计算指标的指定日期。
    :return: 包含计算结果的字典，如果失败则返回None。
    """
    try:
        # --- 数据健壮性处理：开始 ---
        # 强制将所有可能参与计算的列转换为float64类型
        # 定义需要确保为数值类型的核心列
        numeric_cols = ['open', 'high', 'low', 'close', 'volume', 'amount', 'turnoverrate']
        for col in numeric_cols:
            if col in data.columns:
                # 使用pd.to_numeric进行强制转换，无效值变为NaN
                data[col] = pd.to_numeric(data[col], errors='coerce')

       # 使用前向填充和后向填充处理NaN
        data.fillna(method='ffill', inplace=True)
        data.fillna(method='bfill', inplace=True)
        # 如果仍有NaN（比如整列都是NaN），则填充为0
        data.fillna(0, inplace=True)
        # --- 数据健壮性处理：结束 ---

        if date is None:
            date = data.iloc[0]['date']

        code = stock[1]
        # 设置返回数组。
        stock_data_list = [date, code]
        columns_num = len(columns) - 2
        # 增加空判断，如果是空返回 0 数据。
        if len(data.index) <= 1:
            for i in range(columns_num):
                stock_data_list.append(0)
            return pd.Series(stock_data_list, index=columns)

        idr_data = get_indicators(data, end_date=date, threshold=1, calc_threshold=60)

        # 增加空判断，如果是空返回 0 数据。
        if idr_data is None:
            for i in range(columns_num):
                stock_data_list.append(0)
            return pd.Series(stock_data_list, index=columns)

        # 初始化统计类
        for i in range(columns_num):
            # 将数据的最后一个返回。
            tmp_val = idr_data[columns[i + 2]].tail(1).values[0]
            # 解决值中存在INF NaN问题。
            if np.isinf(tmp_val) or np.isnan(tmp_val):
                stock_data_list.append(0)
            else:
                stock_data_list.append(tmp_val)

        return pd.Series(stock_data_list, index=columns)
    except Exception as e:
        # 全局异常捕获，确保单个股票的计算失败不会中断整个流程
        logging.error(f"calculate_indicator.get_indicator处理异常：{stock[1]}代码{e}")
        return None