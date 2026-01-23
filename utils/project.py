import json
import os
import requests
from pathlib import Path

feedmap = {}

def fetch_json(url):
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        "Accept": "application/json",
    }
    response = requests.get(url, headers=headers, timeout=10)
    response.raise_for_status()
    return response.json()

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
