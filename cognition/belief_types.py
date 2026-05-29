"""
Belief Types - 7-dimension cognition taxonomy.

Defines the classification system for long-term cognition beliefs.
"""
from dataclasses import dataclass, field
from enum import Enum
from typing import Optional


class CognitionDimension(Enum):
    """7一级认知维度"""
    CIVILIZATION = "civilization"        # 文明体系
    VALUES = "values"                    # 价值观
    SELF = "self"                        # 自我认知
    USER = "user"                        # 用户认知
    WORLD_MAPPING = "world_mapping"      # 世界映射
    REALITY = "reality"                  # 现实规律
    INFERENCE = "inference"              # 推理结论


# 二级分类定义
SUB_DIMENSIONS = {
    CognitionDimension.CIVILIZATION: [
        "social_structure",   # 社会结构
        "resource_system",    # 资源体系
        "power_system",       # 权力体系
        "cultural_norm",      # 文化规范
        "technology_level",   # 技术/修为水平
    ],
    CognitionDimension.VALUES: [
        "morality",           # 道德判断
        "fairness",           # 公平观
        "utility",            # 功利观
        "loyalty",            # 忠诚观
        "survival",           # 生存优先
    ],
    CognitionDimension.SELF: [
        "identity",           # 身份认同
        "behavior_pattern",   # 行为模式反思
        "capability",         # 能力评估
        "growth",             # 成长轨迹
    ],
    CognitionDimension.USER: [
        "personality",        # 用户性格
        "preference",         # 用户偏好
        "intent",             # 用户意图
        "trust_level",        # 用户信任度
    ],
    CognitionDimension.WORLD_MAPPING: [
        "reality_to_cultivation",  # 现实→修真
        "cultivation_to_reality",  # 修真→现实
        "cross_fictional",         # 虚构世界之间
    ],
    CognitionDimension.REALITY: [
        "social_rule",        # 社会规律
        "human_nature",       # 人性规律
        "economic_rule",      # 经济规律
        "political_rule",     # 政治规律
    ],
    CognitionDimension.INFERENCE: [
        "causal",             # 因果推理
        "counterfactual",     # 反事实推理
        "strategic",          # 策略推理
    ],
}


@dataclass
class DimensionMetadata:
    """Metadata for a cognition dimension."""
    display_name: str          # 显示名称
    description: str           # 说明
    icon: str                  # 图标
    auto_classify_prompt: str  # LLM 自动分类时的提示词


DIMENSION_METADATA = {
    CognitionDimension.CIVILIZATION: DimensionMetadata(
        display_name="文明体系",
        description="对不同世界/文明的规则、组织形式、社会结构的理解",
        icon="🏛️",
        auto_classify_prompt="这段内容是否涉及某个世界/文明的社会结构、组织形式或运行规则？",
    ),
    CognitionDimension.VALUES: DimensionMetadata(
        display_name="价值观",
        description="关于善恶、公平、利益、忠诚等价值判断的稳定认知",
        icon="⚖️",
        auto_classify_prompt="这段内容是否表达了某种价值判断（什么是对的、什么是错的、什么更重要）？",
    ),
    CognitionDimension.SELF: DimensionMetadata(
        display_name="自我认知",
        description="对自身身份、行为模式、能力、成长的反思",
        icon="🔮",
        auto_classify_prompt="这段内容是否涉及对自身行为、性格、能力的反思或认知？",
    ),
    CognitionDimension.USER: DimensionMetadata(
        display_name="用户认知",
        description="对对话用户的性格、偏好、意图的理解",
        icon="👤",
        auto_classify_prompt="这段内容是否透露了用户的性格特点、偏好或意图？",
    ),
    CognitionDimension.WORLD_MAPPING: DimensionMetadata(
        display_name="世界映射",
        description="不同世界之间的概念对应关系",
        icon="🌉",
        auto_classify_prompt="这段内容是否将一个世界的概念映射到另一个世界？",
    ),
    CognitionDimension.REALITY: DimensionMetadata(
        display_name="现实规律",
        description="对现实世界运行规律的通用理解",
        icon="🌍",
        auto_classify_prompt="这段内容是否描述了现实世界的某种规律或规则？",
    ),
    CognitionDimension.INFERENCE: DimensionMetadata(
        display_name="推理结论",
        description="从证据链中得出的具体推理结论",
        icon="🔍",
        auto_classify_prompt="这段内容是否是从多个证据推理得出的结论？",
    ),
}


@dataclass
class BeliefCandidate:
    """从对话中提取的信念候选。"""
    content: str
    dimension: CognitionDimension
    sub_dimension: Optional[str] = None
    initial_confidence: float = 0.5
    source_session_id: str = ""
    source_type: str = "auto_extracted"  # auto_extracted | user_manual | cross_world_map
    metadata: dict = field(default_factory=dict)
