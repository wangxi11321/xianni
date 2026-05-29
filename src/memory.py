#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
用户记忆管理系统
- SQLite 持久化对话历史和用户偏好
- Milvus 语义记忆搜索（历史对话的向量检索）
- 对话摘要压缩（长对话自动总结）
"""
import os
import json
import time
import hashlib
import sqlite3
from datetime import datetime
from pathlib import Path

from pymilvus import MilvusClient, DataType, MilvusException

# 加载环境变量
from dotenv import load_dotenv
load_dotenv()

# 禁用代理
os.environ['NO_PROXY'] = '*'
os.environ['http_proxy'] = ''
os.environ['https_proxy'] = ''

# 配置
ALIYUN_API_KEY = os.environ.get("ALIYUN_API_KEY")
if not ALIYUN_API_KEY:
    raise ValueError("请设置 ALIYUN_API_KEY 环境变量")
MILVUS_URI = os.environ.get("MILVUS_URI", "http://localhost:19530")
MEMORY_COLLECTION = os.environ.get("MEMORY_COLLECTION", "user_conversation_memory")

# 项目目录
PROJECT_DIR = Path(__file__).parent
DB_PATH = PROJECT_DIR / "data" / "memory.db"

# 确保数据目录存在
DB_PATH.parent.mkdir(parents=True, exist_ok=True)

# HTTP Session 复用
import requests
_session = requests.Session()
_session.trust_env = False


# ==================== 向量化 API ====================

def get_embedding(text, retries=3):
    """获取文本向量（阿里云 text-embedding-v4）"""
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
            response = _session.post(url, headers=headers, json=data, timeout=30)
            result = response.json()
            if "output" in result and "embeddings" in result["output"]:
                return result["output"]["embeddings"][0]["embedding"]
            time.sleep(2)
        except Exception:
            if i < retries - 1:
                time.sleep(2)
                continue
            raise
    raise Exception("向量化失败")


# ==================== SQLite 持久化层 ====================

class ConversationStore:
    """SQLite 对话历史存储"""

    def __init__(self, db_path=DB_PATH):
        self.db_path = db_path
        self._init_tables()

    def _get_conn(self):
        conn = sqlite3.connect(str(self.db_path))
        conn.row_factory = sqlite3.Row
        return conn

    def _init_tables(self):
        conn = self._get_conn()
        conn.execute("""
            CREATE TABLE IF NOT EXISTS conversation_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id TEXT NOT NULL,
                question TEXT NOT NULL,
                answer TEXT,
                intent_type TEXT,
                retrieved_context TEXT,
                timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
                session_id TEXT
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS user_preferences (
                user_id TEXT PRIMARY KEY,
                cultivation_realm TEXT DEFAULT '凝气期',
                current_arc TEXT DEFAULT '初入修真',
                npc_relationships TEXT DEFAULT '{}',
                preferred_topics TEXT DEFAULT '[]',
                conversation_summary TEXT,
                last_summarized_at DATETIME,
                last_active DATETIME DEFAULT CURRENT_TIMESTAMP,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS world_state_log (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id TEXT,
                world_era TEXT,
                major_events TEXT,
                user_realm TEXT,
                karma_relations TEXT,
                timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
            )
        """)
        conn.commit()
        conn.close()

    def store_interaction(self, user_id, question, answer, intent_type="",
                          retrieved_context=None, session_id=None):
        """存储一次问答交互"""
        conn = self._get_conn()
        conn.execute("""
            INSERT INTO conversation_history (user_id, question, answer, intent_type, retrieved_context, session_id)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (user_id, question, answer, intent_type,
              json.dumps(retrieved_context, ensure_ascii=False) if retrieved_context else None,
              session_id))
        conn.execute(
            "UPDATE user_preferences SET last_active = CURRENT_TIMESTAMP WHERE user_id = ?",
            (user_id,)
        )
        conn.commit()
        conn.close()

    def get_recent_history(self, user_id, n=5):
        """获取最近 n 条对话（按时间正序）"""
        conn = self._get_conn()
        cursor = conn.execute("""
            SELECT question, answer, intent_type, timestamp
            FROM conversation_history
            WHERE user_id = ?
            ORDER BY timestamp DESC
            LIMIT ?
        """, (user_id, n))
        rows = cursor.fetchall()[::-1]
        conn.close()
        return [dict(r) for r in rows]

    def get_user_preferences(self, user_id):
        """获取用户偏好"""
        conn = self._get_conn()
        cursor = conn.execute(
            "SELECT * FROM user_preferences WHERE user_id = ?", (user_id,)
        )
        row = cursor.fetchone()
        conn.close()
        if row:
            d = dict(row)
            d["npc_relationships"] = json.loads(d.get("npc_relationships") or "{}")
            d["preferred_topics"] = json.loads(d.get("preferred_topics") or "[]")
            return d
        return None

    def init_user_preferences(self, user_id):
        """初始化用户偏好"""
        conn = self._get_conn()
        conn.execute("""
            INSERT OR IGNORE INTO user_preferences (user_id) VALUES (?)
        """, (user_id,))
        conn.commit()
        conn.close()
        return self.get_user_preferences(user_id)

    def update_npc_relationship(self, user_id, npc_name, relationship):
        """更新与某个 NPC 的关系"""
        prefs = self.get_user_preferences(user_id) or self.init_user_preferences(user_id)
        prefs["npc_relationships"][npc_name] = relationship
        conn = self._get_conn()
        conn.execute("""
            UPDATE user_preferences
            SET npc_relationships = ?, last_active = CURRENT_TIMESTAMP
            WHERE user_id = ?
        """, (json.dumps(prefs["npc_relationships"], ensure_ascii=False), user_id))
        conn.commit()
        conn.close()

    def add_preferred_topic(self, user_id, topic):
        """添加偏好话题"""
        prefs = self.get_user_preferences(user_id) or self.init_user_preferences(user_id)
        if topic not in prefs["preferred_topics"]:
            prefs["preferred_topics"].append(topic)
            conn = self._get_conn()
            conn.execute("""
                UPDATE user_preferences
                SET preferred_topics = ?, last_active = CURRENT_TIMESTAMP
                WHERE user_id = ?
            """, (json.dumps(prefs["preferred_topics"], ensure_ascii=False), user_id))
            conn.commit()
            conn.close()

    def update_cultivation_realm(self, user_id, realm):
        """更新修炼境界"""
        conn = self._get_conn()
        conn.execute("""
            UPDATE user_preferences
            SET cultivation_realm = ?, last_active = CURRENT_TIMESTAMP
            WHERE user_id = ?
        """, (realm, user_id))
        conn.commit()
        conn.close()

    def update_conversation_summary(self, user_id, summary):
        """更新对话摘要"""
        conn = self._get_conn()
        conn.execute("""
            UPDATE user_preferences
            SET conversation_summary = ?, last_summarized_at = CURRENT_TIMESTAMP, last_active = CURRENT_TIMESTAMP
            WHERE user_id = ?
        """, (summary, user_id))
        conn.commit()
        conn.close()

    def prune_old_history(self, user_id, keep=3):
        """删除最旧的历史记录，只保留最近 keep 条"""
        conn = self._get_conn()
        cursor = conn.execute("""
            SELECT id FROM conversation_history
            WHERE user_id = ?
            ORDER BY timestamp DESC
            LIMIT -1 OFFSET ?
        """, (user_id, keep))
        old_ids = [r["id"] for r in cursor.fetchall()]
        if old_ids:
            placeholders = ",".join("?" * len(old_ids))
            conn.execute(f"""
                DELETE FROM conversation_history
                WHERE id IN ({placeholders})
            """, old_ids)
            conn.commit()
        conn.close()

    def get_interaction_count(self, user_id):
        """获取用户交互次数"""
        conn = self._get_conn()
        cursor = conn.execute(
            "SELECT COUNT(*) as cnt FROM conversation_history WHERE user_id = ?",
            (user_id,)
        )
        cnt = cursor.fetchone()["cnt"]
        conn.close()
        return cnt


# ==================== Milvus 语义记忆 ====================

class SemanticMemory:
    """Milvus 语义记忆检索"""

    def __init__(self, milvus_uri=MILVUS_URI, collection_name=MEMORY_COLLECTION):
        self.collection_name = collection_name
        self.milvus_available = False
        self._ensure_collection(milvus_uri)

    def _get_client(self):
        return MilvusClient(uri=MILVUS_URI)

    def _ensure_collection(self, milvus_uri):
        """确保记忆集合存在"""
        try:
            client = self._get_client()
            try:
                if not client.has_collection(self.collection_name):
                    schema = client.create_schema()
                    schema.add_field("id", DataType.INT64, is_primary=True, auto_id=True)
                    schema.add_field("user_id", DataType.VARCHAR, max_length=50)
                    schema.add_field("question", DataType.VARCHAR, max_length=2000)
                    schema.add_field("answer", DataType.VARCHAR, max_length=4000)
                    schema.add_field("intent_type", DataType.VARCHAR, max_length=50)
                    schema.add_field("question_embedding", DataType.FLOAT_VECTOR, dim=1024)
                    schema.add_field("timestamp", DataType.VARCHAR, max_length=30)

                    client.create_collection(
                        collection_name=self.collection_name, schema=schema
                    )

                    index_params = client.prepare_index_params()
                    index_params.add_index(
                        field_name="question_embedding",
                        index_type="HNSW",
                        metric_type="COSINE",
                        params={"M": 16, "efConstruction": 200}
                    )
                    client.create_index(
                        collection_name=self.collection_name,
                        index_params=index_params
                    )
                self.milvus_available = True
            finally:
                try:
                    client.close()
                except Exception:
                    pass
        except Exception:
            self.milvus_available = False

    def store_memory(self, user_id, question, answer, intent_type=""):
        """存储语义记忆"""
        if not self.milvus_available:
            return
        client = self._get_client()
        try:
            embedding = get_embedding(question)
            client.insert(
                collection_name=self.collection_name,
                data=[{
                    "user_id": user_id,
                    "question": question,
                    "answer": answer,
                    "intent_type": intent_type,
                    "question_embedding": embedding,
                    "timestamp": datetime.now().isoformat()
                }]
            )
        finally:
            try:
                client.close()
            except Exception:
                pass

    def search_relevant_memory(self, user_id, current_question, top_k=3):
        """检索与当前问题相关的历史记忆"""
        if not self.milvus_available:
            return []
        client = self._get_client()
        try:
            client.load_collection(self.collection_name)
            query_embedding = get_embedding(current_question)

            results = client.search(
                collection_name=self.collection_name,
                data=[query_embedding],
                anns_field="question_embedding",
                search_params={"metric_type": "COSINE", "params": {"ef": 50}},
                limit=top_k,
                output_fields=["user_id", "question", "answer", "intent_type", "timestamp"],
                filter=f"user_id == '{user_id}'"
            )

            memories = []
            for hits in results:
                for hit in hits:
                    memories.append({
                        "question": hit.get("entity", {}).get("question", ""),
                        "answer": hit.get("entity", {}).get("answer", ""),
                        "intent_type": hit.get("entity", {}).get("intent_type", ""),
                        "timestamp": hit.get("entity", {}).get("timestamp", ""),
                        "distance": hit.get("distance", 0)
                    })
            return memories
        except MilvusException:
            return []
        finally:
            try:
                client.close()
            except Exception:
                pass


# ==================== 对话摘要 ====================

def summarize_conversation(turns, llm_callback=None):
    """
    将多轮对话压缩为摘要
    llm_callback: callable(text) -> summary  由调用方提供 LLM 调用
    """
    full_text = "\n".join(
        f"用户: {t.get('question', '')}\n回答: {t.get('answer', '')}"
        for t in turns
    )

    if llm_callback:
        try:
            summary = llm_callback(full_text)
            return summary
        except Exception:
            pass

    # 无 LLM 时返回简单拼接
    return f"【历史对话摘要】\n{full_text[-500:]}"


# ==================== 记忆管理器（统一入口） ====================

class MemoryManager:
    """用户记忆统一管理"""

    def __init__(self, llm_callback=None):
        self.store = ConversationStore()
        try:
            self.semantic = SemanticMemory()
        except Exception:
            self.semantic = None
        self.llm_callback = llm_callback

    def record(self, user_id, question, answer, intent_type="",
               retrieved_context=None, session_id=None):
        """记录一次交互（SQLite + Milvus）"""
        self.store.store_interaction(
            user_id, question, answer, intent_type,
            retrieved_context, session_id
        )
        if self.semantic:
            self.semantic.store_memory(user_id, question, answer, intent_type)

        # 每 10 次交互做一次摘要
        count = self.store.get_interaction_count(user_id)
        if count % 10 == 0:
            self._auto_summarize(user_id)

    def build_prompt_with_memory(self, question, user_id, system_prompt=""):
        """构建包含记忆的 LLM 提示词"""
        # 最近对话
        recent = self.store.get_recent_history(user_id, n=3)
        recent_text = ""
        if recent:
            lines = []
            for r in recent:
                lines.append(f"用户: {r['question']}\n回答: {r['answer']}")
            recent_text = "\n\n".join(lines)

        # 语义相关记忆
        relevant = []
        if self.semantic:
            relevant = self.semantic.search_relevant_memory(user_id, question, top_k=2) or []
        relevant_text = ""
        if relevant:
            lines = []
            for m in relevant:
                lines.append(
                    f"之前相关问题: {m['question']}\n"
                    f"之前的回答: {m['answer']}"
                )
            relevant_text = "\n\n".join(lines)

        # 用户偏好
        prefs = self.store.get_user_preferences(user_id) or self.store.init_user_preferences(user_id)
        npc_text = ""
        if prefs.get("npc_relationships"):
            lines = []
            for npc, rel in prefs["npc_relationships"].items():
                lines.append(f"与{npc}的关系: {rel}")
            if lines:
                npc_text = "【你与角色的关系】\n" + "\n".join(lines)

        summary = prefs.get("conversation_summary") or ""

        # 组装
        memory_sections = []
        if summary:
            memory_sections.append(f"【历史对话摘要】\n{summary}")
        if recent_text:
            memory_sections.append(f"【最近对话】\n{recent_text}")
        if relevant_text:
            memory_sections.append(f"【相关历史对话】\n{relevant_text}")
        if npc_text:
            memory_sections.append(npc_text)

        memory_block = "\n\n".join(memory_sections)

        if memory_block:
            return f"""{system_prompt}

---

{memory_block}

---

用户问题：{question}

请基于以上记忆和上下文回答。"""
        else:
            return f"""{system_prompt}

用户问题：{question}"""

    def _auto_summarize(self, user_id):
        """自动摘要：取最近 10 条对话压缩"""
        recent = self.store.get_recent_history(user_id, n=10)
        if len(recent) < 5:
            return

        summary = summarize_conversation(recent, self.llm_callback)
        self.store.update_conversation_summary(user_id, summary)
        self.store.prune_old_history(user_id, keep=3)
