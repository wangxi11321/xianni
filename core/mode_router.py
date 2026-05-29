#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Mode Router V2 - 3类Agent模式路由

类型1: 剧情分析/改写 (MODE1)
- 开放: 世界知识层 + 人格层
- 关闭: 认知沙盒 + 长期认知层
- 不使用贝叶斯推理，不使用防火墙

类型2: 多维虚构世界探索 (MODE2)
- 开放: 世界知识层 + 人格层 + 认知沙盒
- 使用: 部分认知防火墙 (4层)
- 沙盒数据经过验证后可进入长期认知

类型3: 真实世界认知探索 (MODE3)
- 开放: 全部4层
- 使用: 完整认知防火墙 (6层)
- 贝叶斯架构完整运行
- 世界映射引擎桥接现实↔修真概念
"""

from enum import Enum
from typing import Dict, List, Optional


class AgentType(Enum):
    """3类Agent类型"""
    TYPE1_PLOT = 1      # 剧情分析/改写
    TYPE2_MULTI_WORLD = 2  # 多维虚构世界探索
    TYPE3_REALITY = 3   # 真实世界认知探索
    TYPE0_CHAT = 0      # 纯聊天模式


# 类型配置
AGENT_TYPE_CONFIG = {
    AgentType.TYPE0_CHAT: {
        "name": "纯角色聊天",
        "description": "简单的角色扮演对话",
        "layers_open": ["world_knowledge", "persona"],
        "use_bayesian": False,
        "use_sandbox": False,
        "use_world_belief": False,
        "firewall_layers": 0,
        "max_depth": 1,
        "pipeline": ["persona_prompt", "session_memory", "llm_response"],
        "enabled_agents": ["roleplay_agent"],
    },
    AgentType.TYPE1_PLOT: {
        "name": "剧情分析",
        "description": "基于仙逆世界知识的剧情分析或改写",
        "layers_open": ["world_knowledge", "persona"],
        "use_bayesian": False,
        "use_sandbox": False,
        "use_world_belief": False,
        "firewall_layers": 2,  # 基础世界一致性检查
        "max_depth": 2,
        "pipeline": [
            "intent_analysis",
            "lore_db_query",
            "vector_retrieve",
            "graph_relationship",
            "timeline_chain",
            "persona_output"
        ],
        "enabled_agents": ["plot_agent", "reasoning_agent", "roleplay_agent"],
    },
    AgentType.TYPE2_MULTI_WORLD: {
        "name": "多世界探索",
        "description": "跨虚构世界的客串或探索",
        "layers_open": ["world_knowledge", "persona", "sandbox"],
        "use_bayesian": True,  # 基础贝叶斯
        "use_sandbox": True,
        "use_world_belief": True,  # 读取但不写入
        "firewall_layers": 4,
        "max_depth": 3,
        "pipeline": [
            "intent_analysis",
            "world_belief_retrieve",
            "hypothesis_generation",
            "lore_db_query",
            "vector_retrieve",
            "bayesian_update",
            "sandbox_store",
            "persona_output"
        ],
        "enabled_agents": ["cognition_agent", "emotion_agent", "roleplay_agent"],
    },
    AgentType.TYPE3_REALITY: {
        "name": "现实认知探索",
        "description": "基于真实世界的思考和探索",
        "layers_open": ["world_knowledge", "persona", "sandbox", "world_belief"],
        "use_bayesian": True,  # 完整贝叶斯
        "use_sandbox": True,
        "use_world_belief": True,  # 读取和写入
        "firewall_layers": 6,  # 全部
        "max_depth": 4,
        "pipeline": [
            "intent_analysis",
            "world_belief_retrieve",
            "query_state_init",
            "hypothesis_generation",
            "uncertainty_analysis",
            "planning_graph",
            "evidence_retrieval_loop",  # 迭代检索
            "bayesian_update",
            "convergence_check",
            "sandbox_store",
            "world_mapping",
            "persona_output",
            "firewall_verification",
            "belief_promotion"
        ],
        "enabled_agents": ["all"],
    },
}


class ModeRouter:
    """
    3类Agent模式路由器
    
    核心职责：
    1. 根据查询特征路由到正确的Agent类型
    2. 提供类型相关的配置信息
    3. 控制各层的访问权限
    """
    
    @staticmethod
    def route_by_complexity(complexity_score: float) -> AgentType:
        """
        基于复杂度分数路由
        
        Args:
            complexity_score: 0-100的复杂度分数
        
        Returns:
            对应的Agent类型
        """
        if complexity_score <= 25:
            return AgentType.TYPE0_CHAT
        elif complexity_score <= 55:
            return AgentType.TYPE1_PLOT
        elif complexity_score <= 80:
            return AgentType.TYPE2_MULTI_WORLD
        else:
            return AgentType.TYPE3_REALITY
    
    @staticmethod
    def route_by_keywords(question: str) -> Optional[AgentType]:
        """
        基于关键词路由
        
        某些关键词直接决定Agent类型
        """
        question_lower = question.lower()
        
        # 类型3关键词（涉及现实世界的深度思考）
        type3_keywords = [
            "现实世界", "现实", "社会", "人生", "哲学", "意义",
            "价值观", "道德", "伦理", "人性", "文明", "文化"
        ]
        for kw in type3_keywords:
            if kw in question_lower:
                return AgentType.TYPE3_REALITY
        
        # 类型2关键词（跨世界）
        type2_keywords = [
            "如果", "假设", "穿越", "另一个世界", "平行宇宙",
            "其他小说", "其他世界", "跨界"
        ]
        for kw in type2_keywords:
            if kw in question_lower:
                return AgentType.TYPE2_MULTI_WORLD
        
        # 类型1关键词（剧情相关）
        type1_keywords = [
            "剧情", "故事", "改写", "如果当时", "结局",
            "为什么会", "分析一下", "解读"
        ]
        for kw in type1_keywords:
            if kw in question_lower:
                return AgentType.TYPE1_PLOT
        
        return None
    
    @staticmethod
    def get_config(agent_type: AgentType) -> Dict:
        """获取Agent类型配置"""
        return AGENT_TYPE_CONFIG.get(agent_type, AGENT_TYPE_CONFIG[AgentType.TYPE0_CHAT])
    
    @staticmethod
    def should_use_bayesian(agent_type: AgentType) -> bool:
        """是否使用贝叶斯架构"""
        return AGENT_TYPE_CONFIG[agent_type]["use_bayesian"]
    
    @staticmethod
    def should_use_sandbox(agent_type: AgentType) -> bool:
        """是否使用认知沙盒"""
        return AGENT_TYPE_CONFIG[agent_type]["use_sandbox"]
    
    @staticmethod
    def uses_sandbox(agent_type: AgentType) -> bool:
        """是否使用认知沙盒（向后兼容接口）"""
        return AGENT_TYPE_CONFIG[agent_type]["use_sandbox"]
    
    @staticmethod
    def should_use_world_belief(agent_type: AgentType) -> bool:
        """是否使用长期认知层"""
        return AGENT_TYPE_CONFIG[agent_type]["use_world_belief"]
    
    @staticmethod
    def get_firewall_layers(agent_type: AgentType) -> int:
        """获取防火墙层数"""
        return AGENT_TYPE_CONFIG[agent_type]["firewall_layers"]
    
    @staticmethod
    def get_firewall_layer_count(agent_type: AgentType) -> int:
        """获取防火墙层数（向后兼容接口）"""
        return AGENT_TYPE_CONFIG[agent_type]["firewall_layers"]
    
    @staticmethod
    def get_max_depth(agent_type: AgentType) -> int:
        """获取最大推理深度"""
        return AGENT_TYPE_CONFIG[agent_type]["max_depth"]
    
    @staticmethod
    def get_pipeline(agent_type: AgentType) -> List[str]:
        """获取处理管道"""
        return AGENT_TYPE_CONFIG[agent_type]["pipeline"]
    
    @staticmethod
    def get_enabled_agents(agent_type: AgentType) -> List[str]:
        """获取启用的Agent"""
        return AGENT_TYPE_CONFIG[agent_type]["enabled_agents"]
    
    @staticmethod
    def get_open_layers(agent_type: AgentType) -> List[str]:
        """获取开放的认知层"""
        return AGENT_TYPE_CONFIG[agent_type]["layers_open"]
    
    @staticmethod
    def get_type_info(agent_type: AgentType) -> Dict:
        """获取完整的类型信息"""
        config = AGENT_TYPE_CONFIG[agent_type]
        return {
            "type_id": agent_type.value,
            "type_name": config["name"],
            "description": config["description"],
            "layers_open": config["layers_open"],
            "use_bayesian": config["use_bayesian"],
            "use_sandbox": config["use_sandbox"],
            "use_world_belief": config["use_world_belief"],
            "firewall_layers": config["firewall_layers"],
            "max_depth": config["max_depth"],
            "pipeline": config["pipeline"],
            "enabled_agents": config["enabled_agents"],
        }
    
    @staticmethod
    def get_mode_info(mode_value: int) -> Dict:
        """获取模式信息（向后兼容接口）"""
        agent_type = MODE_TO_AGENT_TYPE.get(mode_value, AgentType.TYPE0_CHAT)
        info = ModeRouter.get_type_info(agent_type)
        info["mode"] = mode_value
        info["mode_name"] = info["type_name"]
        return info


# 向后兼容的Mode映射
MODE_TO_AGENT_TYPE = {
    0: AgentType.TYPE0_CHAT,
    1: AgentType.TYPE1_PLOT,
    2: AgentType.TYPE2_MULTI_WORLD,
    3: AgentType.TYPE3_REALITY,
}

AGENT_TYPE_TO_MODE = {
    AgentType.TYPE0_CHAT: 0,
    AgentType.TYPE1_PLOT: 1,
    AgentType.TYPE2_MULTI_WORLD: 2,
    AgentType.TYPE3_REALITY: 3,
}


class LegacyModeRouter:
    """
    向后兼容的旧版ModeRouter
    
    将旧版Mode调用映射到新的AgentType
    """
    
    @staticmethod
    def get_pipeline(mode_value: int) -> List[str]:
        """向后兼容的get_pipeline"""
        agent_type = MODE_TO_AGENT_TYPE.get(mode_value, AgentType.TYPE0_CHAT)
        return ModeRouter.get_pipeline(agent_type)
    
    @staticmethod
    def get_enabled_agents(mode_value: int) -> List[str]:
        """向后兼容的get_enabled_agents"""
        agent_type = MODE_TO_AGENT_TYPE.get(mode_value, AgentType.TYPE0_CHAT)
        return ModeRouter.get_enabled_agents(agent_type)
    
    @staticmethod
    def get_max_depth(mode_value: int) -> int:
        """向后兼容的get_max_depth"""
        agent_type = MODE_TO_AGENT_TYPE.get(mode_value, AgentType.TYPE0_CHAT)
        return ModeRouter.get_max_depth(agent_type)
    
    @staticmethod
    def uses_sandbox(mode_value: int) -> bool:
        """向后兼容的uses_sandbox"""
        agent_type = MODE_TO_AGENT_TYPE.get(mode_value, AgentType.TYPE0_CHAT)
        return ModeRouter.should_use_sandbox(agent_type)
    
    @staticmethod
    def get_firewall_layer_count(mode_value: int) -> int:
        """向后兼容的get_firewall_layer_count"""
        agent_type = MODE_TO_AGENT_TYPE.get(mode_value, AgentType.TYPE0_CHAT)
        return ModeRouter.get_firewall_layers(agent_type)
    
    @staticmethod
    def get_mode_info(mode_value: int) -> Dict:
        """向后兼容的get_mode_info"""
        agent_type = MODE_TO_AGENT_TYPE.get(mode_value, AgentType.TYPE0_CHAT)
        info = ModeRouter.get_type_info(agent_type)
        info["mode"] = mode_value
        info["mode_name"] = info["type_name"]
        return info
