#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Graph Store - 角色关系知识图谱 (Neo4j 版本)
使用 Neo4j 图数据库存储角色关系
支持：关系路径查询、N跳邻居查询、关系权重分析
"""
import os
from typing import Optional, List, Dict

from neo4j import GraphDatabase, Driver, Session
from dotenv import load_dotenv
load_dotenv()

# Neo4j 配置
NEO4J_URI = os.environ.get("NEO4J_URI", "bolt://localhost:7687")
NEO4J_USER = os.environ.get("NEO4J_USER", "neo4j")
NEO4J_PASSWORD = os.environ.get("NEO4J_PASSWORD", "12345678")


# ==================== 关系定义 ====================

RELATIONSHIP_DATA = [
    # (source, target, relation_type, weight)
    ("王林", "李慕婉", "道侣", 10),
    ("王林", "司徒南", "兄弟", 8),
    ("王林", "藤化元", "仇人", 10),
    ("王林", "清水仙君", "师兄", 7),
    ("王林", "周佚", "兄弟", 6),
    ("王林", "许立国", "主仆", 5),
    ("王林", "拓森", "宿敌", 9),
    ("王林", "柳眉", "情缘", 4),
    ("王林", "连道非", "兄弟", 7),
    ("王林", "云雀子", "师祖", 6),
    ("王林", "古道", "对手", 5),
    ("王林", "雷吉", "对手", 4),
    ("王林", "青霜", "因果", 3),
    ("王林", "周茹", "因果", 3),
    ("王林", "遁天", "师徒", 5),
    ("王林", "掌尊", "对手", 6),
    ("王林", "贪狼", "因果", 3),
    ("王林", "谢青", "因果", 2),
    ("王林", "墨智", "道友", 3),
    ("王林", "十三", "师徒", 6),

    # 李慕婉的关系
    ("李慕婉", "柳眉", "师姐妹", 4),
    ("李慕婉", "周佚", "因果", 3),

    # 其他角色间的关系
    ("司徒南", "拓森", "对手", 6),
    ("清水仙君", "周佚", "道友", 3),
    ("连道非", "拓森", "对手", 5),
]


class GraphStore:
    """
    角色关系知识图谱 (Neo4j)

    节点: Character {name, type}
    边:   RELATES {relation_type, weight}
    """

    def __init__(self, uri=NEO4J_URI, user=NEO4J_USER, password=NEO4J_PASSWORD):
        self.driver: Optional[Driver] = None
        self._uri = uri
        self._user = user
        self._password = password
        self._connect()
        self._ensure_data()

    def _connect(self):
        """连接 Neo4j"""
        try:
            self.driver = GraphDatabase.driver(
                self._uri,
                auth=(self._user, self._password),
                connection_acquisition_timeout=10,
            )
            # 测试连接
            with self.driver.session() as session:
                session.run("RETURN 1")
        except Exception as e:
            print(f"⚠ Neo4j连接失败: {e}")
            self.driver = None

    def _session(self) -> Session:
        """获取会话"""
        if not self.driver:
            raise RuntimeError("Neo4j 未连接")
        return self.driver.session(database="neo4j")

    def _ensure_data(self):
        """确保节点和边存在"""
        if not self.driver:
            return
        with self._session() as session:
            # 创建唯一索引
            session.run(
                "CREATE CONSTRAINT character_name IF NOT EXISTS "
                "FOR (c:Character) REQUIRE c.name IS UNIQUE"
            )
            # 先创建所有节点
            all_chars = set()
            for src, tgt, _, _ in RELATIONSHIP_DATA:
                all_chars.add(src)
                all_chars.add(tgt)
            for char in all_chars:
                session.run(
                    "MERGE (c:Character {name: $name})", name=char
                )
            # 再创建/更新关系（确保 weight 写入）
            for src, tgt, rel_type, weight in RELATIONSHIP_DATA:
                session.run("""
                    MATCH (a:Character {name: $src}), (b:Character {name: $tgt})
                    MERGE (a)-[r:RELATES {relation_type: $rel_type}]->(b)
                    SET r.weight = $weight
                """, src=src, tgt=tgt, rel_type=rel_type, weight=weight)

    # ==================== 查询接口 ====================

    def get_relationship(self, char_a: str, char_b: str) -> Optional[dict]:
        """
        获取两个角色之间的关系（直接 + 最短路径）
        """
        if not self.driver:
            return None
        with self._session() as session:
            # 先查直接关系
            result = session.run("""
                MATCH (a:Character {name: $a})-[r:RELATES]-(b:Character {name: $b})
                RETURN r.relation_type AS relation_type, r.weight AS weight
            """, a=char_a, b=char_b)
            record = result.single()
            if record:
                return {
                    "source": char_a,
                    "target": char_b,
                    "relation": record["relation_type"],
                    "weight": record["weight"],
                    "direct": True,
                }

            # 查最短路径（最多3跳）
            result = session.run("""
                MATCH (a:Character {name: $a}), (b:Character {name: $b}),
                      p = shortestPath((a)-[:RELATES*..3]-(b))
                WHERE a <> b
                RETURN p
            """, a=char_a, b=char_b)
            record = result.single()
            if record:
                path = record["p"]
                nodes = [n["name"] for n in path.nodes]
                relations = []
                for rel in path.relationships:
                    relations.append({
                        "from": rel.start_node["name"],
                        "to": rel.end_node["name"],
                        "relation": rel["relation_type"],
                        "weight": rel["weight"],
                    })
                return {
                    "source": char_a,
                    "target": char_b,
                    "path": nodes,
                    "relations": relations,
                    "direct": False,
                    "hops": len(nodes) - 1,
                }
        return None

    def get_neighbors(self, character: str, depth: int = 1) -> list:
        """获取角色的N跳邻居"""
        if not self.driver:
            return []
        with self._session() as session:
            if depth == 1:
                result = session.run("""
                    MATCH (c:Character {name: $name})-[r:RELATES]-(neighbor)
                    RETURN neighbor.name AS name,
                           r.relation_type AS relation_type,
                           r.weight AS weight
                    ORDER BY r.weight DESC
                """, name=character)
                return [
                    {
                        "name": row["name"],
                        "relation": row["relation_type"],
                        "weight": row["weight"],
                    }
                    for row in result
                ]
            else:
                # 多跳：BFS 到指定深度
                depth_int = int(depth) if depth else 2
                result = session.run(f"""
                    MATCH path = (c:Character {{name: $name}})-[:RELATES*1..{depth_int}]-(other)
                    WHERE other <> c
                    WITH other, path, length(path) AS hops
                    ORDER BY hops
                    RETURN other.name AS name,
                           hops,
                           [n IN nodes(path) | n.name] AS path_nodes
                """, name=character)
                seen = set()
                neighbors = []
                for row in result:
                    name = row["name"]
                    if name not in seen:
                        seen.add(name)
                        neighbors.append({
                            "name": name,
                            "hops": row["hops"],
                            "path": row["path_nodes"],
                        })
                return neighbors

    def get_all_relationships(self, character: str) -> list:
        """获取角色的所有关系（2跳深度）"""
        return self.get_neighbors(character, depth=2)

    def find_path(self, char_a: str, char_b: str) -> Optional[list]:
        """查找两个角色之间的关系路径"""
        if not self.driver:
            return None
        with self._session() as session:
            result = session.run("""
                MATCH (a:Character {name: $a}), (b:Character {name: $b}),
                      p = shortestPath((a)-[:RELATES*..5]-(b))
                WHERE a <> b
                RETURN [n IN nodes(p) | n.name] AS path
            """, a=char_a, b=char_b)
            record = result.single()
            return record["path"] if record else None

    def get_graph_stats(self) -> dict:
        """获取图谱统计信息"""
        if not self.driver:
            return {}
        with self._session() as session:
            nodes_count = session.run("MATCH (c:Character) RETURN count(c) AS cnt").single()["cnt"]
            edges_count = session.run("MATCH ()-[r:RELATES]->() RETURN count(r) AS cnt").single()["cnt"]
            # 连通分量（简化：查王林的连通分量大小）
            component = session.run("""
                MATCH (c:Character {name: '王林'})-[:RELATES*]-(other)
                RETURN count(DISTINCT other) + 1 AS cnt
            """).single()
            component_size = component["cnt"] if component else 0

            # 关系类型分布
            rel_types = {}
            for row in session.run("""
                MATCH ()-[r:RELATES]->()
                RETURN r.relation_type AS type, count(*) AS cnt
            """):
                rel_types[row["type"]] = row["cnt"]

            return {
                "total_characters": nodes_count,
                "total_relationships": edges_count,
                "relation_types": rel_types,
                "wanglin_component_size": component_size,
            }

    def add_character(self, name: str, **properties):
        """添加角色节点"""
        if not self.driver:
            return
        with self._session() as session:
            props = {"name": name, **properties}
            session.run("""
                MERGE (c:Character {name: $name})
                SET c += $props
            """, name=name, props=properties)

    def add_relationship(self, src: str, tgt: str, relation_type: str, weight: int = 5):
        """添加角色关系"""
        if not self.driver:
            return
        with self._session() as session:
            session.run("""
                MERGE (a:Character {name: $src})
                MERGE (b:Character {name: $tgt})
                MERGE (a)-[r:RELATES {relation_type: $rel_type}]->(b)
                SET r.weight = $weight
            """, src=src, tgt=tgt, rel_type=relation_type, weight=weight)

    def close(self):
        """关闭连接"""
        if self.driver:
            self.driver.close()

    def __del__(self):
        try:
            self.close()
        except Exception:
            pass
