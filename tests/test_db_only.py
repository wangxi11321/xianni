#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""只测试数据库连接"""

import sys
import io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

from world_engine import DatabaseConnector

print("Testing DatabaseConnector...")
db = DatabaseConnector()

print("\n=== Testing query_character ===")
char = db.query_character('王林')
print(f"Result type: {type(char)}")
if char:
    print(f"Name: {char.get('name')}")
    print(f"Alias: {char.get('alias')}")
    print(f"Relation: {char.get('relation_to_wanglin')}")

print("\n=== Testing query_all_characters ===")
chars = db.query_all_characters()
print(f"Number of characters: {len(chars)}")
for name in list(chars.keys())[:5]:
    print(f"  - {name}")
    char_data = chars[name]
    print(f"    Type: {type(char_data)}")