import json
import os
from datetime import datetime

HISTORY_FILE = '.autoblog.json'

def get():
    if not os.path.exists(HISTORY_FILE):
        return []
    try:
        with open(HISTORY_FILE, 'r', encoding='utf-8') as f:
            data = json.load(f)
            if isinstance(data, list):
                return data
            return []
    except (json.JSONDecodeError, IOError):
        return []

def handle(data):
    article = data.get('article', {})
    content = data.get('content', '')

    file_path = os.path.join('docs', 'blog', 'posts', datetime.now().strftime('%Y-%m-%d') + '-' + article.get('path', '').replace('/', '-'))
    os.makedirs(os.path.dirname(file_path), exist_ok=True)
    with open(file_path, 'w', encoding='utf-8') as f:
        f.write(content)

    timestamp = datetime.now().isoformat()
    return {
        'write': {
            'path': article.get('path'),
            'title': article.get('title'),
            'timestamp': timestamp
        },
        'log': {
            'path': article.get('path'),
            'message': 'Successfully processed article'
        }
    }

def write(data):
    history = get()
    result = handle(data)
    history.append(result['write'])
    try:
        with open(HISTORY_FILE, 'w', encoding='utf-8') as f:
            json.dump(history, f, ensure_ascii=False, indent=4)
    except IOError as e:
        print(f"Error writing to history file: {e}")
    return result['log']
