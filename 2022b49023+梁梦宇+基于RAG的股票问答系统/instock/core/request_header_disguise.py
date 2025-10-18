import random
import time
import datetime
import logging
from typing import Dict, List, Optional

class RequestHeaderDisguise:
    """
    请求头伪装类 - 模拟真实浏览器行为
    用于避免被反爬系统识别
    """
    
    def __init__(self):
        # 初始化各种浏览器标识
        self._init_browser_identifiers()
        # 初始化请求头模板
        self._init_header_templates()
        # 初始化行为模拟器
        self._init_behavior_simulator()
        
    def _init_browser_identifiers(self):
        """初始化浏览器标识信息"""
        # Chrome浏览器版本列表 - 模拟不同版本的Chrome
        self.chrome_versions = [
            "120.0.0.0",  # 最新版本
            "119.0.0.0",  # 次新版本
            "118.0.0.0",  # 较老版本
            "117.0.0.0",  # 老版本
            "116.0.0.0"   # 更老版本
        ]
        
        # Edge浏览器版本列表
        self.edge_versions = [
            "120.0.0.0",  # 最新版本
            "119.0.0.0",  # 次新版本
            "118.0.0.0"   # 较老版本
        ]
        
    def _init_header_templates(self):
        """初始化请求头模板"""
        # 基础请求头模板 - 所有浏览器都有的通用头部
        self.base_headers = {
            'Accept': 'application/json, text/plain, */*',  # 接受的内容类型
            'Accept-Language': 'zh-CN,zh;q=0.9,en;q=0.8',  # 语言偏好
            'Accept-Encoding': 'gzip, deflate',            # 只接受gzip和deflate，避免Brotli问题
            'Connection': 'keep-alive',                     # 保持连接
            'Cache-Control': 'no-cache',                    # 缓存控制
            'Pragma': 'no-cache',                           # 兼容性缓存控制
            'DNT': '1',                                     # Do Not Track
            'Upgrade-Insecure-Requests': '1'                # 升级不安全请求
        }
        
        # 东方财富网特定的请求头
        self.eastmoney_specific = {
            'Origin': 'https://quote.eastmoney.com',         # 请求来源
            'Referer': 'https://quote.eastmoney.com/center/gridlist.html#hs_a_board',  # 引用页面
            'Sec-Fetch-Dest': 'empty',                       # 安全获取目标
            'Sec-Fetch-Mode': 'cors',                        # 安全获取模式
            'Sec-Fetch-Site': 'same-site',                   # 安全获取站点
            'Sec-Fetch-User': '?1'                           # 安全获取用户
        }
        
    def _init_behavior_simulator(self):
        """初始化行为模拟器"""
        # 请求间隔时间配置 - 模拟人类浏览行为
        self.request_intervals = {
            'fast': (0.5, 2.0),      # 快速浏览：0.5-2秒
            'normal': (2.0, 5.0),    # 正常浏览：2-5秒
            'slow': (5.0, 10.0),     # 慢速浏览：5-10秒
            'reading': (10.0, 30.0)  # 仔细阅读：10-30秒
        }
        
        # 上次请求时间记录
        self.last_request_time = 0
        
        # 当前使用的浏览器类型
        self.current_browser = None
        
    def _generate_user_agent(self, browser_type: str = None) -> str:
        """
        生成User-Agent字符串
        Args:
            browser_type: 浏览器类型 ('chrome', 'firefox', 'safari', 'edge')
        Returns:
            生成的User-Agent字符串
        """
        if browser_type is None:
            # 随机选择浏览器类型
            browser_type = random.choice(['chrome', 'firefox', 'safari', 'edge'])
        
        self.current_browser = browser_type
        
        if browser_type == 'chrome':
            # Chrome浏览器User-Agent格式
            version = random.choice(self.chrome_versions)
            return f'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/{version} Safari/537.36'
        
        else:
            # Edge浏览器User-Agent格式
            version = random.choice(self.edge_versions)
            return f'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/{version} Safari/537.36 Edg/{version}'
        

    def _generate_sec_ch_ua(self, browser_type: str) -> str:
        """
        生成Sec-CH-UA头部 - 客户端提示头部
        Args:
            browser_type: 浏览器类型
        Returns:
            Sec-CH-UA字符串
        """
        if browser_type == 'chrome':
            return '"Not_A Brand";v="8", "Chromium";v="120", "Google Chrome";v="120"'
        else:
            return '"Not_A Brand";v="8", "Chromium";v="120", "Microsoft Edge";v="120"'
        
    
    def _generate_referer(self, target_url: str) -> str:
        """
        生成Referer头部 - 模拟用户来源
        Args:
            target_url: 目标URL
        Returns:
            Referer字符串
        """
        # 东方财富网的引用页面列表
        referer_pages = [
            'https://quote.eastmoney.com/center/gridlist.html#hs_a_board',    # 沪深A股
            'https://quote.eastmoney.com/center/gridlist.html#sz_a_board',    # 深证A股
            'https://quote.eastmoney.com/center/gridlist.html#bj_a_board',    # 北证A股
            'https://quote.eastmoney.com/',                                     # 首页
            'https://www.eastmoney.com/',                                      # 主站首页
            'https://www.google.com/',                                         # 谷歌搜索
            'https://www.baidu.com/',                                          # 百度搜索
            'https://www.bing.com/'                                            # 必应搜索
        ]
        
        # 根据目标URL选择合适的引用页面
        if 'hs_a_board' in target_url:
            # 如果是沪深A股相关，优先选择相关引用页面
            return random.choice(referer_pages[:3])
        else:
            # 其他情况随机选择
            return random.choice(referer_pages)
    
    def _generate_random_ip(self) -> str:
        """
        生成随机IP地址 - 用于X-Forwarded-For头部
        Returns:
            随机IP地址字符串
        """
        # 生成随机IP地址段
        ip_parts = []
        for i in range(4):
            if i == 0:
                # 第一段不能为0
                ip_parts.append(str(random.randint(1, 255)))
            else:
                ip_parts.append(str(random.randint(0, 255)))
        
        return '.'.join(ip_parts)
    
    def _simulate_human_delay(self, pattern: str = 'normal'):
        """
        模拟人类浏览延迟
        Args:
            pattern: 延迟模式 ('fast', 'normal', 'slow', 'reading')
        """
        current_time = time.time()
        time_since_last = current_time - self.last_request_time
        
        # 获取当前模式的延迟范围
        min_delay, max_delay = self.request_intervals[pattern]
        
        # 如果距离上次请求时间太短，添加随机延迟
        if time_since_last < min_delay:
            # 生成随机延迟时间
            delay = random.uniform(min_delay, max_delay)
            logging.debug(f"模拟人类延迟: {delay:.2f}秒")
            time.sleep(delay)
        
        # 更新上次请求时间
        self.last_request_time = time.time()
    
    def _get_browsing_pattern(self) -> str:
        """
        根据当前时间获取浏览模式
        Returns:
            浏览模式字符串
        """
        current_hour = datetime.datetime.now().hour
        
        # 根据时间段判断浏览模式
        if 9 <= current_hour <= 11 or 14 <= current_hour <= 16:
            # 交易时间，快速浏览
            return 'fast'
        elif 12 <= current_hour <= 13:
            # 午休时间，慢速浏览
            return 'slow'
        elif 22 <= current_hour or current_hour <= 6:
            # 深夜时间，仔细阅读
            return 'reading'
        else:
            # 其他时间，正常浏览
            return 'normal'
    
    def get_disguised_headers(self, target_url: str, browser_type: str = None) -> Dict[str, str]:
        """
        获取伪装后的请求头
        Args:
            target_url: 目标URL
            browser_type: 浏览器类型
        Returns:
            伪装后的请求头字典
        """
        # 1. 生成User-Agent
        user_agent = self._generate_user_agent(browser_type)
        
        # 2. 获取当前浏览器类型
        current_browser = self.current_browser or 'chrome'
        
        # 3. 构建完整请求头
        headers = self.base_headers.copy()  # 复制基础头部
        
        # 4. 添加浏览器特定头部
        headers.update({
            'User-Agent': user_agent,                                    # 用户代理
            'Sec-CH-UA': self._generate_sec_ch_ua(current_browser),     # 客户端提示
            'Sec-CH-UA-Mobile': '?0',                                   # 移动设备标识
            'Sec-CH-UA-Platform': '"Windows"',                          # 平台标识
        })
        
        # 5. 添加目标网站特定头部
        headers.update(self.eastmoney_specific)
        
        # 6. 更新Referer
        headers['Referer'] = self._generate_referer(target_url)
        
        # 7. 添加随机性头部
        headers.update({
            'X-Requested-With': 'XMLHttpRequest',                       # AJAX请求标识
            'X-Forwarded-For': self._generate_random_ip(),              # 转发IP
            'X-Real-IP': self._generate_random_ip(),                     # 真实IP
        })
        
        # 8. 模拟人类延迟
        pattern = self._get_browsing_pattern()
        self._simulate_human_delay(pattern)
        
        logging.debug(f"生成伪装请求头 - 浏览器: {current_browser}, 模式: {pattern}")
        
        return headers
    
    def update_session_headers(self, session) -> None:
        """
        更新会话的请求头
        Args:
            session: requests.Session对象
        """
        # 获取新的伪装头部
        headers = self.get_disguised_headers('https://quote.eastmoney.com/')
        
        # 更新会话头部
        session.headers.update(headers)
        
        logging.info(f"会话头部已更新 - 浏览器: {self.current_browser}")
    
    def rotate_browser(self) -> str:
        """
        轮换浏览器类型
        Returns:
            新的浏览器类型
        """
        browsers = ['chrome', 'firefox', 'safari', 'edge']
        new_browser = random.choice(browsers)
        self.current_browser = new_browser
        
        logging.info(f"浏览器类型已轮换: {new_browser}")
        return new_browser
    
    def set_compression_preference(self, prefer_gzip: bool = True) -> None:
        """
        设置压缩偏好
        Args:
            prefer_gzip: 是否优先使用gzip压缩
        """
        if prefer_gzip:
            # 优先使用gzip，避免Brotli问题
            self.base_headers['Accept-Encoding'] = 'gzip, deflate'
            logging.info("压缩偏好设置为: gzip优先")
        else:
            # 支持所有压缩格式
            self.base_headers['Accept-Encoding'] = 'gzip, deflate, br'
            logging.info("压缩偏好设置为: 支持所有格式")
    
    def get_headers_without_compression(self) -> Dict[str, str]:
        """
        获取不压缩的请求头
        Returns:
            不压缩的请求头字典
        """
        headers = self.base_headers.copy()
        headers['Accept-Encoding'] = 'identity'  # 不压缩
        headers['User-Agent'] = self._generate_user_agent()
        headers['Referer'] = self._generate_referer('https://quote.eastmoney.com/')
        
        logging.info("生成不压缩请求头")
        return headers