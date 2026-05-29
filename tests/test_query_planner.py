#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""测试 QueryPlanner"""

import sys
import io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

from query_planner import QueryPlanner, EvidenceChainBuilder

# 创建模拟的world_manager
class MockDB:
    def query_character(self, name):
        return {'name': name, 'relation_to_wanglin': '本人', 'personality': '冷漠'}

class MockWorldManager:
    db = MockDB()

planner = QueryPlanner(
    world_manager=MockWorldManager(),
    llm_callback=None  # 不使用LLM做复杂度分析
)

# 测试问题
questions = [
    '天逆珠是什么？',
    '王林和藤化元的关系？',
    '为什么王林越来越冷漠？',
    '王林和李慕婉的感情发展？'
]

for q in questions:
    plan = planner.plan(q)
    print('问题:', q)
    print('  复杂度:', plan["complexity"])
    print('  维度:', plan["dimensions"])
    print('  查询计划:', len(plan["execution_plan"]), '步')
    print()
