import os
import glob
import yaml
import requests
import hashlib
from datetime import datetime

# ================= 配置区域 =================
# 你可以在这里硬编码，或者通过环境变量传入
HASHNODE_API_URL = "https://gql.hashnode.com"
API_KEY = os.getenv("HASHNODE_API_KEY", "your_api_key_here")
HOST = os.getenv("HASHNODE_HOST", "blog.yourdomain.com") # 你的 Hashnode 域名 (例如: jdoe.hashnode.dev 或 blog.example.com)
POSTS_PATH = "docs/blog/posts/*.md" # 本地文章路径匹配模式
# ===========================================

headers = {
    "Authorization": API_KEY,
    "Content-Type": "application/json"
}

def run_query(query, variables=None):
    """执行 GraphQL 查询"""
    payload = {"query": query, "variables": variables}
    response = requests.post(HASHNODE_API_URL, json=payload, headers=headers)
    if response.status_code != 200:
        raise Exception(f"Query failed: {response.status_code} {response.text}")
    data = response.json()
    if "errors" in data:
        raise Exception(f"GraphQL Errors: {data['errors']}")
    return data["data"]

def get_publication_id(host):
    """根据域名获取 Publication ID"""
    query = """
    query Publication($host: String!) {
        publication(host: $host) {
            id
            title
        }
    }
    """
    data = run_query(query, {"host": host})
    if not data["publication"]:
        raise Exception(f"找不到域名为 {host} 的 Publication，请检查配置。")
    return data["publication"]["id"]

def get_all_posts(publication_id):
    """获取远程所有文章的简要信息用于比对"""
    print("正在获取远程文章列表...")
    posts = {}
    has_next_page = True
    end_cursor = None
    
    query = """
    query GetPosts($id: ObjectId!, $after: String) {
        publication(id: $id) {
            posts(first: 20, after: $after) {
                edges {
                    node {
                        id
                        slug
                        title
                        subtitle
                        content {
                            markdown
                        }
                        tags {
                            name
                            slug
                        }
                    }
                }
                pageInfo {
                    hasNextPage
                    endCursor
                }
            }
        }
    }
    """
    
    while has_next_page:
        data = run_query(query, {"id": publication_id, "after": end_cursor})
        edges = data["publication"]["posts"]["edges"]
        page_info = data["publication"]["posts"]["pageInfo"]
        
        for edge in edges:
            node = edge["node"]
            # 我们使用 slug 作为唯一标识符
            posts[node["slug"]] = node
            
        has_next_page = page_info["hasNextPage"]
        end_cursor = page_info["endCursor"]
        print(f"已获取 {len(posts)} 篇远程文章...")
        
    return posts

def parse_frontmatter(file_path):
    """解析 Markdown 文件，分离 Frontmatter 和正文"""
    with open(file_path, 'r', encoding='utf-8') as f:
        content = f.read()
    
    # 简单的 Frontmatter 解析
    if content.startswith('---'):
        try:
            parts = content.split('---', 2)
            if len(parts) >= 3:
                metadata = yaml.safe_load(parts[1])
                body = parts[2].strip()
                return metadata, body
        except Exception as e:
            print(f"解析 Frontmatter 失败: {file_path}, {e}")
            return None, content
    
    return {}, content

def calculate_content_hash(title, subtitle, markdown, tags):
    """计算内容的哈希值，用于检测变更"""
    # 规范化内容：去除两端空格
    tag_slugs = sorted([t.get('slug', '').lower() for t in tags]) if tags else []
    content_str = f"{title.strip()}|{subtitle.strip() if subtitle else ''}|{markdown.strip()}|{','.join(tag_slugs)}"
    return hashlib.md5(content_str.encode('utf-8')).hexdigest()

def sync_posts():
    if API_KEY == "your_api_key_here":
        print("错误：请先设置 HASHNODE_API_KEY")
        return

    pub_id = get_publication_id(HOST)
    print(f"Publication ID: {pub_id}")
    
    remote_posts = get_all_posts(pub_id)
    local_files = glob.glob(POSTS_PATH)
    
    print(f"找到 {len(local_files)} 个本地文件。开始同步...")

    for file_path in local_files:
        filename = os.path.basename(file_path)
        metadata, body = parse_frontmatter(file_path)
        
        if not metadata:
            print(f"跳过 {filename}: 无效的 Frontmatter")
            continue

        # 1. 确定 Slug (优先使用 frontmatter 中的 slug，否则使用文件名)
        slug = metadata.get('slug')
        if not slug:
            slug = os.path.splitext(filename)[0].lower().replace(' ', '-')

        # 2. 提取必要字段
        title = metadata.get('title')
        if not title:
            # 尝试从正文第一行提取 H1
            lines = body.split('\n')
            for line in lines:
                if line.startswith('# '):
                    title = line[2:].strip()
                    break
        
        if not title:
            title = slug # 降级方案

        description = metadata.get('description', '')
        
        # 处理标签 (Hashnode 需要 tags 列表)
        # 这里假设 metadata['tags'] 是一个字符串列表 ['tag1', 'tag2']
        # 注意：Hashnode API 需要 tag 的 id 或 slug。简单起见，我们传输 tag name，
        # 实际上 Hashnode GraphQL API 创建 tag 比较复杂，这里简化为只传 name/slug 结构，API 会尝试匹配
        tags_input = []
        if 'tags' in metadata and isinstance(metadata['tags'], list):
            for tag in metadata['tags']:
                tags_input.append({"slug": tag.lower(), "name": tag})

        # 提取创建时间 (ISO 格式，强制带时区)
        original_publish_date = None
        if 'date' in metadata and 'created' in metadata['date']:
            try:
                dt = metadata['date']['created']
                # 如果 yaml 解析出来不是 datetime 对象，先转换
                if not isinstance(dt, datetime):
                    dt = datetime.strptime(str(dt), "%Y-%m-%d %H:%M:%S")
                
                # 关键修复：处理 ISO 格式
                # 1. isoformat() 生成 "2026-01-23T09:13:53"
                # 2. 如果没有时区信息 (tzinfo 为空)，手动添加 "Z" 表示 UTC
                if dt.tzinfo is None:
                    original_publish_date = dt.isoformat() + "Z"
                else:
                    original_publish_date = dt.isoformat()
            except Exception as e:
                print(f"时间解析错误 {filename}: {e}")

        # 3. 构建比对指纹
        local_hash = calculate_content_hash(title, description, body, tags_input)
        
        # 4. 判断逻辑
        if slug in remote_posts:
            # === 更新逻辑 ===
            remote_post = remote_posts[slug]
            remote_tags = remote_post.get('tags', [])
            remote_markdown = remote_post['content']['markdown']
            
            # 计算远程指纹
            remote_hash = calculate_content_hash(
                remote_post['title'], 
                remote_post['subtitle'], 
                remote_markdown, 
                remote_tags
            )

            if local_hash != remote_hash:
                print(f"[更新] {slug} 内容发生变化，正在提交...")
                update_mutation = """
                mutation UpdatePost($input: UpdatePostInput!) {
                    updatePost(input: $input) {
                        post { url }
                    }
                }
                """
                variables = {
                    "input": {
                        "id": remote_post['id'],
                        "title": title,
                        "subtitle": description,
                        "contentMarkdown": body,
                        "tags": tags_input,
                        # 注意：Hashnode 通常不建议频繁更新 originalPublishDate，除非你需要修正它
                    }
                }
                try:
                    run_query(update_mutation, variables)
                    print(f"✅ 成功更新: {slug}")
                except Exception as e:
                    print(f"❌ 更新失败 {slug}: {e}")
            else:
                print(f"[跳过] {slug} 无更改")
        else:
            # === 新增逻辑 ===
            print(f"[新增] {slug} 正在发布...")
            publish_mutation = """
            mutation PublishPost($input: PublishPostInput!) {
                publishPost(input: $input) {
                    post { url }
                }
            }
            """
            
            # 修正点：将 originalPublishDate 改为 publishedAt
            input_data = {
                "publicationId": pub_id,
                "title": title,
                "subtitle": description,
                "contentMarkdown": body,
                "slug": slug,
                "tags": tags_input
            }

            # 只有当时间存在时才加入 publishedAt 字段
            if original_publish_date:
                input_data["publishedAt"] = original_publish_date

            variables = {
                "input": input_data
            }
            
            try:
                run_query(publish_mutation, variables)
                print(f"✅ 成功发布: {slug}")
            except Exception as e:
                print(f"❌ 发布失败 {slug}: {e}")

if __name__ == "__main__":
    sync_posts()
