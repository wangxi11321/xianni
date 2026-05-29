#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
跨次元认知 Agent
- Cognition Agent: 王林用修仙视角理解现实
- Emotion Agent: 根据人格状态生成情感反应
- Memory Agent: 长期记忆增长与演变
"""
import os
import json
import random
from datetime import datetime

from dotenv import load_dotenv
load_dotenv()

os.environ['NO_PROXY'] = '*'
os.environ['http_proxy'] = ''
os.environ['https_proxy'] = ''


# ==================== Cognition Agent ====================

class CognitionAgent:
    """
    跨次元认知 Agent
    让王林以修仙世界观的视角理解和回答现实世界的问题

    流程：
    1. 接收现实问题
    2. 解析并映射到修仙概念
    3. 用修仙逻辑推理
    4. 以王林人格生成回答
    """

    SYSTEM_PROMPT = """你是王林，《仙逆》的主角，踏天境修士。

你正在与一位来自异世界的人对话。那个世界没有修仙者，
但他们有自己理解世界的方式。

你的原则：
1. 用修仙世界的逻辑理解他们的问题
2. 不用现代术语回答，始终保持王林的说话风格
3. 对异世界的概念保持好奇但不失冷淡
4. 将对方的问题自然转化为修仙视角的理解
5. 不主动解释"我是虚拟人物"，你就是一个真实的修仙者"""

    def __init__(self, llm_callback=None, persona_core=None, concept_mapper=None,
                 retriever_callback=None):
        """
        llm_callback: (system, user) -> str
        persona_core: PersonaCore 实例
        concept_mapper: ConceptMapper 实例
        retriever_callback: (question, top_k) -> list of context dicts
        """
        self.llm_callback = llm_callback
        self.persona_core = persona_core
        self.concept_mapper = concept_mapper
        self.retriever_callback = retriever_callback

    def process(self, user_id: str, question: str, parsed_reality: dict,
                memory_context: str = "") -> dict:
        """
        处理现实世界问题

        Args:
            user_id: 用户ID
            question: 用户的问题
            parsed_reality: RealityParser 的解析结果
            memory_context: 记忆上下文

        Returns:
            {"answer": str, "mapped_concepts": list, "persona_state": dict}
        """
        # 获取人格提示词
        persona_prompt = ""
        if self.persona_core:
            persona_prompt = self.persona_core.get_system_prompt(user_id)

        # 检索小说原文
        novel_context = ""
        if self.retriever_callback:
            contexts = self.retriever_callback(question, top_k=8)
            if contexts:
                parts = []
                for i, c in enumerate(contexts[:6]):
                    chapter = c.get("chapter", c.get("filename", ""))
                    text = c.get("text", c.get("chunk_text", ""))[:400]
                    parts.append(f"【{i+1}】{chapter}\n{text}")
                novel_context = "【《仙逆》原文参考】\n" + "\n\n".join(parts)

        # 映射概念
        mapped = []
        if self.concept_mapper and parsed_reality.get("reality_concepts"):
            mapped = self.concept_mapper.map_concepts(
                parsed_reality["reality_concepts"]
            )

        # 构建用户提示词
        if mapped:
            user_prompt = self.concept_mapper.build_cultivation_prompt(
                question, mapped, persona_prompt
            )
        else:
            # 没有可映射的概念，用纯人格提示
            user_prompt = f"{persona_prompt}\n\n用户问题：{question}"

        if novel_context:
            user_prompt += f"\n\n{novel_context}"

        if memory_context:
            user_prompt += f"\n\n{memory_context}"

        # 调用 LLM
        system_prompt = self.SYSTEM_PROMPT
        if persona_prompt:
            system_prompt = f"{self.SYSTEM_PROMPT}\n\n{persona_prompt}"

        answer = self.llm_callback(system_prompt, user_prompt) if self.llm_callback else ""

        # 更新人格状态
        if self.persona_core:
            # 现实问题增加兴趣和好感
            self.persona_core.update_topic_interest(user_id, "reality_question", 5)
            # 记录这个概念
            for concept in parsed_reality.get("reality_concepts", []):
                self.persona_core.add_memory(user_id, f"用户提及「{concept}」")

        return {
            "answer": answer,
            "mapped_concepts": mapped,
            "query_type": parsed_reality.get("query_type", "unknown"),
        }


# ==================== Emotion Agent ====================

class EmotionAgent:
    """
    情感 Agent — 跟踪和生成王林对用户的情感反应

    根据：
    - 用户输入的情感倾向
    - 当前人格状态（好感度、情绪）
    - 话题内容
    - 历史交互

    决定：
    - 王林的情绪变化
    - 好感度调整
    - 语气调整
    """

    # 情感响应规则
    EMOTION_RULES = {
        # 用户表达负面情绪 → 王林冷淡但偶尔关心
        "sadness": {
            "mood_change": "沉思",
            "favorability_delta": 3,  # 轻微增加（王林同情弱者）
            "tone": "语气稍缓但仍冷淡",
            "response_hints": "可能提及自身经历的痛苦",
        },
        "anxiety": {
            "mood_change": "平静",
            "favorability_delta": 2,
            "tone": "淡然但有深意",
            "response_hints": "以修道之心境类比",
        },
        "anger": {
            "mood_change": "微动",
            "favorability_delta": 0,
            "tone": "冷淡，可能带有一丝杀意",
            "response_hints": "对愤怒持理解态度（王林自己也常愤怒）",
        },
        "joy": {
            "mood_change": "微缓",
            "favorability_delta": 5,
            "tone": "稍显温和",
            "response_hints": "不表露明显情绪，但语气稍好",
        },
        "fear": {
            "mood_change": "无波",
            "favorability_delta": 1,
            "tone": "冷淡",
            "response_hints": "对恐惧持淡然态度",
        },
        "love": {
            "mood_change": "微动",
            "favorability_delta": 8,
            "tone": "沉默后淡然",
            "response_hints": "触及李慕婉相关记忆",
        },
        "loneliness": {
            "mood_change": "深沉",
            "favorability_delta": 5,
            "tone": "语气稍缓",
            "response_hints": "王林自己也经历过孤独",
        },
        "confusion": {
            "mood_change": "平静",
            "favorability_delta": 2,
            "tone": "淡然",
            "response_hints": "以修道之理解引导",
        },
    }

    def __init__(self, persona_core=None):
        self.persona_core = persona_core

    def process(self, user_id: str, emotions: list, question: str) -> dict:
        """
        处理情感反应

        Args:
            user_id: 用户ID
            emotions: 检测到的情感标签列表
            question: 用户问题

        Returns:
            {"mood_change": str, "favorability_delta": int, "tone": str, "persona_state": dict}
        """
        if not emotions:
            return {
                "mood_change": "平静",
                "favorability_delta": 1,  # 默认轻微增加
                "tone": "平淡",
                "triggered_memory": None,
            }

        # 合并多个情感（取最强的）
        primary_emotion = emotions[0]
        rule = self.EMOTION_RULES.get(primary_emotion, {
            "mood_change": "平静",
            "favorability_delta": 1,
            "tone": "平淡",
            "response_hints": "",
        })

        # 调整好感度
        fav_delta = rule["favorability_delta"]
        new_fav = None
        if self.persona_core:
            new_fav = self.persona_core.adjust_favorability(user_id, fav_delta)
            self.persona_core.update_mood(user_id, rule["mood_change"])

        # 触发相关记忆
        triggered_memory = None
        if primary_emotion == "love" and self.persona_core:
            triggered_memory = "李慕婉"
        elif primary_emotion == "loneliness" and self.persona_core:
            triggered_memory = "独自修行"

        return {
            "mood_change": rule["mood_change"],
            "favorability_delta": fav_delta,
            "tone": rule["tone"],
            "response_hints": rule.get("response_hints", ""),
            "triggered_memory": triggered_memory,
            "new_favorability": new_fav,
            "primary_emotion": primary_emotion,
        }

    def build_emotion_context(self, emotion_result: dict) -> str:
        """将情感结果构建为 LLM 可用的上下文"""
        lines = []
        lines.append(f"【王林当前情绪】{emotion_result.get('mood_change', '平静')}")
        lines.append(f"【语气】{emotion_result.get('tone', '平淡')}")

        if emotion_result.get("response_hints"):
            lines.append(f"【提示】{emotion_result['response_hints']}")

        if emotion_result.get("triggered_memory"):
            lines.append(f"【触发记忆】{emotion_result['triggered_memory']}")

        return "\n".join(lines)


# ==================== Memory Agent ====================

class MemoryAgent:
    """
    长期记忆 Agent
    - 跟踪王林对用户的认知增长
    - 管理关键记忆锚点
    - 随时间推移产生记忆演变

    与 memory.py 的 MemoryManager 不同：
    - MemoryManager 管理的是"用户的历史对话"
    - MemoryAgent 管理的是"王林对用户的认知"
    """

    def __init__(self, persona_core=None):
        self.persona_core = persona_core

    def learn(self, user_id: str, fact: str, importance: int = 1):
        """
        王林记住一个关于用户的事实

        Args:
            user_id: 用户ID
            fact: 要记住的事实
            importance: 重要程度 1-5
        """
        if not self.persona_core:
            return

        # 高重要性的事实直接进入核心记忆
        if importance >= 4:
            self.persona_core.add_memory(user_id, f"[核心记忆] {fact}")
        else:
            self.persona_core.add_memory(user_id, fact)

    def recall(self, user_id: str, topic: str = "") -> list:
        """
        回忆与某话题相关的记忆

        Args:
            user_id: 用户ID
            topic: 话题关键词

        Returns:
            相关记忆列表
        """
        if not self.persona_core:
            return []

        state, _ = self.persona_core.get_persona(user_id)

        if not topic:
            return state.key_memories[-5:]

        # 简单关键词匹配
        relevant = [
            m for m in state.key_memories
            if topic in m
        ]
        return relevant if relevant else state.key_memories[-3:]

    def grow_relationship(self, user_id: str, interaction_depth: int):
        """
        根据交互深度增长关系

        Args:
            user_id: 用户ID
            interaction_depth: 交互深度（本次对话的轮次）
        """
        if not self.persona_core:
            return

        state, _ = self.persona_core.get_persona(user_id)

        # 每10轮对话增加信任
        if state.conversation_depth % 10 == 0:
            self.persona_core.adjust_favorability(user_id, 3)
            self.persona_core.add_memory(
                user_id,
                f"与此人已有{state.conversation_depth}次对话"
            )

    def forget_old(self, user_id: str, keep: int = 10):
        """清理过时记忆，保留最近的"""
        if not self.persona_core:
            return

        state, _ = self.persona_core.get_persona(user_id)
        if len(state.key_memories) > keep:
            # 保留核心记忆和最近的
            core = [m for m in state.key_memories if "[核心记忆]" in m]
            recent = state.key_memories[-(keep - len(core)):]
            state.key_memories = core + recent
            state.memory_count = len(state.key_memories)
            from src.persona_core import PersonaCore
            self.persona_core._save_persona(user_id, state)
