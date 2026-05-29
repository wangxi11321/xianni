#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
从 MySQL 读取角色关系，写入 Neo4j 图谱
- 角色表 relation_to_wanglin 字段 → 王林与该角色的关系
- 战斗记录表 attacker/defender → 对手关系
"""
import sys
import os

sys.stdout.reconfigure(encoding='utf-8')

os.environ['NO_PROXY'] = '*'
os.environ['http_proxy'] = ''
os.environ['https_proxy'] = ''

from dotenv import load_dotenv
load_dotenv()


def relation_to_type(text):
    """将 relation_to_wanglin 文本映射为图谱关系类型"""
    if not text:
        return "因果", 2
    t = text.strip()
    mapping = {
        "道侣": ("道侣", 10),
        "兄弟": ("兄弟", 8),
        "仇人": ("仇人", 10),
        "师兄": ("师兄", 7),
        "师父": ("师徒", 7),
        "师尊": ("师徒", 8),
        "徒弟": ("师徒", 6),
        "对手": ("对手", 6),
        "宿敌": ("宿敌", 9),
        "主仆": ("主仆", 5),
        "因果": ("因果", 3),
        "道友": ("道友", 3),
        "前辈": ("道友", 3),
        "晚辈": ("因果", 2),
        "朋友": ("道友", 4),
        "情人": ("情缘", 6),
        "结拜兄弟": ("兄弟", 9),
    }
    for key, val in mapping.items():
        if key in t:
            return val
    # 默认
    return "因果", 2


def main():
    from graph_store import GraphStore

    # 连接 MySQL
    try:
        from world_engine import DatabaseConnector
        db = DatabaseConnector()
    except Exception as e:
        print(f"[ERROR] MySQL 连接失败: {e}")
        return

    if not db.engine:
        print("[ERROR] MySQL 不可用")
        return

    # 连接 Neo4j
    gs = GraphStore()
    if not gs.driver:
        print("[ERROR] Neo4j 连接失败")
        return

    written = 0

    # 1. 从角色表读取 relation_to_wanglin
    characters = db.query_all_characters()
    print(f"\n[1] 从角色表读取 {len(characters)} 个角色...")

    for name, info in characters.items():
        relation_text = info.get("relation_to_wanglin", "")
        if not relation_text or relation_text == "无":
            continue

        rel_type, weight = relation_to_type(relation_text)

        # 写入 Neo4j: 王林 → 该角色
        gs.add_character(name)
        gs.add_character("王林")
        gs.add_relationship("王林", name, rel_type, weight)
        written += 1
        print(f"  {name} --[{rel_type} w={weight}]--> 王林  ({relation_text})")

    print(f"  写入 {written} 条王林相关关系")

    # 2. 从战斗记录读取对手关系
    print(f"\n[2] 从战斗记录读取对手关系...")
    combat_count = 0

    try:
        from sqlalchemy import text
        with db.engine.connect() as conn:
            result = conn.execute(text(
                "SELECT attacker_name, defender_name, result "
                "FROM xianni_combat_record WHERE attacker_name IS NOT NULL AND defender_name IS NOT NULL"
            ))
            rows = result.fetchall()
            cols = result.keys()
            combat_records = [dict(zip(cols, r)) for r in rows]

        seen = set()
        for c in combat_records:
            a = c.get("attacker_name", "").strip()
            d = c.get("defender_name", "").strip()
            if not a or not d or a == d:
                continue
            key = tuple(sorted([a, d]))
            if key in seen:
                continue
            seen.add(key)

            gs.add_character(a)
            gs.add_character(d)
            gs.add_relationship(a, d, "对手", 3)
            combat_count += 1
            print(f"  {a} --[对手]--> {d}  ({c.get('result', '')})")

    except Exception as e:
        print(f"  [WARN] 战斗记录查询失败: {e}")

    print(f"  写入 {combat_count} 条对手关系")

    # 3. 统计
    print(f"\n[3] Neo4j 图谱统计:")
    stats = gs.get_graph_stats()
    print(f"  角色数: {stats.get('total_characters', 0)}")
    print(f"  关系数: {stats.get('total_relationships', 0)}")
    print(f"  关系类型: {stats.get('relation_types', {})}")
    print(f"\n完成！共写入 {written + combat_count} 条关系")

    gs.close()


if __name__ == "__main__":
    main()
