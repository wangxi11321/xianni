#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
WorldBelief - 王林的世界长期认知层

7维认知体系：
1. civilization - 文明体系
2. values - 价值观
3. self - 自我认知
4. user - 用户认知
5. world_mapping - 世界映射
6. reality - 现实规律
7. inference - 推理结论

职责：
1. 存储王林经过验证的长期认知
2. 支持基于相关性的检索
3. 低速、增量更新
4. 跨会话持久化
"""

import time
from typing import Dict, List, Any, Optional, Tuple
from dataclasses import dataclass, field
from enum import Enum

from cognition.belief_types import CognitionDimension, SUB_DIMENSIONS


@dataclass
class Belief:
    """长期认知信念"""
    belief_id: str
    content: str
    dimension: CognitionDimension
    sub_dimension: str = ""
    confidence: float = 0.5
    source: str = ""  # sandbox_promoted, manual, inferred
    created_at: float = field(default_factory=time.time)
    updated_at: float = field(default_factory=time.time)
    verification_count: int = 0
    last_verified_at: float = 0.0
    evidence_ids: List[str] = field(default_factory=list)
    contradiction_ids: List[str] = field(default_factory=list)
    
    def verify(self):
        """验证通过，增加验证计数"""
        self.verification_count += 1
        self.last_verified_at = time.time()
        self.confidence = min(1.0, self.confidence + 0.05)
    
    def contradict(self, contra_id: str):
        """标记矛盾"""
        if contra_id not in self.contradiction_ids:
            self.contradiction_ids.append(contra_id)
            self.confidence = max(0.0, self.confidence - 0.1)


class WorldBelief:
    """
    王林的世界长期认知层
    
    管理7维认知体系的持久化存储和检索
    """
    
    def __init__(self, cognition_db=None):
        self._db = cognition_db
        self._beliefs: Dict[str, Belief] = {}
        self._index_by_dimension: Dict[CognitionDimension, List[str]] = {
            dim: [] for dim in CognitionDimension
        }
        
        # 如果提供了数据库，加载现有信念
        if self._db:
            self._load_from_db()
    
    def _load_from_db(self):
        """从数据库加载信念"""
        try:
            beliefs = self._db.get_all_beliefs()
            for b in beliefs:
                belief = Belief(
                    belief_id=b["belief_id"],
                    content=b["content"],
                    dimension=CognitionDimension(b["dimension"]),
                    sub_dimension=b.get("sub_dimension", ""),
                    confidence=b.get("confidence", 0.5),
                    source=b.get("source", ""),
                    created_at=b.get("created_at", time.time()),
                    updated_at=b.get("updated_at", time.time()),
                    verification_count=b.get("verification_count", 0),
                    last_verified_at=b.get("last_verified_at", 0),
                    evidence_ids=b.get("evidence_ids", []),
                    contradiction_ids=b.get("contradiction_ids", [])
                )
                self._add_to_memory(belief)
        except Exception as e:
            print(f"[WorldBelief] 加载失败: {e}")
    
    def _add_to_memory(self, belief: Belief):
        """添加到内存索引"""
        self._beliefs[belief.belief_id] = belief
        self._index_by_dimension[belief.dimension].append(belief.belief_id)
    
    # ========== 检索方法 ==========
    
    def retrieve_relevant(
        self,
        query: str,
        entities: List[str],
        top_k: int = 10,
        min_confidence: float = 0.3
    ) -> List[Belief]:
        """
        检索与查询相关的信念
        
        策略：
        1. 基于实体匹配
        2. 基于维度相关性
        3. 基于置信度过滤
        """
        candidates = []
        
        for belief in self._beliefs.values():
            # 置信度过滤
            if belief.confidence < min_confidence:
                continue
            
            # 计算相关性分数
            score = self._calculate_relevance(belief, query, entities)
            
            if score > 0:
                candidates.append((belief, score))
        
        # 按相关性排序
        candidates.sort(key=lambda x: x[1], reverse=True)
        
        return [b for b, _ in candidates[:top_k]]
    
    def _calculate_relevance(self, belief: Belief, query: str, entities: List[str]) -> float:
        """计算信念与查询的相关性"""
        score = 0.0
        query_lower = query.lower()
        content_lower = belief.content.lower()
        
        # 实体匹配
        for entity in entities:
            if entity in belief.content:
                score += 0.5
        
        # 关键词匹配
        query_words = set(query_lower.split())
        content_words = set(content_lower.split())
        overlap = query_words & content_words
        if query_words:
            score += len(overlap) / len(query_words) * 0.3
        
        # 置信度加权
        score *= (0.5 + belief.confidence * 0.5)
        
        return score
    
    def retrieve_by_dimension(
        self,
        dimension: CognitionDimension,
        sub_dimension: Optional[str] = None,
        min_confidence: float = 0.3
    ) -> List[Belief]:
        """按维度检索信念"""
        belief_ids = self._index_by_dimension.get(dimension, [])
        beliefs = [self._beliefs[bid] for bid in belief_ids if bid in self._beliefs]
        
        if sub_dimension:
            beliefs = [b for b in beliefs if b.sub_dimension == sub_dimension]
        
        beliefs = [b for b in beliefs if b.confidence >= min_confidence]
        
        # 按置信度排序
        beliefs.sort(key=lambda b: b.confidence, reverse=True)
        
        return beliefs
    
    def retrieve_for_query_init(
        self,
        question: str,
        entities: List[str],
        query_type: str
    ) -> List[Dict]:
        """
        为QueryState初始化检索相关已知事实
        
        这是从长期认知层初始化QueryState的关键方法
        """
        # 确定相关维度
        relevant_dims = self._determine_relevant_dimensions(question, query_type)
        
        all_beliefs = []
        
        # 从相关维度检索
        for dim in relevant_dims:
            beliefs = self.retrieve_by_dimension(dim, min_confidence=0.4)
            all_beliefs.extend(beliefs)
        
        # 基于实体再检索
        entity_beliefs = self.retrieve_relevant(question, entities, top_k=5)
        all_beliefs.extend(entity_beliefs)
        
        # 去重
        seen_ids = set()
        unique_beliefs = []
        for b in all_beliefs:
            if b.belief_id not in seen_ids:
                seen_ids.add(b.belief_id)
                unique_beliefs.append(b)
        
        # 转换为字典格式
        return [
            {
                "belief_id": b.belief_id,
                "content": b.content,
                "confidence": b.confidence,
                "dimension": b.dimension.value,
                "sub_dimension": b.sub_dimension
            }
            for b in unique_beliefs[:10]  # 最多10条
        ]
    
    def _determine_relevant_dimensions(
        self,
        question: str,
        query_type: str
    ) -> List[CognitionDimension]:
        """确定问题相关的认知维度"""
        dims = []
        question_lower = question.lower()
        
        # 基于查询类型
        type_dim_map = {
            "relationship": [CognitionDimension.USER, CognitionDimension.SELF],
            "character": [CognitionDimension.SELF, CognitionDimension.INFERENCE],
            "emotion": [CognitionDimension.SELF, CognitionDimension.VALUES],
            "reason": [CognitionDimension.INFERENCE, CognitionDimension.REALITY],
            "event": [CognitionDimension.INFERENCE, CognitionDimension.CIVILIZATION],
        }
        
        if query_type in type_dim_map:
            dims.extend(type_dim_map[query_type])
        
        # 基于关键词
        keyword_dims = {
            "文明": CognitionDimension.CIVILIZATION,
            "社会": CognitionDimension.CIVILIZATION,
            "价值": CognitionDimension.VALUES,
            "道德": CognitionDimension.VALUES,
            "自我": CognitionDimension.SELF,
            "性格": CognitionDimension.SELF,
            "用户": CognitionDimension.USER,
            "你": CognitionDimension.USER,
            "映射": CognitionDimension.WORLD_MAPPING,
            "现实": CognitionDimension.REALITY,
            "世界": CognitionDimension.REALITY,
            "推理": CognitionDimension.INFERENCE,
            "原因": CognitionDimension.INFERENCE,
        }
        
        for keyword, dim in keyword_dims.items():
            if keyword in question_lower and dim not in dims:
                dims.append(dim)
        
        # 默认包含推理维度
        if CognitionDimension.INFERENCE not in dims:
            dims.append(CognitionDimension.INFERENCE)
        
        return dims
    
    # ========== 更新方法 ==========
    
    def add_belief(
        self,
        content: str,
        dimension: CognitionDimension,
        sub_dimension: str = "",
        confidence: float = 0.5,
        source: str = "",
        evidence_ids: List[str] = None
    ) -> str:
        """添加新信念（通常来自沙盒晋升）"""
        belief_id = f"wb_{int(time.time())}_{len(self._beliefs)}"
        
        belief = Belief(
            belief_id=belief_id,
            content=content,
            dimension=dimension,
            sub_dimension=sub_dimension,
            confidence=confidence,
            source=source,
            evidence_ids=evidence_ids or []
        )
        
        self._add_to_memory(belief)
        
        # 持久化到数据库
        if self._db:
            try:
                self._db.add_belief(belief.__dict__)
            except Exception as e:
                print(f"[WorldBelief] 持久化失败: {e}")
        
        return belief_id
    
    def verify_belief(self, belief_id: str):
        """验证信念"""
        if belief_id in self._beliefs:
            self._beliefs[belief_id].verify()
            
            if self._db:
                try:
                    self._db.update_belief(
                        belief_id,
                        {
                            "verification_count": self._beliefs[belief_id].verification_count,
                            "last_verified_at": self._beliefs[belief_id].last_verified_at,
                            "confidence": self._beliefs[belief_id].confidence
                        }
                    )
                except Exception as e:
                    print(f"[WorldBelief] 更新失败: {e}")
    
    def contradict_belief(self, belief_id: str, contra_id: str):
        """标记信念矛盾"""
        if belief_id in self._beliefs:
            self._beliefs[belief_id].contradict(contra_id)
    
    # ========== 统计方法 ==========
    
    def get_stats(self) -> Dict:
        """获取统计信息"""
        stats = {
            "total_beliefs": len(self._beliefs),
            "by_dimension": {},
            "avg_confidence": 0.0,
            "high_confidence_count": 0  # > 0.8
        }
        
        total_confidence = 0.0
        for belief in self._beliefs.values():
            dim = belief.dimension.value
            if dim not in stats["by_dimension"]:
                stats["by_dimension"][dim] = 0
            stats["by_dimension"][dim] += 1
            
            total_confidence += belief.confidence
            if belief.confidence > 0.8:
                stats["high_confidence_count"] += 1
        
        if self._beliefs:
            stats["avg_confidence"] = total_confidence / len(self._beliefs)
        
        return stats
    
    def to_dict(self) -> Dict:
        """转换为字典"""
        return {
            "belief_count": len(self._beliefs),
            "stats": self.get_stats(),
            "beliefs": [
                {
                    "belief_id": b.belief_id,
                    "content": b.content[:100],
                    "dimension": b.dimension.value,
                    "confidence": b.confidence,
                    "verification_count": b.verification_count
                }
                for b in list(self._beliefs.values())[:20]  # 只显示前20
            ]
        }
