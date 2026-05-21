#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
《仙逆》智能问答 - 简易 Web 服务
"""
import os
import time
import json
import requests
import sys
from http.server import HTTPServer, BaseHTTPRequestHandler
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

HTML_TEMPLATE = """
<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>《仙逆》智能问答</title>
    <style>
        * {
            margin: 0;
            padding: 0;
            box-sizing: border-box;
        }
        
        body {
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, 'Helvetica Neue', Arial, sans-serif;
            background: linear-gradient(135deg, #1a1a2e 0%, #16213e 50%, #0f3460 100%);
            min-height: 100vh;
        }
        
        .container {
            max-width: 800px;
            margin: 0 auto;
            padding: 20px;
        }
        
        .header {
            text-align: center;
            padding: 40px 20px 30px;
            color: white;
        }
        
        .header h1 {
            font-size: 2.5rem;
            margin-bottom: 10px;
            background: linear-gradient(90deg, #00d2ff, #3a7bd5);
            -webkit-background-clip: text;
            -webkit-text-fill-color: transparent;
            background-clip: text;
        }
        
        .header p {
            color: rgba(255, 255, 255, 0.7);
            font-size: 1.1rem;
        }
        
        .chat-container {
            background: rgba(255, 255, 255, 0.05);
            border-radius: 20px;
            backdrop-filter: blur(10px);
            border: 1px solid rgba(255, 255, 255, 0.1);
            overflow: hidden;
        }
        
        .chat-messages {
            height: 500px;
            overflow-y: auto;
            padding: 20px;
        }
        
        .chat-messages::-webkit-scrollbar {
            width: 6px;
        }
        
        .chat-messages::-webkit-scrollbar-track {
            background: rgba(255, 255, 255, 0.05);
        }
        
        .chat-messages::-webkit-scrollbar-thumb {
            background: rgba(255, 255, 255, 0.2);
            border-radius: 3px;
        }
        
        .message {
            display: flex;
            margin-bottom: 20px;
            animation: fadeIn 0.3s ease;
        }
        
        @keyframes fadeIn {
            from { opacity: 0; transform: translateY(10px); }
            to { opacity: 1; transform: translateY(0); }
        }
        
        .user-message {
            justify-content: flex-end;
        }
        
        .user-message .message-content {
            background: linear-gradient(135deg, #00d2ff, #3a7bd5);
            color: white;
            border-radius: 18px 18px 4px 18px;
        }
        
        .bot-message {
            justify-content: flex-start;
        }
        
        .bot-message .message-content {
            background: rgba(255, 255, 255, 0.1);
            color: white;
            border-radius: 18px 18px 18px 4px;
        }
        
        .message-content {
            max-width: 70%;
            padding: 15px 20px;
            line-height: 1.6;
            font-size: 15px;
        }
        
        .message-content .contexts {
            margin-top: 15px;
            padding-top: 15px;
            border-top: 1px solid rgba(255, 255, 255, 0.1);
            font-size: 13px;
        }
        
        .message-content .context-item {
            margin-bottom: 10px;
            padding: 10px;
            background: rgba(255, 255, 255, 0.05);
            border-radius: 10px;
        }
        
        .message-content .context-chapter {
            color: #00d2ff;
            font-weight: bold;
            margin-bottom: 5px;
        }
        
        .message-content .context-text {
            color: rgba(255, 255, 255, 0.8);
            display: -webkit-box;
            -webkit-line-clamp: 3;
            -webkit-box-orient: vertical;
            overflow: hidden;
        }
        
        .typing-indicator {
            display: flex;
            padding: 15px 20px;
            color: rgba(255, 255, 255, 0.6);
        }
        
        .typing-dot {
            width: 8px;
            height: 8px;
            border-radius: 50%;
            background: #00d2ff;
            margin-right: 5px;
            animation: typing 1.4s infinite ease-in-out;
        }
        
        .typing-dot:nth-child(1) { animation-delay: 0s; }
        .typing-dot:nth-child(2) { animation-delay: 0.2s; }
        .typing-dot:nth-child(3) { animation-delay: 0.4s; }
        
        @keyframes typing {
            0%, 60%, 100% { transform: translateY(0); }
            30% { transform: translateY(-5px); }
        }
        
        .input-container {
            padding: 20px;
            border-top: 1px solid rgba(255, 255, 255, 0.1);
            background: rgba(0, 0, 0, 0.2);
        }
        
        .input-wrapper {
            display: flex;
            gap: 10px;
        }
        
        #question-input {
            flex: 1;
            padding: 15px 20px;
            border: none;
            border-radius: 30px;
            background: rgba(255, 255, 255, 0.1);
            color: white;
            font-size: 16px;
            outline: none;
            transition: background 0.3s;
        }
        
        #question-input:focus {
            background: rgba(255, 255, 255, 0.15);
        }
        
        #question-input::placeholder {
            color: rgba(255, 255, 255, 0.5);
        }
        
        #send-btn {
            padding: 15px 30px;
            border: none;
            border-radius: 30px;
            background: linear-gradient(135deg, #00d2ff, #3a7bd5);
            color: white;
            font-size: 16px;
            cursor: pointer;
            transition: transform 0.2s, box-shadow 0.2s;
        }
        
        #send-btn:hover {
            transform: translateY(-2px);
            box-shadow: 0 5px 20px rgba(0, 210, 255, 0.3);
        }
        
        #send-btn:disabled {
            opacity: 0.5;
            cursor: not-allowed;
            transform: none;
        }
        
        .error-message {
            background: rgba(255, 100, 100, 0.2);
            color: #ff6b6b;
            padding: 15px;
            border-radius: 10px;
            margin-bottom: 15px;
        }
        
        .status-bar {
            text-align: center;
            padding: 15px;
            color: rgba(255, 255, 255, 0.5);
            font-size: 14px;
        }
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h1>《仙逆》智能问答</h1>
            <p>基于 Milvus 向量检索 + 阿里云大模型</p>
        </div>
        
        <div class="chat-container">
            <div class="chat-messages" id="chat-messages">
                <div class="message bot-message">
                    <div class="message-content">
                        你好！我是《仙逆》智能问答机器人。请问你想了解关于《仙逆》的什么内容？
                    </div>
                </div>
            </div>
            
            <div class="input-container">
                <div class="input-wrapper">
                    <input type="text" id="question-input" placeholder="输入你的问题...">
                    <button id="send-btn">发送</button>
                </div>
            </div>
        </div>
        
        <div class="status-bar">
            按 Enter 键快速发送 | 输入 q 退出
        </div>
    </div>

    <script>
        const chatMessages = document.getElementById('chat-messages');
        const questionInput = document.getElementById('question-input');
        const sendBtn = document.getElementById('send-btn');
        
        function addMessage(content, isUser, contexts = null) {
            const messageDiv = document.createElement('div');
            messageDiv.className = `message ${isUser ? 'user-message' : 'bot-message'}`;
            
            let contentHtml = content;
            if (contexts && contexts.length > 0) {
                contentHtml += '<div class="contexts"><strong>参考上下文：</strong>';
                contexts.forEach((ctx, index) => {
                    contentHtml += `
                        <div class="context-item">
                            <div class="context-chapter">章节 ${index + 1}: ${ctx.chapter || '未知章节'}</div>
                            <div class="context-text">${ctx.text}</div>
                        </div>
                    `;
                });
                contentHtml += '</div>';
            }
            
            messageDiv.innerHTML = `<div class="message-content">${contentHtml}</div>`;
            chatMessages.appendChild(messageDiv);
            chatMessages.scrollTop = chatMessages.scrollHeight;
        }
        
        function addTypingIndicator() {
            const typingDiv = document.createElement('div');
            typingDiv.className = 'typing-indicator';
            typingDiv.innerHTML = '<span class="typing-dot"></span><span class="typing-dot"></span><span class="typing-dot"></span>';
            chatMessages.appendChild(typingDiv);
            chatMessages.scrollTop = chatMessages.scrollHeight;
            return typingDiv;
        }
        
        async function sendQuestion() {
            const question = questionInput.value.trim();
            if (!question) return;
            if (question.toLowerCase() === 'q') {
                addMessage('再见！', false);
                return;
            }
            
            addMessage(question, true);
            questionInput.value = '';
            sendBtn.disabled = true;
            
            const typingIndicator = addTypingIndicator();
            
            try {
                const response = await fetch('/api/chat', {
                    method: 'POST',
                    headers: {
                        'Content-Type': 'application/json'
                    },
                    body: JSON.stringify({ question: question })
                });
                
                const data = await response.json();
                
                if (response.ok) {
                    addMessage(data.answer, false, data.contexts);
                } else {
                    addMessage(`错误: ${data.error}`, false);
                }
            } catch (error) {
                addMessage(`网络错误: ${error.message}`, false);
            } finally {
                typingIndicator.remove();
                sendBtn.disabled = false;
            }
        }
        
        sendBtn.addEventListener('click', sendQuestion);
        
        questionInput.addEventListener('keypress', (e) => {
            if (e.key === 'Enter') {
                sendQuestion();
            }
        });
    </script>
</body>
</html>
"""

class RequestHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == '/' or self.path == '/index.html':
            self.send_response(200)
            self.send_header('Content-Type', 'text/html; charset=utf-8')
            self.end_headers()
            self.wfile.write(HTML_TEMPLATE.encode('utf-8'))
        elif self.path == '/api/health':
            self.send_response(200)
            self.send_header('Content-Type', 'application/json')
            self.end_headers()
            self.wfile.write(json.dumps({"status": "ok"}).encode())
        else:
            self.send_response(404)
            self.end_headers()
    
    def do_POST(self):
        if self.path == '/api/chat':
            try:
                content_length = int(self.headers['Content-Length'])
                body = self.rfile.read(content_length).decode('utf-8')
                data = json.loads(body)
                question = data.get('question', '').strip()
                
                if not question:
                    self.send_response(400)
                    self.send_header('Content-Type', 'application/json')
                    self.end_headers()
                    self.wfile.write(json.dumps({"error": "请输入问题"}).encode())
                    return
                
                contexts = search_context(question, top_k=3)
                
                context_text = "\n\n".join([
                    f"【上下文 {i+1}】\n章节: {ctx['chapter']}\n{ctx['text']}"
                    for i, ctx in enumerate(contexts)
                ])
                
                prompt = f"""基于以下《仙逆》小说的上下文内容，回答用户的问题。

{context_text}

---

用户问题：{question}

请根据上述上下文内容回答用户的问题。回答要准确、简洁、自然，使用中文。"""
                
                answer = call_aliyun(prompt)
                
                self.send_response(200)
                self.send_header('Content-Type', 'application/json')
                self.send_header('Access-Control-Allow-Origin', '*')
                self.end_headers()
                self.wfile.write(json.dumps({
                    "answer": answer,
                    "contexts": contexts,
                    "question": question
                }).encode())
                
            except MilvusException as e:
                self.send_response(500)
                self.send_header('Content-Type', 'application/json')
                self.end_headers()
                self.wfile.write(json.dumps({"error": f"数据库连接失败: {str(e)}"}).encode())
            except Exception as e:
                self.send_response(500)
                self.send_header('Content-Type', 'application/json')
                self.end_headers()
                self.wfile.write(json.dumps({"error": f"服务错误: {str(e)}"}).encode())
        else:
            self.send_response(404)
            self.end_headers()
    
    def log_message(self, format, *args):
        pass

def main():
    port = 5000
    server = HTTPServer(('0.0.0.0', port), RequestHandler)
    print(f"服务已启动，访问 http://localhost:{port}")
    server.serve_forever()

if __name__ == "__main__":
    main()