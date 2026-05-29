#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
改进的切片脚本 - 带章节信息
"""

import os
import sys
import time
import requests
import re
from pymilvus import MilvusClient, DataType, MilvusException

# 加载环境变量
from dotenv import load_dotenv
load_dotenv()

# 禁用代理
os.environ['NO_PROXY'] = '*'
os.environ['http_proxy'] = ''
os.environ['https_proxy'] = ''

ALIYUN_API_KEY = os.environ.get("ALIYUN_API_KEY")
if not ALIYUN_API_KEY:
    raise ValueError("请设置 ALIYUN_API_KEY 环境变量")

# 模块级 Session 复用
session = requests.Session()
session.trust_env = False

def log(msg):
    print(msg, flush=True)

def get_embedding(text, retries=3):
    """使用阿里云API生成向量（带重试）"""
    url = "https://dashscope.aliyuncs.com/api/v1/services/embeddings/text-embedding/text-embedding"
    headers = {
        "Content-Type": "application/json",
        "Authorization": "Bearer " + ALIYUN_API_KEY
    }
    data = {
        "model": "text-embedding-v4",
        "input": {"texts": [text]}
    }

    for i in range(retries):
        try:
            response = session.post(url, headers=headers, json=data, timeout=30)
            result = response.json()
            if "output" in result and "embeddings" in result["output"]:
                return result["output"]["embeddings"][0]["embedding"]
            log(f"      API error: {result}")
            time.sleep(2)
        except Exception as e:
            log(f"      Retry {i+1}/{retries}: {e}")
            time.sleep(5)

    raise Exception("Failed after retries")

def parse_chapters(text):
    """解析章节信息并切分文本"""
    chunks = []
    
    # 章节匹配模式
    # 模式1: 第一卷 平庸少年 第001章 离乡
    # 模式2: 第001章 离乡
    # 模式3: 第一章 离乡
    chapter_pattern = re.compile(r'(第[零一二三四五六七八九十百千\d]+[卷部集篇]?\s*.+?\s+)?(第[零一二三四五六七八九十百千\d]+章\s+.+?)(?=\n第|$)')
    
    # 按空行分割段落
    paragraphs = text.split('\n\n')
    
    current_chapter = "未知章节"
    current_content = ""
    
    for para in paragraphs:
        para = para.strip()
        if not para:
            continue
            
        # 检查是否是章节标题
        chapter_match = chapter_pattern.match(para)
        if chapter_match:
            # 如果之前有内容，保存为一个切片
            if current_content.strip():
                chunks.append({
                    "chapter": current_chapter,
                    "content": current_content.strip()
                })
            
            # 更新当前章节
            current_chapter = chapter_match.group(0).strip()
            current_content = ""
        else:
            # 添加到当前内容
            if current_content:
                current_content += "\n\n"
            current_content += para
    
    # 添加最后一个切片
    if current_content.strip():
        chunks.append({
            "chapter": current_chapter,
            "content": current_content.strip()
        })
    
    # 如果没有找到任何章节，使用默认章节
    if not chunks:
        chunks.append({
            "chapter": "未知章节",
            "content": text[:5000]
        })
    
    return chunks

def split_with_chapter(chunks, max_length=500):
    """将大块内容切分为更小的切片，保持章节信息"""
    result = []
    
    for chunk in chunks:
        content = chunk["content"]
        chapter = chunk["chapter"]
        
        if len(content) <= max_length:
            result.append({
                "chapter": chapter,
                "content": content
            })
        else:
            # 需要切分
            paragraphs = content.split('\n\n')
            current = ""
            
            for para in paragraphs:
                if len(current) + len(para) + 2 <= max_length:
                    if current:
                        current += "\n\n"
                    current += para
                else:
                    if current:
                        result.append({
                            "chapter": chapter,
                            "content": current.strip()
                        })
                        current = para
                    else:
                        # 单段太长，强行截断
                        result.append({
                            "chapter": chapter,
                            "content": para[:max_length]
                        })
                        current = para[max_length:]
            
            if current:
                result.append({
                    "chapter": chapter,
                    "content": current.strip()
                })
    
    return result

def main():
    log("=" * 60)
    log("创建带章节信息的切片")
    log("=" * 60)

    # 获取文件路径（支持 CLI 参数或环境变量）
    input_file = None
    if len(sys.argv) > 1:
        input_file = sys.argv[1]
    else:
        input_file = os.environ.get("INPUT_FILE", r'D:\仙逆.txt')
    
    log(f"      Input file: {input_file}")

    # 1. 读取文件
    log("\n[1/4] Reading file...")
    try:
        with open(input_file, 'r', encoding='gbk') as f:
            text = f.read()
        log(f"      File size: {len(text):,} characters")
    except Exception as e:
        log(f"      Error reading file: {e}")
        return

    # 2. 解析章节并切分
    log("\n[2/4] Parsing chapters and splitting...")
    chapter_chunks = parse_chapters(text)
    log(f"      Found {len(chapter_chunks)} chapters")
    
    # 切分为更小的切片
    final_chunks = split_with_chapter(chapter_chunks, max_length=500)
    log(f"      Total chunks after splitting: {len(final_chunks):,}")
    
    # 显示前几个切片预览
    log("\n      Sample chunks:")
    for i in range(min(3, len(final_chunks))):
        preview = final_chunks[i]["content"][:100].replace('\n', ' ')
        log(f"      [{i+1}] 章节: {final_chunks[i]['chapter'][:30]}")
        log(f"         内容: {preview}...")

    # 3. 删除旧集合并创建新集合（带session字段）
    log("\n[3/4] Creating new Milvus collection...")
    client = None
    try:
        client = MilvusClient(uri="http://localhost:19530")
        collection_name = "xianni_chunks_1024"

        if client.has_collection(collection_name):
            log(f"      Dropping existing collection...")
            client.drop_collection(collection_name)

        schema = client.create_schema()
        schema.add_field(field_name="id", datatype=DataType.INT64, is_primary=True, auto_id=True)
        schema.add_field(field_name="filename", datatype=DataType.VARCHAR, max_length=255)
        schema.add_field(field_name="chapter", datatype=DataType.VARCHAR, max_length=500)
        schema.add_field(field_name="chunk_text", datatype=DataType.VARCHAR, max_length=65535)
        schema.add_field(field_name="chunk_dense", datatype=DataType.FLOAT_VECTOR, dim=1024)

        client.create_collection(collection_name=collection_name, schema=schema)
        log(f"      Collection created: {collection_name}")

        # 4. 向量化和插入（先插入再建索引）
        log("\n[4/4] Vectorizing and inserting...")
        log("      This will take a while... (about 20-30 minutes)")

        batch_size = 20
        total_inserted = 0
        errors = 0
        skipped = 0

        for batch_idx in range(0, len(final_chunks), batch_size):
            batch_chunks = final_chunks[batch_idx:batch_idx + batch_size]
            embeddings = []

            log(f"      Processing batch {batch_idx//batch_size + 1}/{(len(final_chunks)-1)//batch_size + 1}...")

            for chunk in batch_chunks:
                try:
                    emb = get_embedding(chunk["content"])
                    embeddings.append({
                        "filename": input_file.split('\\')[-1],
                        "chapter": chunk["chapter"],
                        "chunk_text": chunk["content"],
                        "chunk_dense": emb
                    })
                except Exception as e:
                    errors += 1
                    log(f"      Error embedding, skipping: {e}")
                    # 跳过失败的chunk，不插入零向量
                    skipped += 1

            if embeddings:
                try:
                    result = client.insert(collection_name=collection_name, data=embeddings)
                    total_inserted += result["insert_count"]
                    log(f"      Inserted: {result['insert_count']} records")
                    log(f"      Total so far: {total_inserted:,}/{len(final_chunks):,}")
                except Exception as e:
                    log(f"      Insert error: {e}")
                    # 跳过失败批次继续处理
                    continue

        # 插入完成后再创建索引
        log("\n      Creating index...")
        index_params = client.prepare_index_params()
        index_params.add_index(
            field_name="chunk_dense",
            index_type="HNSW",
            metric_type="COSINE",
            params={"M": 16, "efConstruction": 200}
        )
        client.create_index(collection_name=collection_name, index_params=index_params)
        log("      Index created")

        log(f"\n      Done! Total inserted: {total_inserted:,}")
        log(f"      Total skipped: {skipped}")
        log(f"      Total errors: {errors}")

    except MilvusException as e:
        log(f"      Milvus error: {e}")
    except Exception as e:
        log(f"      Unexpected error: {e}")
    finally:
        if client:
            try:
                client.close()
            except:
                pass

if __name__ == "__main__":
    main()