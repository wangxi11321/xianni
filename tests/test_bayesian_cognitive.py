#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
测试贝叶斯认知查询引擎
验证 Evidence-based Reasoning 架构：
1. 假设生成（均匀初始概率）
2. 证据召回
3. 贝叶斯信念更新（更新假设概率）
4. 不确定性分析
5. 动态规划
6. 最终推理
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from query_planner import (
    CognitiveQueryEngine,
    CognitiveState,
    CognitiveStateManager,
    BayesianUpdater,
    Evidence,
    Hypothesis
)


def test_bayesian_update():
    """测试贝叶斯信念更新机制"""
    print("="*60)
    print("测试1: 贝叶斯信念更新机制")
    print("="*60)
    
    # 创建认知状态
    state = CognitiveState()
    
    # 添加假设（模拟"王林为什么冷漠"的场景）
    state.add_hypothesis("hypo_trauma", "李慕婉死亡导致情感创伤", 0.25)
    state.add_hypothesis("hypo_killing", "长期杀戮导致情感钝化", 0.25)
    state.add_hypothesis("hypo_loneliness", "长期孤独导致人格封闭", 0.25)
    state.add_hypothesis("hypo_revenge", "长期复仇执念导致人格异化", 0.25)
    
    print("\n初始假设概率（均匀分布）:")
    for hypo_id, hypo in state.hypotheses.items():
        print(f"  {hypo_id}: {hypo.description} = {hypo.posterior_prob:.2%}")
    
    # 创建贝叶斯更新器
    updater = BayesianUpdater()
    
    # 证据1: 发现"李慕婉死亡"
    evidence1 = Evidence("ev1", "李慕婉死亡后，王林性格出现明显转折", "vector", confidence=0.9)
    state.add_evidence("ev1", "李慕婉死亡后，王林性格出现明显转折", "vector", confidence=0.9)
    
    # 更新假设概率
    updates = updater.update_all_hypotheses(evidence1, state)
    
    print("\n证据1: 李慕婉死亡后，王林性格出现明显转折")
    print("贝叶斯更新后:")
    for hypo_id, hypo in state.hypotheses.items():
        delta = updates.get(hypo_id, {}).get("delta", 0)
        print(f"  {hypo_id}: {hypo.description} = {hypo.posterior_prob:.2%} (变化: {'+' if delta > 0 else ''}{delta:.2%})")
    
    # 证据2: 发现"王林长期征战"
    evidence2 = Evidence("ev2", "王林经历无数战斗，杀戮无数", "sql", confidence=0.85)
    state.add_evidence("ev2", "王林经历无数战斗，杀戮无数", "sql", confidence=0.85)
    
    # 更新假设概率
    updates = updater.update_all_hypotheses(evidence2, state)
    
    print("\n证据2: 王林经历无数战斗，杀戮无数")
    print("贝叶斯更新后:")
    for hypo_id, hypo in state.hypotheses.items():
        delta = updates.get(hypo_id, {}).get("delta", 0)
        print(f"  {hypo_id}: {hypo.description} = {hypo.posterior_prob:.2%} (变化: {'+' if delta > 0 else ''}{delta:.2%})")
    
    # 证据3: 发现"王林长期独处"
    evidence3 = Evidence("ev3", "王林长期孤独修炼，极少与人交往", "vector", confidence=0.8)
    state.add_evidence("ev3", "王林长期孤独修炼，极少与人交往", "vector", confidence=0.8)
    
    # 更新假设概率
    updates = updater.update_all_hypotheses(evidence3, state)
    
    print("\n证据3: 王林长期孤独修炼，极少与人交往")
    print("贝叶斯更新后:")
    for hypo_id, hypo in state.hypotheses.items():
        delta = updates.get(hypo_id, {}).get("delta", 0)
        print(f"  {hypo_id}: {hypo.description} = {hypo.posterior_prob:.2%} (变化: {'+' if delta > 0 else ''}{delta:.2%})")
    
    # 计算信息熵
    entropy = state.get_hypothesis_entropy()
    print(f"\n假设分布信息熵: {entropy:.3f} (越低越确定)")
    
    # 获取最可能的假设
    top_hypo = state.get_most_likely_hypothesis()
    print(f"最可能的假设: {top_hypo.description} ({top_hypo.posterior_prob:.2%})")


def test_cognitive_state_initialization():
    """测试认知状态初始化"""
    print("\n" + "="*60)
    print("测试2: 认知状态初始化")
    print("="*60)
    
    # 创建状态管理器
    manager = CognitiveStateManager()
    
    # 从问题初始化
    question = "为什么王林后期越来越冷漠？"
    state = manager.initialize_from_question(question)
    
    print(f"\n问题: {question}")
    print("\n已知事实:")
    for fact_id, belief in state.beliefs.items():
        print(f"  - [{belief.confidence:.1%}] {belief.content}")
    
    print("\n认知缺口:")
    for unknown_id, unknown in state.unknowns.items():
        print(f"  - [{unknown.importance:.1%}] {unknown.question}")
    
    print("\n初始假设（均匀分布）:")
    for hypo_id, hypo in state.hypotheses.items():
        print(f"  - [{hypo.prior_prob:.1%}] {hypo.description}")


def test_uncertainty_reduction():
    """测试不确定性减少过程"""
    print("\n" + "="*60)
    print("测试3: 不确定性减少过程")
    print("="*60)
    
    # 创建状态
    state = CognitiveState()
    
    # 添加假设
    state.add_hypothesis("hypo_a", "假设A", 0.25)
    state.add_hypothesis("hypo_b", "假设B", 0.25)
    state.add_hypothesis("hypo_c", "假设C", 0.25)
    state.add_hypothesis("hypo_d", "假设D", 0.25)
    
    updater = BayesianUpdater()
    
    print(f"初始熵: {state.get_hypothesis_entropy():.3f}")
    
    # 添加支持假设A的证据
    evidence = Evidence("ev1", "强烈支持假设A的证据", "source", confidence=0.9)
    state.add_evidence("ev1", "强烈支持假设A的证据", "source", confidence=0.9)
    updater.update_all_hypotheses(evidence, state)
    
    print(f"添加证据后熵: {state.get_hypothesis_entropy():.3f}")
    
    # 检查冲突假设
    conflicting = state.get_conflicting_hypotheses()
    print(f"冲突假设数量: {len(conflicting)}")


def test_bayesian_formula():
    """验证贝叶斯公式正确性"""
    print("\n" + "="*60)
    print("测试4: 贝叶斯公式验证")
    print("="*60)
    
    updater = BayesianUpdater()
    
    # 测试标准贝叶斯更新
    # P(H|E) = P(E|H) * P(H) / P(E)
    # 如果 P(H)=0.5, P(E|H)=0.9, P(E|¬H)=0.1
    # 则 P(H|E) ≈ 0.9
    
    prior = 0.5
    likelihood = 0.9
    result = updater._bayesian_update(prior, likelihood, 1.0)
    
    print(f"先验概率 P(H) = {prior}")
    print(f"似然度 P(E|H) = {likelihood}")
    print(f"后验概率 P(H|E) ≈ {result:.4f}")
    print(f"预期值 ≈ 0.9")
    
    # 验证优势比计算
    odds = prior / (1 - prior)
    likelihood_ratio = likelihood / 0.5  # P(E|¬H) = 0.5
    posterior_odds = odds * likelihood_ratio
    expected = posterior_odds / (1 + posterior_odds)
    print(f"\n优势比验证:")
    print(f"  先验优势比 O(H) = {odds}")
    print(f"  似然比 LR = {likelihood_ratio}")
    print(f"  后验优势比 O(H|E) = {posterior_odds}")
    print(f"  后验概率 P(H|E) = {expected:.4f}")


if __name__ == "__main__":
    test_bayesian_update()
    test_cognitive_state_initialization()
    test_uncertainty_reduction()
    test_bayesian_formula()
    
    print("\n" + "="*60)
    print("所有测试完成！")
    print("="*60)