#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Cognition Module - 王林Agent的认知架构

4层认知架构：
1. 世界知识层 (World Knowledge) - 客观知识库
2. 人格层 (Persona) - 静态人格状态
3. 认知沙盒 (Sandbox) - 过渡筛选层
4. 长期认知层 (World Belief) - 7维认知体系

3类Agent模式：
- Type1: 剧情分析/改写 (开放1-2层)
- Type2: 多维虚构世界探索 (开放1-3层)
- Type3: 真实世界认知探索 (开放全部4层)
"""

from cognition.query_state import QueryState
from cognition.world_belief import WorldBelief
from cognition.hypothesis_engine import (
    HypothesisGenerator,
    BayesianEngine,
    UncertaintyAnalyzer
)
from cognition.cognitive_processor import CognitiveProcessor, CognitiveResult

__all__ = [
    # 核心状态管理
    "QueryState",
    "WorldBelief",
    
    # 推理引擎
    "HypothesisGenerator",
    "BayesianEngine",
    "UncertaintyAnalyzer",
    
    # 处理器
    "CognitiveProcessor",
    "CognitiveResult",
]
