#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import os.path
import sys
import random
import time
import requests
import json
import logging
from instock.lib.singleton_type import singleton_type

# 在项目运行时，临时将项目路径添加到环境变量
cpath_current = os.path.dirname(os.path.dirname(__file__))
cpath = os.path.abspath(os.path.join(cpath_current, os.pardir))
sys.path.append(cpath)
proxy_filename = os.path.join(cpath_current, 'config', 'proxy.txt')
# 断点续传状态文件
checkpoint_filename = os.path.join(cpath_current, 'config', 'proxy_checkpoint.json')

__author__ = 'myh '
__date__ = '2025/1/6 '


# 读取代理
class proxys(metaclass=singleton_type):

    def __init__(self):
        # 检查环境变量
        if os.environ.get('DISABLE_PROXY') == '1':
            logging.info("代理系统已通过环境变量禁用")
            # 直接返回，不初始化任何代理相关变量
            self._disabled = True
            return
        
        # 初始化代理相关属性
        self._proxy_list = []
        self._failed_proxies = set()
        self._proxy_fail_count = {}
        self._proxy_request_count = {}
        self._current_proxy_index = 0
        self._last_update = 0
        self._current_proxy = None
        
        # 增强重试机制配置 - 根据测试结果优化
        self.max_retries = 6           # 适中的重试次数
        self.retry_delay = 3           # 适中的重试间隔
        self.long_wait_interval = 30   # 长等待间隔，避免频繁重试
        self.short_retry_threshold = 2 # 2次失败后进入长等待
        self.request_timeout = 20      # 适中的超时时间
        
        # 断点续传配置
        self.enable_checkpoint = True  # 启用断点续传
        self._checkpoint_data = {}     # 断点数据
        
        # 隧道代理配置 - 针对大规模爬虫优化
        self.proxy_count = 1          # 隧道代理只需要1个配置，IP是无限的
        self.max_request_per_proxy = 1 # 使用次数为1
        self.primary_server = "j587.kdltps.com:15818"  # 主服务器
        self.backup_server = "j588.kdltps.com:15818"   # 备用服务器
        self.use_primary = True       # 优先使用主服务器
        
        # 并发限制配置 - 根据测试结果优化
        self.max_requests_per_second = 1  # 每秒最多1次请求，避免反爬
        self.request_timestamps = []      # 记录请求时间戳
        
        # 快代理API配置
        self.secret_id = 'ouvku9sfnk824f5dgx70'
        self.signature = 'sz5y1s6597y4ffkx4lo5j7cxgww1x97r'
        self.username = '18557543165'
        self.password = '13857448345.ll'
        
        # 是否启用快代理API
        self.enable_kuaidaili_api = True
        
        # 加载断点数据
        self._load_checkpoint()
        
        # 初始化时尝试加载代理
        self._initialize_proxies()

    def _load_checkpoint(self):
        """加载断点续传数据"""
        if not self.enable_checkpoint:
            return
            
        try:
            if os.path.exists(checkpoint_filename):
                with open(checkpoint_filename, 'r', encoding='utf-8') as f:
                    self._checkpoint_data = json.load(f)
                    logging.info(f"加载断点数据: {len(self._checkpoint_data)} 个任务状态")
            else:
                self._checkpoint_data = {}
        except Exception as e:
            logging.error(f"加载断点数据失败: {e}")
            self._checkpoint_data = {}

    def _save_checkpoint(self):
        """保存断点续传数据"""
        if not self.enable_checkpoint:
            return
            
        try:
            with open(checkpoint_filename, 'w', encoding='utf-8') as f:
                json.dump(self._checkpoint_data, f, ensure_ascii=False, indent=2)
                logging.debug("断点数据已保存")
        except Exception as e:
            logging.error(f"保存断点数据失败: {e}")

    def set_task_progress(self, task_id, progress_data):
        """设置任务进度（用于断点续传）"""
        if not self.enable_checkpoint:
            return
            
        self._checkpoint_data[task_id] = {
            'progress': progress_data,
            'timestamp': time.time(),
            'last_update': time.strftime('%Y-%m-%d %H:%M:%S')
        }
        self._save_checkpoint()

    def get_task_progress(self, task_id):
        """获取任务进度（用于断点续传）"""
        if not self.enable_checkpoint:
            return None
            
        return self._checkpoint_data.get(task_id, {}).get('progress')

    def clear_task_progress(self, task_id):
        """清除任务进度（任务完成后调用）"""
        if not self.enable_checkpoint:
            return
            
        if task_id in self._checkpoint_data:
            del self._checkpoint_data[task_id]
            self._save_checkpoint()
            logging.info(f"清除任务 {task_id} 的断点数据")

    def make_request_with_retry(self, url, method='GET', params=None, data=None, headers=None, **kwargs):
        """带增强重试机制的网络请求"""
        # 1. 首先检查环境变量
        if os.environ.get('DISABLE_PROXY') == '1':
            # 直接使用requests，不使用代理
            if method.upper() == 'GET':
                return requests.get(url, params=params, headers=headers, **kwargs)
            elif method.upper() == 'POST':
                return requests.post(url, params=params, data=data, headers=headers, **kwargs)
            else:
                return requests.request(method, url, params=params, data=data, headers=headers, **kwargs)
        
        # 2. 原有的代理逻辑
        last_exception = None
        
        for attempt in range(self.max_retries + 1):
            try:
                # 获取代理
                proxy_config = self.get_proxies()
                
                # 设置默认超时
                if 'timeout' not in kwargs:
                    kwargs['timeout'] = self.request_timeout
                
                # 发起请求（使用代理）
                if method.upper() == 'GET':
                    response = requests.get(url, params=params, headers=headers, 
                                        proxies=proxy_config, **kwargs)
                elif method.upper() == 'POST':
                    response = requests.post(url, params=params, data=data, headers=headers,
                                        proxies=proxy_config, **kwargs)
                else:
                    response = requests.request(method, url, params=params, data=data, 
                                            headers=headers, proxies=proxy_config, **kwargs)
                
                # 检查响应状态
                if response.status_code == 200:
                    logging.info(f"请求成功 (尝试 {attempt + 1}/{self.max_retries + 1}): {url}")
                    return response
                elif response.status_code in [407, 403, 429, 460]:
                    # 代理相关错误，标记代理失败
                    self.mark_proxy_failed(proxy_config)
                    logging.warning(f"代理错误 {response.status_code} (尝试 {attempt + 1}/{self.max_retries + 1}): {url}")
                else:
                    logging.warning(f"HTTP错误 {response.status_code} (尝试 {attempt + 1}/{self.max_retries + 1}): {url}")
                    
            except requests.exceptions.Timeout:
                logging.warning(f"请求超时 (尝试 {attempt + 1}/{self.max_retries + 1}): {url}")
                last_exception = "请求超时"
            except requests.exceptions.ConnectionError as e:
                logging.warning(f"连接错误 (尝试 {attempt + 1}/{self.max_retries + 1}): {url} - {e}")
                # 标记代理失败
                if hasattr(self, '_current_proxy') and self._current_proxy:
                    self.mark_proxy_failed(self._current_proxy)
                last_exception = f"连接错误: {e}"
            except Exception as e:
                logging.error(f"请求异常 (尝试 {attempt + 1}/{self.max_retries + 1}): {url} - {e}")
                last_exception = f"请求异常: {e}"
            
            # 如果不是最后一次尝试，等待后重试
            if attempt < self.max_retries:
                if attempt >= self.short_retry_threshold - 1:
                    # 4次失败后进入长等待
                    logging.info(f"进入长等待模式，等待 {self.long_wait_interval} 秒后重试...")
                    time.sleep(self.long_wait_interval)
                else:
                    # 短等待，递增时间
                    wait_time = self.retry_delay * (attempt + 1)
                    logging.info(f"等待 {wait_time} 秒后重试...")
                    time.sleep(wait_time)
        
        # 所有重试都失败
        logging.error(f"请求最终失败 ({self.max_retries + 1} 次尝试): {url}")
        if last_exception:
            logging.error(f"最后错误: {last_exception}")
        return None
    def _initialize_proxies(self):
        """初始化隧道代理"""
        # 隧道代理不需要初始化IP池，每次请求都是新IP
        logging.info("隧道代理初始化完成")

    def get_data(self):
        """保持兼容性的方法"""
        return self._proxy_list

    # 隧道代理不需要强制刷新，每次请求都是新IP

    # 隧道代理不需要智能获取，每次请求都是新IP

    def get_proxies(self):
        """获取隧道代理配置"""
        # 检查是否被禁用
        if hasattr(self, '_disabled') and self._disabled:
            logging.debug("代理系统已禁用，返回None")
            return None
            
        # 使用隧道代理
        proxy_config = self._get_tunnel_proxy()
        self._current_proxy = proxy_config
        return proxy_config

    def get_proxy_status(self):
        """获取代理详细状态"""
        status = {
            'total_proxies': len(self._proxy_list),
            'failed_proxies': len(self._failed_proxies),
            'available_proxies': len(self._proxy_list) - len(self._failed_proxies),
            'current_index': self._current_proxy_index,
            'last_update_minutes_ago': (time.time() - self._last_update) / 60,
            'need_update': (time.time() - self._last_update) > self.update_interval
        }
        
        # 检查每个代理的使用情况
        proxy_details = []
        for i, proxy in enumerate(self._proxy_list):
            detail = {
                'index': i,
                'proxy': proxy,
                'requests': self._proxy_request_count.get(proxy, 0),
                'failures': self._proxy_fail_count.get(proxy, 0),
                'is_failed': proxy in self._failed_proxies,
                'is_overused': self._proxy_request_count.get(proxy, 0) >= self.max_request_per_proxy
            }
            proxy_details.append(detail)
        
        status['proxy_details'] = proxy_details
        return status

    def _check_rate_limit(self):
        """检查并发限制"""
        current_time = time.time()
        
        # 清理超过1秒的时间戳
        self.request_timestamps = [ts for ts in self.request_timestamps if current_time - ts < 1]
        
        # 检查是否超过限制
        if len(self.request_timestamps) >= self.max_requests_per_second:
            # 计算需要等待的时间
            oldest_timestamp = min(self.request_timestamps)
            wait_time = 1 - (current_time - oldest_timestamp)
            if wait_time > 0:
                logging.info(f"达到并发限制({self.max_requests_per_second}次/秒)，等待 {wait_time:.2f} 秒")
                time.sleep(wait_time)
        
        # 添加当前请求时间戳
        self.request_timestamps.append(time.time())

    def _get_tunnel_proxy(self):
        """获取隧道代理配置"""
        try:
            # 检查并发限制
            self._check_rate_limit()
            
            # 选择服务器（主备切换）
            if self.use_primary:
                tunnel_server = self.primary_server
                server_type = "主服务器"
            else:
                tunnel_server = self.backup_server
                server_type = "备用服务器"
            
            # 用户名密码认证格式
            proxy_url = f"{self.username}:{self.password}@{tunnel_server}"
            proxy_config = {
                "http": f"http://{proxy_url}",
                "https": f"http://{proxy_url}"
                }
            logging.debug(f"使用隧道代理{server_type}: {tunnel_server}")
            return proxy_config
        except Exception as e:
            logging.error(f"获取隧道代理异常: {e}")
        return None

    def _get_local_proxy(self):
        """从本地文件获取代理（原有逻辑）"""
        try:
            with open(proxy_filename, "r", encoding='utf-8') as file:
                proxy_lines = [line.strip() for line in file.readlines() if line.strip() and not line.strip().startswith('#')]
                if proxy_lines:
                    proxy = random.choice(proxy_lines)
                    return {"http": proxy, "https": proxy}
        except Exception as e:
            logging.error(f"读取本地代理文件失败: {e}")
        return None


    def set_task_mode(self, task_type):
        """
        根据任务类型设置不同的代理配置
        
        Args:
            task_type: 'crawler' 或 'strategy'
        """
        if task_type == 'crawler':
            # 爬虫模式：严格限制，避免反爬
            self.max_requests_per_second = 1  # 每秒1次请求
            self.retry_delay = 3
            self.max_retries = 6
            self.long_wait_interval = 30
            logging.info("切换到爬虫模式：严格限制配置")
        elif task_type == 'strategy':
            # 策略模式：相对宽松
            self.max_requests_per_second = 2  # 每秒2次请求
            self.retry_delay = 2
            self.max_retries = 4
            self.long_wait_interval = 20
            logging.info("切换到策略模式：相对宽松配置")
        else:
            logging.warning(f"未知任务类型: {task_type}")

    def mark_proxy_failed(self, proxy_dict):
        """标记代理失败 - 隧道代理版本"""
        # 隧道代理失败时切换主备服务器
        if self.use_primary:
            logging.warning("主服务器失败，切换到备用服务器")
            self.use_primary = False
        else:
            logging.warning("备用服务器失败，切换回主服务器")
            self.use_primary = True
        logging.debug("隧道代理失败，已切换服务器")


    def test_proxy(self, proxies):
        """测试代理是否可用"""
        if not proxies:
            return True  # 直接连接
            
        try:
            test_url = "http://www.baidu.com"
            response = requests.get(test_url, proxies=proxies, timeout=5)
            return response.status_code == 200
        except Exception:
            return False



    def get_proxy_info(self):
        """获取代理信息统计"""
        return {
            'api_enabled': self.enable_kuaidaili_api,
            'current_count': len(self._proxy_list),
            'configured_count': self.proxy_count,
            'current_index': self._current_proxy_index,
            'failed_count': len(self._failed_proxies),
            'request_counts': dict(self._proxy_request_count),
            'last_update': time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(self._last_update)),
            'max_request_per_proxy': self.max_request_per_proxy,
            'max_retries': self.max_retries,
            'retry_delay': self.retry_delay,
            'checkpoint_enabled': self.enable_checkpoint,
            'active_tasks': len(self._checkpoint_data),
            'max_requests_per_second': self.max_requests_per_second,
            'long_wait_interval': self.long_wait_interval
        }

    def get_checkpoint_info(self):
        """获取断点续传信息"""
        if not self.enable_checkpoint:
            return "断点续传功能已禁用"
            
        if not self._checkpoint_data:
            return "没有活跃的断点任务"
            
        info = []
        for task_id, task_data in self._checkpoint_data.items():
            info.append(f"任务 {task_id}: {task_data.get('last_update', '未知时间')}")
        
        return "\n".join(info)

# 保持向后兼容的验证函数
def https_validator(proxy):
    """验证代理是否可用"""
    headers = {'User-Agent': 'Mozilla/5.0 (Windows NT 6.1; WOW64; rv:34.0) Gecko/20100101 Firefox/34.0',
               'Accept': '*/*',
               'Connection': 'keep-alive',
               'Accept-Language': 'zh-CN,zh;q=0.8'}
    proxies = {"http": f"{proxy}", "https": f"{proxy}"}
    try:
        r = requests.head("https://data.eastmoney.com", headers=headers, proxies=proxies, timeout=3, verify=False)
        return r.status_code == 200
    except Exception:
        return False