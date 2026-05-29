#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""测试升级后的认知查询引擎 - 真正的Query Planner"""

import sys
sys.path.append(r'd:\AI 项目\RAG 练习\milvus_honor')

from world_engine import WorldStateManager
from query_planner import CognitiveQueryEngine
from agents import call_llm

# 初始化
wm = WorldStateManager()

# 测试问题列表（复杂问题）
test_questions = [
    "王林参与过哪些战斗？",  # 需要联表：character + combat_record
    "李慕婉的境界变化历史？",  # 需要联表：character + realm_history
    "王林的战斗记录和境界变化？",  # 需要联表：character + combat_record + realm_history
    "谁和王林有战斗记录？",  # 需要联表：character + combat_record
    "柳眉的境界历史和与王林的关系？",  # 需要联表：character + realm_history + graph
    "为什么王林后期越来越冷漠？"  # 复杂推理问题
]

print("=" * 70)
print("[测试升级后的认知查询引擎 - 真正的Query Planner]")
print("=" * 70)

# 创建认知查询引擎（使用真实LLM）
try:
    engine = CognitiveQueryEngine(world_manager=wm, llm_callback=call_llm)
    print("[OK] CognitiveQueryEngine 初始化成功（使用LLM）")
except Exception as e:
    print(f"[ERR] CognitiveQueryEngine 初始化失败: {e}")
    sys.exit(1)

for i, question in enumerate(test_questions, 1):
    print(f"\n{'='*70}")
    print(f"[测试 {i}] {question}")
    print(f"{'='*70}")
    
    try:
        result = engine.query(question)
        
        # 打印意图分析结果
        print("\n[意图分析]:")
        intent = result.get("intent", {})
        print(f"   - 查询类型: {intent.get('query_type', '未知')}")
        print(f"   - 复杂度: {intent.get('complexity', '未知')}")
        root_goal = intent.get('root_goal', '')
        print(f"   - 根目标: {root_goal[:50]}..." if len(root_goal) > 50 else f"   - 根目标: {root_goal}")
        print(f"   - 推理深度: {result.get('reasoning_depth', 0)} 层")
        
        # 打印规划图
        print("\n[规划图]:")
        plan = result.get("plan", {})
        goals = plan.get("goals", {})
        for goal_id, goal_info in goals.items():
            status_icon = "[OK]" if goal_info["status"] == "completed" else "[--]"
            print(f"   {status_icon} [{goal_id}] {goal_info['goal_type']}: {goal_info['description']}")
            print(f"      └─ 工具: {goal_info['tools']}")
            print(f"      └─ 依赖: {goal_info['dependencies'] or '无'}")
        
        # 打印证据链
        print("\n[证据链]:")
        evidence = result.get("evidence_chain", [])
        for j, e in enumerate(evidence[:5], 1):
            content = e.get("content", "")[:60]
            print(f"   {j}. [{e.get('source', '未知')}] {content}...")
        
        # 打印回答和置信度
        answer = result.get("answer", "")
        confidence = result.get("confidence", 0.0)
        print(f"\n[回答]: {answer}")
        print(f"\n[置信度]: {confidence:.2%}")
        
    except Exception as e:
        print(f"[ERR] 查询失败: {e}")
        import traceback
        traceback.print_exc()

print("\n" + "="*70)
print("[测试完成]")
print("="*70)