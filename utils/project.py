import json
import os
import random
import time
import requests
from pathlib import Path

feedmap = {}

# Session 复用，保持连接
_session = None

def get_session():
    """获取或创建全局 Session 对象"""
    global _session
    if _session is None:
        _session = requests.Session()
        # 设置连接池大小
        adapter = requests.adapters.HTTPAdapter(
            pool_connections=10,
            pool_maxsize=20,
            max_retries=0  # 我们自己处理重试
        )
        _session.mount('http://', adapter)
        _session.mount('https://', adapter)
    return _session

# User-Agent 池，模拟不同浏览器和操作系统
USER_AGENTS = [
    # Chrome on Windows
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/119.0.0.0 Safari/537.36",
    # Chrome on macOS
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    # Firefox on Windows
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:121.0) Gecko/20100101 Firefox/121.0",
    # Firefox on macOS
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10.15; rv:121.0) Gecko/20100101 Firefox/121.0",
    # Safari on macOS
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.1 Safari/605.1.15",
    # Edge on Windows
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36 Edg/120.0.0.0",
]

def fetch_json(url, max_retries=3, base_delay=2):
    """
    获取 JSON 数据，带有强化的防反爬措施
    
    Args:
        url: 目标 URL
        max_retries: 最大重试次数
        base_delay: 基础延迟时间（秒）
    
    Returns:
        JSON 数据
    """
    session = get_session()
    
    for attempt in range(max_retries):
        try:
            # 随机延迟，避免请求过于频繁
            if attempt > 0:
                # 指数退避：第一次重试 2-4 秒，第二次 4-8 秒
                delay = base_delay * (2 ** attempt) + random.uniform(0, 2)
                time.sleep(delay)
            else:
                # 首次请求也加入随机延迟
                time.sleep(random.uniform(1, 3))
            
            # 构建更真实的请求头
            headers = {
                "User-Agent": random.choice(USER_AGENTS),
                "Accept": "application/json, text/plain, */*",
                "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8,en-US;q=0.7",
                "Accept-Encoding": "gzip, deflate, br",
                "Connection": "keep-alive",
                "Cache-Control": "no-cache",
                "Pragma": "no-cache",
                "Sec-Fetch-Dest": "empty",
                "Sec-Fetch-Mode": "cors",
                "Sec-Fetch-Site": "same-origin",
                "DNT": "1",  # Do Not Track
            }
            
            # 添加 Referer（模拟从网站内部跳转）
            if attempt > 0:
                # 重试时添加 Referer
                from urllib.parse import urlparse
                parsed = urlparse(url)
                headers["Referer"] = f"{parsed.scheme}://{parsed.netloc}/"
            
            # 发送请求，使用更长的超时时间
            response = session.get(
                url, 
                headers=headers, 
                timeout=30,  # 增加超时时间到 30 秒
                allow_redirects=True
            )
            
            # 检查状态码
            if response.status_code == 429:  # Too Many Requests
                if attempt < max_retries - 1:
                    # 如果是速率限制，等待更长时间
                    retry_after = int(response.headers.get('Retry-After', base_delay * 3))
                    time.sleep(retry_after)
                    continue
                else:
                    response.raise_for_status()
            
            response.raise_for_status()
            
            # 成功获取数据
            return response.json()
            
        except requests.exceptions.Timeout:
            if attempt < max_retries - 1:
                continue
            raise
            
        except requests.exceptions.RequestException as e:
            # 如果是最后一次尝试，抛出异常
            if attempt >= max_retries - 1:
                raise
            
            # 检查是否是可重试的错误
            if isinstance(e, (
                requests.exceptions.ConnectionError,
                requests.exceptions.ChunkedEncodingError,
                requests.exceptions.ContentDecodingError
            )):
                continue
            else:
                # 其他类型的错误直接抛出
                raise
    
    # 理论上不会到达这里
    raise Exception(f"Failed to fetch {url} after {max_retries} attempts")

def path2url(path):
    return os.environ.get("BASE_URL") + path.replace('.md', '/').replace('index/', '')

def read(path):
    with open(Path("docs") / path, "r", encoding="utf-8") as f:
        return f.read()

def read_headings(path):
    lines = read(path).splitlines()
    return "\n".join(line for line in lines if line.startswith("#") and not line.startswith("####"))

def get():
    feed_url = os.environ.get("FEED_URL")
    if not feed_url:
        raise ValueError("FEED_URL environment variable is not set")
    feed = fetch_json(feed_url)
    for item in feed['items']:
        feedmap[item['url']] = item
    with open('info.json', 'r', encoding='utf-8') as file:
        nav = json.load(file)
    final_list = []
    for project in nav['nav']:
        if 'export' in project:
            for child in project['children']:
                for path_list in child.values():
                    for path in path_list:
                        url = str(path2url(path))
                        if url in feedmap:
                            feed = feedmap[url]
                            final_list.append({
                                'url': url,
                                'path': path,
                                'title': feed['title'],
                                'date': feed['date_modified'],
                                'headings': read_headings(path)
                            })
    return final_list
