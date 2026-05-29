#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
统一检索编排器 (Retriever Orchestrator)
- LLM 意图识别（替代关键词匹配）
- 按意图路由到不同数据源（SQL / Vector / Graph / Memory）
- 元数据加权 rerank
- 自适应上下文组装
"""
import os
import re
import json
import time
import requests
from collections import defaultdict

from pymilvus import MilvusClient

from dotenv import load_dotenv
load_dotenv()

os.environ['NO_PROXY'] = '*'
os.environ['http_proxy'] = ''
os.environ['https_proxy'] = ''

ALIYUN_API_KEY = os.environ.get("ALIYUN_API_KEY")
if not ALIYUN_API_KEY:
    raise ValueError("请设置 ALIYUN_API_KEY 环境变量")

MILVUS_URI = os.environ.get("MILVUS_URI", "http://localhost:19530")
COLLECTION_NAME = os.environ.get("COLLECTION_NAME", "xianni_chunks_1024")

_session = requests.Session()
_session.trust_env = False


# ==================== 意图类型定义 ====================

INTENT_TYPES = {
    "character": "角色信息查询（身份、背景、别名）",
    "relationship": "角色间关系（恩怨、师徒、情感）",
    "plot": "剧情经过（事件、过程、结果）",
    "realm": "境界、修为、实力等级",
    "item": "法宝、功法、神通",
    "location": "地点、地域、世界",
    "cultivation": "修炼相关内容",
    "combat": "战斗、战力对比、对决",
    "worldview": "世界观、天道规则、哲学思考",
    "npc_interaction": "与具体 NPC 的互动",
    "general": "其他类型"
}

INTENT_CONFIG = {
    "character":       {"top_k": 5,  "sources": ["sql", "vector"],    "rerank": True,  "multi_hop": False},
    "relationship":    {"top_k": 8,  "sources": ["sql", "vector"],    "rerank": True,  "multi_hop": True},
    "plot":            {"top_k": 10, "sources": ["vector"],           "rerank": True,  "multi_hop": True},
    "realm":           {"top_k": 3,  "sources": ["sql"],              "rerank": False, "multi_hop": False},
    "item":            {"top_k": 5,  "sources": ["sql", "vector"],    "rerank": True,  "multi_hop": False},
    "location":        {"top_k": 5,  "sources": ["vector"],           "rerank": True,  "multi_hop": False},
    "cultivation":     {"top_k": 5,  "sources": ["sql", "vector"],    "rerank": False, "multi_hop": False},
    "combat":          {"top_k": 8,  "sources": ["sql", "vector"],    "rerank": True,  "multi_hop": True},
    "worldview":       {"top_k": 5,  "sources": ["vector"],           "rerank": False, "multi_hop": False},
    "npc_interaction": {"top_k": 5,  "sources": ["sql", "vector"],    "rerank": True,  "multi_hop": False},
    "general":         {"top_k": 3,  "sources": ["vector"],           "rerank": False, "multi_hop": False},
}


# ==================== 向量化 ====================

def get_embedding(text, retries=3):
    """获取文本向量"""
    url = "https://dashscope.aliyuncs.com/api/v1/services/embeddings/text-embedding/text-embedding"
    headers = {
        "Content-Type": "application/json",
        "Authorization": "Bearer " + ALIYUN_API_KEY
    }
    data = {"model": "text-embedding-v4", "input": {"texts": [text]}}

    for i in range(retries):
        try:
            resp = _session.post(url, headers=headers, json=data, timeout=30)
            result = resp.json()
            if "output" in result and "embeddings" in result["output"]:
                return result["output"]["embeddings"][0]["embedding"]
            time.sleep(2)
        except Exception:
            if i < retries - 1:
                time.sleep(2)
                continue
            raise
    raise Exception("向量化失败")


# ==================== LLM 意图识别 ====================

INTENT_CLASSIFY_SYSTEM = """请判断以下问题的意图类型，返回 JSON 格式。

可选类型及说明：
""" + "\n".join(f'- {k}: {v}' for k, v in INTENT_TYPES.items()) + """

同时提取问题中的实体（角色名、法宝名、地点名等）。
复杂度分 simple（单一事实）和 complex（多事实/需要推理）。

返回格式示例：
{"intent": "plot", "entities": ["王林", "藤化元"], "complexity": "complex"}
{"intent": "character", "entities": ["李慕婉"], "complexity": "simple"}

只返回 JSON，不要包含其他文字。"""


def classify_intent(question, conversation_history=None, llm_callback=None):
    """使用 LLM 进行意图分类"""
    history_text = ""
    if conversation_history:
        history_text = "\n".join(
            f"Q: {h.get('question', '')}\nA: {h.get('answer', '')}"
            for h in conversation_history[-3:]
        )

    history_line = f"最近对话历史：\n{history_text}" if history_text else ""
    prompt = f"""{INTENT_CLASSIFY_SYSTEM}

问题：{question}
{history_line}"""

    from src.agents import call_llm_json
    result = call_llm_json(INTENT_CLASSIFY_SYSTEM, prompt, temperature=0.1)

    return {
        "intent": result.get("intent", "general"),
        "entities": result.get("entities", []),
        "complexity": result.get("complexity", "simple"),
        "raw_result": result
    }


# ==================== 实体提取（轻量正则） ====================

# 已知角色名列表（用于快速提取）
KNOWN_CHARACTERS = [
    "王林", "李慕婉", "司徒南", "清水仙君", "周佚", "红蝶", "许立国",
    "十三", "藤化元", "云雀子", "连道非", "古道", "拓森", "雷吉",
    "青霜", "周茹", "遁天", "掌尊", "贪狼", "柳眉", "谢青", "黄龙上人", "墨智",
    "铁柱", "王麻子", "许木", "魔道子", "婉儿", "司徒兄", "藤老怪",
    "古神涂司", "雷电鼠", "雨之仙子", "周逸", "痴情道", "朱雀女",
    "许爷爷", "魔头", "王十三", "遁天老怪", "天宫掌尊", "贪狼星君",
    "柳眉仙子", "灭世情道", "谢青仙子", "黄龙老怪", "墨智大师", "古道大天尊"
]


# ==================== LLM 实体提取（增强版） ====================

def extract_entities_llm(question, llm_callback=None):
    """使用 LLM 动态提取实体（增强版，备用）"""
    if not llm_callback:
        return extract_entities(question)

    prompt = f"""从以下问题中提取所有实体，返回 JSON 数组格式。

问题：{question}

实体类型包括：角色、法宝、功法、地点、境界、事件

返回格式示例：
["王林", "天逆珠", "元婴"]

只返回 JSON 数组，不要其他文字。"""

    try:
        result = llm_callback("你是一个实体提取专家", prompt)
        # 清理结果
        result = result.strip()
        if "```json" in result:
            result = result.split("```json")[1].split("```")[0]
        elif "```" in result:
            result = result.split("```")[1].split("```")[0]
        import json
        entities = json.loads(result.strip())
        return entities if isinstance(entities, list) else []
    except (json.JSONDecodeError, Exception) as e:
        print(f"[WARN] LLM 实体提取失败: {e}")
        return extract_entities(question)


def extract_entities(question):
    """从问题中提取已知实体（快速版：正则+词典）"""
    entities = []

    # 1. 已知角色名匹配
    for name in KNOWN_CHARACTERS:
        if name in question:
            entities.append(name)

    # 2. 地点/区域匹配
    location_patterns = [
        r'赵国', r'朱雀星', r'罗天星域', r'仙罡大陆', r'云海星域',
        r'修魔海', r'天逆珠空间', r'封界大阵', r'联盟星域',
        r'青灵星', r'天牛洲', r'朱雀星域'
    ]
    for pattern in location_patterns:
        if pattern in question and pattern not in entities:
            entities.append(pattern)

    # 3. 境界/修为匹配
    realm_patterns = [
        r'凝气', r'筑基', r'结丹', r'元婴', r'化神', r'婴变',
        r'问鼎', r'踏天', r'大乘', r'阴虚', r'阳实'
    ]
    for pattern in realm_patterns:
        if pattern in question and pattern not in entities:
            entities.append(pattern)

    # 4. 法宝匹配
    artifact_patterns = [
        r'天逆珠', r'定界罗盘', r'因果鞭', r'封界大阵',
        r'雷诀', r'杀戮剑意', r'因果剑', r'古神之力'
    ]
    for pattern in artifact_patterns:
        if pattern in question and pattern not in entities:
            entities.append(pattern)

    return list(set(entities))  # 去重


# ==================== 向量检索（增强版） ====================

class VectorRetriever:
    """Milvus 向量检索（增强版：多查询+多域）"""

    def __init__(self, milvus_uri=MILVUS_URI, collection_name=COLLECTION_NAME):
        self.collection_name = collection_name
        self.milvus_uri = milvus_uri

    def _get_client(self):
        return MilvusClient(uri=self.milvus_uri)

    def _build_queries(self, question, entities):
        """构建多个检索查询（不同角度）"""
        queries = []

        # 1. 原始问题
        queries.append(question)

        # 2. 如果有实体，用实体作为中心词
        for entity in entities[:3]:
            queries.append(f"{entity}相关剧情")
            queries.append(f"{entity}的详细信息")

        # 3. 抽象化查询（捕捉语义相似）
        if len(entities) >= 1:
            queries.append(f"{entities[0]}发生的事件")

        # 去重但保留顺序，原始问题始终排第一
        seen = {queries[0]}
        deduped = [queries[0]]
        for q in queries[1:]:
            if q not in seen:
                seen.add(q)
                deduped.append(q)
        return deduped[:4]  # 最多4个查询

    def search(self, query, top_k=5, expr=None, entities=None):
        """向量检索（增强版：多查询+去重）"""
        client = self._get_client()
        try:
            client.load_collection(self.collection_name)

            # 如果有实体，构建多查询
            if entities:
                all_results = []
                queries = self._build_queries(query, entities)

                for q in queries:
                    try:
                        embedding = get_embedding(q)
                        params = {
                            "collection_name": self.collection_name,
                            "data": [embedding],
                            "anns_field": "chunk_dense",
                            "search_params": {"metric_type": "COSINE", "params": {"ef": 128}},
                            "limit": top_k,
                            "output_fields": ["chunk_text", "chapter", "filename"],
                        }
                        if expr:
                            params["filter"] = expr

                        results = client.search(**params)
                        for hits in results:
                            for hit in hits:
                                all_results.append({
                                    "text": hit.get("entity", {}).get("chunk_text", ""),
                                    "chapter": hit.get("entity", {}).get("chapter", ""),
                                    "filename": hit.get("entity", {}).get("filename", ""),
                                    "distance": hit.get("distance", 0),
                                    "source": "vector"
                                })
                    except Exception as e:
                        print(f"[WARN] Query failed: {q}, error: {e}")
                        continue

                # 去重（按文本相似）
                all_results = _deduplicate_contexts(all_results, threshold=0.85)

                # 按距离排序并限制数量
                all_results.sort(key=lambda x: x.get("distance", 0), reverse=True)
                return all_results[:top_k]
            else:
                # 无实体，单查询
                embedding = get_embedding(query)
                params = {
                    "collection_name": self.collection_name,
                    "data": [embedding],
                    "anns_field": "chunk_dense",
                    "search_params": {"metric_type": "COSINE", "params": {"ef": 128}},
                    "limit": top_k,
                    "output_fields": ["chunk_text", "chapter", "filename"],
                }
                if expr:
                    params["filter"] = expr

                results = client.search(**params)

                contexts = []
                for hits in results:
                    for hit in hits:
                        contexts.append({
                            "text": hit.get("entity", {}).get("chunk_text", ""),
                            "chapter": hit.get("entity", {}).get("chapter", ""),
                            "filename": hit.get("entity", {}).get("filename", ""),
                            "distance": hit.get("distance", 0),
                            "source": "vector"
                        })
                return contexts
        finally:
            try:
                client.close()
            except Exception:
                pass


# ==================== SQL 检索（增强版） ====================

class SQLRetriever:
    """MySQL 结构化数据检索（增强版：多表检索）"""

    def __init__(self, db_connector=None):
        self.db = db_connector

    def search(self, question, entities, top_k=5):
        """基于实体从 MySQL 多表检索"""
        if not self.db:
            return []

        results = []

        for entity in entities:
            # 1. 角色查询
            char_info = self.db.query_character(entity)
            if char_info:
                results.append({
                    "text": (
                        f"【角色信息】\n"
                        f"姓名：{char_info.get('name', '')}\n"
                        f"别名：{char_info.get('alias', '')}\n"
                        f"与王林关系：{char_info.get('relation_to_wanglin', '')}\n"
                        f"种族：{char_info.get('race', '')}\n"
                        f"性格：{char_info.get('personality', '')}\n"
                        f"背景：{char_info.get('background', '')}"
                    ),
                    "chapter": "",
                    "distance": 1.0,
                    "source": "sql_character",
                    "entity": char_info
                })

            # 2. 战斗记录查询
            char_id = char_info.get("id") if char_info else None
            if char_id:
                # 作为攻击者的战斗
                combat_as_attacker = self.db.query_combat(attacker_id=char_id) or []
                for combat in combat_as_attacker[:2]:
                    results.append({
                        "text": (
                            f"【战斗记录】\n"
                            f"{combat.get('attacker_name', '')} vs {combat.get('defender_name', '')}\n"
                            f"结果：{combat.get('result', '')}\n"
                            f"章节：{combat.get('chapter', '')}\n"
                            f"描述：{combat.get('description', '')}"
                        ),
                        "chapter": combat.get('chapter', ''),
                        "distance": 0.9,
                        "source": "sql_combat",
                        "entity": combat
                    })

                # 境界历史查询
                realm_history = self.db.query_realm_history(char_id) or []
                for realm in realm_history[:2]:
                    results.append({
                        "text": (
                            f"【境界历程】\n"
                            f"角色：{entity}\n"
                            f"境界：{realm.get('realm_name', '')}\n"
                            f"开始章节：{realm.get('start_chapter', '')}\n"
                            f"结束章节：{realm.get('end_chapter', '')}"
                        ),
                        "chapter": realm.get('start_chapter', ''),
                        "distance": 0.85,
                        "source": "sql_realm",
                        "entity": realm
                    })

            # 3. 法宝查询
            artifact = self.db.query_artifact(entity)
            if artifact:
                results.append({
                    "text": (
                        f"【法宝信息】\n"
                        f"名称：{artifact.get('name', '')}\n"
                        f"等级：{artifact.get('level', '')}\n"
                        f"描述：{artifact.get('description', '')}\n"
                        f"所有者：{artifact.get('owner', '')}"
                    ),
                    "chapter": "",
                    "distance": 0.9,
                    "source": "sql_artifact",
                    "entity": artifact
                })

            # 4. 功法查询
            skills = self.db.query_skill(entity)
            if skills and isinstance(skills, list):
                for skill in skills[:3]:  # 最多取3条
                    results.append({
                        "text": (
                            f"【功法信息】\n"
                            f"名称：{skill.get('name', '')}\n"
                            f"类型：{skill.get('type', '')}\n"
                            f"描述：{skill.get('description', '')}\n"
                            f"掌握者：{skill.get('master', '')}"
                        ),
                        "chapter": "",
                        "distance": 0.9,
                        "source": "sql_skill",
                        "entity": skill
                    })

        # 不在这里截断，交给编排器统一去重+重排后再限制数量
        return results


# ==================== Reranking（增强版） ====================

def metadata_rerank(contexts, question, intent_type):
    """基于多信号融合的增强 rerank"""
    if not contexts:
        return contexts

    # 提取问题中的关键词信号
    question_keywords = _extract_question_keywords(question)
    chapter_hint = _extract_chapter_keywords(question)

    # 来源优先级
    source_priority = {
        "sql_character": 1.2,  # SQL结构化数据优先
        "sql_combat": 1.15,
        "sql_realm": 1.1,
        "sql_artifact": 1.1,
        "sql_skill": 1.1,
        "vector": 1.0,
        "graph": 0.95
    }

    # 文本长度偏好（适中最好）
    def length_score(text):
        length = len(text)
        if 100 < length < 500:
            return 1.1
        elif 50 < length < 800:
            return 1.0
        else:
            return 0.9

    for ctx in contexts:
        score = ctx.get("distance", 0.5)
        boost = 1.0

        # 1. 来源优先级
        source = ctx.get("source", "vector")
        boost *= source_priority.get(source, 1.0)

        # 2. 章节匹配
        chapter = ctx.get("chapter", "")
        if chapter_hint and chapter_hint in chapter:
            boost *= 1.4

        # 3. 关键词命中
        text = ctx.get("text", "")
        keyword_hits = sum(1 for kw in question_keywords if kw in text)
        if keyword_hits > 0:
            boost *= (1.0 + 0.1 * min(keyword_hits, 3))

        # 4. 文本长度
        boost *= length_score(text)

        # 5. 不再重复加分，source_priority 已覆盖
        # （之前 source.startswith("sql_") 的 boost *= 1.15 已移除，避免双重放大）

        ctx["rerank_score"] = score * boost

    # 按 rerank 分数排序
    contexts.sort(key=lambda x: x.get("rerank_score", x.get("distance", 0)), reverse=True)
    return contexts


def _extract_question_keywords(question):
    """从问题中提取关键词"""
    keywords = []

    # 角色名
    for name in KNOWN_CHARACTERS:
        if name in question:
            keywords.append(name)

    # 地点
    locations = ['赵国', '朱雀星', '罗天星域', '仙罡大陆', '云海星域', '修魔海']
    for loc in locations:
        if loc in question:
            keywords.append(loc)

    # 境界
    realms = ['凝气', '筑基', '结丹', '元婴', '化神', '婴变', '问鼎', '踏天']
    for realm in realms:
        if realm in question:
            keywords.append(realm)

    # 问题词
    question_words = ['为什么', '如何', '什么时候', '哪里', '谁', '什么']
    for qw in question_words:
        if qw in question:
            keywords.append(qw)

    return list(set(keywords))


def _extract_chapter_keywords(question):
    """从问题中提取可能的章节关键词"""
    patterns = [
        r'第[零一二三四五六七八九十百千\d]+章',
        r'第[零一二三四五六七八九十百千\d]+卷',
        r'(朱雀星|罗天星域|仙罡大陆|赵国|云海星域|修魔海)'
    ]
    for pat in patterns:
        match = re.search(pat, question)
        if match:
            return match.group(0)
    return None


# ==================== 上下文组装 ====================

def assemble_context(contexts, intent_type, max_tokens=4000):
    """
    自适应上下文组装
    - 去重（文本相似度）
    - 按叙事顺序排列
    - 按意图分配 token 预算
    """
    token_budgets = {
        "fact": {"max_chunks": 3, "max_chars": 500},
        "plot": {"max_chunks": 8, "max_chars": 800},
        "character": {"max_chunks": 5, "max_chars": 600},
        "comparison": {"max_chunks": 10, "max_chars": 500},
        "general": {"max_chunks": 3, "max_chars": 500},
    }

    config = token_budgets.get(intent_type, token_budgets["general"])

    # 去重：Jaccard 相似度 > 0.7 视为重复
    deduped = _deduplicate_contexts(contexts, threshold=0.7)

    # 按章节号排序（叙事顺序）
    ordered = _order_by_chapter(deduped)

    # 选择 + 截断
    selected = []
    total_chars = 0
    for ctx in ordered[:config["max_chunks"]]:
        text = ctx.get("text", "")
        if len(text) > config["max_chars"]:
            text = text[:config["max_chars"]] + "..."
        selected.append({**ctx, "text": text})
        total_chars += len(text)
        if total_chars > max_tokens:
            break

    return selected


def _deduplicate_contexts(contexts, threshold=0.7):
    """基于 Jaccard 相似度去重"""
    selected = []
    for ctx in contexts:
        is_dup = False
        tokens_new = set(ctx.get("text", "").split())
        for existing in selected:
            tokens_exist = set(existing.get("text", "").split())
            if not tokens_new or not tokens_exist:
                continue
            intersection = tokens_new & tokens_exist
            union = tokens_new | tokens_exist
            jaccard = len(intersection) / len(union) if union else 0
            if jaccard > threshold:
                is_dup = True
                break
        if not is_dup:
            selected.append(ctx)
    return selected


def _order_by_chapter(contexts):
    """按章节号排序（叙事顺序）"""
    def chapter_key(ctx):
        chapter = ctx.get("chapter", "")
        if not isinstance(chapter, str):
            chapter = str(chapter) if chapter else ""
        match = re.search(r'第(\d+)章', chapter)
        if match:
            return int(match.group(1))
        return 9999
    return sorted(contexts, key=chapter_key)


# ==================== 统一检索编排器 ====================

class RetrieverOrchestrator:
    """
    统一检索编排器
    用户问题 → LLM 意图识别 → 按意图路由到不同数据源 → rerank → 上下文组装
    """

    def __init__(self, db_connector=None, milvus_uri=MILVUS_URI):
        self.vector = VectorRetriever(milvus_uri=milvus_uri)
        self.sql = SQLRetriever(db_connector)
        self.db_connector = db_connector

    def retrieve(self, question, user_id="default",
                 conversation_history=None, memory_context="",
                 force_intent=None):
        """
        统一检索入口

        Args:
            question: 用户问题
            user_id: 用户标识
            conversation_history: 最近对话历史（用于意图分类）
            memory_context: 记忆文本（已在上层构建）
            force_intent: 强制指定意图类型（跳过 LLM 分类）

        Returns:
            {
                "intent": str,
                "entities": list,
                "complexity": str,
                "contexts": list,
                "memory_context": str,
                "is_multi_hop": bool
            }
        """
        # 步骤1：意图识别
        if force_intent:
            intent_result = {
                "intent": force_intent,
                "entities": extract_entities(question),
                "complexity": "simple"
            }
        else:
            intent_result = classify_intent(question, conversation_history)

        intent = intent_result["intent"]
        entities = intent_result.get("entities", []) or extract_entities(question)
        complexity = intent_result.get("complexity", "simple")

        # 获取该意图的检索配置
        config = INTENT_CONFIG.get(intent, INTENT_CONFIG["general"])

        # 步骤2：按数据源检索
        all_contexts = []

        if "sql" in config["sources"] and entities:
            sql_results = self.sql.search(question, entities, top_k=config["top_k"])
            all_contexts.extend(sql_results)

        if "vector" in config["sources"]:
            # 使用增强的向量检索（多查询+实体感知）
            try:
                vector_results = self.vector.search(
                    question,
                    top_k=config["top_k"],
                    entities=entities if entities else None
                )
                all_contexts.extend(vector_results)
            except Exception as e:
                # Milvus不可用时降级，不影响整体查询
                print(f"[WARN] Vector检索不可用: {e}")

        # 步骤3：去重（相同 text 视为重复）
        all_contexts = _deduplicate_contexts(all_contexts, threshold=0.8)

        # 步骤4：Rerank
        if config["rerank"] and len(all_contexts) > 3:
            all_contexts = metadata_rerank(all_contexts, question, intent)

        # 步骤5：限制数量
        all_contexts = all_contexts[:config["top_k"]]

        # 步骤6：上下文组装
        assembled = assemble_context(all_contexts, intent)

        return {
            "intent": intent,
            "entities": entities,
            "complexity": complexity,
            "contexts": assembled,
            "all_contexts": all_contexts,
            "memory_context": memory_context,
            "is_multi_hop": config["multi_hop"] and complexity == "complex"
        }
