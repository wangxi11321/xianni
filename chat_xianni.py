#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
《仙逆》智能问答 - 阿里云版本
"""
import os
import time
import requests
from pymilvus import MilvusClient, MilvusException
from openai import OpenAI

# 加载环境变量
from dotenv import load_dotenv
load_dotenv()

# 禁用代理
os.environ['NO_PROXY'] = '*'
os.environ['http_proxy'] = ''
os.environ['https_proxy'] = ''

# ==================== 配置 ====================
ALIYUN_API_KEY = os.environ.get("ALIYUN_API_KEY")
if not ALIYUN_API_KEY:
    raise ValueError("请设置 ALIYUN_API_KEY 环境变量")
MILVUS_URI = os.environ.get("MILVUS_URI", "http://localhost:19530")
COLLECTION_NAME = os.environ.get("COLLECTION_NAME", "xianni_chunks_1024")
# ============================================

# 模块级 Session 复用
session = requests.Session()
session.trust_env = False

def get_embedding(text, retries=3):
    """获取文本向量（使用阿里云 text-embedding-v4，带超时和重试）"""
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
            else:
                raise Exception("向量化失败：" + str(result))
        except Exception as e:
            if i < retries - 1:
                print(f"向量化失败，重试 {i+1}/{retries}: {e}")
                time.sleep(2)
                continue
            raise

def search_context(query, top_k=3):
    """检索相关上下文"""
    client = None
    try:
        client = MilvusClient(uri=MILVUS_URI)
        client.load_collection(COLLECTION_NAME)
        
        query_embedding = get_embedding(query)
        
        results = client.search(
            collection_name=COLLECTION_NAME,
            data=[query_embedding],
            anns_field="chunk_dense",
            search_params={"metric_type": "COSINE", "params": {"ef": 100}},
            limit=top_k,
            output_fields=["chunk_text", "filename"]
        )
        
        contexts = []
        for hits in results:
            for hit in hits:
                contexts.append({
                    "text": hit["chunk_text"],
                    "distance": hit["distance"]
                })
        
        return contexts
    finally:
        if client:
            try:
                client.close()
            except:
                pass

def call_aliyun(prompt, retries=2):
    """调用阿里云 Qwen-Plus 大模型"""
    for i in range(retries):
        try:
            client = OpenAI(
                api_key=ALIYUN_API_KEY,
                base_url="https://dashscope.aliyuncs.com/compatible-mode/v1"
            )
            
            response = client.chat.completions.create(
                model="qwen-plus",
                messages=[
                    {"role": "system", "content": "你是一个精通《仙逆》的专家，基于提供的上下文回答用户问题。请用中文回答，如果上下文没有相关信息，请如实告知。"},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.7,
                timeout=60
            )
            
            return response.choices[0].message.content
        except Exception as e:
            if i < retries - 1:
                print(f"大模型调用失败，重试 {i+1}/{retries}: {e}")
                time.sleep(3)
                continue
            raise

def answer_question(question, show_context=False):
    """回答问题"""
    print("\n" + "=" * 60)
    print("正在检索和思考...")
    print("=" * 60)
    
    # 1. 检索上下文
    contexts = search_context(question, top_k=3)
    
    if show_context:
        print("\n【检索到的相关上下文】")
        for i, ctx in enumerate(contexts, 1):
            print(f"\n[{i}] 相似度：{ctx['distance']:.4f}")
            print(f"    内容：{ctx['text'][:100]}...")
    
    # 2. 组装提示词
    context_text = "\n\n".join([
        f"【上下文 {i+1}】\n{ctx['text']}"
        for i, ctx in enumerate(contexts)
    ])
    
    prompt = f"""基于以下《仙逆》小说的上下文内容，回答用户的问题。

{context_text}

---

用户问题：{question}

请根据上述上下文内容回答用户的问题。回答要准确、简洁、自然，使用中文。"""
    
    # 3. 调用大模型
    answer = call_aliyun(prompt)
    
    print("\n" + "=" * 60)
    print("【回答】")
    print("=" * 60)
    print(answer)
    print("=" * 60)
    
    return answer

def chat():
    """交互式聊天"""
    print("=" * 60)
    print("《仙逆》智能问答机器人")
    print("=" * 60)
    print("\n我可以回答关于《仙逆》小说的任何问题！")
    print("输入 q 退出\n")
    
    while True:
        try:
            question = input("\n你：").strip()
            
            if question.lower() in ["q", "quit", "exit"]:
                print("\n再见！")
                break
            
            if not question:
                continue
            
            answer_question(question, show_context=False)
        
        except MilvusException as e:
            print(f"\n数据库连接错误: {e}")
            print("请确保 Milvus 服务已启动")
        except Exception as e:
            print(f"\n回答失败: {e}")
            print("请稍后重试")

if __name__ == "__main__":
    import sys
    
    if len(sys.argv) > 1:
        # 命令行模式
        question = " ".join(sys.argv[1:])
        try:
            answer_question(question, show_context=True)
        except MilvusException as e:
            print(f"数据库连接错误: {e}")
            print("请确保 Milvus 服务已启动")
        except Exception as e:
            print(f"回答失败: {e}")
    else:
        # 交互模式
        chat()