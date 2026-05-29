#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
认知查询引擎 - Cognitive Query Engine
真正的认知级 Query Planner：基于贝叶斯信念更新的认知型 RAG

核心架构（Evidence-based Reasoning）：
Question
    ↓
Cognitive Goal Decomposition（认知目标分解）
    ↓
Hypothesis Generation（生成多个假设）
    ↓
RAG Evidence Retrieval（召回证据）
    ↓
Bayesian Belief Update（更新假设概率）
    ↓
Uncertainty Analysis（分析认知缺口）
    ↓
Need More Evidence? → Yes → Query Planner → NL2SQL/Graph/Vector → New Evidence → Belief Update
    ↓ No
LLM Final Reasoning（最终推理）
    ↓
Answer

核心组件：
1. IntentAnalyzer - 意图分析器
2. CognitiveStateManager - 认知状态管理（核心）
3. HypothesisGenerator - 假设生成器
4. BayesianUpdater - 贝叶斯信念更新器
5. UncertaintyAnalyzer - 不确定性分析器
6. PlanningGraphBuilder - 规划图构建器
7. EvidenceEvaluator - 证据评估器
8. ReasoningEngine - 推理引擎
"""

import json
import math
import re
from typing import List, Dict, Any, Optional, Callable, Set
from enum import Enum
from collections import defaultdict


# ==================== 意图分析器 ====================

class IntentAnalyzer:
    """意图分析器 - 分析用户问题的意图类型、实体和复杂度"""
    
    def __init__(self, llm_callback: Optional[Callable] = None):
        self.llm_callback = llm_callback
        
        # 角色名称列表（用于实体识别）
        self.character_names = [
            "王林", "李慕婉", "藤化元", "柳眉", "许立国", "司徒南",
            "红蝶", "清水仙君", "天运子", "云雀子", "周佚", "婉儿",
            "李倩梅", "姚惜雪", "孙泰", "恒岳派", "朱雀星", "赵国"
        ]
        
        # 意图类型关键词
        self.intent_keywords = {
            "character": ["是谁", "什么人", "人物", "角色", "介绍", "身份"],
            "relationship": ["关系", "什么关系", "和谁", "认识", "仇人", "朋友", "恋人"],
            "event": ["事件", "发生了什么", "剧情", "故事", "经过", "结局"],
            "power": ["修为", "境界", "实力", "等级", "战力", "道果"],
            "reason": ["为什么", "原因", "为何", "为何会", "怎么会", "缘由"],
            "timeline": ["时间线", "什么时候", "第几章", "章节", "先后"],
            "location": ["在哪里", "地点", "位置", "来自", "故乡"],
            "item": ["法宝", "武器", "宝物", "神器", "物品"],
            "cultivation": ["修炼", "闭关", "突破", "功法", "法术"],
            "emotion": ["为什么", "冷漠", "无情", "感情", "心境"],
            "chat": ["你好", "在吗", "聊天", "谈谈", "说说"],
        }
    
    def analyze(self, question: str, context: Optional[Dict] = None) -> Dict:
        """分析用户问题的意图"""
        intent_result = {
            "query_type": "unknown",
            "entities": {
                "characters": [],
                "artifacts": [],
                "realms": [],
                "skills": []
            },
            "complexity": "simple",
            "requires_multihop": False,
            "intent_description": ""
        }
        
        # 1. 识别实体
        intent_result["entities"]["characters"] = self._extract_characters(question)
        
        # 2. 识别意图类型
        intent_result["query_type"] = self._detect_intent(question)
        
        # 3. 判断复杂度
        intent_result["complexity"], intent_result["requires_multihop"] = self._analyze_complexity(question)
        
        # 4. 生成意图描述
        intent_result["intent_description"] = self._generate_intent_description(intent_result)
        
        return intent_result
    
    def _extract_characters(self, question: str) -> List[str]:
        """从问题中提取角色名称"""
        characters = []
        for name in self.character_names:
            if name in question:
                characters.append(name)
        return list(set(characters))
    
    def _detect_intent(self, question: str) -> str:
        """检测意图类型"""
        for intent_type, keywords in self.intent_keywords.items():
            for keyword in keywords:
                if keyword in question:
                    return intent_type
        return "unknown"
    
    def _analyze_complexity(self, question: str) -> tuple:
        """分析问题复杂度"""
        complexity = "simple"
        requires_multihop = False
        
        # 检测多跳推理关键词
        multihop_keywords = ["为什么", "原因", "影响", "导致", "关系", "如何", "过程"]
        
        # 检测问题长度
        if len(question) > 30:
            complexity = "medium"
        
        # 检测多实体问题
        entities = self._extract_characters(question)
        if len(entities) >= 2:
            complexity = "complex"
            requires_multihop = True
        
        # 检测因果/推理关键词
        for keyword in multihop_keywords:
            if keyword in question:
                complexity = "causal"
                requires_multihop = True
                break
        
        return complexity, requires_multihop
    
    def _generate_intent_description(self, intent_result: Dict) -> str:
        """生成意图描述"""
        type_descriptions = {
            "character": "查询角色信息",
            "relationship": "查询人物关系",
            "event": "查询事件剧情",
            "power": "查询修为境界",
            "reason": "查询原因因果",
            "timeline": "查询时间线",
            "location": "查询地点",
            "item": "查询物品法宝",
            "cultivation": "查询修炼相关",
            "emotion": "查询情感心境",
            "chat": "闲聊对话",
            "unknown": "未知意图"
        }
        
        description = type_descriptions.get(intent_result["query_type"], "未知意图")
        characters = intent_result["entities"]["characters"]
        
        if characters:
            description += f"，涉及角色: {', '.join(characters)}"
        
        return description


# ==================== 认知状态定义 ====================

class Belief:
    """信念节点 - 表示系统对某个事实的认知"""
    
    def __init__(self, fact_id: str, content: str, confidence: float = 0.0, 
                 sources: List[str] = None, timestamp: float = None):
        self.fact_id = fact_id
        self.content = content
        self.confidence = confidence  # 0-1
        self.sources = sources or []
        self.timestamp = timestamp
        self.supporting_evidence = []
        self.contradicting_evidence = []
    
    def update_confidence(self, delta: float):
        """更新置信度"""
        self.confidence = max(0.0, min(1.0, self.confidence + delta))
    
    def add_supporting_evidence(self, evidence_id: str):
        """添加支持证据"""
        if evidence_id not in self.supporting_evidence:
            self.supporting_evidence.append(evidence_id)
    
    def add_contradicting_evidence(self, evidence_id: str):
        """添加矛盾证据"""
        if evidence_id not in self.contradicting_evidence:
            self.contradicting_evidence.append(evidence_id)
    
    def to_dict(self):
        return {
            "fact_id": self.fact_id,
            "content": self.content,
            "confidence": self.confidence,
            "sources": self.sources,
            "supporting_evidence": self.supporting_evidence,
            "contradicting_evidence": self.contradicting_evidence
        }


class HypothesisStatus(Enum):
    """假设状态"""
    PENDING = "pending"
    CONFIRMED = "confirmed"
    REJECTED = "rejected"
    IN_PROGRESS = "in_progress"


class Hypothesis:
    """假设节点 - 表示对未知问题的推测
    
    核心区别：使用贝叶斯概率更新，而不是简单的置信度delta
    """
    
    def __init__(self, hypo_id: str, description: str, prior_prob: float = 0.0,
                 supporting_facts: List[str] = None, contradicting_facts: List[str] = None,
                 required_evidence: List[str] = None):
        self.hypo_id = hypo_id
        self.description = description
        self.prior_prob = prior_prob  # 先验概率
        self.posterior_prob = prior_prob  # 后验概率（贝叶斯更新后）
        self.supporting_facts = supporting_facts or []
        self.contradicting_facts = contradicting_facts or []
        self.required_evidence = required_evidence or []
        self.status = HypothesisStatus.PENDING
        self.evidence_collected = []
        self.likelihoods = {}  # 存储每个证据的似然度 P(E|H)
    
    def update_posterior(self, new_prob: float):
        """更新后验概率"""
        self.posterior_prob = max(0.0, min(1.0, new_prob))
        # 根据后验概率自动更新状态
        if self.posterior_prob >= 0.8:
            self.status = HypothesisStatus.CONFIRMED
        elif self.posterior_prob <= 0.1:
            self.status = HypothesisStatus.REJECTED
    
    def add_evidence(self, evidence_id: str, likelihood: float = 0.5, supports: bool = True):
        """添加证据及似然度"""
        if evidence_id not in self.evidence_collected:
            self.evidence_collected.append(evidence_id)
            self.likelihoods[evidence_id] = likelihood
            if supports:
                if evidence_id not in self.supporting_facts:
                    self.supporting_facts.append(evidence_id)
            else:
                if evidence_id not in self.contradicting_facts:
                    self.contradicting_facts.append(evidence_id)
    
    def is_verified(self) -> bool:
        """判断假设是否已验证"""
        return self.status in [HypothesisStatus.CONFIRMED, HypothesisStatus.REJECTED]
    
    def reset_posterior(self):
        """重置后验概率为先验"""
        self.posterior_prob = self.prior_prob
    
    def to_dict(self):
        return {
            "hypo_id": self.hypo_id,
            "description": self.description,
            "prior_prob": self.prior_prob,
            "posterior_prob": self.posterior_prob,
            "status": self.status.value,
            "supporting_facts": self.supporting_facts,
            "contradicting_facts": self.contradicting_facts,
            "required_evidence": self.required_evidence,
            "evidence_collected": self.evidence_collected
        }


class Unknown:
    """未知节点 - 表示需要解决的认知缺口"""
    
    def __init__(self, unknown_id: str, question: str, importance: float = 1.0,
                 related_hypotheses: List[str] = None, resolved: bool = False,
                 resolved_by: str = None):
        self.unknown_id = unknown_id
        self.question = question
        self.importance = importance  # 0-1
        self.related_hypotheses = related_hypotheses or []
        self.resolved = resolved
        self.resolved_by = resolved_by
        self.attempt_count = 0
    
    def mark_resolved(self, evidence_id: str):
        """标记为已解决"""
        self.resolved = True
        self.resolved_by = evidence_id
    
    def increment_attempt(self):
        """增加尝试次数"""
        self.attempt_count += 1
    
    def to_dict(self):
        return {
            "unknown_id": self.unknown_id,
            "question": self.question,
            "importance": self.importance,
            "resolved": self.resolved,
            "resolved_by": self.resolved_by,
            "related_hypotheses": self.related_hypotheses,
            "attempt_count": self.attempt_count
        }


class ContradictionResolution(Enum):
    """矛盾解决方式"""
    NONE = "none"
    DISCARD_FIRST = "discard_first"
    DISCARD_SECOND = "discard_second"
    MERGE = "merge"
    INCONCLUSIVE = "inconclusive"


class Contradiction:
    """矛盾节点 - 表示认知冲突"""
    
    def __init__(self, contra_id: str, belief1_id: str, belief2_id: str,
                 severity: float = 1.0, resolved: bool = False, resolution: str = None):
        self.contra_id = contra_id
        self.belief1_id = belief1_id
        self.belief2_id = belief2_id
        self.severity = severity  # 0-1
        self.resolved = resolved
        self.resolution = resolution
        self.analysis = None
    
    def resolve(self, method: ContradictionResolution, analysis: str = None):
        """解决矛盾"""
        self.resolved = True
        self.resolution = method.value
        self.analysis = analysis
    
    def to_dict(self):
        return {
            "contra_id": self.contra_id,
            "belief1_id": self.belief1_id,
            "belief2_id": self.belief2_id,
            "severity": self.severity,
            "resolved": self.resolved,
            "resolution": self.resolution,
            "analysis": self.analysis
        }


class Evidence:
    """证据节点 - 表示收集到的证据"""
    
    def __init__(self, evidence_id: str, content: str, source: str, 
                 confidence: float = 0.8, timestamp: float = None):
        self.evidence_id = evidence_id
        self.content = content
        self.source = source  # sql, vector, graph, memory, timeline
        self.confidence = confidence
        self.timestamp = timestamp
        self.beliefs_supported = []
        self.beliefs_contradicted = []
    
    def supports_belief(self, belief_id: str):
        """标记支持某个信念"""
        if belief_id not in self.beliefs_supported:
            self.beliefs_supported.append(belief_id)
    
    def contradicts_belief(self, belief_id: str):
        """标记与某个信念矛盾"""
        if belief_id not in self.beliefs_contradicted:
            self.beliefs_contradicted.append(belief_id)
    
    def to_dict(self):
        return {
            "evidence_id": self.evidence_id,
            "content": self.content,
            "source": self.source,
            "confidence": self.confidence,
            "beliefs_supported": self.beliefs_supported,
            "beliefs_contradicted": self.beliefs_contradicted
        }


class CognitiveState:
    """认知状态 - 表示系统当前的认知全貌
    
    核心概念：
    - beliefs: 已知事实（信念）
    - hypotheses: 假设（带贝叶斯概率）
    - unknowns: 未知（认知缺口）
    - contradictions: 矛盾（认知冲突）
    - evidence: 证据链
    
    Planner目标：减少不确定性（消除unknown，收敛假设概率分布）
    """
    
    def __init__(self):
        self.beliefs: Dict[str, Belief] = {}  # 已知事实（信念）
        self.hypotheses: Dict[str, Hypothesis] = {}  # 假设（带贝叶斯概率）
        self.unknowns: Dict[str, Unknown] = {}  # 未知（认知缺口）
        self.contradictions: Dict[str, Contradiction] = {}  # 矛盾
        self.evidence: Dict[str, Evidence] = {}  # 证据链
        self.world_state: Dict[str, Any] = {}  # 世界状态
        self.memory: List[Dict] = []  # 短期记忆
    
    def add_belief(self, fact_id: str, content: str, confidence: float, sources: List[str] = None):
        """添加或更新信念"""
        if fact_id in self.beliefs:
            existing = self.beliefs[fact_id]
            if confidence > existing.confidence:
                self.beliefs[fact_id].confidence = confidence
            if sources:
                for src in sources:
                    if src not in self.beliefs[fact_id].sources:
                        self.beliefs[fact_id].sources.append(src)
        else:
            self.beliefs[fact_id] = Belief(fact_id, content, confidence, sources)
    
    def add_hypothesis(self, hypo_id: str, description: str, prior_prob: float = 0.0,
                       required_evidence: List[str] = None):
        """添加假设"""
        if hypo_id not in self.hypotheses:
            self.hypotheses[hypo_id] = Hypothesis(hypo_id, description, prior_prob, [], [], required_evidence)
    
    def initialize_hypothesis_priors(self):
        """初始化所有假设的先验概率（均匀分布）"""
        if self.hypotheses:
            num_hypotheses = len(self.hypotheses)
            for hypo in self.hypotheses.values():
                hypo.prior_prob = 1.0 / num_hypotheses
                hypo.posterior_prob = 1.0 / num_hypotheses
    
    def add_unknown(self, unknown_id: str, question: str, importance: float = 1.0,
                    related_hypotheses: List[str] = None):
        """添加未知"""
        if unknown_id not in self.unknowns:
            self.unknowns[unknown_id] = Unknown(unknown_id, question, importance, related_hypotheses)
    
    def add_evidence(self, evidence_id: str, content: str, source: str, confidence: float = 0.8):
        """添加证据"""
        if evidence_id not in self.evidence:
            self.evidence[evidence_id] = Evidence(evidence_id, content, source, confidence)
    
    def add_contradiction(self, contra_id: str, belief1_id: str, belief2_id: str, severity: float = 1.0):
        """添加矛盾"""
        if contra_id not in self.contradictions:
            self.contradictions[contra_id] = Contradiction(contra_id, belief1_id, belief2_id, severity)
    
    def get_total_uncertainty(self) -> float:
        """计算整体不确定性 - 未解决的unknown比例"""
        if not self.unknowns:
            return 0.0
        unresolved = sum(1 for u in self.unknowns.values() if not u.resolved)
        return unresolved / len(self.unknowns)
    
    def get_hypothesis_entropy(self) -> float:
        """计算假设分布的信息熵（衡量不确定性）"""
        if not self.hypotheses:
            return 0.0
        
        probs = [h.posterior_prob for h in self.hypotheses.values()]
        total = sum(probs)
        
        if total == 0:
            return 1.0  # 完全不确定
        
        entropy = 0.0
        for p in probs:
            if p > 0:
                entropy -= p * math.log(p)
        
        max_entropy = math.log(len(self.hypotheses)) if len(self.hypotheses) > 0 else 0
        return entropy / max_entropy if max_entropy > 0 else 0.0
    
    def get_most_likely_hypothesis(self) -> Optional[Hypothesis]:
        """获取最可能的假设"""
        if not self.hypotheses:
            return None
        return max(self.hypotheses.values(), key=lambda h: h.posterior_prob)
    
    def get_conflicting_hypotheses(self, threshold: float = 0.15) -> List[Hypothesis]:
        """获取冲突的假设（概率差距小于阈值）"""
        if len(self.hypotheses) < 2:
            return []
        
        sorted_hypotheses = sorted(self.hypotheses.values(), key=lambda h: -h.posterior_prob)
        if len(sorted_hypotheses) >= 2:
            top1, top2 = sorted_hypotheses[:2]
            if abs(top1.posterior_prob - top2.posterior_prob) < threshold:
                return [top1, top2]
        return []
    
    def get_critical_unknowns(self) -> List[Unknown]:
        """获取关键未知（未解决且重要性高）"""
        return [u for u in self.unknowns.values() if not u.resolved and u.importance >= 0.7]
    
    def get_pending_hypotheses(self) -> List[Hypothesis]:
        """获取待验证的假设"""
        return [h for h in self.hypotheses.values() if h.status == HypothesisStatus.PENDING]
    
    def has_unresolved_contradictions(self) -> bool:
        """检查是否有未解决的矛盾"""
        return any(not c.resolved for c in self.contradictions.values())
    
    def detect_contradictions(self):
        """检测信念之间的矛盾"""
        belief_list = list(self.beliefs.values())
        
        for i, belief1 in enumerate(belief_list):
            for j in range(i + 1, len(belief_list)):
                belief2 = belief_list[j]
                if self._are_contradictory(belief1, belief2):
                    contra_id = f"contra_{belief1.fact_id}_{belief2.fact_id}"
                    self.add_contradiction(contra_id, belief1.fact_id, belief2.fact_id, severity=0.8)
    
    def _are_contradictory(self, belief1: Belief, belief2: Belief) -> bool:
        """判断两个信念是否矛盾"""
        content1 = belief1.content.lower()
        content2 = belief2.content.lower()
        
        # 检测明显矛盾的关键词
        contradiction_pairs = [
            ("死亡", "活着"),
            ("冷漠", "深情"),
            ("敌对", "友好"),
            ("背叛", "忠诚"),
            ("善", "恶")
        ]
        
        for positive, negative in contradiction_pairs:
            has_positive1 = positive in content1
            has_negative1 = negative in content1
            has_positive2 = positive in content2
            has_negative2 = negative in content2
            
            if (has_positive1 and has_negative2) or (has_negative1 and has_positive2):
                return True
        
        return False
    
    def to_dict(self):
        return {
            "beliefs": {k: v.to_dict() for k, v in self.beliefs.items()},
            "hypotheses": {k: v.to_dict() for k, v in self.hypotheses.items()},
            "unknowns": {k: v.to_dict() for k, v in self.unknowns.items()},
            "contradictions": {k: v.to_dict() for k, v in self.contradictions.items()},
            "evidence": {k: v.to_dict() for k, v in self.evidence.items()},
            "total_uncertainty": self.get_total_uncertainty(),
            "hypothesis_entropy": self.get_hypothesis_entropy(),
            "has_unresolved_contradictions": self.has_unresolved_contradictions()
        }


# ==================== 认知目标定义 ====================

class GoalType(Enum):
    """目标类型"""
    RETRIEVAL = "retrieval"      # 检索信息
    ANALYSIS = "analysis"        # 分析
    REASONING = "reasoning"      # 推理
    VERIFICATION = "verification" # 验证假设
    CONTRADICTION_RESOLUTION = "contradiction_resolution"  # 矛盾解决


class CognitiveGoal:
    """认知目标 - 以减少不确定性为目的
    
    核心区别：
    - 不是"任务拆分"，而是"缩小认知不确定性"
    - 目标是消除unknown，收敛假设概率分布
    """
    
    def __init__(self, goal_id: str, goal_type: GoalType, description: str,
                 target_unknown: str = None, target_hypothesis: str = None,
                 target_contradiction: str = None,
                 tools: List[str] = None, dependencies: List[str] = None,
                 priority: float = 1.0, uncertainty_reduction: float = 0.0):
        self.goal_id = goal_id
        self.goal_type = goal_type
        self.description = description
        self.target_unknown = target_unknown
        self.target_hypothesis = target_hypothesis
        self.target_contradiction = target_contradiction
        self.tools = tools or []
        self.dependencies = dependencies or []
        self.priority = priority
        self.uncertainty_reduction = uncertainty_reduction
        self.status = "pending"
        self.result = None
        self.evidence_collected = []
        self.actual_uncertainty_reduction = 0.0
    
    def mark_completed(self, result=None, evidence=None):
        """标记完成"""
        self.status = "completed"
        self.result = result
        if evidence:
            self.evidence_collected.extend(evidence)
    
    def mark_failed(self):
        """标记失败"""
        self.status = "failed"
    
    def is_ready(self, completed_goals: Set[str]) -> bool:
        """判断是否就绪"""
        return all(dep in completed_goals for dep in self.dependencies)
    
    def to_dict(self):
        return {
            "goal_id": self.goal_id,
            "goal_type": self.goal_type.value,
            "description": self.description,
            "target_unknown": self.target_unknown,
            "target_hypothesis": self.target_hypothesis,
            "target_contradiction": self.target_contradiction,
            "tools": self.tools,
            "dependencies": self.dependencies,
            "priority": self.priority,
            "status": self.status,
            "uncertainty_reduction": self.uncertainty_reduction
        }


class PlanningGraph:
    """规划图 - 动态推理DAG"""
    
    def __init__(self):
        self.goals: Dict[str, CognitiveGoal] = {}
        self.edges: Dict[str, List[str]] = {}
        self.root_goal: str = None
        self.execution_history: List[Dict] = []
    
    def add_goal(self, goal: CognitiveGoal):
        """添加目标到图"""
        self.goals[goal.goal_id] = goal
        if goal.dependencies:
            for dep in goal.dependencies:
                if dep not in self.edges:
                    self.edges[dep] = []
                self.edges[dep].append(goal.goal_id)
    
    def get_ready_goals(self) -> List[str]:
        """获取可执行的目标"""
        completed = {gid for gid, g in self.goals.items() if g.status == "completed"}
        ready = []
        for goal_id, goal in self.goals.items():
            if goal.status == "pending" and goal.is_ready(completed):
                ready.append(goal_id)
        ready.sort(key=lambda gid: -self.goals[gid].priority)
        return ready
    
    def mark_completed(self, goal_id: str, result=None, evidence=None):
        """标记目标完成"""
        if goal_id in self.goals:
            self.goals[goal_id].mark_completed(result, evidence)
            self.execution_history.append({
                "goal_id": goal_id,
                "status": "completed",
                "result": result
            })
    
    def mark_failed(self, goal_id: str):
        """标记目标失败"""
        if goal_id in self.goals:
            self.goals[goal_id].mark_failed()
            self.execution_history.append({
                "goal_id": goal_id,
                "status": "failed"
            })
    
    def mark_in_progress(self, goal_id: str):
        """标记目标执行中"""
        if goal_id in self.goals:
            self.goals[goal_id].status = "in_progress"
    
    def is_complete(self) -> bool:
        """判断规划是否完成"""
        return all(g.status in ["completed", "failed"] for g in self.goals.values())
    
    def to_dict(self):
        return {
            "root_goal": self.root_goal,
            "goals": {k: v.to_dict() for k, v in self.goals.items()},
            "edges": self.edges,
            "execution_history": self.execution_history,
            "is_complete": self.is_complete()
        }


# ==================== 贝叶斯信念更新器（核心） ====================

class BayesianUpdater:
    """贝叶斯信念更新器 - 使用贝叶斯定理更新假设概率
    
    核心公式：
    P(H|E) = P(E|H) * P(H) / P(E)
    
    其中：
    - P(H): 假设H的先验概率
    - P(E|H): 似然度（假设H成立时观察到证据E的概率）
    - P(E): 证据E的边际概率
    - P(H|E): 假设H的后验概率
    
    对于多个证据，使用链式更新：
    P(H|E1,E2,...En) ∝ P(E1|H) * P(E2|H) * ... * P(En|H) * P(H)
    """
    
    def __init__(self, llm_callback: Callable = None):
        self.llm_callback = llm_callback
        self.default_likelihood = 0.7  # 默认似然度
        self.default_contradiction_likelihood = 0.1  # 默认矛盾证据似然度
    
    def update_all_hypotheses(self, evidence: Evidence, state: CognitiveState):
        """根据证据更新所有假设的后验概率"""
        if not state.hypotheses:
            return {}
        
        updates = {}
        
        # 计算每个假设的似然度 P(E|H)
        likelihoods = self._calculate_likelihoods(evidence, state)
        
        # 使用贝叶斯定理更新每个假设的后验概率
        for hypo_id, hypo in state.hypotheses.items():
            likelihood = likelihoods.get(hypo_id, 0.5)
            
            # 贝叶斯更新
            new_posterior = self._bayesian_update(
                prior=hypo.posterior_prob,
                likelihood=likelihood,
                evidence_confidence=evidence.confidence
            )
            
            # 记录更新
            delta = new_posterior - hypo.posterior_prob
            updates[hypo_id] = {
                "old_prob": hypo.posterior_prob,
                "new_prob": new_posterior,
                "delta": delta,
                "likelihood": likelihood
            }
            
            # 更新假设
            hypo.update_posterior(new_posterior)
            hypo.add_evidence(evidence.evidence_id, likelihood, likelihood > 0.5)
        
        # 归一化所有假设的概率（确保总和为1）
        self._normalize_probabilities(state)
        
        return updates
    
    def _calculate_likelihoods(self, evidence: Evidence, state: CognitiveState) -> Dict[str, float]:
        """计算每个假设的似然度 P(E|H)"""
        likelihoods = {}
        
        for hypo_id, hypo in state.hypotheses.items():
            likelihood = self._calculate_single_likelihood(hypo, evidence)
            likelihoods[hypo_id] = likelihood
        
        return likelihoods
    
    def _calculate_single_likelihood(self, hypo: Hypothesis, evidence: Evidence) -> float:
        """计算单个假设的似然度"""
        content = evidence.content
        
        # 基于规则的似然度计算
        # 如果证据内容与假设描述高度相关，似然度高
        
        # 情感创伤假设
        if "hypo_trauma" in hypo.hypo_id:
            if "李慕婉" in content and ("死亡" in content or "陨落" in content):
                return 0.9
            elif "心碎" in content or "痛苦" in content or "创伤" in content:
                return 0.7
            return 0.3
        
        # 杀戮钝化假设
        elif "hypo_killing" in hypo.hypo_id:
            if "战斗" in content or "杀戮" in content or "征战" in content:
                return 0.8
            elif "无情" in content or "冷漠" in content:
                return 0.6
            return 0.25
        
        # 孤独封闭假设
        elif "hypo_loneliness" in hypo.hypo_id:
            if "孤独" in content or "独处" in content or "一人" in content:
                return 0.85
            elif "寂寞" in content:
                return 0.65
            return 0.2
        
        # 复仇异化假设
        elif "hypo_revenge" in hypo.hypo_id:
            if "复仇" in content or "报仇" in content or "执念" in content:
                return 0.85
            elif "恩怨" in content:
                return 0.6
            return 0.25
        
        # 机缘突破假设
        elif "hypo_opportunity" in hypo.hypo_id:
            if "奇遇" in content or "传承" in content or "宝物" in content:
                return 0.85
            return 0.2
        
        # 刻苦修炼假设
        elif "hypo_hardwork" in hypo.hypo_id:
            if "修炼" in content or "努力" in content or "苦修" in content:
                return 0.8
            return 0.2
        
        # 逆境磨砺假设
        elif "hypo_adversity" in hypo.hypo_id:
            if "绝境" in content or "生死" in content or "突破" in content:
                return 0.85
            return 0.2
        
        # 默认似然度
        return 0.5
    
    def _bayesian_update(self, prior: float, likelihood: float, evidence_confidence: float) -> float:
        """执行贝叶斯更新
        
        P(H|E) = P(E|H) * P(H) / P(E)
        
        简化计算：使用优势比 (Odds) 形式避免计算 P(E)
        """
        # 确保概率在有效范围内
        prior = max(0.001, min(0.999, prior))
        likelihood = max(0.01, min(0.99, likelihood))
        
        # 使用优势比更新
        # O(H|E) = O(H) * P(E|H) / P(E|¬H)
        
        # 计算先验优势比
        prior_odds = prior / (1 - prior)
        
        # 计算似然比
        # 假设 P(E|¬H) = 0.5（证据与假设无关时的概率）
        likelihood_ratio = likelihood / 0.5
        
        # 更新优势比
        posterior_odds = prior_odds * likelihood_ratio
        
        # 转换回概率
        posterior = posterior_odds / (1 + posterior_odds)
        
        # 根据证据置信度加权
        posterior = prior + (posterior - prior) * evidence_confidence
        
        return posterior
    
    def _normalize_probabilities(self, state: CognitiveState):
        """归一化所有假设的概率，确保总和为1"""
        total = sum(h.posterior_prob for h in state.hypotheses.values())
        
        if total == 0:
            # 如果所有概率都为0，重置为均匀分布
            state.initialize_hypothesis_priors()
            return
        
        # 归一化
        for hypo in state.hypotheses.values():
            hypo.posterior_prob /= total
    
    def reset_all_hypotheses(self, state: CognitiveState):
        """重置所有假设的后验概率为先验"""
        for hypo in state.hypotheses.values():
            hypo.reset_posterior()


# ==================== 认知状态管理器 ====================

class CognitiveStateManager:
    """认知状态管理器 - 管理整个认知状态"""
    
    def __init__(self, llm_callback: Callable = None):
        self.llm_callback = llm_callback
        self.state = CognitiveState()
    
    def initialize_from_question(self, question: str) -> CognitiveState:
        """从问题初始化认知状态"""
        analysis = self._analyze_question(question)
        
        self.state = CognitiveState()
        
        # 设置初始信念
        for fact in analysis.get("known_facts", []):
            self.state.add_belief(
                fact["id"], 
                fact["content"], 
                fact.get("confidence", 0.9),
                fact.get("sources", ["question"])
            )
        
        # 设置初始未知
        for unknown in analysis.get("unknowns", []):
            self.state.add_unknown(
                unknown["id"], 
                unknown["question"], 
                unknown.get("importance", 1.0),
                unknown.get("related_hypotheses", [])
            )
        
        # 设置初始假设
        for hypo in analysis.get("hypotheses", []):
            self.state.add_hypothesis(
                hypo["id"], 
                hypo["description"], 
                0.0,  # 先验概率稍后初始化
                hypo.get("required_evidence", [])
            )
        
        # 初始化假设先验概率（均匀分布）
        self.state.initialize_hypothesis_priors()
        
        return self.state
    
    def _analyze_question(self, question: str) -> Dict:
        """分析问题，提取已知、未知和假设"""
        if self.llm_callback:
            return self._llm_analyze(question)
        else:
            return self._rule_based_analyze(question)
    
    def _llm_analyze(self, question: str) -> Dict:
        """使用LLM进行深度认知分析"""
        prompt = f"""
你是一个认知分析专家。请深度分析以下问题，提取已知事实、未知和假设。

问题：{question}

输出JSON格式：
{{
    "known_facts": [
        {{"id": "fact1", "content": "问题中明确提到的事实", "confidence": 0.9}}
    ],
    "unknowns": [
        {{"id": "unknown1", "question": "需要解答的认知缺口", "importance": 1.0}}
    ],
    "hypotheses": [
        {{"id": "hypo1", "description": "可能的解释/假设"}}
    ]
}}
"""
        result = self.llm_callback("认知分析专家", prompt)
        try:
            return json.loads(result)
        except:
            return self._rule_based_analyze(question)
    
    def _rule_based_analyze(self, question: str) -> Dict:
        """基于规则的问题分析"""
        known_facts = []
        unknowns = []
        hypotheses = []
        
        characters = ["王林", "李慕婉", "柳眉", "司徒南", "藤化元", "周佚", "许立国", "红蝶"]
        sects = ["朱雀星", "恒岳派", "楚国", "仙遗族", "界外"]
        
        found_chars = [c for c in characters if c in question]
        found_sects = [s for s in sects if s in question]
        
        # 已知事实
        for char in found_chars:
            known_facts.append({
                "id": f"fact_char_{char}",
                "content": f"{char}是《仙逆》中的角色",
                "confidence": 1.0
            })
        
        for sect in found_sects:
            known_facts.append({
                "id": f"fact_sect_{sect}",
                "content": f"{sect}是《仙逆》中的势力/地点",
                "confidence": 1.0
            })
        
        # 认知缺口
        if "为什么" in question:
            unknowns.extend([
                {"id": "unknown_cause", "question": "导致该现象的根本原因是什么？", "importance": 1.0},
                {"id": "unknown_evidence", "question": "有哪些证据支持各种可能的原因？", "importance": 0.9},
                {"id": "unknown_timeline", "question": "该现象发生的时间线和关键节点是什么？", "importance": 0.8}
            ])
            
            # 假设生成
            if "冷漠" in question or "冷淡" in question:
                hypotheses.extend([
                    {"id": "hypo_trauma", "description": "长期情感创伤导致冷漠"},
                    {"id": "hypo_killing", "description": "长期杀戮导致情感钝化"},
                    {"id": "hypo_loneliness", "description": "长期孤独导致人格封闭"},
                    {"id": "hypo_revenge", "description": "长期复仇执念导致人格异化"},
                    {"id": "hypo_cultivation", "description": "修仙境界提升导致情感淡漠"}
                ])
            
            elif "变强" in question or "实力" in question:
                hypotheses.extend([
                    {"id": "hypo_opportunity", "description": "获得机缘突破"},
                    {"id": "hypo_hardwork", "description": "刻苦修炼"},
                    {"id": "hypo_adversity", "description": "逆境磨砺"},
                    {"id": "hypo_reincarnation", "description": "轮回转世带来的底蕴"}
                ])
        
        elif "关系" in question or "和" in question:
            unknowns.extend([
                {"id": "unknown_relation", "question": "角色之间的关系是什么？", "importance": 1.0},
                {"id": "unknown_relation_history", "question": "他们关系的发展历程是怎样的？", "importance": 0.8}
            ])
            
            if len(found_chars) >= 2:
                hypotheses.extend([
                    {"id": "hypo_lover", "description": "恋人关系"},
                    {"id": "hypo_enemy", "description": "敌对关系"},
                    {"id": "hypo_master", "description": "师徒关系"},
                    {"id": "hypo_friend", "description": "朋友关系"}
                ])
        
        elif "战斗" in question or "杀" in question:
            unknowns.extend([
                {"id": "unknown_combat", "question": "战斗的具体情况是什么？", "importance": 1.0},
                {"id": "unknown_motive", "question": "战斗的动机和原因是什么？", "importance": 0.9}
            ])
        
        return {
            "known_facts": known_facts,
            "unknowns": unknowns,
            "hypotheses": hypotheses
        }


# ==================== 假设生成器 ====================

class HypothesisGenerator:
    """假设生成器 - 生成和管理假设"""
    
    def __init__(self, llm_callback: Callable = None):
        self.llm_callback = llm_callback
    
    def generate_hypotheses(self, question: str, known_facts: List[Dict]) -> List[Dict]:
        """生成假设"""
        if self.llm_callback:
            return self._llm_generate(question, known_facts)
        else:
            return self._rule_based_generate(question, known_facts)
    
    def _llm_generate(self, question: str, known_facts: List[Dict]) -> List[Dict]:
        """使用LLM生成深度假设"""
        facts_text = "\n".join([f"- {f['content']}" for f in known_facts])
        prompt = f"""
基于以下已知事实，为问题生成可能的假设。

已知事实：
{facts_text}

问题：{question}

请输出JSON格式的假设列表：
[
    {{"id": "hypo1", "description": "假设描述"}}
]
"""
        result = self.llm_callback("假设生成专家", prompt)
        try:
            return json.loads(result)
        except:
            return self._rule_based_generate(question, known_facts)
    
    def _rule_based_generate(self, question: str, known_facts: List[Dict]) -> List[Dict]:
        """基于规则生成假设"""
        hypotheses = []
        
        if "为什么" in question:
            if "冷漠" in question or "冷淡" in question:
                hypotheses.extend([
                    {"id": "hypo_trauma", "description": "长期情感创伤导致冷漠"},
                    {"id": "hypo_killing", "description": "长期杀戮导致情感钝化"},
                    {"id": "hypo_loneliness", "description": "长期孤独导致人格封闭"},
                    {"id": "hypo_revenge", "description": "长期复仇执念导致人格异化"},
                    {"id": "hypo_cultivation", "description": "修仙境界提升导致情感淡漠"}
                ])
            
            elif "变强" in question or "实力" in question:
                hypotheses.extend([
                    {"id": "hypo_opportunity", "description": "获得机缘突破"},
                    {"id": "hypo_hardwork", "description": "刻苦修炼"},
                    {"id": "hypo_adversity", "description": "逆境磨砺"},
                    {"id": "hypo_reincarnation", "description": "轮回转世带来的底蕴"}
                ])
        
        elif "关系" in question and len(known_facts) >= 2:
            hypotheses.extend([
                {"id": "hypo_lover", "description": "恋人关系"},
                {"id": "hypo_enemy", "description": "敌对关系"},
                {"id": "hypo_master", "description": "师徒关系"},
                {"id": "hypo_friend", "description": "朋友关系"}
            ])
        
        return hypotheses


# ==================== 不确定性分析器 ====================

class UncertaintyAnalyzer:
    """不确定性分析器 - 分析和量化认知不确定性"""
    
    def __init__(self):
        pass
    
    def analyze(self, state: CognitiveState) -> Dict:
        """分析认知状态的不确定性"""
        analysis = {
            "total_uncertainty": state.get_total_uncertainty(),
            "hypothesis_entropy": state.get_hypothesis_entropy(),
            "unknown_count": len([u for u in state.unknowns.values() if not u.resolved]),
            "critical_unknowns": [],
            "conflicting_hypotheses": [],
            "contradiction_count": len([c for c in state.contradictions.values() if not c.resolved]),
            "evidence_gap": self._calculate_evidence_gap(state)
        }
        
        # 识别关键未知
        for unknown in state.unknowns.values():
            if not unknown.resolved and unknown.importance >= 0.7:
                analysis["critical_unknowns"].append(unknown.to_dict())
        
        # 识别冲突的假设
        conflicting = state.get_conflicting_hypotheses(threshold=0.15)
        analysis["conflicting_hypotheses"] = [h.to_dict() for h in conflicting]
        
        return analysis
    
    def prioritize_unknowns(self, state: CognitiveState) -> List[str]:
        """对未知进行优先级排序"""
        unresolved = [u for u in state.unknowns.values() if not u.resolved]
        sorted_unknowns = sorted(unresolved, key=lambda x: (-x.importance, -len(x.related_hypotheses), x.attempt_count))
        return [u.unknown_id for u in sorted_unknowns]
    
    def _calculate_evidence_gap(self, state: CognitiveState) -> float:
        """计算证据缺口"""
        total_required = 0
        total_collected = 0
        
        for hypo in state.hypotheses.values():
            total_required += len(hypo.required_evidence)
            total_collected += len(hypo.evidence_collected)
        
        if total_required == 0:
            return 0.0
        
        return max(0.0, (total_required - total_collected) / total_required)
    
    def need_more_evidence(self, state: CognitiveState) -> bool:
        """判断是否需要更多证据"""
        analysis = self.analyze(state)
        
        # 如果假设熵太高（不确定性大），需要更多证据
        if analysis["hypothesis_entropy"] > 0.5:
            return True
        
        # 如果有冲突的假设，需要更多证据
        if analysis["conflicting_hypotheses"]:
            return True
        
        # 如果关键未知未解决，需要更多证据
        if analysis["critical_unknowns"]:
            return True
        
        return False


# ==================== 规划图构建器 ====================

class PlanningGraphBuilder:
    """规划图构建器 - 基于认知状态构建规划图"""
    
    def __init__(self, llm_callback: Callable = None):
        self.llm_callback = llm_callback
    
    def build(self, state: CognitiveState) -> PlanningGraph:
        """基于认知状态构建规划图"""
        graph = PlanningGraph()
        goal_id_counter = 1
        goals = []
        
        pending_unknowns = [u for u in state.unknowns.values() if not u.resolved]
        pending_hypotheses = [h for h in state.hypotheses.values() if h.status == HypothesisStatus.PENDING]
        pending_contradictions = [c for c in state.contradictions.values() if not c.resolved]
        
        # 1. 为每个未知创建检索目标
        for unknown in pending_unknowns:
            goals.append({
                "goal_id": f"goal_{goal_id_counter}",
                "goal_type": GoalType.RETRIEVAL,
                "description": f"解答未知: {unknown.question}",
                "target_unknown": unknown.unknown_id,
                "tools": self._select_tools(unknown.question),
                "dependencies": [],
                "priority": unknown.importance,
                "uncertainty_reduction": unknown.importance * 0.3
            })
            goal_id_counter += 1
        
        # 2. 为冲突假设创建验证目标
        conflicting_hypotheses = state.get_conflicting_hypotheses(threshold=0.15)
        for hypo in conflicting_hypotheses:
            goals.append({
                "goal_id": f"goal_{goal_id_counter}",
                "goal_type": GoalType.VERIFICATION,
                "description": f"验证冲突假设: {hypo.description}",
                "target_hypothesis": hypo.hypo_id,
                "tools": ["vector", "sql"],
                "dependencies": [],
                "priority": 0.9,
                "uncertainty_reduction": 0.3
            })
            goal_id_counter += 1
        
        # 3. 为矛盾创建解决目标
        for contra in pending_contradictions:
            goals.append({
                "goal_id": f"goal_{goal_id_counter}",
                "goal_type": GoalType.CONTRADICTION_RESOLUTION,
                "description": f"解决矛盾: {contra.contra_id}",
                "target_contradiction": contra.contra_id,
                "tools": ["vector", "memory"],
                "dependencies": [],
                "priority": 0.95,
                "uncertainty_reduction": 0.25
            })
            goal_id_counter += 1
        
        # 4. 添加推理目标
        reasoning_deps = [f"goal_{i}" for i in range(1, goal_id_counter)]
        goals.append({
            "goal_id": f"goal_{goal_id_counter}",
            "goal_type": GoalType.REASONING,
            "description": "综合所有证据进行因果推理，生成最终答案",
            "tools": ["vector", "memory", "reasoning"],
            "dependencies": reasoning_deps,
            "priority": 1.0,
            "uncertainty_reduction": 0.3
        })
        
        graph.root_goal = f"goal_{goal_id_counter}"
        
        # 添加到图
        for goal_data in goals:
            goal = CognitiveGoal(
                goal_id=goal_data["goal_id"],
                goal_type=goal_data["goal_type"],
                description=goal_data["description"],
                target_unknown=goal_data.get("target_unknown"),
                target_hypothesis=goal_data.get("target_hypothesis"),
                target_contradiction=goal_data.get("target_contradiction"),
                tools=goal_data["tools"],
                dependencies=goal_data["dependencies"],
                priority=goal_data["priority"],
                uncertainty_reduction=goal_data["uncertainty_reduction"]
            )
            graph.add_goal(goal)
        
        return graph
    
    def _select_tools(self, question: str) -> List[str]:
        """根据问题选择工具"""
        tools = ["sql"]
        
        if "关系" in question:
            tools.append("graph")
        if "历史" in question or "时间" in question:
            tools.append("timeline")
        if "为什么" in question or "原因" in question:
            tools.append("vector")
        if "记忆" in question or "回忆" in question:
            tools.append("memory")
        
        return tools


# ==================== 证据评估器 ====================

class EvidenceEvaluator:
    """证据评估器 - 评估证据对信念和假设的影响"""
    
    def __init__(self, llm_callback: Callable = None):
        self.llm_callback = llm_callback
        self.evidence_id_counter = 1
    
    def evaluate(self, raw_evidence: List[Dict], state: CognitiveState, 
                 bayesian_updater: BayesianUpdater) -> Dict:
        """评估证据并更新认知状态（使用贝叶斯更新）"""
        updates = {
            "belief_updates": [],
            "hypothesis_updates": [],
            "new_evidence": [],
            "contradictions_found": []
        }
        
        for ev in raw_evidence:
            content = ev.get("content", "")
            source = ev.get("source", "unknown")
            confidence = ev.get("confidence", 0.8)
            
            evidence_id = f"evidence_{self.evidence_id_counter}"
            self.evidence_id_counter += 1
            
            # 创建证据对象
            evidence = Evidence(evidence_id, content, source, confidence)
            state.add_evidence(evidence_id, content, source, confidence)
            updates["new_evidence"].append(evidence_id)
            
            # 使用贝叶斯更新假设概率
            hypo_updates = bayesian_updater.update_all_hypotheses(evidence, state)
            updates["hypothesis_updates"].extend([
                {"hypo_id": k, **v} for k, v in hypo_updates.items()
            ])
            
            # 更新信念
            belief_updates = self._update_beliefs(evidence, state)
            updates["belief_updates"].extend(belief_updates)
        
        # 检测矛盾
        state.detect_contradictions()
        updates["contradictions_found"] = [c for c in state.contradictions.keys()]
        
        return updates
    
    def _update_beliefs(self, evidence: Evidence, state: CognitiveState) -> List[Dict]:
        """根据证据更新信念"""
        updates = []
        
        content = evidence.content
        
        if "李慕婉" in content and ("死亡" in content or "陨落" in content):
            fact_id = "fact_li_mu_wan_death"
            state.add_belief(fact_id, "李慕婉死亡", 0.95, [evidence.source])
            updates.append({"fact_id": fact_id, "update_type": "add", "evidence_id": evidence.evidence_id})
        
        if "王林" in content and ("战斗" in content or "杀戮" in content):
            fact_id = "fact_wang_lin_combat"
            state.add_belief(fact_id, "王林有多次战斗经历", 0.9, [evidence.source])
            updates.append({"fact_id": fact_id, "update_type": "add", "evidence_id": evidence.evidence_id})
        
        if "王林" in content and ("孤独" in content or "独处" in content):
            fact_id = "fact_wang_lin_lonely"
            state.add_belief(fact_id, "王林长期孤独", 0.85, [evidence.source])
            updates.append({"fact_id": fact_id, "update_type": "add", "evidence_id": evidence.evidence_id})
        
        return updates


# ==================== 执行调度器 ====================

class ExecutionScheduler:
    """执行调度器 - 执行规划图并收集证据"""
    
    def __init__(self, world_manager, llm_callback=None, orchestrator=None, graph_store=None):
        self.world_manager = world_manager
        self.llm_callback = llm_callback
        self.orchestrator = orchestrator
        self.graph_store = graph_store
        
        self.executors = {
            "sql": self._execute_sql,
            "graph": self._execute_graph,
            "vector": self._execute_vector,
            "memory": self._execute_memory,
            "timeline": self._execute_timeline,
            "reasoning": self._execute_reasoning
        }
    
    def execute(self, graph: PlanningGraph, state: CognitiveState) -> Dict:
        """执行规划图"""
        results = {}
        evidence_chain = []
        completed_goals = set()
        
        while not graph.is_complete():
            ready_goals = graph.get_ready_goals()
            
            if not ready_goals:
                pending = [g for g in graph.goals.values() if g.status == "pending"]
                if pending:
                    pending.sort(key=lambda x: -x.priority)
                    ready_goals = [pending[0].goal_id]
                else:
                    break
            
            for goal_id in ready_goals:
                goal = graph.goals[goal_id]
                if goal.status != "pending":
                    continue
                
                graph.mark_in_progress(goal_id)
                
                try:
                    goal_result = self._execute_goal(goal, state)
                    results[goal_id] = goal_result
                    
                    if goal_result:
                        extracted_evidence = self._extract_evidence(goal, goal_result)
                        evidence_chain.extend(extracted_evidence)
                        for ev in extracted_evidence:
                            state.add_evidence(ev["evidence_id"], ev["content"], ev["source"], ev["confidence"])
                    
                    graph.mark_completed(goal_id, goal_result, extracted_evidence)
                    completed_goals.add(goal_id)
                
                except Exception as e:
                    graph.mark_failed(goal_id)
                    goal.result = str(e)
        
        return {
            "results": results,
            "evidence_chain": evidence_chain,
            "completed_goals": list(completed_goals)
        }
    
    def _execute_goal(self, goal: CognitiveGoal, state: CognitiveState):
        """执行单个目标"""
        results = []
        for tool in goal.tools:
            if tool in self.executors:
                try:
                    result = self.executors[tool](goal, state)
                    if result:
                        results.extend(result)
                except Exception as e:
                    continue
        return results
    
    def _execute_sql(self, goal: CognitiveGoal, state: CognitiveState) -> List[Dict]:
        """执行SQL查询 - 使用LLM生成SQL，而非硬编码逻辑"""
        results = []
        
        if not self.llm_callback:
            # 如果没有LLM，使用回退策略
            return self._execute_sql_fallback(goal, state)
        
        try:
            # 使用LLM生成SQL
            user_question = goal.description
            sql = self.llm_callback("SQL生成专家", f"""
你是一个SQL专家，请将以下问题转换为MySQL SQL查询语句。

数据库表结构（MySQL）：
- xianni_character: id, name, alias, gender, relation_to_wanglin, race, personality, finally_realm_id, first_appearance_chapter, is_alive, background
- xianni_combat_record: id, attacker_id, defender_id, chapter, location, combat_type, result, victory_factor, loot_gained, injury_level, description, physique_type
- xianni_character_realm_history: id, char_id, realm_id, sub_realm, start_chapter, end_chapter, age, location, breakthrough_event, mentality
- xianni_realm: id, step, realm_name, sub_levels, current_realm_id, start_chapter, end_chapter, lifespan, description
- xianni_skill: id, name, type, source, required_realm, description_power, side_effect_cost, mastery_level
- xianni_artifact: id, name, owner_id, artifact_type, level_rank, origin_source, ability_desc, evolution_stage, first_chapter, current_status

问题：{user_question}

请输出纯SQL语句，不要包含其他内容。
""")
            
            # 清理SQL（移除可能的markdown格式）
            sql = sql.strip().replace("```sql", "").replace("```", "")
            
            if sql:
                # 执行SQL
                result = self.world_manager.db.execute_sql(sql)
                if result:
                    results.append({
                        "source": "sql",
                        "content": str(result),
                        "confidence": 0.85,
                        "sql": sql
                    })
        
        except Exception as e:
            # 如果LLM生成失败，使用回退策略
            results = self._execute_sql_fallback(goal, state)
        
        return results
    
    def _execute_sql_fallback(self, goal: CognitiveGoal, state: CognitiveState) -> List[Dict]:
        """SQL查询回退策略 - 当LLM不可用时使用"""
        results = []
        entities = self._extract_entities(goal.description)
        
        for entity in entities:
            char_info = self.world_manager.db.query_character(entity)
            if char_info:
                results.append({"source": "sql_character", "content": str(char_info)})
            
            if char_info and char_info.get("id"):
                combat_records = self.world_manager.db.query_combat(attacker_id=char_info["id"])
                if combat_records:
                    for record in combat_records[:3]:
                        results.append({"source": "sql_combat", "content": str(record)})
                
                realm_history = self.world_manager.db.query_realm_history(char_info["id"])
                if realm_history:
                    for record in realm_history[:3]:
                        results.append({"source": "sql_realm", "content": str(record)})
        
        return results
    
    def _execute_graph(self, goal: CognitiveGoal, state: CognitiveState) -> List[Dict]:
        """执行图查询 - 使用LLM生成Cypher查询Neo4j关系"""
        results = []
        
        if not self.llm_callback:
            # 如果没有LLM，使用回退策略
            return self._execute_graph_fallback(goal, state)
        
        try:
            # 使用LLM生成Cypher
            user_question = goal.description
            cypher = self.llm_callback("Cypher生成专家", f"""
你是一个Neo4j Cypher专家，请将以下问题转换为Cypher查询语句。

图数据库节点类型和关系：
- 节点标签：Character, Sect, Event, Item, Realm
- Character节点属性：name, title, power_level
- 关系类型：RELATIONSHIP(关系), ENEMY(敌对), LOVER(恋人), MASTER(师徒), FRIEND(朋友), 
            BELONGS_TO(属于), EXPERIENCED(经历), POSSESSES(拥有), KILLED(杀死)

问题：{user_question}

请输出纯Cypher语句，不要包含其他内容。
""")
            
            # 清理Cypher（移除可能的markdown格式）
            cypher = cypher.strip().replace("```cypher", "").replace("```", "")
            
            if cypher and self.graph_store:
                # 执行Cypher查询
                result = self.graph_store.execute_cypher(cypher)
                if result:
                    results.append({
                        "source": "graph",
                        "content": str(result),
                        "confidence": 0.85,
                        "cypher": cypher
                    })
        
        except Exception as e:
            # 如果LLM生成失败，使用回退策略
            results = self._execute_graph_fallback(goal, state)
        
        return results
    
    def _execute_graph_fallback(self, goal: CognitiveGoal, state: CognitiveState) -> List[Dict]:
        """图查询回退策略 - 当LLM不可用时使用"""
        results = []
        entities = self._extract_entities(goal.description)
        
        if self.graph_store and len(entities) >= 2:
            rel = self.graph_store.get_relationship(entities[0], entities[-1])
            if rel:
                results.append({"source": "graph", "content": str(rel)})
        
        return results
    
    def _execute_vector(self, goal: CognitiveGoal, state: CognitiveState) -> List[Dict]:
        """执行向量检索"""
        results = []
        
        if self.orchestrator:
            query = goal.description
            contexts = self.orchestrator.retrieve(query, top_k=5)
            if contexts:
                for ctx in contexts:
                    chapter = ctx.get("chapter", ctx.get("filename", ""))
                    text = ctx.get("text", ctx.get("chunk_text", ""))[:300]
                    results.append({"source": "vector", "content": f"{chapter}: {text}"})
        
        return results
    
    def _execute_memory(self, goal: CognitiveGoal, state: CognitiveState) -> List[Dict]:
        """执行记忆检索"""
        return []
    
    def _execute_timeline(self, goal: CognitiveGoal, state: CognitiveState) -> List[Dict]:
        """执行时间线查询"""
        results = []
        entities = self._extract_entities(goal.description)
        
        for entity in entities:
            char_info = self.world_manager.db.query_character(entity)
            if char_info and char_info.get("id"):
                realm_history = self.world_manager.db.query_realm_history(char_info["id"])
                if realm_history:
                    sorted_history = sorted(realm_history, key=lambda x: x.get("start_chapter", 0))
                    timeline = []
                    for record in realm_history:
                        timeline.append(f"章节{record.get('start_chapter', '')}: {record.get('realm_name', '')}")
                    if timeline:
                        results.append({"source": "timeline", "content": " → ".join(timeline)})
        
        return results
    
    def _execute_reasoning(self, goal: CognitiveGoal, state: CognitiveState) -> List[Dict]:
        """执行推理"""
        return []
    
    def _extract_entities(self, text: str) -> List[str]:
        """提取文本中的实体"""
        characters = ["王林", "李慕婉", "柳眉", "司徒南", "藤化元", "周佚", "许立国", "红蝶"]
        return [c for c in characters if c in text]
    
    def _extract_evidence(self, goal: CognitiveGoal, result) -> List[Dict]:
        """从执行结果中提取证据"""
        evidence = []
        evidence_id_counter = 1
        
        for item in result:
            if isinstance(item, dict):
                evidence.append({
                    "evidence_id": f"ev_{goal.goal_id}_{evidence_id_counter}",
                    "goal_id": goal.goal_id,
                    "source": item.get("source", "unknown"),
                    "content": item.get("content", str(item))[:300],
                    "confidence": item.get("confidence", 0.8)
                })
                evidence_id_counter += 1
        
        return evidence


# ==================== 推理引擎 ====================

class ReasoningEngine:
    """推理引擎 - 综合证据进行推理
    
    LLM负责：解释（基于证据生成自然语言回答）
    而不是：决定真相（真相由贝叶斯概率决定）
    """
    
    def __init__(self, llm_callback: Callable = None):
        self.llm_callback = llm_callback
    
    def reason(self, question: str, state: CognitiveState) -> str:
        """进行最终推理"""
        if not self.llm_callback:
            return self._rule_based_reason(question, state)
        
        return self._llm_reason(question, state)
    
    def _llm_reason(self, question: str, state: CognitiveState) -> str:
        """使用LLM进行深度推理"""
        # 获取最可能的假设
        top_hypothesis = state.get_most_likely_hypothesis()
        
        # 构建证据文本
        beliefs_text = "\n".join([
            f"- [{b.confidence:.1%}] {b.content}" 
            for b in state.beliefs.values()
        ])
        
        hypotheses_text = "\n".join([
            f"- [{h.posterior_prob:.1%}] {h.description}" 
            for h in sorted(state.hypotheses.values(), key=lambda x: -x.posterior_prob)
        ])
        
        evidence_text = "\n".join([
            f"- [{e.confidence:.1%}] [{e.source}] {e.content[:100]}" 
            for e in state.evidence.values()
        ])
        
        prompt = f"""
问题：{question}

已知事实：
{beliefs_text}

假设概率：
{hypotheses_text}

证据：
{evidence_text}

请以《仙逆》主角王林的口吻，基于上述证据和假设概率，解释问题的答案。保持冷漠、深邃、淡然的性格，语言简洁。
"""
        
        answer = self.llm_callback("你是王林，《仙逆》的主角", prompt)
        
        if len(answer) > 500:
            answer = answer[:497] + "..."
        
        return answer
    
    def _rule_based_reason(self, question: str, state: CognitiveState) -> str:
        """基于规则的推理"""
        if not state.beliefs and not state.hypotheses:
            return "（淡然）此问题，吾需细想。"
        
        # 获取最可能的假设
        top_hypothesis = state.get_most_likely_hypothesis()
        
        if top_hypothesis and top_hypothesis.posterior_prob >= 0.5:
            return f"（目光深邃）{top_hypothesis.description} ({top_hypothesis.posterior_prob:.1%})"
        
        # 回退到事实
        key_facts = [b.content for b in state.beliefs.values() if b.confidence >= 0.7]
        if key_facts:
            return f"（平静）{'；'.join(key_facts[:3])}"
        
        return "（淡然）此事需从长计议。"


# ==================== 认知查询引擎（主入口） ====================

class CognitiveQueryEngine:
    """认知查询引擎 - 真正的认知级 Query Planner
    
    完整认知循环（Evidence-based Reasoning）：
    Question
        ↓
    Cognitive Goal Decomposition
        ↓
    Hypothesis Generation（生成多个假设，初始概率均匀分布）
        ↓
    RAG Evidence Retrieval（召回证据）
        ↓
    Bayesian Belief Update（更新假设概率）
        ↓
    Uncertainty Analysis（分析认知缺口）
        ↓
    Need More Evidence? → Yes → Query Planner → NL2SQL/Graph/Vector → New Evidence → Belief Update
        ↓ No
    LLM Final Reasoning（最终推理）
        ↓
    Answer
    """
    
    def __init__(self, world_manager, llm_callback=None, orchestrator=None, graph_store=None):
        self.world_manager = world_manager
        self.llm_callback = llm_callback
        self.orchestrator = orchestrator
        self.graph_store = graph_store
        
        # 初始化认知组件
        self.state_manager = CognitiveStateManager(llm_callback=llm_callback)
        self.hypothesis_generator = HypothesisGenerator(llm_callback=llm_callback)
        self.bayesian_updater = BayesianUpdater(llm_callback=llm_callback)
        self.uncertainty_analyzer = UncertaintyAnalyzer()
        self.graph_builder = PlanningGraphBuilder(llm_callback=llm_callback)
        self.evidence_evaluator = EvidenceEvaluator(llm_callback=llm_callback)
        self.execution_scheduler = ExecutionScheduler(
            world_manager=world_manager,
            llm_callback=llm_callback,
            orchestrator=orchestrator,
            graph_store=graph_store
        )
        self.reasoning_engine = ReasoningEngine(llm_callback=llm_callback)
    
    def query(self, question: str, context=None) -> Dict:
        """
        认知查询主入口 - 完整的认知循环
        
        返回：
        {
            "answer": str,           # 最终回答
            "cognitive_state": dict, # 认知状态
            "replan_count": int,     # 重规划次数
            "confidence": float,     # 置信度
            "plan_history": list     # 执行计划历史
        }
        """
        replan_count = 0
        max_replans = 3
        plan_history = []
        
        # 1. 初始化认知状态（生成假设，初始概率均匀分布）
        state = self.state_manager.initialize_from_question(question)
        
        while replan_count < max_replans:
            # 2. 分析不确定性
            uncertainty = self.uncertainty_analyzer.analyze(state)
            
            if uncertainty["hypothesis_entropy"] < 0.2 and uncertainty["total_uncertainty"] < 0.1:
                break  # 不确定性足够低，停止规划
            
            # 3. 构建规划图（决定下一步调查方向）
            planning_graph = self.graph_builder.build(state)
            plan_history.append(planning_graph.to_dict())
            
            # 4. 执行规划（召回证据）
            execution_result = self.execution_scheduler.execute(planning_graph, state)
            
            # 5. 评估证据并贝叶斯更新假设概率
            self.evidence_evaluator.evaluate(
                execution_result["evidence_chain"], state, self.bayesian_updater)
            
            # 6. 检查是否需要更多证据
            if not self.uncertainty_analyzer.need_more_evidence(state):
                break
            
            replan_count += 1
        
        # 7. 最终推理生成回答（LLM负责解释，不决定真相）
        answer = self.reasoning_engine.reason(question, state)
        
        return {
            "answer": answer,
            "cognitive_state": state.to_dict(),
            "replan_count": replan_count,
            "confidence": 1.0 - state.get_hypothesis_entropy(),
            "plan_history": plan_history
        }


# ==================== 保留原有兼容接口 ====================

class QueryPlanner:
    """原有 QueryPlanner 兼容接口"""
    
    def __init__(self, world_manager, llm_callback=None, orchestrator=None, graph_store=None):
        self.engine = CognitiveQueryEngine(
            world_manager=world_manager,
            llm_callback=llm_callback,
            orchestrator=orchestrator,
            graph_store=graph_store
        )
    
    def plan(self, question):
        """生成规划（兼容接口）"""
        state = self.engine.state_manager.initialize_from_question(question)
        graph = self.engine.graph_builder.build(state)
        return {
            "cognitive_state": state.to_dict(),
            "plan": graph.to_dict()
        }
    
    def execute_plan(self, plan, entities=None):
        """执行规划（兼容接口）"""
        state = CognitiveState()
        return {"results": [], "evidence_chain": []}
    
    def reason(self, plan, execution_results, question):
        """推理（兼容接口）"""
        return self.engine.reasoning_engine.reason(question, CognitiveState())