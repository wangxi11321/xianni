#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
《仙逆》智能问答 - Web API 服务
"""
import os
import time
import requests
from flask import Flask, request, jsonify, render_template
from flask_cors import CORS
from pymilvus import MilvusClient, MilvusException
from openai import OpenAI

# 加载环境变量
from dotenv import load_dotenv
load_dotenv()

# 禁用代理
os.environ['NO_PROXY'] = '*'
os.environ['http_proxy'] = ''
os.environ['https_proxy'] = ''

# 配置
ALIYUN_API_KEY = os.environ.get("ALIYUN_API_KEY")
MILVUS_URI = os.environ.get("MILVUS_URI", "http://localhost:19530")
COLLECTION_NAME = os.environ.get("COLLECTION_NAME", "xianni_chunks_1024")

# Session 复用
session = requests.Session()
session.trust_env = False

app = Flask(__name__)
CORS(app)

def get_embedding(text, retries=3):
    """获取文本向量"""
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
            time.sleep(2)
        except Exception as e:
            if i < retries - 1:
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
            output_fields=["chunk_text", "chapter"]
        )
        
        contexts = []
        for hits in results:
            for hit in hits:
                contexts.append({
                    "text": hit["chunk_text"],
                    "chapter": hit.get("chapter", ""),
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
    """调用阿里云 Qwen-Plus"""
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
                time.sleep(3)
                continue
            raise

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/api/chat', methods=['POST'])
def chat_api():
    try:
        data = request.json
        question = data.get('question', '').strip()
        
        if not question:
            return jsonify({"error": "请输入问题"}), 400
        
        # 检索上下文
        contexts = search_context(question, top_k=3)
        
        # 组装提示词
        context_text = "\n\n".join([
            f"【上下文 {i+1}】\n章节: {ctx['chapter']}\n{ctx['text']}"
            for i, ctx in enumerate(contexts)
        ])
        
        prompt = f"""基于以下《仙逆》小说的上下文内容，回答用户的问题。

{context_text}

---

用户问题：{question}

请根据上述上下文内容回答用户的问题。回答要准确、简洁、自然，使用中文。"""
        
        # 调用大模型
        answer = call_aliyun(prompt)
        
        return jsonify({
            "answer": answer,
            "contexts": contexts,
            "question": question
        })
    
    except MilvusException as e:
        return jsonify({"error": f"数据库连接失败: {str(e)}"}), 500
    except Exception as e:
        return jsonify({"error": f"服务错误: {str(e)}"}), 500

@app.route('/api/health', methods=['GET'])
def health():
    return jsonify({"status": "ok"})

if __name__ == "__main__":
    app.run(host='0.0.0.0', port=5000, debug=True)