#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
HypothesisEngine - 假设生成与贝叶斯更新引擎

职责：
1. 基于QueryState生成推理假设
2. 计算证据的似然度 P(E|H)
3. 执行贝叶斯更新
4. 评估假设收敛性
"""

import json
from typing import Dict, List, Any, Optional, Callable
from cognition.query_state import QueryState


class HypothesisGenerator:
    """
    假设生成器
    
    基于QueryState的已知事实和未知缺口，生成推理假设
    """
    
    def __init__(self, llm_callback: Optional[Callable] = None):
        self.llm_callback = llm_callback
    
    def generate_hypotheses(
        self,
        query_state: QueryState,
        question: str,
        entities: List[str],
        query_type: str
    ) -> List[Dict]:
        """
        生成假设
        
        策略：
        1. 基于查询类型生成模板假设
        2. 如果有LLM，使用LLM生成更精细的假设
        3. 初始化先验概率
        """
        hypotheses = []
        
        # 基于类型生成基础假设
        type_hypotheses = self._get_type_based_hypotheses(query_type, entities, question)
        hypotheses.extend(type_hypotheses)
        
        # 如果有LLM，尝试生成更精细的假设
        if self.llm_callback and len(entities) >= 1:
            llm_hypotheses = self._generate_with_llm(question, entities, query_type)
            hypotheses.extend(llm_hypotheses)
        
        # 去重
        seen_descriptions = set()
        unique_hypotheses = []
        for h in hypotheses:
            desc = h["description"]
            if desc not in seen_descriptions:
                seen_descriptions.add(desc)
                unique_hypotheses.append(h)
        
        # 限制数量
        unique_hypotheses = unique_hypotheses[:5]
        
        # 初始化先验概率（均匀分布）
        if unique_hypotheses:
            prior = 1.0 / len(unique_hypotheses)
            for h in unique_hypotheses:
                h["prior_prob"] = prior
        
        return unique_hypotheses
    
    def _get_type_based_hypotheses(
        self,
        query_type: str,
        entities: List[str],
        question: str
    ) -> List[Dict]:
        """基于查询类型生成假设模板"""
        hypotheses = []
        
        if query_type == "relationship" and len(entities) >= 2:
            hypotheses = [
                {"description": f"{entities[0]}与{entities[1]}是敌对关系", "type": "hostile"},
                {"description": f"{entities[0]}与{entities[1]}是朋友/盟友关系", "type": "friendly"},
                {"description": f"{entities[0]}与{entities[1]}是师徒关系", "type": "mentor"},
            ]
        elif query_type == "character":
            char = entities[0] if entities else "该角色"
            hypotheses = [
                {"description": f"{char}是主要正面角色，与王林有重要交集", "type": "major_positive"},
                {"description": f"{char}是反派角色，与王林有冲突", "type": "antagonist"},
                {"description": f"{char}是次要角色，对主线影响有限", "type": "minor"},
            ]
        elif query_type == "emotion" or query_type == "reason":
            hypotheses = [
                {"description": "与李慕婉的情感经历是主要原因", "type": "emotion"},
                {"description": "长期的战斗和杀戮经历导致性格变化", "type": "combat"},
                {"description": "修炼道路上的选择和突破影响性格", "type": "cultivation"},
                {"description": "遭遇的重大挫折或背叛导致变化", "type": "trauma"},
            ]
        elif query_type == "event":
            hypotheses = [
                {"description": "该事件是剧情转折点，影响重大", "type": "major_turning"},
                {"description": "该事件是支线剧情，影响局部", "type": "side_plot"},
                {"description": "该事件是背景设定，影响深远", "type": "background"},
            ]
        else:
            # 通用假设
            hypotheses = [
                {"description": "从数据库可以查询到明确答案", "type": "factual"},
                {"description": "需要从原文中检索相关信息", "type": "retrieval"},
                {"description": "需要基于已有信息进行推理", "type": "inference"},
            ]
        
        # 添加ID
        for i, h in enumerate(hypotheses):
            h["hypo_id"] = f"hypo_{i}"
            h["prior_prob"] = 0.0
        
        return hypotheses
    
    def _generate_with_llm(
        self,
        question: str,
        entities: List[str],
        query_type: str
    ) -> List[Dict]:
        """使用LLM生成假设"""
        if not self.llm_callback:
            return []
        
        prompt = f"""基于以下问题，生成3-4个可能的推理假设。

问题：{question}
涉及实体：{entities}
问题类型：{query_type}

要求：
1. 每个假设应该是可以验证的陈述
2. 假设之间应该互斥或部分互斥
3. 假设应该覆盖主要的可能性

输出JSON格式：
{{
    "hypotheses": [
        {{"description": "假设1的描述", "type": "分类标签"}},
        {{"description": "假设2的描述", "type": "分类标签"}},
        {{"description": "假设3的描述", "type": "分类标签"}}
    ]
}}

只输出JSON，不要其他内容。"""
        
        try:
            response = self.llm_callback("你是一个推理专家", prompt)
            
            # 解析JSON
            if "```json" in response:
                response = response.split("```json")[1].split("```")[0]
            elif "```" in response:
                response = response.split("```")[1].split("```")[0]
            
            data = json.loads(response.strip())
            hypotheses = data.get("hypotheses", [])
            
            # 添加ID
            for i, h in enumerate(hypotheses):
                h["hypo_id"] = f"hypo_llm_{i}"
                h["prior_prob"] = 0.0
            
            return hypotheses
        except Exception as e:
            print(f"[HypothesisGenerator] LLM生成失败: {e}")
            return []
    
    def identify_unknowns(
        self,
        question: str,
        entities: List[str],
        query_type: str
    ) -> List[Dict]:
        """
        识别未知缺口
        
        基于问题类型和实体，识别需要检索的信息缺口
        """
        unknowns = []
        
        # 基于类型的未知缺口模板
        if query_type == "relationship":
            unknowns = [
                {"question": f"{entities[0]}与{entities[1]}的直接互动记录", "importance": 0.9},
                {"question": f"{entities[0]}对{entities[1]}的态度变化", "importance": 0.8},
                {"question": f"两人关系的关键转折点", "importance": 0.85},
            ]
        elif query_type == "character":
            char = entities[0] if entities else "该角色"
            unknowns = [
                {"question": f"{char}的完整背景和来历", "importance": 0.9},
                {"question": f"{char}与王林的所有互动", "importance": 0.85},
                {"question": f"{char}在剧情中的角色定位", "importance": 0.8},
            ]
        elif query_type == "emotion" or query_type == "reason":
            unknowns = [
                {"question": "导致变化的关键事件", "importance": 0.9},
                {"question": "变化的时间线和过程", "importance": 0.85},
                {"question": "相关人物对此的影响", "importance": 0.8},
            ]
        else:
            # 通用未知缺口
            unknowns = [
                {"question": "问题的核心事实", "importance": 0.9},
                {"question": "相关的背景信息", "importance": 0.7},
                {"question": "可能的影响因素", "importance": 0.6},
            ]
        
        # 添加ID
        for i, u in enumerate(unknowns):
            u["unknown_id"] = f"unknown_{i}"
        
        return unknowns


class BayesianEngine:
    """
    贝叶斯更新引擎
    
    计算证据的似然度并执行贝叶斯更新
    """
    
    def __init__(self, llm_callback: Optional[Callable] = None):
        self.llm_callback = llm_callback
    
    def calculate_likelihoods(
        self,
        query_state: QueryState,
        evidence_id: str
    ) -> Dict[str, float]:
        """
        计算证据在各假设下的似然度 P(E|H)
        
        策略：
        1. 基于证据内容和假设描述的匹配度
        2. 使用LLM进行精细评估（如果有）
        """
        if evidence_id not in query_state.evidence:
            return {}
        
        evidence = query_state.evidence[evidence_id]
        likelihoods = {}
        
        for hypo_id, hypo in query_state.hypotheses.items():
            # 基础似然度
            likelihood = self._calculate_base_likelihood(evidence, hypo)
            likelihoods[hypo_id] = likelihood
        
        return likelihoods
    
    def _calculate_base_likelihood(self, evidence, hypothesis) -> float:
        """计算基础似然度"""
        evidence_text = evidence.content.lower()
        hypo_text = hypothesis.description.lower()
        
        # 关键词匹配
        score = 0.5  # 基础值
        
        # 提取关键词
        evidence_words = set(evidence_text.split())
        hypo_words = set(hypo_text.split())
        
        # 计算重叠
        overlap = evidence_words & hypo_words
        if hypo_words:
            match_ratio = len(overlap) / len(hypo_words)
            score += match_ratio * 0.3
        
        # 如果证据明确支持假设，提高似然度
        support_keywords = ["是", "为", "原因", "导致", "因为"]
        for kw in support_keywords:
            if kw in evidence_text and kw in hypo_text:
                score += 0.1
        
        return min(0.95, max(0.1, score))
    
    def update_with_evidence(
        self,
        query_state: QueryState,
        evidence_id: str
    ):
        """
        使用证据更新QueryState
        
        完整的贝叶斯更新流程
        """
        # 计算似然度
        likelihoods = self.calculate_likelihoods(query_state, evidence_id)
        
        # 执行贝叶斯更新
        query_state.bayesian_update(evidence_id, likelihoods)
        
        # 检查是否有未知可以被解决
        self._check_resolved_unknowns(query_state, evidence_id)
    
    def _check_resolved_unknowns(self, query_state: QueryState, evidence_id: str):
        """检查是否有未知缺口被解决"""
        evidence = query_state.evidence.get(evidence_id)
        if not evidence:
            return
        
        evidence_text = evidence.content.lower()
        
        for unknown_id, unknown in query_state.unknowns.items():
            if unknown.resolved:
                continue
            
            # 简单匹配：证据内容是否回答了未知问题
            question_keywords = set(unknown.question.lower().split())
            evidence_keywords = set(evidence_text.split())
            
            overlap = question_keywords & evidence_keywords
            if question_keywords and len(overlap) / len(question_keywords) > 0.5:
                query_state.resolve_unknown(unknown_id, evidence_id)


class UncertaintyAnalyzer:
    """
    不确定性分析器
    
    判断QueryState的不确定性是否达标
    """
    
    def __init__(self):
        self.uncertainty_threshold = 0.3
        self.entropy_threshold = 0.5
        self.confidence_threshold = 0.85
    
    def analyze(self, query_state: QueryState) -> Dict:
        """
        分析QueryState的不确定性
        
        Returns:
            {
                "should_continue": bool,  # 是否应该继续检索
                "converged": bool,        # 是否已收敛
                "reason": str,            # 原因说明
                "metrics": {              # 各项指标
                    "uncertainty": float,
                    "entropy": float,
                    "confidence": float,
                    "iteration": int
                }
            }
        """
        uncertainty = query_state.get_total_uncertainty()
        entropy = query_state.get_hypothesis_entropy()
        confidence = query_state.get_confidence_score()
        iteration = query_state.iteration_count
        
        result = {
            "should_continue": True,
            "converged": False,
            "reason": "",
            "metrics": {
                "uncertainty": uncertainty,
                "entropy": entropy,
                "confidence": confidence,
                "iteration": iteration
            }
        }
        
        # 检查迭代次数
        if iteration >= query_state.max_iterations:
            result["should_continue"] = False
            result["converged"] = True
            result["reason"] = f"达到最大迭代次数 ({iteration})"
            return result
        
        # 检查不确定性
        if uncertainty < self.uncertainty_threshold and entropy < self.entropy_threshold:
            result["should_continue"] = False
            result["converged"] = True
            result["reason"] = f"不确定性达标 (u={uncertainty:.2f}, e={entropy:.2f})"
            return result
        
        # 检查置信度
        if confidence > self.confidence_threshold and uncertainty < 0.2:
            result["should_continue"] = False
            result["converged"] = True
            result["reason"] = f"高置信度收敛 (c={confidence:.2f})"
            return result
        
        # 继续检索
        result["reason"] = f"需要继续检索 (u={uncertainty:.2f}, e={entropy:.2f}, c={confidence:.2f})"
        return result
