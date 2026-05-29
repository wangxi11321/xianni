#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""测试数据库查询"""

import sys
import io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

from world_engine import DatabaseConnector

db = DatabaseConnector()
print('=== 测试数据库查询 ===')

# 测试法宝查询
print('\n1. 法宝查询 - 天逆珠:')
result = db.query_artifact('天逆珠')
print(f'结果类型: {type(result)}')
if result:
    if isinstance(result, dict):
        print(f'名称: {result.get("name")}')
        desc = result.get('description_power', '')
        print(f'描述: {desc[:100]}')
    else:
        print(f'返回 {len(result)} 条记录')
        for r in result[:3]:
            print(f'  - {r.get("name")}')
else:
    print('无结果')

# 测试境界查询
print('\n2. 境界查询 - 筑基:')
result = db.query_realm('筑基')
print(f'结果类型: {type(result)}')
if result:
    for r in result[:3]:
        print(f'  - {r.get("realm_name")}: {r.get("description", "")[:50]}')
else:
    print('无结果')

# 测试角色查询
print('\n3. 角色查询 - 王林:')
result = db.query_character('王林')
print(f'结果类型: {type(result)}')
if result:
    print(f'名称: {result.get("name")}')
    print(f'关系: {result.get("relation_to_wanglin")}')
else:
    print('无结果')
