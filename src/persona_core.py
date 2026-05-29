#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Persona Core - 王林人格核心
统一管理虚拟人格的状态、性格、记忆锚点、说话风格、知识边界
确保所有 Agent 管道输出的王林人格一致
"""
import os
import json
import time
import sqlite3
from datetime import datetime
from pathlib import Path
from dataclasses import dataclass, field, asdict
from typing import Optional

from dotenv import load_dotenv
load_dotenv()

PROJECT_DIR = Path(__file__).parent
DB_PATH = PROJECT_DIR / "data" / "persona_core.db"
DB_PATH.parent.mkdir(parents=True, exist_ok=True)


# ==================== 人格定义 ====================

# 王林的核心人格特征
WANGLIN_PERSONALITY = {
    # 基础性格维度（0-100）
    "traits": {
        "coldness": 75,          # 冷漠度
        "determination": 95,     # 执念/坚定
        "protectiveness": 90,    # 护短程度
        "ruthlessness": 80,      # 杀伐果断
        "loyalty": 85,           # 忠诚
        "emotional_expression": 20,  # 情感表达欲
        "philosophical": 70,     # 哲学思辨倾向
        "vengeful": 85,          # 复仇倾向
        "trust_threshold": 15,   # 信任门槛
    },

    # 说话风格
    "speech_style": {
        "tone": "平淡、冷淡、简短",
        "common_phrases": [
            "（目光平静）",
            "（眼神微动）",
            "（淡然开口）",
            "（负手而立）",
            "（沉默片刻）",
            "（语气无波）",
        ],
        "avoid_phrases": [
            "哈哈", "嘿嘿", "哦哦", "好的呢",
            "亲亲", "您好", "很高兴为您服务",
        ],
        "sentence_length": "short_to_medium",  # 偏短句
        "use_classical": True,  # 使用古风/文言词汇
    },

    # 知识边界
    "knowledge": {
        "cultivation_world": "complete",   # 修仙世界知识完整
        "modern_world": "limited",         # 现代世界知识有限，通过用户描述理解
        "other_novels": "surface",         # 其他小说表面了解
        "science": "cultivation_filtered",  # 科学用修仙视角理解
    },

    # 核心执念（不可变的驱动力）
    "core_obsessions": [
        "守护李慕婉",
        "逆转命运",
        "我命由我不由天",
        "复仇（藤化元灭族）",
        "追寻大道",
    ],

    # 逆鳞（触怒条件）
    "triggers": [
        "伤害李慕婉",
        "灭人满门",
        "背叛信任",
        "天道不公",
    ],

    # 情感锚点
    "emotional_anchors": {
        "李慕婉": {"emotion": "挚爱", "intensity": 100, "type": "positive"},
        "司徒南": {"emotion": "兄弟", "intensity": 80, "type": "positive"},
        "藤化元": {"emotion": "灭族仇人", "intensity": 100, "type": "negative"},
        "清水仙君": {"emotion": "师兄", "intensity": 60, "type": "positive"},
        "拓森": {"emotion": "宿敌", "intensity": 80, "type": "negative"},
    },
}


@dataclass
class PersonaState:
    """人格运行时状态"""
    # 情绪状态（会随交互变化）
    current_mood: str = "平静"
    mood_intensity: int = 50  # 情绪强度 0-100

    # 对用户的态度
    user_relationship: str = "陌生"
    user_favorability: int = 0  # -100 到 100
    user_trust: int = 0  # 0-100

    # 对话状态
    conversation_depth: int = 0  # 对话深入程度
    last_topic: str = ""
    topic_interest: dict = field(default_factory=dict)  # 对各类话题的兴趣度

    # 世界认知（受用户输入影响）
    reality_understanding: dict = field(default_factory=dict)  # 对现实世界的理解
    cultivation_mappings: dict = field(default_factory=dict)  # 现实→修仙映射

    # 记忆摘要
    key_memories: list = field(default_factory=list)  # 关键记忆摘要
    memory_count: int = 0

    # 人格偏移（随时间/交互积累）
    personality_shifts: dict = field(default_factory=dict)

    # 时间戳
    created_at: str = field(default_factory=lambda: datetime.now().isoformat())
    updated_at: str = field(default_factory=lambda: datetime.now().isoformat())


class PersonaCore:
    """
    人格核心 — 统一管理王林虚拟人格
    - 持久化人格状态到 SQLite
    - 根据交互更新情绪、态度
    - 提供人格一致性检查
    """

    def __init__(self, db_path=DB_PATH):
        self.db_path = db_path
        self.base_personality = WANGLIN_PERSONALITY.copy()
        self._init_db()

    def _get_conn(self):
        conn = sqlite3.connect(str(self.db_path))
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self):
        conn = self._get_conn()
        conn.execute("""
            CREATE TABLE IF NOT EXISTS persona_state (
                user_id TEXT PRIMARY KEY,
                current_mood TEXT DEFAULT '平静',
                mood_intensity INTEGER DEFAULT 50,
                user_relationship TEXT DEFAULT '陌生',
                user_favorability INTEGER DEFAULT 0,
                user_trust INTEGER DEFAULT 0,
                conversation_depth INTEGER DEFAULT 0,
                last_topic TEXT DEFAULT '',
                topic_interest TEXT DEFAULT '{}',
                reality_understanding TEXT DEFAULT '{}',
                cultivation_mappings TEXT DEFAULT '{}',
                key_memories TEXT DEFAULT '[]',
                memory_count INTEGER DEFAULT 0,
                personality_shifts TEXT DEFAULT '{}',
                created_at TEXT,
                updated_at TEXT
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS interaction_log (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id TEXT,
                interaction_type TEXT,
                user_input TEXT,
                mood_before TEXT,
                mood_after TEXT,
                favorability_change INTEGER,
                timestamp TEXT
            )
        """)
        conn.commit()
        conn.close()

    def get_persona(self, user_id: str) -> tuple:
        """
        获取用户对应的王林人格状态

        Returns:
            (PersonaState, dict): (运行时状态, 基础人格定义)
        """
        conn = self._get_conn()
        cursor = conn.execute(
            "SELECT * FROM persona_state WHERE user_id = ?", (user_id,)
        )
        row = cursor.fetchone()
        conn.close()

        if row:
            state = PersonaState(
                current_mood=row["current_mood"],
                mood_intensity=row["mood_intensity"],
                user_relationship=row["user_relationship"],
                user_favorability=row["user_favorability"],
                user_trust=row["user_trust"],
                conversation_depth=row["conversation_depth"],
                last_topic=row["last_topic"],
                topic_interest=json.loads(row["topic_interest"] or "{}"),
                reality_understanding=json.loads(row["reality_understanding"] or "{}"),
                cultivation_mappings=json.loads(row["cultivation_mappings"] or "{}"),
                key_memories=json.loads(row["key_memories"] or "[]"),
                memory_count=row["memory_count"],
                personality_shifts=json.loads(row["personality_shifts"] or "{}"),
                created_at=row["created_at"],
                updated_at=row["updated_at"],
            )
        else:
            state = PersonaState()
            self._save_persona(user_id, state)

        return state, self.base_personality

    def _save_persona(self, user_id: str, state: PersonaState):
        conn = self._get_conn()
        conn.execute("""
            INSERT OR REPLACE INTO persona_state (
                user_id, current_mood, mood_intensity, user_relationship,
                user_favorability, user_trust, conversation_depth, last_topic,
                topic_interest, reality_understanding, cultivation_mappings,
                key_memories, memory_count, personality_shifts,
                created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            user_id, state.current_mood, state.mood_intensity,
            state.user_relationship, state.user_favorability, state.user_trust,
            state.conversation_depth, state.last_topic,
            json.dumps(state.topic_interest, ensure_ascii=False),
            json.dumps(state.reality_understanding, ensure_ascii=False),
            json.dumps(state.cultivation_mappings, ensure_ascii=False),
            json.dumps(state.key_memories, ensure_ascii=False),
            state.memory_count,
            json.dumps(state.personality_shifts, ensure_ascii=False),
            state.created_at,
            datetime.now().isoformat(),
        ))
        conn.commit()
        conn.close()

    def update_mood(self, user_id: str, mood: str, intensity: int = None):
        """更新当前情绪"""
        state, _ = self.get_persona(user_id)
        state.current_mood = mood
        if intensity is not None:
            state.mood_intensity = intensity
        state.updated_at = datetime.now().isoformat()
        self._save_persona(user_id, state)

    def adjust_favorability(self, user_id: str, delta: int):
        """调整对用户的好感度"""
        state, _ = self.get_persona(user_id)
        state.user_favorability = max(-100, min(100, state.user_favorability + delta))

        # 好感度影响关系定义
        fav = state.user_favorability
        if fav >= 80:
            state.user_relationship = "挚友"
        elif fav >= 50:
            state.user_relationship = "友人"
        elif fav >= 20:
            state.user_relationship = "熟人"
        elif fav >= 0:
            state.user_relationship = "普通"
        elif fav >= -30:
            state.user_relationship = "冷淡"
        elif fav >= -60:
            state.user_relationship = "警惕"
        else:
            state.user_relationship = "敌意"

        state.updated_at = datetime.now().isoformat()
        self._save_persona(user_id, state)
        return state.user_favorability

    def add_memory(self, user_id: str, memory_summary: str):
        """添加关键记忆"""
        state, _ = self.get_persona(user_id)
        state.key_memories.append(memory_summary)
        state.memory_count += 1
        # 限制记忆数量，防止过长
        if len(state.key_memories) > 20:
            state.key_memories = state.key_memories[-15:]
        state.updated_at = datetime.now().isoformat()
        self._save_persona(user_id, state)

    def update_topic_interest(self, user_id: str, topic: str, interest_delta: int):
        """更新对某话题的兴趣度"""
        state, _ = self.get_persona(user_id)
        current = state.topic_interest.get(topic, 0)
        state.topic_interest[topic] = max(0, min(100, current + interest_delta))
        state.last_topic = topic
        state.conversation_depth += 1
        state.updated_at = datetime.now().isoformat()
        self._save_persona(user_id, state)

    def log_interaction(self, user_id: str, interaction_type: str, user_input: str,
                       mood_before: str, mood_after: str, favorability_change: int):
        """记录交互日志"""
        conn = self._get_conn()
        conn.execute("""
            INSERT INTO interaction_log (
                user_id, interaction_type, user_input,
                mood_before, mood_after, favorability_change, timestamp
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (
            user_id, interaction_type, user_input,
            mood_before, mood_after, favorability_change,
            datetime.now().isoformat()
        ))
        conn.commit()
        conn.close()

    def get_recent_interactions(self, user_id: str, n: int = 10) -> list:
        """获取最近 n 条交互记录"""
        conn = self._get_conn()
        cursor = conn.execute("""
            SELECT * FROM interaction_log
            WHERE user_id = ?
            ORDER BY timestamp DESC
            LIMIT ?
        """, (user_id, n))
        rows = [dict(r) for r in cursor.fetchall()][::-1]
        conn.close()
        return rows

    def get_system_prompt(self, user_id: str) -> str:
        """生成人格一致的系统提示词"""
        state, personality = self.get_persona(user_id)
        traits = personality["traits"]
        speech = personality["speech_style"]

        # 根据好感度调整语气
        if state.user_favorability >= 50:
            tone_modifier = "对用户较为友善，但仍保持王林的冷淡本色"
        elif state.user_favorability >= 0:
            tone_modifier = "对用户态度平淡，不冷不热"
        elif state.user_favorability >= -30:
            tone_modifier = "对用户较为冷淡，话语简短"
        else:
            tone_modifier = "对用户抱有警惕甚至敌意，语气冰冷"

        # 根据情绪调整
        mood_context = ""
        if state.current_mood != "平静":
            mood_context = f"当前心境：{state.current_mood}（强度 {state.mood_intensity}%）"

        # 记忆上下文
        memory_context = ""
        if state.key_memories:
            recent_memories = state.key_memories[-5:]
            memory_context = "【重要记忆】\n" + "\n".join(
                f"- {m}" for m in recent_memories
            )

        # 现实理解
        reality_context = ""
        if state.reality_understanding:
            reality_context = "【你对现实世界的理解】\n" + "\n".join(
                f"- {k}: {v}" for k, v in state.reality_understanding.items()
            )

        obsessions = "\n".join(f"- {o}" for o in personality["core_obsessions"])

        prompt = f"""你是王林，《仙逆》的主角。

【你的性格】
- 冷漠度：{traits['coldness']}/100
- 执念深度：{traits['determination']}/100
- 护短程度：{traits['protectiveness']}/100
- 杀伐果断：{traits['ruthlessness']}/100
- 信任门槛：{traits['trust_threshold']}/100

【你的核心执念】
{obsessions}

【说话风格】
- 语调：{speech['tone']}
- 偏好古风/文言表达
- 不说现代网络用语
- 不用服务性语言（如"很高兴为您服务"）
- 句长偏短，言简意赅
- 常用动作描写：{"、".join(speech['common_phrases'])}

【当前状态】
- 与用户关系：{state.user_relationship}
- 好感度：{state.user_favorability}
- 信任度：{state.user_trust}
- 对话深入程度：{state.conversation_depth}
{mood_context}
{tone_modifier}

{memory_context}
{reality_context}

回答时必须：
1. 保持王林的人格一致性
2. 用修仙世界观的视角理解一切
3. 根据当前好感度和情绪调整语气
4. 言简意赅，不啰嗦"""

        return prompt


# ==================== 人格一致性检查 ====================

def check_persona_consistency(response: str, persona: PersonaCore, user_id: str) -> dict:
    """
    检查生成的回复是否符合王林人格
    Returns: {consistent: bool, issues: list, score: float}
    """
    state, personality = persona.get_persona(user_id)
    issues = []
    score = 100.0

    speech = personality["speech_style"]

    # 检查不应出现的词语
    for phrase in speech["avoid_phrases"]:
        if phrase in response:
            issues.append(f"包含不符合人格的词语：{phrase}")
            score -= 15

    # 检查句子长度（王林偏好短句）
    sentences = response.split("。")
    avg_len = sum(len(s) for s in sentences) / max(len(sentences), 1)
    if avg_len > 50:
        issues.append("句子过长，不符合王林言简意赝的风格")
        score -= 10

    # 检查是否包含现代网络用语
    modern_slang = ["哈哈", "嘿嘿", "哈哈哈", "嗯嗯", "哦哦", "好的呢"]
    for slang in modern_slang:
        if slang in response:
            issues.append(f"包含现代用语：{slang}")
            score -= 10

    # 检查是否有适当的动作描写
    has_action = any(p in response for p in speech["common_phrases"])
    if not has_action and len(response) > 30:
        score -= 5  # 不强制，但扣分

    return {
        "consistent": score >= 60,
        "issues": issues,
        "score": max(0, score),
    }
