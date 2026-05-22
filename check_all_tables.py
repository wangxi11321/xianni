#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""查看xianni库所有表的数据"""

import sys
import io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

import pymysql

conn = pymysql.connect(
    host='localhost',
    user='root',
    password='123456',
    database='xianni',
    charset='utf8mb4'
)

cursor = conn.cursor()

# 获取所有表
cursor.execute("SHOW TABLES")
tables = cursor.fetchall()

print("="*60)
print("xianni 数据库中的所有表：")
print("="*60)

for table in tables:
    table_name = table[0]
    print(f"\n### {table_name} ###")

    # 获取表结构
    cursor.execute(f"DESCRIBE {table_name}")
    columns = cursor.fetchall()
    print("字段:")
    for col in columns:
        print(f"  {col[0]}: {col[1]}")

    # 获取数据条数
    cursor.execute(f"SELECT COUNT(*) FROM {table_name}")
    count = cursor.fetchone()[0]
    print(f"数据条数: {count}")

    # 获取前3条数据
    if count > 0:
        cursor.execute(f"SELECT * FROM {table_name} LIMIT 3")
        rows = cursor.fetchall()
        print("示例数据:")
        for row in rows:
            # 只显示前几个字段
            preview = str(row)[:150] + "..." if len(str(row)) > 150 else str(row)
            print(f"  {preview}")

conn.close()
