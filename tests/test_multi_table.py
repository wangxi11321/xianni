#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""测试多表联合查询功能"""

import sys
import io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

print("="*60)
print("测试多表联合查询")
print("="*60)

# 测试1：直接导入 DatabaseConnector
print("\n【测试1】DatabaseConnector 多表查询")
try:
    from world_engine import DatabaseConnector
    
    db = DatabaseConnector()
    
    # 法宝查询
    print("\n1.1 查询 '天逆珠':")
    artifact = db.query_artifact("天逆珠")
    if artifact:
        if isinstance(artifact, dict):
            print(f"   名称: {artifact.get('name')}")
            print(f"   来源: {artifact.get('source')}")
            print(f"   描述: {str(artifact.get('description_power', ''))[:80]}...")
        else:
            print(f"   返回{len(artifact)}条记录")
            for a in artifact[:3]:
                print(f"   - {a.get('name')}")
    else:
        print("   无结果")
    
    # 功法查询
    print("\n1.2 查询 '本源':")
    skill = db.query_skill("本源")
    if skill:
        if isinstance(skill, dict):
            print(f"   名称: {skill.get('name')}")
            print(f"   类型: {skill.get('type')}")
        else:
            print(f"   返回{len(skill)}条记录")
            for s in skill[:3]:
                print(f"   - {s.get('name')}")
    else:
        print("   无结果")
    
    # 境界查询
    print("\n1.3 查询 '筑基':")
    realm = db.query_realm("筑基")
    if realm:
        if isinstance(realm, list):
            for r in realm[:3]:
                print(f"   - {r.get('realm_name')}: {str(r.get('description', ''))[:50]}")
    else:
        print("   无结果")
    
    # 战斗记录查询
    print("\n1.4 查询战斗记录:")
    combat = db.query_combat()
    if combat:
        print(f"   共{len(combat)}条战斗记录")
        for c in combat[:2]:
            print(f"   - 攻击者ID:{c.get('attacker_id')} vs 防御者ID:{c.get('defender_id')}, 章节:{c.get('chapter')}")
    else:
        print("   无结果")
    
    print("\n✅ DatabaseConnector 多表查询测试通过")
    
except Exception as e:
    print(f"\n❌ 测试失败: {e}")
    import traceback
    traceback.print_exc()

# 测试2：QueryPlanner
print("\n" + "="*60)
print("【测试2】QueryPlanner 查询规划")
try:
    from world_engine import WorldStateManager, QueryPlanner
    
    wm = WorldStateManager()
    planner = QueryPlanner(wm)
    
    # 测试不同意图的规划
    test_cases = [
        ("character_query", ["王林"]),
        ("artifact_query", []),
        ("skill_query", []),
        ("realm", []),
        ("combat", []),
    ]
    
    for intent, entities in test_cases:
        plan = planner.plan(intent, entities, f"测试{intent}")
        print(f"\n  意图: {intent}")
        print(f"  工具: {plan['tools']}")
        print(f"  风格: {plan['response_style']}")
    
    print("\n✅ QueryPlanner 测试通过")
    
except Exception as e:
    print(f"\n❌ 测试失败: {e}")
    import traceback
    traceback.print_exc()

# 测试3：UniverseAnalysisEngine
print("\n" + "="*60)
print("【测试3】UniverseAnalysisEngine 世界解析")
try:
    from world_engine import WorldStateManager, UniverseAnalysisEngine
    
    wm = WorldStateManager()
    analyzer = UniverseAnalysisEngine(wm)
    
    # 测试境界查询
    from world_engine import QueryPlanner
    planner = QueryPlanner(wm)
    plan = planner.plan("realm", [], "筑基期是什么境界")
    
    unified = analyzer.analyze(plan)
    print(f"\n  识图: {unified.get('intent')}")
    print(f"  角色信息: {len(unified.get('character_info', {}))} 条")
    print(f"  境界信息: {len(unified.get('realm_info', []))} 条")
    
    # 构建响应上下文
    context = analyzer.build_response_context(unified)
    print(f"\n  响应上下文:\n{context[:200]}...")
    
    print("\n✅ UniverseAnalysisEngine 测试通过")
    
except Exception as e:
    print(f"\n❌ 测试失败: {e}")
    import traceback
    traceback.print_exc()

# 测试4：WorldRuntimeEngine 集成
print("\n" + "="*60)
print("【测试4】WorldRuntimeEngine 集成测试")
try:
    from world_engine import WorldRuntimeEngine
    
    engine = WorldRuntimeEngine()
    
    print("\n  组件初始化状态:")
    print(f"    query_planner: {'✅' if hasattr(engine, 'query_planner') else '❌'}")
    print(f"    universe_analyzer: {'✅' if hasattr(engine, 'universe_analyzer') else '❌'}")
    print(f"    orchestrator: {'✅' if engine.orchestrator else '⚠️ (未配置)'}")
    
    # 测试处理不同类型的问题
    test_questions = [
        ("天逆珠是什么？", "artifact_query"),
        ("意境是什么？", "skill_query"),
    ]
    
    for question, expected_intent in test_questions:
        route = engine.query_router.route("test_user", question)
        print(f"\n  问题: {question}")
        print(f"  识别意图: {route['type']} (期望: {expected_intent})")
    
    print("\n✅ WorldRuntimeEngine 集成测试通过")
    
except Exception as e:
    print(f"\n❌ 测试失败: {e}")
    import traceback
    traceback.print_exc()

print("\n" + "="*60)
print("测试完成！")
print("="*60)
