#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""检查数据库表结构"""

import sys
sys.path.append(r'd:\AI 项目\RAG 练习\milvus_honor')

from world_engine import DatabaseConnector

db = DatabaseConnector()

# 检查表结构
tables = ["xianni_character", "xianni_combat_record", "xianni_character_realm_history"]

for table in tables:
    print(f"\n{'='*50}")
    print(f"[表结构] {table}")
    print(f"{'='*50}")
    
    # 使用 SHOW COLUMNS 查询表结构
    try:
        sql = f"SHOW COLUMNS FROM {table}"
        result = db.execute_sql(sql)
        if result:
            print(f"字段列表:")
            for row in result:
                print(f"  - {row['Field']} ({row['Type']})")
        else:
            print("  [ERR] 查询失败")
    except Exception as e:
        print(f"  [ERR] {e}")

print("\n" + "="*50)
print("[检查完成]")
print("="*50)
