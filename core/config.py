"""
WangLin Cognitive Agent System - Central Configuration
"""
import os
from pathlib import Path
from enum import Enum

# ========== Project Paths ==========
PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_ROOT / "data"
DATA_DIR.mkdir(exist_ok=True)

# ========== Mode Definitions ==========

class Mode(Enum):
    MODE0 = 0   # 纯角色聊天模式
    MODE1 = 1   # 剧情分析 / 剧情改写模式
    MODE2 = 2   # 多维虚构世界探索模式
    MODE3 = 3   # 现实世界认知探索模式


MODE_NAMES = {
    0: "纯角色聊天",
    1: "剧情分析",
    2: "多世界探索",
    3: "现实认知探索",
}

# ========== Complexity Thresholds ==========

MODE_THRESHOLDS = {
    0: (0, 25),     # 简单闲聊
    1: (26, 55),    # 剧情分析、角色查询
    2: (56, 80),    # 跨世界概念映射
    3: (81, 100),   # 全认知推理
}

# ========== Reasoning Depth Limits ==========

MAX_REASONING_DEPTH = 4
MODE_MAX_DEPTHS = {0: 1, 1: 2, 2: 3, 3: 4}

# ========== Mode Behavior ==========

MODE_BEHAVIOR = {
    0: {
        "pipeline": ["persona_prompt", "session_memory", "llm_response"],
        "enabled_agents": ["roleplay_agent"],
        "max_depth": 1,
        "use_sandbox": False,
        "firewall_layers": 0,
    },
    1: {
        "pipeline": ["intent_analysis", "lore_db_query", "vector_retrieve",
                      "graph_relationship", "timeline_chain", "persona_output"],
        "enabled_agents": ["plot_agent", "reasoning_agent", "roleplay_agent"],
        "max_depth": 2,
        "use_sandbox": False,
        "firewall_layers": 2,  # Layer1-2
    },
    2: {
        "pipeline": ["reality_parse", "concept_map", "lore_db_query",
                      "vector_retrieve", "sandbox_store", "persona_output"],
        "enabled_agents": ["cognition_agent", "emotion_agent", "roleplay_agent"],
        "max_depth": 3,
        "use_sandbox": True,
        "firewall_layers": 4,  # Layer1-4
    },
    3: {
        "pipeline": ["full_cognitive_cycle", "bayesian_update",
                      "planning_graph", "multi_agent_coordination", "sandbox", "persona_output"],
        "enabled_agents": ["all"],
        "max_depth": 4,
        "use_sandbox": True,
        "firewall_layers": 6,  # All layers
    },
}

# ========== Database Paths ==========

SESSION_DB_PATH = DATA_DIR / "session.db"
COGNITION_DB_PATH = DATA_DIR / "cognition.db"
SANDBOX_DB_PATH = DATA_DIR / "sandbox.db"
MAPPING_DB_PATH = DATA_DIR / "mapping.db"

# Existing DB paths (backward compatible)
MEMORY_DB_PATH = DATA_DIR / "memory.db"
PERSONA_DB_PATH = DATA_DIR / "persona_core.db"

# MySQL lore DB
LORE_DB_URL = "mysql+pymysql://root:123456@localhost/xianni?charset=utf8mb4"

# ========== Keyword-based Complexity Scoring ==========

# 因果/深度推理关键词
CAUSAL_KEYWORDS = [
    "为什么", "为何", "原因", "因果", "导致", "因为",
    "如果...会", "假设", "推演", "分析", "判断",
]

# 跨世界概念关键词
CROSS_WORLD_KEYWORDS = [
    "火影", "遮天", "斗破", "现实", "现代", "如果王林",
    "在火影世界", "在修仙世界", "对比", "相当于",
]

# 时间线分析关键词
TIMELINE_KEYWORDS = [
    "时间线", "历程", "经历", "阶段", "演变", "变化",
    "先后", "之后", "之前", "从...到",
]

# 矛盾检测关键词
CONTRADICTION_KEYWORDS = [
    "矛盾", "冲突", "不一致", "但是", "然而", "却",
    "为什么不同", "有什么区别", "差异",
]

# 多跳推理关键词
MULTIHOP_KEYWORDS = [
    "和", "与", "及", "所有", "全部", "完整",
    "关系", "联系", "影响",
]
