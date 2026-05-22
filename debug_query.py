#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""调试查询错误"""

import sys
import io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

from sqlalchemy import create_engine, text

# 连接数据库
DB_URL = "mysql+pymysql://root:123456@localhost/xianni?charset=utf8mb4"
engine = create_engine(DB_URL)

print("Testing SQLAlchemy row access...")

try:
    with engine.connect() as conn:
        # 查询单行
        result = conn.execute(text("SELECT * FROM xianni_character WHERE name = '王林'"))
        row = result.fetchone()
        print(f"Row type: {type(row)}")
        print(f"Row repr: {repr(row)}")
        
        # 尝试不同的访问方式
        print("\n--- Testing row access ---")
        
        # 方式1: row._mapping
        try:
            mapping = row._mapping
            print(f"_mapping type: {type(mapping)}")
            print(f"_mapping['name']: {mapping['name']}")
        except Exception as e:
            print(f"ERROR _mapping: {e}")
        
        # 方式2: dict(row)
        try:
            row_dict = dict(row)
            print(f"dict(row) type: {type(row_dict)}")
            print(f"dict(row)['name']: {row_dict['name']}")
        except Exception as e:
            print(f"ERROR dict(row): {e}")
        
        # 方式3: 直接索引
        try:
            name = row['name']
            print(f"row['name']: {name}")
        except Exception as e:
            print(f"ERROR row['name']: {e}")
        
        # 查询多行
        print("\n--- Testing multiple rows ---")
        result2 = conn.execute(text("SELECT * FROM xianni_character LIMIT 3"))
        rows = result2.fetchall()
        print(f"Number of rows: {len(rows)}")
        
        for i, r in enumerate(rows):
            try:
                r_dict = dict(r._mapping)
                print(f"Row {i}: name={r_dict['name']}")
            except Exception as e:
                print(f"ERROR row {i}: {e}")
                
except Exception as e:
    print(f"Connection error: {e}")
