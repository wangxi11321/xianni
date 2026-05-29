#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""测试MySQL连接"""

import sys
import io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

print("Python version:", sys.version)
print()

try:
    import pymysql
    print("[OK] pymysql installed, version:", pymysql.__version__)
    
    # 尝试连接xianni数据库
    try:
        conn = pymysql.connect(
            host='localhost',
            user='root',
            password='123456',
            database='xianni',
            charset='utf8mb4'
        )
        print("[OK] Connected to xianni database!")
        
        cursor = conn.cursor()
        cursor.execute("SHOW TABLES")
        tables = cursor.fetchall()
        print("\nTables in xianni database:")
        for table in tables:
            print("  -", table[0])
        
        # 如果有角色表，查询数据
        cursor.execute("SHOW TABLES LIKE '%character%'")
        char_tables = cursor.fetchall()
        if char_tables:
            char_table = char_tables[0][0]
            print(f"\nFound character table: {char_table}")
            cursor.execute(f"SELECT * FROM {char_table} LIMIT 3")
            rows = cursor.fetchall()
            print("Sample data:")
            for row in rows:
                print("  ", row)
        
        cursor.close()
        conn.close()
        
    except Exception as e:
        print("[ERROR] Database connection failed:", str(e))
        
except ImportError:
    print("[INFO] pymysql not installed")
