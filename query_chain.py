#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Multi-layer Query Chain
多层查询链：Timeline → Relationship → Emotion → Vector → Reasoning → Persona Output

将复杂问题拆解为多层检索，每层的结果作为下一层的输入
"""
import os
import json
import time
from typing import Optional, Callable

from dotenv import load_dotenv
load_dotenv()

os.environ['NO_PROXY'] = '*'
os.environ['http_proxy'] = ''
os.environ['https_proxy'] = ''


# ==================== 查询链定义 ====================

class QueryLayer:
    """查询链中的一层"""

    def __init__(self, name: str, executor: Callable, depends_on: list = None):
        """
        name: 层名称
        executor: (context: dict) -> dict  执行函数
        depends_on: 依赖的层名称列表
        """
        self.name = name
        self.executor = executor
        self.depends_on = depends_on or []
        self.result = None
        self.executed = False

    def execute(self, context: dict) -> dict:
        """执行本层"""
        self.result = self.executor(context)
        self.executed = True
        return self.result


class QueryChain:
    """
    多层查询链编排器

    预定义链：
    1. timeline_chain: 时间线 → 剧情检索 → 推理
    2. relationship_chain: 角色查询 → 关系图谱 → 剧情补充
    3. emotion_chain: 情感检测 → 记忆检索 → 人格响应
    4. reality_chain: 现实解析 → 概念映射 → 人格响应
    5. complex_chain: 全部层（最复杂查询）
    """

    def __init__(self):
        self.layers = {}
        self.chain_order = []

    def add_layer(self, layer: QueryLayer):
        self.layers[layer.name] = layer

    def set_order(self, order: list):
        self.chain_order = order

    def execute(self, initial_context: dict) -> dict:
        """按顺序执行查询链"""
        context = dict(initial_context)
        results = {}

        for layer_name in self.chain_order:
            if layer_name not in self.layers:
                continue

            layer = self.layers[layer_name]

            # 检查依赖
            deps_met = all(
                self.layers.get(dep, QueryLayer("", lambda x: {})).executed
                for dep in layer.depends_on
            )

            if deps_met:
                layer_result = layer.execute(context)
                context[f"{layer_name}_result"] = layer_result
                results[layer_name] = layer_result
            else:
                # 跳过不满足依赖的层
                layer.executed = True
                layer.result = {}

        context["chain_results"] = results
        return context


# ==================== 链工厂 ====================

def build_timeline_chain(retriever_cb=None, sql_cb=None) -> QueryChain:
    """
    时间线查询链
    时间线索引 → Vector检索相关章节 → 组装
    """
    chain = QueryChain()

    # Layer 1: 从SQL获取时间线信息
    def timeline_lookup(ctx):
        if not sql_cb:
            return {"entities": ctx.get("entities", [])}
        entities = ctx.get("entities", [])
        results = {}
        for entity in entities:
            char_info = sql_cb(entity)
            if char_info:
                results[entity] = {
                    "realm": char_info.get("finally_realm_id", ""),
                    "relation": char_info.get("relation_to_wanglin", ""),
                    "race": char_info.get("race", ""),
                }
        return {"timeline_data": results}

    # Layer 2: Vector检索剧情
    def plot_search(ctx):
        if not retriever_cb:
            return {"contexts": []}
        question = ctx.get("question", "")
        entities = ctx.get("entities", [])
        search_query = " ".join(entities + [question])
        contexts = retriever_cb(search_query, top_k=10)
        return {"contexts": contexts, "count": len(contexts)}

    # Layer 3: 组装上下文
    def context_assemble(ctx):
        timeline = ctx.get("timeline_lookup_result", {}).get("timeline_data", {})
        contexts = ctx.get("plot_search_result", {}).get("contexts", [])

        assembled = {
            "character_info": timeline,
            "plot_contexts": contexts[:5],
            "summary": f"检索到 {len(contexts)} 条相关剧情",
        }
        return assembled

    chain.add_layer(QueryLayer("timeline_lookup", timeline_lookup))
    chain.add_layer(QueryLayer("plot_search", plot_search, depends_on=["timeline_lookup"]))
    chain.add_layer(QueryLayer("context_assemble", context_assemble,
                               depends_on=["timeline_lookup", "plot_search"]))
    chain.set_order(["timeline_lookup", "plot_search", "context_assemble"])
    return chain


def build_relationship_chain(retriever_cb=None, sql_cb=None, graph_cb=None) -> QueryChain:
    """
    关系查询链
    角色SQL → 关系图谱 → 剧情补充
    """
    chain = QueryChain()

    # Layer 1: 查询角色信息
    def character_lookup(ctx):
        if not sql_cb:
            return {}
        entities = ctx.get("entities", [])
        results = {}
        for entity in entities:
            info = sql_cb(entity)
            if info:
                results[entity] = info
        return {"characters": results}

    # Layer 2: 查询关系图
    def relationship_graph(ctx):
        if not graph_cb:
            return {"relations": []}
        entities = ctx.get("entities", [])
        if len(entities) >= 2:
            relations = graph_cb(entities[0], entities[1])
        elif len(entities) == 1:
            relations = graph_cb(entities[0])
        else:
            relations = []
        return {"relations": relations}

    # Layer 3: 剧情补充
    def plot_supplement(ctx):
        if not retriever_cb:
            return {"supplement": []}
        entities = ctx.get("entities", [])
        relations = ctx.get("relationship_graph_result", {}).get("relations", [])

        search_query = " ".join(entities)
        if relations:
            # 有关联关系，加上关系类型
            rel_types = [r.get("relation", "") for r in relations if isinstance(r, dict)]
            search_query += " " + " ".join(rel_types)

        contexts = retriever_cb(search_query, top_k=8)
        return {"supplement": contexts}

    chain.add_layer(QueryLayer("character_lookup", character_lookup))
    chain.add_layer(QueryLayer("relationship_graph", relationship_graph,
                               depends_on=["character_lookup"]))
    chain.add_layer(QueryLayer("plot_supplement", plot_supplement,
                               depends_on=["character_lookup", "relationship_graph"]))
    chain.set_order(["character_lookup", "relationship_graph", "plot_supplement"])
    return chain


def build_emotion_chain(memory_cb=None, persona_cb=None) -> QueryChain:
    """
    情感查询链
    情感检测 → 记忆检索 → 人格响应
    """
    chain = QueryChain()

    # Layer 1: 情感检测
    def emotion_detect(ctx):
        emotions = ctx.get("emotions", [])
        return {"detected": emotions, "has_emotion": len(emotions) > 0}

    # Layer 2: 记忆检索
    def memory_search(ctx):
        if not memory_cb:
            return {"memories": []}
        emotions = ctx.get("emotions", [])
        user_id = ctx.get("user_id", "")
        memories = []
        for emotion in emotions:
            mems = memory_cb(user_id, topic=emotion)
            memories.extend(mems)
        return {"memories": memories}

    # Layer 3: 人格响应
    def persona_respond(ctx):
        if not persona_cb:
            return {"persona_context": ""}
        user_id = ctx.get("user_id", "")
        emotion_result = ctx.get("emotion_detect_result", {})
        memories = ctx.get("memory_search_result", {}).get("memories", [])

        persona_prompt = persona_cb(user_id)
        memory_text = "\n".join(f"- {m}" for m in memories[:3])

        context = {
            "persona_prompt": persona_prompt,
            "memory_context": memory_text,
            "emotion": emotion_result.get("detected", []),
        }
        return context

    chain.add_layer(QueryLayer("emotion_detect", emotion_detect))
    chain.add_layer(QueryLayer("memory_search", memory_search,
                               depends_on=["emotion_detect"]))
    chain.add_layer(QueryLayer("persona_respond", persona_respond,
                               depends_on=["emotion_detect", "memory_search"]))
    chain.set_order(["emotion_detect", "memory_search", "persona_respond"])
    return chain


def build_complex_chain(retriever_cb=None, sql_cb=None, graph_cb=None,
                        memory_cb=None, persona_cb=None) -> QueryChain:
    """
    复杂查询链：组合所有层
    时间线 → 关系 → 情感 → 向量 → 推理 → 人格输出
    """
    chain = QueryChain()

    # Layer 1: 实体提取与角色查询
    def entity_resolve(ctx):
        if not sql_cb:
            return {"entities": ctx.get("entities", []), "character_data": {}}
        entities = ctx.get("entities", [])
        char_data = {}
        for e in entities:
            info = sql_cb(e)
            if info:
                char_data[e] = info
        return {"entities": entities, "character_data": char_data}

    # Layer 2: 关系图谱
    def relation_lookup(ctx):
        if not graph_cb:
            return {"relations": {}}
        entities = ctx.get("entities", [])
        relations = {}
        for e in entities:
            rels = graph_cb(e)
            relations[e] = rels
        return {"relations": relations}

    # Layer 3: 向量检索
    def vector_search(ctx):
        if not retriever_cb:
            return {"contexts": []}
        question = ctx.get("question", "")
        entities = ctx.get("entity_resolve_result", {}).get("entities", [])
        search_query = " ".join(entities + [question])
        contexts = retriever_cb(search_query, top_k=10)
        return {"contexts": contexts}

    # Layer 4: 记忆检索
    def memory_lookup(ctx):
        if not memory_cb:
            return {"memories": []}
        user_id = ctx.get("user_id", "")
        question = ctx.get("question", "")
        memories = memory_cb(user_id, topic=question[:10])
        return {"memories": memories}

    # Layer 5: 人格提示构建
    def persona_build(ctx):
        if not persona_cb:
            return {"system_prompt": ""}
        user_id = ctx.get("user_id", "")
        return {"system_prompt": persona_cb(user_id)}

    # Layer 6: 上下文组装
    def final_assemble(ctx):
        all_data = {
            "characters": ctx.get("entity_resolve_result", {}),
            "relations": ctx.get("relation_lookup_result", {}),
            "contexts": ctx.get("vector_search_result", {}).get("contexts", []),
            "memories": ctx.get("memory_lookup_result", {}).get("memories", []),
            "persona_prompt": ctx.get("persona_build_result", {}).get("system_prompt", ""),
        }
        return all_data

    chain.add_layer(QueryLayer("entity_resolve", entity_resolve))
    chain.add_layer(QueryLayer("relation_lookup", relation_lookup,
                               depends_on=["entity_resolve"]))
    chain.add_layer(QueryLayer("vector_search", vector_search,
                               depends_on=["entity_resolve"]))
    chain.add_layer(QueryLayer("memory_lookup", memory_lookup,
                               depends_on=["entity_resolve"]))
    chain.add_layer(QueryLayer("persona_build", persona_build,
                               depends_on=["entity_resolve"]))
    chain.add_layer(QueryLayer("final_assemble", final_assemble,
                               depends_on=["entity_resolve", "relation_lookup",
                                           "vector_search", "memory_lookup", "persona_build"]))
    chain.set_order([
        "entity_resolve", "relation_lookup", "vector_search",
        "memory_lookup", "persona_build", "final_assemble"
    ])
    return chain
