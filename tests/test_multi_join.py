#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""测试复杂问题联表查询能力"""

import sys
sys.path.append(r'd:\AI 项目\RAG 练习\milvus_honor')

from world_engine import WorldStateManager
from query_planner import CognitiveQueryEngine
from agents import call_llm

# 初始化
wm = WorldStateManager()

# 测试问题列表（需要联表查询的复杂问题）
test_questions = [
    "王林参与过哪些战斗？",  # 需要联表：character + combat_record
    "李慕婉的境界变化历史？",  # 需要联表：character + realm_history
    "王林的战斗记录和境界变化？",  # 需要联表：character + combat_record + realm_history
    "谁和王林有战斗记录？",  # 需要联表：character + combat_record
    "柳眉的境界历史和与王林的关系？"  # 需要联表：character + realm_history + graph
]

print("=" * 60)
print("[测试复杂问题联表查询能力]")
print("=" * 60)

# 创建认知查询引擎（使用真实LLM）
try:
    engine = CognitiveQueryEngine(world_manager=wm, llm_callback=call_llm)
    print("[OK] CognitiveQueryEngine 初始化成功（使用LLM）")
except Exception as e:
    print(f"[ERR] CognitiveQueryEngine 初始化失败: {e}")
    sys.exit(1)

for i, question in enumerate(test_questions, 1):
    print(f"\n{''.join(['=']*60)}")
    print(f"[测试 {i}] {question}")
    print(f"{''.join(['=']*60)}")
    
    try:
        result = engine.query(question)
        
        # 打印意图分析结果
        print("\n[意图分析]:")
        intent = result.get("intent", {})
        print(f"   - 查询类型: {intent.get('query_type', '未知')}")
        print(f"   - 复杂度: {intent.get('complexity', '未知')}")
        print(f"   - 维度: {intent.get('dimensions', [])}")
        print(f"   - 实体: {intent.get('entities', {})}")
        
        # 打印查询计划
        print("\n[查询计划]:")
        plan = result.get("plan", {})
        print(f"   - 需要工具: {plan.get('tools_needed', [])}")
        sql = plan.get("sql", "")
        print(f"   - 生成的SQL: {'未生成' if not sql else sql}")
        
        # 打印证据链
        print("\n[证据链]:")
        evidence = result.get("evidence_chain", {}).get("evidence", [])
        for j, e in enumerate(evidence[:5], 1):
            content = e.get("content", "")[:50]
            print(f"   {j}. [{e.get('source', '未知')}] {content}...")
        
        # 打印回答
        answer = result.get("answer", "")[:150]
        print(f"\n[回答]: {answer}...")
        
    except Exception as e:
        print(f"[ERR] 查询失败: {e}")

print("\n" + "=" * 60)
print("[测试完成]")
print("=" * 60)
