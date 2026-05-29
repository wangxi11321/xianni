#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
CognitiveProcessor - 完整的认知处理流程

这是类型3（真实世界认知探索）的核心处理器，实现完整的认知循环：

Question
    ↓
1. 从 WorldBelief 检索已知信息 → 初始化 QueryState
2. 识别未知缺口
    ↓
3. 【假设生成器】生成推理假设 + 初始化先验概率
    ↓
4. 【贝叶斯引擎】分配假设先验概率
    ↓
5. 【Planner】基于未知缺口生成查询任务、选择检索工具
    ↓
6. 【工具执行层】SQL/向量/图谱/RAG 检索外部证据
    ↓
7. 证据回流 → 更新 QueryState 已知集合
    ↓
8. 【贝叶斯引擎】根据新证据更新后验概率，计算整体不确定性
    ↓
9. 【不确定性分析器】判断：不确定性达标 / 无高优先级未知？
    ├─ 否 → 回到步骤5，循环检索迭代
    └─ 是 → 推理收敛
    ↓
10. 本轮推理结论、新认知观点 存入【认知沙盒】（标记待验证）
    ↓
11. 【世界映射引擎】完成「现实概念 ↔ 仙逆原生概念」桥接
    ↓
12. 结合人格+原生知识+推理结论+现实认知 生成最终回答
    ↓
13. 【认知防火墙】多轮校验（一致性、可信度、人格匹配度）
    ├─ 校验失败 → 丢弃沙盒数据，不更新长期认知
    └─ 校验成功 → 增量、低速更新【WorldBelief】（持久化）
"""

import time
from typing import Dict, List, Any, Optional, Callable
from dataclasses import dataclass

from cognition.query_state import QueryState
from cognition.world_belief import WorldBelief
from cognition.hypothesis_engine import (
    HypothesisGenerator, BayesianEngine, UncertaintyAnalyzer
)


@dataclass
class CognitiveResult:
    """认知处理结果"""
    answer: str
    query_state: QueryState
    sandbox_stored: bool
    firewall_passed: bool
    promoted_beliefs: List[str]
    reasoning_steps: List[Dict]


class CognitiveProcessor:
    """
    完整认知处理器
    
    专门处理类型3（真实世界认知探索）的复杂查询
    """
    
    def __init__(
        self,
        world_belief: WorldBelief,
        sandbox_manager=None,
        firewall_pipeline=None,
        world_mapper=None,
        lore_db=None,
        retriever=None,
        llm_callback: Optional[Callable] = None
    ):
        self.world_belief = world_belief
        self.sandbox_manager = sandbox_manager
        self.firewall_pipeline = firewall_pipeline
        self.world_mapper = world_mapper
        self.lore_db = lore_db
        self.retriever = retriever
        self.llm_callback = llm_callback
        
        # 初始化子组件
        self.hypothesis_generator = HypothesisGenerator(llm_callback)
        self.bayesian_engine = BayesianEngine()
        self.uncertainty_analyzer = UncertaintyAnalyzer()
    
    def process(
        self,
        user_id: str,
        question: str,
        entities: List[str],
        query_type: str,
        persona_context: Dict = None
    ) -> CognitiveResult:
        """
        执行完整认知处理流程
        
        Args:
            user_id: 用户ID
            question: 用户问题
            entities: 识别出的实体
            query_type: 查询类型
            persona_context: 人格上下文
        
        Returns:
            CognitiveResult: 处理结果
        """
        start_time = time.time()
        reasoning_steps = []
        
        # ========== 步骤1-2: 初始化 QueryState ==========
        query_state = self._initialize_query_state(
            question, entities, query_type, reasoning_steps
        )
        
        # ========== 步骤3-4: 生成假设并初始化概率 ==========
        self._generate_hypotheses(query_state, question, entities, query_type, reasoning_steps)
        
        # ========== 步骤5-9: 迭代检索循环 ==========
        self._iterative_retrieval_loop(query_state, entities, reasoning_steps)
        
        # ========== 步骤10: 存入认知沙盒 ==========
        sandbox_stored = self._store_in_sandbox(query_state, user_id)
        
        # ========== 步骤11: 世界映射 ==========
        mapped_concepts = self._apply_world_mapping(query_state)
        
        # ========== 步骤12: 生成最终回答 ==========
        answer = self._generate_answer(
            question, query_state, mapped_concepts, persona_context
        )
        
        # ========== 步骤13: 防火墙校验 ==========
        firewall_passed, promoted_beliefs = self._run_firewall_verification(
            query_state, answer, user_id
        )
        
        # 记录总耗时
        total_time = time.time() - start_time
        reasoning_steps.append({
            "step": "complete",
            "duration_ms": int(total_time * 1000),
            "iterations": query_state.iteration_count,
            "converged": query_state.converged
        })
        
        return CognitiveResult(
            answer=answer,
            query_state=query_state,
            sandbox_stored=sandbox_stored,
            firewall_passed=firewall_passed,
            promoted_beliefs=promoted_beliefs,
            reasoning_steps=reasoning_steps
        )
    
    def _initialize_query_state(
        self,
        question: str,
        entities: List[str],
        query_type: str,
        reasoning_steps: List[Dict]
    ) -> QueryState:
        """初始化 QueryState"""
        query_id = f"query_{int(time.time())}"
        query_state = QueryState(query_id, question)
        
        # 从 WorldBelief 检索已知信息
        world_facts = self.world_belief.retrieve_for_query_init(
            question, entities, query_type
        )
        query_state.init_from_world_belief(world_facts)
        
        # 识别未知缺口
        unknowns = self.hypothesis_generator.identify_unknowns(
            question, entities, query_type
        )
        for u in unknowns:
            query_state.add_unknown(
                u["unknown_id"], u["question"], u["importance"]
            )
        
        reasoning_steps.append({
            "step": "init",
            "known_facts": len(query_state.known_facts),
            "unknowns": len(query_state.unknowns),
            "world_belief_facts": len(world_facts)
        })
        
        return query_state
    
    def _generate_hypotheses(
        self,
        query_state: QueryState,
        question: str,
        entities: List[str],
        query_type: str,
        reasoning_steps: List[Dict]
    ):
        """生成假设并初始化概率"""
        hypotheses = self.hypothesis_generator.generate_hypotheses(
            query_state, question, entities, query_type
        )
        
        for h in hypotheses:
            query_state.add_hypothesis(
                h["hypo_id"], h["description"], h.get("prior_prob", 0.0)
            )
        
        # 初始化先验概率
        query_state.initialize_hypothesis_priors()
        
        reasoning_steps.append({
            "step": "hypothesis_generation",
            "hypotheses_count": len(query_state.hypotheses),
            "hypotheses": [
                {"id": h.hypo_id, "desc": h.description[:50], "prior": h.prior_prob}
                for h in query_state.hypotheses.values()
            ]
        })
    
    def _iterative_retrieval_loop(
        self,
        query_state: QueryState,
        entities: List[str],
        reasoning_steps: List[Dict]
    ):
        """迭代检索循环"""
        iteration_actions = []
        
        while query_state.should_continue_retrieval():
            query_state.start_iteration()
            
            # 获取关键未知
            critical_unknowns = query_state.get_critical_unknowns()
            
            if not critical_unknowns:
                break
            
            # 选择最优先的未知进行检索
            target_unknown = critical_unknowns[0]
            
            # 执行检索（简化版，实际应该调用Planner选择工具）
            evidence_list = self._retrieve_evidence(
                target_unknown.question, entities
            )
            
            # 添加证据并更新
            new_evidence_ids = []
            for i, ev in enumerate(evidence_list):
                ev_id = f"ev_{query_state.iteration_count}_{i}"
                query_state.add_evidence(
                    ev_id, ev["content"], ev["source"], ev.get("confidence", 0.8)
                )
                new_evidence_ids.append(ev_id)
                
                # 贝叶斯更新
                self.bayesian_engine.update_with_evidence(query_state, ev_id)
            
            # 记录迭代
            query_state.record_iteration(
                actions=[f"retrieve_{target_unknown.unknown_id}"],
                new_evidence=new_evidence_ids
            )
            
            iteration_actions.append({
                "iteration": query_state.iteration_count,
                "target": target_unknown.question[:30],
                "evidence_count": len(evidence_list),
                "uncertainty": query_state.get_total_uncertainty(),
                "entropy": query_state.get_hypothesis_entropy()
            })
        
        reasoning_steps.append({
            "step": "iterative_retrieval",
            "iterations": query_state.iteration_count,
            "iteration_details": iteration_actions,
            "final_uncertainty": query_state.get_total_uncertainty(),
            "final_entropy": query_state.get_hypothesis_entropy(),
            "converged": query_state.converged,
            "convergence_reason": query_state.convergence_reason
        })
    
    def _retrieve_evidence(
        self,
        question: str,
        entities: List[str]
    ) -> List[Dict]:
        """检索证据（简化版）"""
        evidence = []
        
        # 尝试从 lore_db 检索
        if self.lore_db and entities:
            try:
                for entity in entities[:2]:
                    result = self.lore_db.query_character(entity)
                    if result:
                        evidence.append({
                            "content": str(result)[:500],
                            "source": "lore_db",
                            "confidence": 0.9
                        })
            except Exception as e:
                print(f"[CognitiveProcessor] Lore DB检索失败: {e}")
        
        # 尝试向量检索
        if self.retriever:
            try:
                results = self.retriever.search(question, top_k=3)
                for r in results:
                    evidence.append({
                        "content": r.get("content", "")[:500],
                        "source": "vector",
                        "confidence": r.get("score", 0.7)
                    })
            except Exception as e:
                print(f"[CognitiveProcessor] 向量检索失败: {e}")
        
        return evidence
    
    def _store_in_sandbox(self, query_state: QueryState, user_id: str) -> bool:
        """存入认知沙盒"""
        if not self.sandbox_manager:
            return False
        
        try:
            # 提取新的认知观点
            new_beliefs = []
            
            # 从假设中提取
            for hypo in query_state.hypotheses.values():
                if hypo.posterior_prob > 0.7:
                    new_beliefs.append({
                        "content": hypo.description,
                        "confidence": hypo.posterior_prob,
                        "source": "inference"
                    })
            
            # 存入沙盒
            for belief in new_beliefs:
                self.sandbox_manager.propose_belief(
                    content=belief["content"],
                    source_session_id=user_id,
                    confidence=belief["confidence"]
                )
            
            return len(new_beliefs) > 0
        except Exception as e:
            print(f"[CognitiveProcessor] 沙盒存储失败: {e}")
            return False
    
    def _apply_world_mapping(self, query_state: QueryState) -> List[Dict]:
        """应用世界映射"""
        mapped = []
        
        if not self.world_mapper:
            return mapped
        
        # 尝试映射已知事实中的概念
        for fact in query_state.known_facts.values():
            try:
                mapping = self.world_mapper.map_concept(fact.content)
                if mapping:
                    mapped.append({
                        "source": mapping.source_concept,
                        "target": mapping.target_concept,
                        "confidence": mapping.confidence
                    })
            except Exception:
                pass
        
        return mapped
    
    def _generate_answer(
        self,
        question: str,
        query_state: QueryState,
        mapped_concepts: List[Dict],
        persona_context: Dict
    ) -> str:
        """生成最终回答"""
        if not self.llm_callback:
            return "[系统错误: 无法生成回答]"
        
        # 构建上下文
        context = self._build_answer_context(query_state, mapped_concepts)
        
        # 构建提示词
        if isinstance(persona_context, str):
            persona_desc = persona_context
        else:
            persona = persona_context or {}
            persona_desc = persona.get("description", "王林，冷漠深邃的修仙者")
        
        prompt = f"""你正在扮演《仙逆》中的主角王林。

{persona_desc}

用户问题：{question}

【认知推理结果】
{context}

请基于以上认知推理结果，以王林的口吻回答用户问题。
要求：
1. 保持王林冷漠、淡然、深邃的性格特点
2. 语言简洁有力，不超过300字
3. 结合推理结果中的关键信息
4. 如果是关于现实世界的问题，尝试用修仙世界的概念进行类比理解"""
        
        try:
            answer = self.llm_callback("你是王林，仙逆世界的主角。", prompt)
            return answer
        except Exception as e:
            print(f"[CognitiveProcessor] 生成回答失败: {e}")
            return "[思考中...]"
    
    def _build_answer_context(
        self,
        query_state: QueryState,
        mapped_concepts: List[Dict]
    ) -> str:
        """构建回答上下文"""
        context_parts = []
        
        # 添加最可能的假设
        most_likely = query_state.get_most_likely_hypothesis()
        if most_likely:
            context_parts.append(f"最可能的解释：{most_likely.description} (置信度: {most_likely.posterior_prob:.2f})")
        
        # 添加已知事实
        if query_state.known_facts:
            facts = [f.content[:100] for f in list(query_state.known_facts.values())[:3]]
            context_parts.append(f"已知信息：{'；'.join(facts)}")
        
        # 添加世界映射
        if mapped_concepts:
            mappings = [f"{m['source']}→{m['target']}" for m in mapped_concepts[:3]]
            context_parts.append(f"概念映射：{'；'.join(mappings)}")
        
        return "\n".join(context_parts)
    
    def _run_firewall_verification(
        self,
        query_state: QueryState,
        answer: str,
        user_id: str
    ) -> tuple[bool, List[str]]:
        """
        运行防火墙校验
        
        Returns:
            (是否通过, 晋升的信念ID列表)
        """
        if not self.firewall_pipeline:
            return True, []
        
        try:
            # 运行防火墙检查
            results = self.firewall_pipeline.check_output(
                answer,
                context={"user_id": user_id}
            )
            
            # 检查是否被阻断
            from firewall.pipeline import FirewallPipeline
            if FirewallPipeline.is_blocked(results):
                return False, []
            
            # 如果通过，尝试晋升沙盒信念
            promoted = []
            if self.sandbox_manager:
                # 触发验证和晋升
                self.sandbox_manager.verify_pending_beliefs(user_id)
                # 这里简化处理，实际应该检查晋升结果
            
            return True, promoted
        except Exception as e:
            print(f"[CognitiveProcessor] 防火墙校验失败: {e}")
            return False, []
