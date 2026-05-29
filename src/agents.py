#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
多 Agent 定义
- 自动推理链 Agent（复杂问题拆解）
- 战力分析 Agent（角色战力对比、战斗模拟）
- 世界观演化 Agent（世界状态推演、以修仙视角理解现实）
- AI 剧情分析 Agent（剧情解读、角色关系分析、伏笔解读）
"""
import os
import json
import time
import requests
from datetime import datetime

from dotenv import load_dotenv
load_dotenv()

os.environ['NO_PROXY'] = '*'
os.environ['http_proxy'] = ''
os.environ['https_proxy'] = ''

ALIYUN_API_KEY = os.environ.get("ALIYUN_API_KEY")
if not ALIYUN_API_KEY:
    raise ValueError("请设置 ALIYUN_API_KEY 环境变量")

_session = requests.Session()
_session.trust_env = False


# ==================== LLM 调用封装 ====================

def call_llm(system_prompt, user_prompt, model="qwen-plus", temperature=0.7, timeout=60):
    """调用阿里云 Qwen-Plus"""
    from openai import OpenAI
    client = OpenAI(
        api_key=ALIYUN_API_KEY,
        base_url="https://dashscope.aliyuncs.com/compatible-mode/v1"
    )
    response = client.chat.completions.create(
        model=model,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt}
        ],
        temperature=temperature,
        timeout=timeout
    )
    return response.choices[0].message.content


def call_llm_json(system_prompt, user_prompt, model="qwen-plus", temperature=0.1, retries=2):
    """调用 LLM 并要求返回 JSON"""
    for i in range(retries):
        try:
            text = call_llm(system_prompt, user_prompt, model=model, temperature=temperature)
            # 尝试提取 JSON
            start = text.find("{")
            end = text.rfind("}") + 1
            if start >= 0 and end > start:
                return json.loads(text[start:end])
            # 兼容数组
            start = text.find("[")
            end = text.rfind("]") + 1
            if start >= 0 and end > start:
                return json.loads(text[start:end])
            return {"raw": text}
        except Exception:
            if i < retries - 1:
                time.sleep(1)
                continue
            return {}


# ==================== 1. 自动推理链 Agent ====================

class ReasoningChainAgent:
    """
    自动推理链 Agent
    将复杂问题拆解为子问题 → 并行检索 → 综合回答
    """

    DECOMPOSE_SYSTEM = """你是一个问题拆解专家。将用户的复杂问题拆解为多个独立的子问题。
每个子问题应该可以单独检索和回答。
返回 JSON 数组格式，不要包含其他文字。
示例：
输入："李慕婉是怎么死的，后来又怎么复活的"
输出：["李慕婉是怎么死的", "李慕婉是怎么复活的"]

输入："王林在朱雀星时期获得了哪些法宝，又遇到了哪些敌人"
输出：["王林在朱雀星时期获得了哪些法宝", "王林在朱雀星时期遇到了哪些敌人"]"""

    def __init__(self, retriever_callback=None, llm_callback=None):
        """
        retriever_callback: (sub_question) -> list of context dicts
        llm_callback: (system, user) -> answer text
        """
        self.retriever_callback = retriever_callback
        self.llm_callback = llm_callback or call_llm

    def is_complex(self, question):
        """判断是否为复杂问题（需要多跳推理）"""
        complex_keywords = [
            "怎么", "后来", "然后", "又", "先", "最终", "结果",
            "为什么", "如何", "所有", "全部", "每一个", "哪些",
            "和", "与", "对比", "区别", "区别是什么",
            "比", "vs", "哪个更强"
        ]
        # 简单关键词匹配不足以判断，用 LLM 更准
        # 这里用启发式规则：包含多个实体 + 关系词
        has_relation = any(kw in question for kw in complex_keywords)
        is_long = len(question) > 20
        has_multiple_clauses = question.count("，") + question.count(",") >= 1
        return has_relation and (is_long or has_multiple_clauses)

    def process(self, question, memory_context=""):
        """处理复杂问题"""
        # 步骤1：拆解子问题
        decompose_prompt = f"""{self.DECOMPOSE_SYSTEM}

当前问题：{question}"""
        result = call_llm_json(self.DECOMPOSE_SYSTEM, decompose_prompt, temperature=0.1)

        sub_queries = result if isinstance(result, list) else [question]
        if not sub_queries:
            sub_queries = [question]

        # 步骤2：并行检索每个子问题
        all_contexts = {}
        for sq in sub_queries:
            if self.retriever_callback:
                contexts = self.retriever_callback(sq, top_k=5)
            else:
                contexts = []
            all_contexts[sq] = contexts

        # 步骤3：组装综合提示词
        context_sections = []
        for sq, contexts in all_contexts.items():
            ctx_lines = []
            for i, c in enumerate(contexts, 1):
                chapter = c.get("chapter", c.get("filename", ""))
                text_preview = c.get("text", c.get("chunk_text", ""))[:300]
                ctx_lines.append(f"  [{i}]{' ' + chapter if chapter else ''} {text_preview}")
            if ctx_lines:
                context_sections.append(f"【子问题：{sq}】\n" + "\n".join(ctx_lines))
            else:
                context_sections.append(f"【子问题：{sq}】\n  未检索到相关内容")

        memory_line = f"【历史对话记忆】\n{memory_context}" if memory_context else ""
        synthesis_prompt = f"""基于以下检索结果，回答用户问题。

{chr(10).join(context_sections)}

{memory_line}

---

用户问题：{question}

请综合所有子问题的检索结果，给出完整、准确的回答。使用中文，以《仙逆》修仙世界观的视角回答。"""

        # 步骤4：生成最终回答
        answer = self.llm_callback("", synthesis_prompt)
        return {
            "answer": answer,
            "sub_queries": sub_queries,
            "contexts": {sq: ctxs for sq, ctxs in all_contexts.items()},
            "is_multi_hop": True
        }


# ==================== 2. 战力分析 Agent ====================

class CombatAnalysisAgent:
    """
    战力分析 Agent
    查询角色 SQL → 比较境界等级 → 检索战斗记录 Vector → 生成战力分析
    """

    REALM_POWER_INDEX = {
        "凝气期": 1, "筑基期": 2, "结丹期": 3, "元婴期": 4, "化神期": 5,
        "婴变期": 6, "问鼎期": 7, "阴虚期": 8, "阳实期": 9,
        "窥涅期": 10, "净涅期": 11, "碎涅期": 12,
        "天人衰劫期": 13, "空涅期": 14, "空灵期": 15, "空劫期": 16,
        "踏天境": 17
    }

    def __init__(self, db_connector=None, retriever_callback=None, llm_callback=None):
        """
        db_connector: DatabaseConnector 实例（用于查询 MySQL 角色表）
        retriever_callback: (question) -> contexts
        llm_callback: (system, user) -> text
        """
        self.db = db_connector
        self.retriever_callback = retriever_callback
        self.llm_callback = llm_callback or call_llm

    def get_realm_index(self, realm_name):
        """获取境界等级索引"""
        if not realm_name:
            return -1
        for key, val in self.REALM_POWER_INDEX.items():
            if key in str(realm_name):
                return val
        return -1

    def analyze(self, char_a, char_b, memory_context=""):
        """分析两个角色的战力对比"""
        # 步骤1：查询角色信息
        info_a = self._query_character(char_a)
        info_b = self._query_character(char_b)

        # 步骤2：比较境界
        realm_a = info_a.get("finally_realm_id", -1) if info_a else -1
        realm_b = info_b.get("finally_realm_id", -1) if info_b else -1

        # 尝试从 realm_id 获取境界名
        realm_name_a = self._realm_id_to_name(realm_a)
        realm_name_b = self._realm_id_to_name(realm_b)

        realm_diff = realm_a - realm_b

        # 步骤3：检索战斗记录
        fight_context = []
        if self.retriever_callback:
            fight_context = self.retriever_callback(
                f"{char_a} {char_b} 战斗 对决 战斗记录", top_k=8
            )

        # 境界对比文本
        if realm_diff == 0:
            realm_text = "境界相同"
        elif realm_diff > 0:
            realm_text = f"{char_a} 高 {abs(realm_diff)} 个境界"
        else:
            realm_text = f"{char_b} 高 {abs(realm_diff)} 个境界"

        # 战斗记录文本
        if fight_context:
            fight_lines = [f'【战斗记录参考】']
            for c in fight_context[:5]:
                fight_lines.append(f'- {c.get("chapter", "")}: {c.get("text", "")[:200]}')
            fight_text = chr(10).join(fight_lines)
        else:
            fight_text = '【战斗记录参考】\n未检索到相关战斗记录'

        # 历史记忆文本
        memory_line = f"【历史对话记忆】\n{memory_context}" if memory_context else ""

        # 步骤4：生成分析
        analysis_prompt = f"""你是《仙逆》世界的战力分析专家。请分析以下两个角色的战力对比。

【角色 A】{char_a}
- 最终境界：{realm_name_a}（等级 {realm_a}）
- 种族：{info_a.get('race', '未知') if info_a else '未知'}
- 关系：{info_a.get('relation_to_wanglin', '未知') if info_a else '未知'}
- 背景：{info_a.get('background', '未知') if info_a else '未知'}

【角色 B】{char_b}
- 最终境界：{realm_name_b}（等级 {realm_b}）
- 种族：{info_b.get('race', '未知') if info_b else '未知'}
- 关系：{info_b.get('relation_to_wanglin', '未知') if info_b else '未知'}
- 背景：{info_b.get('background', '未知') if info_b else '未知'}

【境界对比】
{realm_text}

{fight_text}

{memory_line}

---

请分析：
1. 谁的战力更强？为什么？
2. 如果两人对决，结果会如何？
3. 关键因素是什么？（境界、法宝、实战经验、功法等）

用王林的语气和修仙视角回答。"""

        answer = self.llm_callback("", analysis_prompt)
        return {
            "answer": answer,
            "char_a": {"name": char_a, **info_a} if info_a else {"name": char_a},
            "char_b": {"name": char_b, **info_b} if info_b else {"name": char_b},
            "realm_diff": realm_diff,
            "agent": "combat_analysis"
        }

    def _query_character(self, name):
        """查询角色信息"""
        if self.db:
            return self.db.query_character(name)
        return None

    def _realm_id_to_name(self, realm_id):
        """将境界 ID 转换为名称"""
        if realm_id is None or realm_id < 0:
            return "未知"
        # 查找对应名称
        for name, idx in self.REALM_POWER_INDEX.items():
            if idx == realm_id:
                return name
        return f"等级{realm_id}"


# ==================== 3. 世界观演化 Agent ====================

class WorldEvolutionAgent:
    """
    世界观演化 Agent
    - 跟踪世界状态变化
    - 根据用户行为推演世界变化
    - 以修仙视角理解现实问题
    """

    def __init__(self, world_manager=None, retriever_callback=None, llm_callback=None):
        """
        world_manager: WorldStateManager 实例
        retriever_callback: (question) -> contexts
        llm_callback: (system, user) -> text
        """
        self.world_manager = world_manager
        self.retriever_callback = retriever_callback
        self.llm_callback = llm_callback or call_llm

    def process(self, question, user_id="", user_profile=None, memory_context=""):
        """处理世界观演化相关的问题"""
        world_state = self.world_manager.get_world_state() if self.world_manager else {}

        # 检索相关的世界观/设定内容
        world_context = []
        if self.retriever_callback:
            world_context = self.retriever_callback(
                f"世界观 天道规则 时代背景 {question}", top_k=5
            )

        # 用户状态文本
        if user_profile:
            user_status_text = f"【你的状态】\n- 境界：{user_profile.get('realm', '未知')}\n- 位置：{user_profile.get('current_location', '未知')}"
        else:
            user_status_text = ""

        # 小说内容参考
        if world_context:
            novel_lines = ['【小说内容参考】']
            for c in world_context[:3]:
                novel_lines.append(f'- {c.get("chapter", "")}: {c.get("text", "")[:200]}')
            novel_text = chr(10).join(novel_lines)
        else:
            novel_text = ""

        # 历史记忆文本
        memory_line = f"【历史对话记忆】\n{memory_context}" if memory_context else ""

        prompt = f"""你是《仙逆》世界观的守护者，以王林的视角回答用户的问题。

【当前世界状态】
- 时代：{world_state.get('current_era', '未知')}
- 灵气浓度：{world_state.get('spiritual_density', '未知')}%
- 天道规则：{world_state.get('heavenly_rule', '未知')}
- 世界稳定度：{world_state.get('world_stability', '未知')}%
- 重大事件：{', '.join(world_state.get('major_events', []))}

{user_status_text}

{novel_text}

{memory_line}

---

用户问题：{question}

请以修仙世界观的视角，用王林的语气回答。
将问题放在《仙逆》的世界观框架下理解，结合小说的设定和天道规则来解答。
如果涉及现实世界的问题，也要用修仙的哲学视角来解读。"""

        answer = self.llm_callback("", prompt)

        # 更新世界状态（用户每次交互，世界时间推进）
        if self.world_manager:
            stability = world_state.get("world_stability", 70)
            # 微小波动
            import random
            new_stability = max(0, min(100, stability + random.randint(-2, 2)))
            self.world_manager.update_world_state("world_stability", new_stability)

        return {
            "answer": answer,
            "world_state": world_state,
            "agent": "world_evolution"
        }

    def trigger_world_event(self, event_name):
        """触发世界事件"""
        if not self.world_manager:
            return None
        world_state = self.world_manager.get_world_state()
        events = world_state.get("major_events", [])
        if event_name not in events:
            events.append(event_name)
            self.world_manager.update_world_state("major_events", events)
        return {
            "event": event_name,
            "world_state": self.world_manager.get_world_state()
        }


# ==================== 4. AI 剧情分析 Agent ====================

class PlotAnalysisAgent:
    """
    AI 剧情分析 Agent
    - 剧情解读
    - 角色关系分析
    - 伏笔解读
    - 时间线梳理
    """

    def __init__(self, retriever_callback=None, llm_callback=None):
        self.retriever_callback = retriever_callback
        self.llm_callback = llm_callback or call_llm

    def analyze_plot(self, question, memory_context=""):
        """分析剧情"""
        # 检索相关剧情内容（扩大检索范围）
        contexts = []
        if self.retriever_callback:
            contexts = self.retriever_callback(question, top_k=10)

        # 剧情参考文本
        if contexts:
            ctx_parts = []
            for i, c in enumerate(contexts[:8]):
                ctx_parts.append(f"【{i+1}】{c.get('chapter', '')}\n{c.get('text', '')[:400]}")
            context_text = "\n\n".join(ctx_parts)
        else:
            context_text = "未检索到相关原文"

        # 历史记忆文本
        memory_line = f"【历史对话记忆】\n{memory_context}" if memory_context else ""

        prompt = f"""你是《仙逆》剧情分析大师，精通耳根原著的所有伏笔、角色关系和剧情走向。

【用户问题】{question}

【检索到的相关剧情】
{context_text}

{memory_line}

---

请从以下角度分析（如果适用）：
1. **剧情梳理**：该事件/情节的前因后果
2. **角色关系**：涉及的角色及其关系变化
3. **伏笔解读**：是否有伏笔、暗线、暗示
4. **时间线**：在整体故事时间线中的位置
5. **深层含义**：该剧情反映的主题或作者的用意

用王林的语气和修仙视角回答，分析要深入、有条理。"""

        answer = self.llm_callback("", prompt)
        return {
            "answer": answer,
            "contexts_used": len(contexts),
            "agent": "plot_analysis"
        }

    def analyze_character_relationship(self, char_a, char_b, memory_context=""):
        """分析两个角色之间的关系"""
        # 检索两人相关的所有剧情
        contexts_a = self.retriever_callback(char_a, top_k=5) if self.retriever_callback else []
        contexts_b = self.retriever_callback(char_b, top_k=5) if self.retriever_callback else []
        contexts_ab = self.retriever_callback(
            f"{char_a} {char_b} 关系", top_k=5
        ) if self.retriever_callback else []

        # 合并去重
        seen = set()
        all_contexts = []
        for c in contexts_a + contexts_b + contexts_ab:
            text = c.get("text", c.get("chunk_text", ""))
            if text not in seen:
                seen.add(text)
                all_contexts.append(c)

        # 相关原文片段
        if all_contexts:
            parts = []
            for i, c in enumerate(all_contexts[:8]):
                parts.append(f"【{i+1}】{c.get('chapter', '')}\n{c.get('text', '')[:300]}")
            context_text = "\n\n".join(parts)
        else:
            context_text = "未检索到相关原文"

        # 历史记忆文本
        memory_line = f"【历史对话记忆】\n{memory_context}" if memory_context else ""

        prompt = f"""你是《仙逆》角色关系分析专家。

请分析【{char_a}】和【{char_b}】之间的关系。

【相关原文片段】
{context_text}

{memory_line}

---

请分析：
1. 两人是什么关系？（师徒、道侣、仇人、兄弟等）
2. 关系是如何发展变化的？
3. 关键事件和转折点是什么？
4. 这段关系在小说中的意义

用王林的语气回答。"""

        answer = self.llm_callback("", prompt)
        return {
            "answer": answer,
            "char_a": char_a,
            "char_b": char_b,
            "contexts_used": len(all_contexts),
            "agent": "relationship_analysis"
        }
