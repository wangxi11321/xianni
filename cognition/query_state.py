#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
QueryState - 单次查询的认知状态管理

管理一次查询周期内的所有认知元素：
- known_facts: 已知事实（从长期认知初始化 + 查询过程中积累）
- unknowns: 未知缺口（需要检索填补）
- hypotheses: 假设（带贝叶斯概率）
- evidence: 证据链
- contradictions: 矛盾

生命周期：查询开始 → 初始化 → 迭代更新 → 收敛/结束 → 销毁
"""

import time
import math
from typing import Dict, List, Any, Optional, Set
from dataclasses import dataclass, field
from enum import Enum


class HypothesisStatus(Enum):
    """假设状态"""
    PENDING = "pending"
    CONFIRMED = "confirmed"
    REJECTED = "rejected"


@dataclass
class KnownFact:
    """已知事实"""
    fact_id: str
    content: str
    confidence: float = 0.0
    source: str = ""  # world_belief, retrieved, inferred
    timestamp: float = field(default_factory=time.time)
    supporting_evidence: List[str] = field(default_factory=list)


@dataclass
class Unknown:
    """未知缺口"""
    unknown_id: str
    question: str
    importance: float = 1.0  # 0-1
    related_hypotheses: List[str] = field(default_factory=list)
    resolved: bool = False
    resolved_by: str = ""  # evidence_id
    attempt_count: int = 0


@dataclass
class Hypothesis:
    """假设（贝叶斯概率）"""
    hypo_id: str
    description: str
    prior_prob: float = 0.0
    posterior_prob: float = 0.0
    status: HypothesisStatus = HypothesisStatus.PENDING
    supporting_facts: List[str] = field(default_factory=list)
    contradicting_facts: List[str] = field(default_factory=list)
    evidence_collected: List[str] = field(default_factory=list)
    likelihoods: Dict[str, float] = field(default_factory=dict)  # P(E|H)


@dataclass
class Evidence:
    """证据"""
    evidence_id: str
    content: str
    source: str  # sql, vector, graph, memory, timeline
    confidence: float = 0.8
    timestamp: float = field(default_factory=time.time)
    supports_hypotheses: List[str] = field(default_factory=list)
    contradicts_hypotheses: List[str] = field(default_factory=list)


@dataclass
class Contradiction:
    """矛盾"""
    contra_id: str
    fact1_id: str
    fact2_id: str
    severity: float = 1.0
    resolved: bool = False


class QueryState:
    """
    单次查询的认知状态
    
    核心职责：
    1. 管理查询周期内的所有认知元素
    2. 计算不确定性指标
    3. 支持贝叶斯更新
    4. 判断是否需要继续检索
    """
    
    def __init__(self, query_id: str, question: str):
        self.query_id = query_id
        self.question = question
        self.created_at = time.time()
        self.iteration_count = 0
        self.max_iterations = 5
        
        # 认知元素
        self.known_facts: Dict[str, KnownFact] = {}
        self.unknowns: Dict[str, Unknown] = {}
        self.hypotheses: Dict[str, Hypothesis] = {}
        self.evidence: Dict[str, Evidence] = {}
        self.contradictions: Dict[str, Contradiction] = {}
        
        # 迭代历史
        self.iteration_history: List[Dict] = []
        
        # 收敛标志
        self.converged = False
        self.convergence_reason = ""
    
    # ========== 初始化方法 ==========
    
    def init_from_world_belief(self, world_belief_facts: List[Dict]):
        """从长期认知层初始化已知事实"""
        for fact in world_belief_facts:
            fact_id = fact.get("belief_id", f"wb_{len(self.known_facts)}")
            self.known_facts[fact_id] = KnownFact(
                fact_id=fact_id,
                content=fact.get("content", ""),
                confidence=fact.get("confidence", 0.8),
                source="world_belief"
            )
    
    def add_known_fact(self, fact_id: str, content: str, confidence: float, source: str = "retrieved"):
        """添加已知事实"""
        if fact_id not in self.known_facts:
            self.known_facts[fact_id] = KnownFact(
                fact_id=fact_id,
                content=content,
                confidence=confidence,
                source=source
            )
        else:
            # 更新置信度（取更高）
            existing = self.known_facts[fact_id]
            if confidence > existing.confidence:
                existing.confidence = confidence
    
    def add_unknown(self, unknown_id: str, question: str, importance: float = 1.0):
        """添加未知缺口"""
        if unknown_id not in self.unknowns:
            self.unknowns[unknown_id] = Unknown(
                unknown_id=unknown_id,
                question=question,
                importance=importance
            )
    
    def add_hypothesis(self, hypo_id: str, description: str, prior_prob: float = 0.0):
        """添加假设"""
        if hypo_id not in self.hypotheses:
            self.hypotheses[hypo_id] = Hypothesis(
                hypo_id=hypo_id,
                description=description,
                prior_prob=prior_prob,
                posterior_prob=prior_prob
            )
    
    def add_evidence(self, evidence_id: str, content: str, source: str, confidence: float = 0.8):
        """添加证据"""
        if evidence_id not in self.evidence:
            self.evidence[evidence_id] = Evidence(
                evidence_id=evidence_id,
                content=content,
                source=source,
                confidence=confidence
            )
    
    # ========== 贝叶斯更新 ==========
    
    def initialize_hypothesis_priors(self):
        """初始化假设先验概率（均匀分布）"""
        if self.hypotheses:
            num = len(self.hypotheses)
            for hypo in self.hypotheses.values():
                hypo.prior_prob = 1.0 / num
                hypo.posterior_prob = 1.0 / num
    
    def bayesian_update(self, evidence_id: str, likelihoods: Dict[str, float]):
        """
        贝叶斯更新
        
        Args:
            evidence_id: 证据ID
            likelihoods: {hypo_id: P(E|H)} 各假设下观察到该证据的似然度
        """
        if evidence_id not in self.evidence:
            return
        
        evidence = self.evidence[evidence_id]
        
        # 计算 P(E) = Σ P(E|H) * P(H)
        p_evidence = 0.0
        for hypo_id, likelihood in likelihoods.items():
            if hypo_id in self.hypotheses:
                p_evidence += likelihood * self.hypotheses[hypo_id].posterior_prob
        
        if p_evidence == 0:
            return
        
        # 更新每个假设的后验概率 P(H|E) = P(E|H) * P(H) / P(E)
        for hypo_id, likelihood in likelihoods.items():
            if hypo_id in self.hypotheses:
                hypo = self.hypotheses[hypo_id]
                posterior = (likelihood * hypo.posterior_prob) / p_evidence
                hypo.posterior_prob = max(0.0, min(1.0, posterior))
                hypo.likelihoods[evidence_id] = likelihood
                
                # 记录证据
                if evidence_id not in hypo.evidence_collected:
                    hypo.evidence_collected.append(evidence_id)
        
        # 记录证据支持的假设
        for hypo_id in likelihoods.keys():
            if hypo_id not in evidence.supports_hypotheses:
                evidence.supports_hypotheses.append(hypo_id)
    
    # ========== 不确定性计算 ==========
    
    def get_total_uncertainty(self) -> float:
        """计算整体不确定性（未解决的未知比例）"""
        if not self.unknowns:
            return 0.0
        unresolved = sum(1 for u in self.unknowns.values() if not u.resolved)
        return unresolved / len(self.unknowns)
    
    def get_hypothesis_entropy(self) -> float:
        """计算假设分布的信息熵"""
        if not self.hypotheses:
            return 0.0
        
        probs = [h.posterior_prob for h in self.hypotheses.values()]
        total = sum(probs)
        
        if total == 0:
            return 1.0
        
        # 归一化
        probs = [p / total for p in probs]
        
        entropy = 0.0
        for p in probs:
            if p > 0:
                entropy -= p * math.log2(p)
        
        max_entropy = math.log2(len(self.hypotheses)) if len(self.hypotheses) > 1 else 1
        return entropy / max_entropy if max_entropy > 0 else 0.0
    
    def get_confidence_score(self) -> float:
        """计算整体置信度分数"""
        if not self.hypotheses:
            return 0.5
        
        # 取最高概率假设的概率值
        max_prob = max(h.posterior_prob for h in self.hypotheses.values())
        return max_prob
    
    def should_continue_retrieval(self, threshold: float = 0.3) -> bool:
        """
        判断是否应该继续检索
        
        Args:
            threshold: 不确定性阈值，低于此值认为可以收敛
        
        Returns:
            True: 需要继续检索
            False: 可以收敛
        """
        # 检查迭代次数
        if self.iteration_count >= self.max_iterations:
            self.converged = True
            self.convergence_reason = "达到最大迭代次数"
            return False
        
        # 检查不确定性
        uncertainty = self.get_total_uncertainty()
        entropy = self.get_hypothesis_entropy()
        
        # 不确定性低于阈值且假设熵较低，可以收敛
        if uncertainty < threshold and entropy < 0.5:
            self.converged = True
            self.convergence_reason = f"不确定性达标 (u={uncertainty:.2f}, e={entropy:.2f})"
            return False
        
        # 检查是否有高置信度假设
        confidence = self.get_confidence_score()
        if confidence > 0.85 and uncertainty < 0.2:
            self.converged = True
            self.convergence_reason = f"高置信度收敛 (c={confidence:.2f})"
            return False
        
        return True
    
    # ========== 迭代管理 ==========
    
    def start_iteration(self):
        """开始新一轮迭代"""
        self.iteration_count += 1
    
    def record_iteration(self, actions: List[str], new_evidence: List[str]):
        """记录迭代历史"""
        self.iteration_history.append({
            "iteration": self.iteration_count,
            "timestamp": time.time(),
            "actions": actions,
            "new_evidence": new_evidence,
            "uncertainty": self.get_total_uncertainty(),
            "entropy": self.get_hypothesis_entropy(),
            "confidence": self.get_confidence_score()
        })
    
    # ========== 实用方法 ==========
    
    def get_critical_unknowns(self, min_importance: float = 0.7) -> List[Unknown]:
        """获取关键未知缺口"""
        return [
            u for u in self.unknowns.values()
            if not u.resolved and u.importance >= min_importance
        ]
    
    def get_pending_hypotheses(self) -> List[Hypothesis]:
        """获取待验证的假设"""
        return [
            h for h in self.hypotheses.values()
            if h.status == HypothesisStatus.PENDING
        ]
    
    def get_most_likely_hypothesis(self) -> Optional[Hypothesis]:
        """获取最可能的假设"""
        if not self.hypotheses:
            return None
        return max(self.hypotheses.values(), key=lambda h: h.posterior_prob)
    
    def resolve_unknown(self, unknown_id: str, evidence_id: str):
        """标记未知为已解决"""
        if unknown_id in self.unknowns:
            self.unknowns[unknown_id].resolved = True
            self.unknowns[unknown_id].resolved_by = evidence_id
    
    def to_dict(self) -> Dict:
        """转换为字典（用于序列化）"""
        return {
            "query_id": self.query_id,
            "question": self.question,
            "iteration_count": self.iteration_count,
            "converged": self.converged,
            "convergence_reason": self.convergence_reason,
            "uncertainty": self.get_total_uncertainty(),
            "entropy": self.get_hypothesis_entropy(),
            "confidence": self.get_confidence_score(),
            "known_facts_count": len(self.known_facts),
            "unknowns_count": len(self.unknowns),
            "hypotheses_count": len(self.hypotheses),
            "evidence_count": len(self.evidence),
            "known_facts": [
                {"fact_id": f.fact_id, "content": f.content[:100], "confidence": f.confidence}
                for f in self.known_facts.values()
            ],
            "unknowns": [
                {"unknown_id": u.unknown_id, "question": u.question, "resolved": u.resolved}
                for u in self.unknowns.values()
            ],
            "hypotheses": [
                {
                    "hypo_id": h.hypo_id,
                    "description": h.description,
                    "prior_prob": h.prior_prob,
                    "posterior_prob": h.posterior_prob,
                    "status": h.status.value
                }
                for h in self.hypotheses.values()
            ],
            "evidence": [
                {"evidence_id": e.evidence_id, "source": e.source, "confidence": e.confidence}
                for e in self.evidence.values()
            ],
            "iteration_history": self.iteration_history
        }
