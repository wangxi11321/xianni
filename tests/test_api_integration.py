#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""API集成测试 - 多表联合查询"""

import sys
import io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

import requests
import json

BASE_URL = "http://localhost:9000"

def test_api():
    print("="*60)
    print("API 集成测试 - 多表联合查询")
    print("="*60)

    # 1. 健康检查
    print("\n【1】健康检查")
    try:
        resp = requests.get(f"{BASE_URL}/api/health")
        print(f"    状态: {resp.status_code}")
        data = resp.json()
        print(f"    MySQL: {data.get('milvus', 'N/A')}")
        print(f"    引擎: {data.get('engine', 'N/A')}")
    except Exception as e:
        print(f"    ❌ 失败: {e}")
        return

    # 2. 测试不同意图
    test_cases = [
        ("天逆珠是什么？", "法宝查询"),
        ("意境是什么？", "功法查询"),
        ("筑基期是什么境界？", "境界查询"),
        ("王林和藤化元战斗结果？", "战斗查询"),
        ("李慕婉是谁？", "角色查询"),
    ]

    for question, desc in test_cases:
        print(f"\n【{desc}】")
        print(f"    问题: {question}")
        try:
            resp = requests.post(
                f"{BASE_URL}/api/chat",
                json={"user_id": "test_user", "message": question},
                timeout=30
            )
            data = resp.json()
            answer = data.get("answer", "")[:150]
            print(f"    回答: {answer}...")
        except Exception as e:
            print(f"    ❌ 失败: {e}")

    print("\n" + "="*60)
    print("测试完成！")
    print("="*60)

if __name__ == "__main__":
    test_api()
