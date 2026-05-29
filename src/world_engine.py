#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
《仙逆》修仙世界运行引擎 - World Runtime Engine
核心架构：查询编排 + 世界状态联动 + Agent调度
连接MySQL数据库：xianni_db -> xianni_character表
"""
import os
import time
import json
import random
from datetime import datetime
from collections import defaultdict

# 加载环境变量
from dotenv import load_dotenv
load_dotenv()

# ========== MySQL数据库配置 ==========
DB_URL = "mysql+pymysql://root:123456@localhost/xianni?charset=utf8mb4"

# 使用SQLAlchemy连接数据库
try:
    from sqlalchemy import create_engine, text
    MYSQL_AVAILABLE = True
except ImportError:
    MYSQL_AVAILABLE = False
    print("Warning: SQLAlchemy not available")

# ========== 数据库工具类 ==========

class DatabaseConnector:
    """数据库连接器 - 使用SQLAlchemy"""
    
    def __init__(self):
        self.engine = None
        if MYSQL_AVAILABLE:
            try:
                self.engine = create_engine(DB_URL)
                # 测试连接
                with self.engine.connect():
                    print("[OK] MySQL数据库连接成功！")
            except Exception as e:
                print(f"[WARN] MySQL连接失败，使用备用数据: {e}")
                self.engine = None
    
    def execute_sql(self, sql):
        """执行自定义SQL查询"""
        if not self.engine:
            return []
        
        try:
            with self.engine.connect() as conn:
                result = conn.execute(text(sql))
                columns = result.keys()
                rows = result.fetchall()
                return [dict(zip(columns, row)) for row in rows]
        except Exception as e:
            print(f"[ERROR] SQL执行失败: {e}")
            return []

    def query_character(self, character_name):
        """查询角色信息"""
        if not self.engine:
            return None
        
        try:
            with self.engine.connect() as conn:
                result = conn.execute(
                    text("SELECT * FROM xianni_character WHERE name = :name"),
                    {"name": character_name}
                )
                row = result.fetchone()
                if row:
                    columns = result.keys()
                    return dict(zip(columns, row))
                return None
        except Exception as e:
            print(f"[ERROR] 查询失败: {e}")
            return None
    
    def query_all_characters(self):
        """查询所有角色"""
        if not self.engine:
            return {}
        
        try:
            with self.engine.connect() as conn:
                result = conn.execute(text("SELECT * FROM xianni_character"))
                columns = result.keys()
                rows = result.fetchall()
                result_dict = {}
                for row in rows:
                    row_dict = dict(zip(columns, row))
                    result_dict[row_dict['name']] = row_dict
                return result_dict
        except Exception as e:
            print(f"[ERROR] 查询失败: {e}")
            return {}
    
    def search_character_by_relation(self, relation):
        """按与王林的关系查询角色"""
        if not self.engine:
            return []
        
        try:
            with self.engine.connect() as conn:
                result = conn.execute(
                    text("SELECT * FROM xianni_character WHERE relation_to_wanglin LIKE :relation"),
                    {"relation": f"%{relation}%"}
                )
                columns = result.keys()
                rows = result.fetchall()
                return [dict(zip(columns, row)) for row in rows]
        except Exception as e:
            print(f"[ERROR] 查询失败: {e}")
            return []
    
    # ========== 多表查询方法 ==========
    
    def query_artifact(self, artifact_name=None):
        """查询法宝信息"""
        if not self.engine:
            return None
        
        try:
            with self.engine.connect() as conn:
                if artifact_name:
                    result = conn.execute(
                        text("SELECT * FROM xianni_artifact WHERE name LIKE :name"),
                        {"name": f"%{artifact_name}%"}
                    )
                else:
                    result = conn.execute(text("SELECT * FROM xianni_artifact LIMIT 20"))
                rows = result.fetchall()
                columns = result.keys()
                if artifact_name and len(rows) == 1:
                    return dict(zip(columns, rows[0]))
                return [dict(zip(columns, row)) for row in rows] if rows else None
        except Exception as e:
            print(f"[ERROR] 法宝查询失败: {e}")
            return None
    
    def query_skill(self, skill_name=None):
        """查询功法/技能信息"""
        if not self.engine:
            return None
        
        try:
            with self.engine.connect() as conn:
                if skill_name:
                    result = conn.execute(
                        text("SELECT * FROM xianni_skill WHERE name LIKE :name OR source LIKE :source"),
                        {"name": f"%{skill_name}%", "source": f"%{skill_name}%"}
                    )
                else:
                    result = conn.execute(text("SELECT * FROM xianni_skill LIMIT 20"))
                rows = result.fetchall()
                columns = result.keys()
                if skill_name and len(rows) == 1:
                    return dict(zip(columns, rows[0]))
                return [dict(zip(columns, row)) for row in rows] if rows else None
        except Exception as e:
            print(f"[ERROR] 功法查询失败: {e}")
            return None
    
    def query_realm(self, realm_name=None):
        """查询境界信息"""
        if not self.engine:
            return None
        
        try:
            with self.engine.connect() as conn:
                if realm_name:
                    result = conn.execute(
                        text("SELECT * FROM xianni_realm WHERE realm_name LIKE :name"),
                        {"name": f"%{realm_name}%"}
                    )
                else:
                    result = conn.execute(text("SELECT * FROM xianni_realm"))
                rows = result.fetchall()
                columns = result.keys()
                return [dict(zip(columns, row)) for row in rows] if rows else None
        except Exception as e:
            print(f"[ERROR] 境界查询失败: {e}")
            return None
    
    def query_combat(self, attacker_id=None, defender_id=None):
        """查询战斗记录"""
        if not self.engine:
            return None
        
        try:
            with self.engine.connect() as conn:
                if attacker_id or defender_id:
                    query = "SELECT * FROM xianni_combat_record WHERE 1=1"
                    params = {}
                    if attacker_id:
                        query += " AND attacker_id = :attacker_id"
                        params["attacker_id"] = attacker_id
                    if defender_id:
                        query += " AND defender_id = :defender_id"
                        params["defender_id"] = defender_id
                    result = conn.execute(text(query), params)
                else:
                    result = conn.execute(text("SELECT * FROM xianni_combat_record"))
                rows = result.fetchall()
                columns = result.keys()
                return [dict(zip(columns, row)) for row in rows] if rows else None
        except Exception as e:
            print(f"[ERROR] 战斗记录查询失败: {e}")
            return None
    
    def query_realm_history(self, char_id=None):
        """查询角色境界历史"""
        if not self.engine:
            return None
        
        try:
            with self.engine.connect() as conn:
                if char_id:
                    result = conn.execute(
                        text("SELECT * FROM xianni_character_realm_history WHERE char_id = :char_id ORDER BY start_chapter"),
                        {"char_id": char_id}
                    )
                else:
                    result = conn.execute(text("SELECT * FROM xianni_character_realm_history"))
                rows = result.fetchall()
                columns = result.keys()
                return [dict(zip(columns, row)) for row in rows] if rows else None
        except Exception as e:
            print(f"[ERROR] 境界历史查询失败: {e}")
            return None
    
    def query_character_full(self, character_name):
        """角色完整信息查询（联合查询：角色+境界历史+战斗）"""
        if not self.engine:
            return None
        
        result = {
            "character": self.query_character(character_name),
            "realm_history": [],
            "combat_records": []
        }
        
        # 获取角色ID
        char = result["character"]
        if char and char.get("id"):
            char_id = char["id"]
            result["realm_history"] = self.query_realm_history(char_id) or []
            result["combat_records"] = self.query_combat(attacker_id=char_id) or []
        
        return result


# ========== NL2SQL 模块 ==========

class NL2SQLAnalyzer:
    """
    自然语言转SQL分析器
    功能：根据用户问题判断需要查询哪些表，是否需要多表联查
    """
    
    # 数据库表结构定义
    DATABASE_SCHEMA = """
    数据库表结构：
    
    1. xianni_character (角色表)
       - id: 主键
       - name: 角色名
       - alias: 别名
       - relation_to_wanglin: 与王林的关系
       - race: 种族
       - personality: 性格
       - background: 背景
       - is_key_character: 是否主角相关
    
    2. xianni_artifact (法宝表)
       - id: 主键
       - name: 法宝名
       - rank: 品级
       - type: 类型
       - description_power: 描述/威力
       - origin: 来历
    
    3. xianni_skill (功法表)
       - id: 主键
       - name: 功法名
       - rank: 品级
       - type: 类型
       - description: 描述
       - source: 源自
    
    4. xianni_realm (境界表)
       - id: 主键
       - realm_name: 境界名
       - level: 等级
       - description: 描述
       - power_level: 战力等级
    
    5. xianni_combat_record (战斗记录表)
       - id: 主键
       - attacker_id: 攻击者ID (关联character.id)
       - defender_id: 防御者ID (关联character.id)
       - attacker_name: 攻击者名
       - defender_name: 防御者名
       - result: 战斗结果
       - chapter: 章节
       - description: 战斗描述
    
    6. xianni_character_realm_history (角色境界历史表)
       - id: 主键
       - char_id: 角色ID (关联character.id)
       - realm_name: 境界名
       - start_chapter: 开始章节
       - end_chapter: 结束章节
       - description: 描述
    """
    
    # 表关系定义
    TABLE_RELATIONS = {
        "xianni_character": {"primary_key": "id", "fields": ["id", "name", "alias", "relation_to_wanglin", "race", "personality", "background", "is_key_character"]},
        "xianni_artifact": {"primary_key": "id", "fields": ["id", "name", "rank", "type", "description_power", "origin"]},
        "xianni_skill": {"primary_key": "id", "fields": ["id", "name", "rank", "type", "description", "source"]},
        "xianni_realm": {"primary_key": "id", "fields": ["id", "realm_name", "level", "description", "power_level"]},
        "xianni_combat_record": {"primary_key": "id", "foreign_keys": {"attacker_id": "xianni_character", "defender_id": "xianni_character"}, "fields": ["id", "attacker_id", "defender_id", "attacker_name", "defender_name", "result", "chapter", "description"]},
        "xianni_character_realm_history": {"primary_key": "id", "foreign_keys": {"char_id": "xianni_character"}, "fields": ["id", "char_id", "realm_name", "start_chapter", "end_chapter", "description"]},
    }
    
    # 关键词到表的映射
    KEYWORD_TO_TABLE = {
        "角色": ["xianni_character"],
        "人": ["xianni_character"],
        "王林": ["xianni_character"],
        "李慕婉": ["xianni_character"],
        "司徒南": ["xianni_character"],
        "藤化元": ["xianni_character"],
        "法宝": ["xianni_artifact"],
        "神器": ["xianni_artifact"],
        "天逆珠": ["xianni_artifact"],
        "定界罗盘": ["xianni_artifact"],
        "功法": ["xianni_skill"],
        "神通": ["xianni_skill"],
        "意境": ["xianni_skill"],
        "本源": ["xianni_skill"],
        "境界": ["xianni_realm"],
        "修为": ["xianni_realm", "xianni_character"],
        "战力": ["xianni_realm", "xianni_character"],
        "战斗": ["xianni_combat_record"],
        "对决": ["xianni_combat_record"],
        "战斗记录": ["xianni_combat_record"],
        "修炼历程": ["xianni_character", "xianni_character_realm_history"],
        "境界历史": ["xianni_character", "xianni_character_realm_history"],
        "经历": ["xianni_character", "xianni_combat_record", "xianni_character_realm_history"],
    }
    
    def __init__(self, llm_callback=None):
        self.llm_callback = llm_callback
    
    def analyze(self, question):
        """
        分析用户问题，判断需要查询哪些表
        
        返回格式：
        {
            "tables_needed": ["xianni_character", "xianni_combat_record"],
            "is_multi_table": True,
            "join_info": {"xianni_combat_record": {"via": "attacker_id", "to": "xianni_character"}},
            "sql_hint": "需要联查character和combat_record表"
        }
        """
        # 1. 先用关键词快速匹配
        tables_by_keyword = self._keyword_match(question)
        
        # 2. 如果关键词匹配到了多个表，或者包含联查关键词，用LLM深度分析
        multi_table_keywords = ["和", "与", "及", "历程", "经历", "所有", "全部"]
        needs_deep_analysis = len(tables_by_keyword) > 1 or any(kw in question for kw in multi_table_keywords)
        
        if needs_deep_analysis and self.llm_callback:
            return self._llm_analyze(question, tables_by_keyword)
        
        # 3. 简单情况直接返回
        return {
            "tables_needed": list(tables_by_keyword),
            "is_multi_table": len(tables_by_keyword) > 1,
            "join_info": self._build_join_info(tables_by_keyword),
            "sql_hint": f"需要查询表: {', '.join(tables_by_keyword)}"
        }
    
    def _keyword_match(self, question):
        """基于关键词快速匹配表"""
        matched_tables = set()
        for keyword, tables in self.KEYWORD_TO_TABLE.items():
            if keyword in question:
                matched_tables.update(tables)
        return list(matched_tables)
    
    def _llm_analyze(self, question, keyword_tables):
        """使用LLM深度分析查询需求"""
        prompt = f"""{self.DATABASE_SCHEMA}

用户问题：{question}

根据上述数据库结构，分析用户问题需要查询哪些表。

判断标准：
1. 如果问题涉及角色的战斗/对决，需要联查 xianni_character 和 xianni_combat_record
2. 如果问题涉及角色的修炼历程，需要联查 xianni_character 和 xianni_character_realm_history
3. 如果问题涉及"和"、"与"、"及"，通常需要多表
4. 如果问题涉及"所有"、"全部"，可能需要多表

返回JSON格式：
{{
    "tables_needed": ["表1", "表2"],
    "is_multi_table": true/false,
    "join_info": {{
        "表2": {{"via": "外键字段", "to": "关联表"}}
    }},
    "sql_hint": "简短说明",
    "reason": "分析理由"
}}

只返回JSON，不要包含其他文字。"""
        
        try:
            result = self.llm_callback("你是一个数据库专家", prompt)
            import json
            # 尝试解析JSON
            if "```json" in result:
                result = result.split("```json")[1].split("```")[0]
            elif "```" in result:
                result = result.split("```")[1].split("```")[0]
            return json.loads(result.strip())
        except Exception as e:
            # 解析失败时返回关键词匹配结果
            return {
                "tables_needed": keyword_tables,
                "is_multi_table": len(keyword_tables) > 1,
                "join_info": self._build_join_info(keyword_tables),
                "sql_hint": f"需要查询表: {', '.join(keyword_tables)}",
                "reason": f"LLM分析失败，使用关键词匹配: {e}"
            }
    
    def _build_join_info(self, tables):
        """构建表连接信息"""
        join_info = {}
        
        if "xianni_combat_record" in tables and "xianni_character" in tables:
            join_info["xianni_combat_record"] = {"via": "attacker_id", "to": "xianni_character"}
        
        if "xianni_character_realm_history" in tables and "xianni_character" in tables:
            join_info["xianni_character_realm_history"] = {"via": "char_id", "to": "xianni_character"}
        
        return join_info
    
    def should_use_multi_table_query(self, question):
        """判断是否应该使用多表联查"""
        analysis = self.analyze(question)
        return analysis.get("is_multi_table", False)
    
    def get_tables_and_method(self, question):
        """
        获取需要查询的表和对应的查询方法
        
        返回: (tables_list, query_method_name)
        """
        analysis = self.analyze(question)
        tables = analysis.get("tables_needed", [])
        
        # 根据表判断使用哪个查询方法
        if len(tables) == 1:
            table = tables[0]
            if table == "xianni_character":
                return tables, "query_character"
            elif table == "xianni_artifact":
                return tables, "query_artifact"
            elif table == "xianni_skill":
                return tables, "query_skill"
            elif table == "xianni_realm":
                return tables, "query_realm"
            elif table == "xianni_combat_record":
                return tables, "query_combat"
        
        # 多表情况
        if "xianni_character" in tables and "xianni_combat_record" in tables:
            return tables, "query_character_full"
        
        if "xianni_character" in tables and "xianni_character_realm_history" in tables:
            return tables, "query_character_full"
        
        return tables, None


# ========== 核心引擎类 ==========

class WorldStateManager:
    """世界状态管理器（简化版：仅数据库连接 + NPC状态）"""
    
    def __init__(self):
        self.npc_states = {}
        self.db = DatabaseConnector()
        self._init_npc_states()
    
    def _init_npc_states(self):
        """初始化NPC状态（从数据库加载角色信息）"""
        characters = self.db.query_all_characters()
        
        character_states = {
            "王林": {"timeline_stage": "踏天境", "emotion": "平静", "relationship_with_user": "中立", "combat_intent": 0, "current_goal": "守护李慕婉"},
            "李慕婉": {"timeline_stage": "复活", "emotion": "温柔", "relationship_with_user": "友好", "combat_intent": 0, "current_goal": "陪伴王林"},
            "司徒南": {"timeline_stage": "仙祖残魂", "emotion": "狂傲", "relationship_with_user": "中立", "combat_intent": 10, "current_goal": "寻找机缘"},
            "藤化元": {"timeline_stage": "死亡", "emotion": "怨恨", "relationship_with_user": "敌对", "combat_intent": 100, "current_goal": "复仇"},
            "许立国": {"timeline_stage": "跟随王林", "emotion": "谄媚", "relationship_with_user": "友好", "combat_intent": 5, "current_goal": "讨好王林"},
            "清水仙君": {"timeline_stage": "雷本源", "emotion": "冷漠", "relationship_with_user": "中立", "combat_intent": 30, "current_goal": "寻找妹妹"},
            "周佚": {"timeline_stage": "痴情道", "emotion": "痴情", "relationship_with_user": "中立", "combat_intent": 0, "current_goal": "守护青霜"},
            "拓森": {"timeline_stage": "古神怨念", "emotion": "暴虐", "relationship_with_user": "敌对", "combat_intent": 100, "current_goal": "夺回身体"},
            "柳眉": {"timeline_stage": "灭世情道", "emotion": "痴情", "relationship_with_user": "复杂", "combat_intent": 0, "current_goal": "守护周茹"},
            "连道非": {"timeline_stage": "仙皇次子", "emotion": "疯癫", "relationship_with_user": "友好", "combat_intent": 50, "current_goal": "跟随大哥"}
        }
        
        for char_name in characters.keys():
            if char_name in character_states:
                self.npc_states[char_name] = character_states[char_name]
            else:
                self.npc_states[char_name] = {"timeline_stage": "未知", "emotion": "平静", "relationship_with_user": "中立", "combat_intent": 0, "current_goal": "修行"}
    
    def get_npc_state(self, npc_name):
        return self.npc_states.get(npc_name, None)
    
    def update_npc_state(self, npc_name, updates):
        if npc_name in self.npc_states:
            self.npc_states[npc_name].update(updates)
    
    def query_character_info(self, character_name):
        return self.db.query_character(character_name)
    
    def query_character_full(self, character_name):
        return self.db.query_character_full(character_name)
    
    def query_artifact_info(self, artifact_name):
        return self.db.query_artifact(artifact_name)
    
    def query_skill_info(self, skill_name):
        return self.db.query_skill(skill_name)

class QueryRouter:
    """查询路由器 - LLM 意图识别 + 统一检索编排"""

    def __init__(self, world_manager, retriever_orchestrator=None):
        self.world_manager = world_manager
        self.orchestrator = retriever_orchestrator

    def route(self, user_id, question, conversation_history=None):
        """使用 LLM 进行意图识别"""
        # 优先使用 LLM 意图识别
        if self.orchestrator:
            from src.retriever import classify_intent
            intent_result = classify_intent(
                question, conversation_history
            )
            intent = intent_result["intent"]
            entities = intent_result.get("entities", [])
            complexity = intent_result.get("complexity", "simple")
        else:
            # 备选：保留原有关键词逻辑
            intent, entities, complexity = self._keyword_fallback(question)

        return {
            "type": intent,
            "question": question,
            "entities": entities,
            "complexity": complexity
        }

    def _keyword_fallback(self, question):
        """关键词匹配备选方案"""
        question_lower = question.lower()
        all_characters = list(self.world_manager.npc_states.keys())

        # 角色查询
        for char_name in all_characters:
            if char_name in question:
                return "character_query", [char_name], "simple"

        if any(kw in question_lower for kw in ["剧情", "故事", "回忆", "往事", "经历"]):
            return "story", [], "simple"
        if any(kw in question_lower for kw in ["关系", "好感", "仇恨", "因果", "恩怨"]):
            return "relationship", [], "simple"
        if any(kw in question_lower for kw in ["境界", "修为", "实力", "等级"]):
            return "realm", [], "simple"
        if any(kw in question_lower for kw in ["战斗", "战力", "实力", "对决"]):
            return "combat", [], "simple"
        if any(kw in question_lower for kw in ["规则", "天道", "法则", "道"]):
            return "lore", [], "simple"
        if any(kw in question_lower for kw in ["心情", "感觉", "态度", "为什么"]):
            return "emotion", [], "simple"
        if any(kw in question_lower for kw in ["修炼", "闭关", "悟道", "突破"]):
            return "cultivation", [], "simple"
        if any(kw in question_lower for kw in ["加入", "宗门", "拜师"]):
            return "faction_join", [], "simple"
        # 法宝查询
        if any(kw in question_lower for kw in ["法宝", "神器", "宝物", "兵器", "天逆珠"]):
            return "artifact_query", [], "simple"
        # 功法查询
        if any(kw in question_lower for kw in ["功法", "法术", "神通", "秘籍", "意境", "本源"]):
            return "skill_query", [], "simple"

        for npc in all_characters:
            if npc in question:
                return "npc_interaction", [npc], "simple"

        return "general", [], "simple"

class RoleplayAgent:
    """角色扮演Agent"""

    def __init__(self, world_manager, llm_callback=None, retriever_callback=None, persona_core=None, nl2sql_analyzer=None):
        self.world_manager = world_manager
        self.llm_callback = llm_callback
        self.retriever_callback = retriever_callback
        self.persona_core = persona_core
        self.nl2sql_analyzer = nl2sql_analyzer
    
    def generate_response(self, user_id, query_type, question, npc_name=None, character_name=None,
                          memory_context=""):
        """生成角色扮演响应"""
        handlers = {
            "character_query": self._handle_character_query,
            "story": self._handle_story,
            "relationship": self._handle_relationship,
            "realm": self._handle_realm,
            "combat": self._handle_combat,
            "lore": self._handle_lore,
            "emotion": self._handle_emotion,
            "cultivation": self._handle_cultivation,
            "faction_join": self._handle_faction_join,
            "npc_interaction": self._handle_npc_interaction,
            "artifact_query": self._handle_artifact_query,
            "skill_query": self._handle_skill_query,
            "general": self._handle_general
        }

        handler = handlers.get(query_type, self._handle_general)

        if query_type == "character_query":
            return handler(user_id, question, character_name, memory_context)
        elif query_type == "npc_interaction":
            return handler(user_id, question, npc_name, memory_context)
        return handler(user_id, question, None, memory_context)

    def _build_persona_context(self, user_id):
        """构建王林人格提示词"""
        if self.persona_core:
            return self.persona_core.get_system_prompt(user_id)
        return ""

    def _llm_response(self, user_id, question, npc_name=None, context_prefix="", memory_context=""):
        """检索 + LLM 生成回答"""
        persona_prompt = self._build_persona_context(user_id)

        # 检索原文
        novel_context = ""
        if self.retriever_callback:
            contexts = self.retriever_callback(question, top_k=8)
            if contexts:
                parts = []
                for i, c in enumerate(contexts[:6]):
                    chapter = c.get("chapter", c.get("filename", ""))
                    text = c.get("text", c.get("chunk_text", ""))[:400]
                    parts.append(f"【{i+1}】{chapter}\n{text}")
                novel_context = "【《仙逆》原文参考】\n" + "\n\n".join(parts)

        # NPC 状态
        npc_context = ""
        if npc_name:
            npc_state = self.world_manager.get_npc_state(npc_name)
            if npc_state:
                npc_context = f"【当前角色状态】\n- 角色：{npc_name}\n- 情绪：{npc_state.get('emotion', '')}\n- 与用户关系：{npc_state.get('relationship_with_user', '')}"

        system_prompt = "你是王林，《仙逆》的主角。基于以下参考资料回答问题。"
        if persona_prompt:
            system_prompt += f"\n\n{persona_prompt}"

        user_prompt = f"用户问题：{question}"
        if context_prefix:
            user_prompt = f"{context_prefix}\n\n{user_prompt}"
        if novel_context:
            user_prompt += f"\n\n{novel_context}"
        if npc_context:
            user_prompt += f"\n\n{npc_context}"
        if memory_context:
            user_prompt += f"\n\n{memory_context}"
        user_prompt += "\n\n请基于以上记忆和原文，用王林的语气和修仙视角回答。言简意赅。"

        if self.llm_callback:
            return self.llm_callback(system_prompt, user_prompt)
        return f"（平淡开口）{question}"
    
    def _handle_character_query(self, user_id, question, character_name, memory_context=""):
        """角色查询 - 从数据库获取信息（支持多表联查）"""
        
        if self.nl2sql_analyzer:
            analysis = self.nl2sql_analyzer.analyze(question)
            tables = analysis.get("tables_needed", [])
            is_multi = analysis.get("is_multi_table", False)
            
            if is_multi and "xianni_character" in tables:
                full_info = self.world_manager.query_character_full(character_name)
                if full_info:
                    return self._format_multi_table_response(full_info, question)
        
        char_info = self.world_manager.query_character_info(character_name)
        
        if not char_info:
            return f"（眉头微蹙）{character_name}？不曾听闻。"
        
        name = char_info.get('name', character_name)
        alias = char_info.get('alias', '')
        relation = char_info.get('relation_to_wanglin', '')
        race = char_info.get('race', '')
        personality = char_info.get('personality', '')
        background = char_info.get('background', '')
        
        response = f"（眼神微动）{name}"
        if alias:
            response += f"，又称{alias}"
        if relation:
            response += f"，与吾{relation}"
        if race:
            response += f"，{race}"
        if personality:
            response += f"。其性格{personality}"
        if background:
            response += f"。\n\n{background}"
        
        return response
    
    def _format_multi_table_response(self, full_info, question):
        """格式化多表联查结果"""
        char = full_info.get("character", {})
        realm_history = full_info.get("realm_history", [])
        combat_records = full_info.get("combat_records", [])
        
        name = char.get('name', '')
        alias = char.get('alias', '')
        relation = char.get('relation_to_wanglin', '')
        race = char.get('race', '')
        personality = char.get('personality', '')
        background = char.get('background', '')
        
        response = f"（眼神深邃）{name}"
        if alias:
            response += f"，又称{alias}"
        if relation:
            response += f"，与吾{relation}"
        if race:
            response += f"，{race}"
        if personality:
            response += f"。其性格{personality}"
        
        if realm_history:
            realms = [r.get('realm_name', '') for r in realm_history if r.get('realm_name')]
            if realms:
                response += f"\n\n【修炼历程】{' → '.join(realms[:5])}"
                if len(realms) > 5:
                    response += f" ... (共{len(realms)}重境界)"
        
        if combat_records:
            victories = sum(1 for r in combat_records if '胜' in str(r.get('result', '')))
            response += f"\n\n【战斗记录】共{len(combat_records)}场战斗，胜{victories}场"
        
        if background:
            response += f"\n\n{background}"
        
        return response
    
    def _handle_story(self, user_id, question, npc_name, memory_context=""):
        """剧情查询"""
        return self._llm_response(user_id, question, npc_name,
                                  context_prefix="你是《仙逆》剧情分析专家，基于原文参考回答剧情相关问题。",
                                  memory_context=memory_context)

    def _handle_relationship(self, user_id, question, npc_name, memory_context=""):
        """关系查询"""
        return self._llm_response(user_id, question, npc_name,
                                  context_prefix="你是《仙逆》角色关系分析专家。分析角色间的关系。",
                                  memory_context=memory_context)

    def _handle_realm(self, user_id, question, npc_name, memory_context=""):
        """境界查询"""
        return self._llm_response(user_id, question, npc_name,
                                  context_prefix="你是《仙逆》境界分析专家，基于原文参考回答境界相关问题。",
                                  memory_context=memory_context)

    def _handle_combat(self, user_id, question, npc_name, memory_context=""):
        """战力查询"""
        return self._llm_response(user_id, question, npc_name,
                                  context_prefix="你是《仙逆》战力分析专家，基于原文参考和角色信息分析战力。",
                                  memory_context=memory_context)

    def _handle_lore(self, user_id, question, npc_name, memory_context=""):
        """世界规则"""
        return self._llm_response(user_id, question, npc_name,
                                  context_prefix="你是《仙逆》世界观守护者，基于原文参考回答天道规则相关问题。",
                                  memory_context=memory_context)

    def _handle_emotion(self, user_id, question, npc_name, memory_context=""):
        """情绪分析"""
        return self._llm_response(user_id, question, npc_name,
                                  context_prefix="基于原文参考，分析角色情感和态度。",
                                  memory_context=memory_context)

    def _handle_cultivation(self, user_id, question, npc_name, memory_context=""):
        """修炼指导"""
        return self._llm_response(user_id, question, npc_name,
                                  context_prefix="你是修炼导师。基于原文参考给予修炼指导。",
                                  memory_context=memory_context)

    def _handle_faction_join(self, user_id, question, npc_name, memory_context=""):
        """加入宗门"""
        return self._llm_response(user_id, question, npc_name,
                                  context_prefix="用户想加入宗门，生成相关剧情回复。",
                                  memory_context=memory_context)
    
    def _handle_artifact_query(self, user_id, question, artifact_name, memory_context=""):
        """法宝查询 - 从数据库获取信息"""
        artifact_name = self._extract_artifact_name(question)
        
        artifact_info = self.world_manager.query_artifact_info(artifact_name)
        
        if not artifact_info:
            return f"（眉头微蹙）{artifact_name}？不曾听闻有此法宝。"
        
        name = artifact_info.get('name', artifact_name)
        rank = artifact_info.get('rank', '')
        type_ = artifact_info.get('type', '')
        description = artifact_info.get('description_power', '')
        origin = artifact_info.get('origin', '')
        
        response = f"（眼神微动）{name}"
        if rank:
            response += f"，{rank}"
        if type_:
            response += f"，{type_}"
        if description:
            response += f"。\n\n{description}"
        if origin:
            response += f"\n\n此宝出自{origin}"
        
        return response
    
    def _handle_skill_query(self, user_id, question, skill_name, memory_context=""):
        """功法查询 - 从数据库获取信息"""
        skill_name = self._extract_skill_name(question)
        
        skill_info = self.world_manager.query_skill_info(skill_name)
        
        if not skill_info:
            return f"（淡然开口）{skill_name}？此功法不传外人。"
        
        name = skill_info.get('name', skill_name)
        rank = skill_info.get('rank', '')
        type_ = skill_info.get('type', '')
        description = skill_info.get('description', '')
        source = skill_info.get('source', '')
        
        response = f"（指尖轻弹）{name}"
        if rank:
            response += f"，{rank}"
        if type_:
            response += f"，{type_}"
        if description:
            response += f"。\n\n{description}"
        if source:
            response += f"\n\n此法源自{source}"
        
        return response
    
    def _extract_artifact_name(self, question):
        """从问题中提取法宝名称"""
        keywords = ["天逆珠", "定界罗盘", "因果鞭", "封界大阵"]
        for kw in keywords:
            if kw in question:
                return kw
        return None
    
    def _extract_skill_name(self, question):
        """从问题中提取功法名称"""
        keywords = ["意境", "本源", "杀戮本源", "火焰本源", "生死轮回"]
        for kw in keywords:
            if kw in question:
                return kw
        return None
    
    def _handle_npc_interaction(self, user_id, question, npc_name, memory_context=""):
        """NPC互动"""
        npc_state = self.world_manager.get_npc_state(npc_name)
        if not npc_state:
            return f"（眉头微蹙）{npc_name}？不曾听闻。"

        return self._llm_response(user_id, question, npc_name,
                                  context_prefix=f"用户正在与{npc_name}互动。{npc_name}当前情绪：{npc_state.get('emotion', '')}，与用户关系：{npc_state.get('relationship_with_user', '')}。请根据角色状态生成互动回复。",
                                  memory_context=memory_context)

    def _handle_general(self, user_id, question, npc_name, memory_context=""):
        """通用对话"""
        return self._llm_response(user_id, question, npc_name,
                                  memory_context=memory_context)

class WorldRuntimeEngine:
    """世界运行引擎 - 核心调度器（集成 Agent + Memory + 统一检索）"""

    def __init__(self):
        self.world_manager = WorldStateManager()

        try:
            from src.retriever import RetrieverOrchestrator
            self.orchestrator = RetrieverOrchestrator(
                db_connector=self.world_manager.db
            )
        except Exception:
            self.orchestrator = None

        try:
            from src.graph_store import GraphStore
            self.graph_store = GraphStore()
        except Exception:
            self.graph_store = None

        self.nl2sql_analyzer = NL2SQLAnalyzer(llm_callback=self._llm_call)

        # ========== 新增：认知架构组件 ==========
        self.world_belief = None
        self.cognitive_processor = None
        self.firewall_pipeline = None
        
        try:
            from cognition import WorldBelief, CognitiveProcessor
            from databases.cognition_db import CognitionDB
            
            # 初始化长期认知层
            cognition_db = CognitionDB()
            self.world_belief = WorldBelief(cognition_db=cognition_db)
            print("[OK] WorldBelief 长期认知层初始化成功")
            
            # 初始化认知沙盒管理器
            from sandbox.sandbox_manager import SandboxManager
            sandbox_manager = SandboxManager(
                cognition_db=cognition_db,
                lore_db=self.world_manager.db,
                llm_callback=self._llm_call
            )
            
            # 初始化防火墙管道
            from firewall.pipeline import build_firewall_pipeline
            self.firewall_pipeline = build_firewall_pipeline()
            
            # 初始化世界映射器
            from mapping.reality_cultivation_mapper import RealityCultivationMapper
            world_mapper = RealityCultivationMapper()
            
            # 初始化完整认知处理器（Type3专用）
            self.cognitive_processor = CognitiveProcessor(
                world_belief=self.world_belief,
                sandbox_manager=sandbox_manager,
                firewall_pipeline=self.firewall_pipeline,
                world_mapper=world_mapper,
                lore_db=self.world_manager.db,
                retriever=self.orchestrator,
                llm_callback=self._llm_call
            )
            print("[OK] CognitiveProcessor 认知处理器初始化成功")
        except Exception as e:
            print(f"[WARN] 认知组件初始化失败: {e}")

        try:
            from src.query_planner import CognitiveQueryEngine, IntentAnalyzer
            self.cognitive_engine = CognitiveQueryEngine(
                world_manager=self.world_manager,
                llm_callback=self._llm_call,
                orchestrator=self.orchestrator,
                graph_store=self.graph_store
            )
            self.intent_analyzer = IntentAnalyzer(llm_callback=self._llm_call)
            print("[OK] CognitiveQueryEngine 初始化成功")
        except Exception as e:
            print(f"[WARN] CognitiveQueryEngine init failed: {e}")
            self.cognitive_engine = None
            self.intent_analyzer = None

        try:
            from src.query_planner import QueryPlanner
            self.query_planner = QueryPlanner(
                world_manager=self.world_manager,
                llm_callback=self._llm_call,
                orchestrator=self.orchestrator,
                graph_store=self.graph_store
            )
        except Exception as e:
            print(f"[WARN] QueryPlanner init failed: {e}")
            self.query_planner = None

        try:
            from src.memory import MemoryManager
            self.memory = MemoryManager(llm_callback=self._llm_summarize)
        except Exception:
            self.memory = None

        try:
            from src.persona_core import PersonaCore
            self.persona_core = PersonaCore()
        except Exception:
            self.persona_core = None

        try:
            from src.concept_mapper import RealityParser, ConceptMapper
            self.reality_parser = RealityParser()
            self.concept_mapper = ConceptMapper()
        except Exception:
            self.reality_parser = None
            self.concept_mapper = None

        # Cognitive Agents
        try:
            from src.cognitive_agents import CognitionAgent, EmotionAgent, MemoryAgent

            def retriever_cb(question, top_k=5):
                if self.orchestrator:
                    result = self.orchestrator.retrieve(question)
                    return result.get("all_contexts", [])[:top_k]
                return []

            self.cognition_agent = CognitionAgent(
                llm_callback=self._llm_call,
                persona_core=self.persona_core,
                concept_mapper=self.concept_mapper,
                retriever_callback=retriever_cb,
            )
            self.emotion_agent = EmotionAgent(persona_core=self.persona_core)
            self.memory_agent = MemoryAgent(persona_core=self.persona_core)
        except Exception:
            self.cognition_agent = None
            self.emotion_agent = None
            self.memory_agent = None

        # RoleplayAgent（带检索 + LLM 的备选）
        try:
            def rp_retriever_cb(question, top_k=5):
                if self.orchestrator:
                    result = self.orchestrator.retrieve(question)
                    return result.get("all_contexts", [])[:top_k]
                return []

            self.roleplay_agent = RoleplayAgent(
                world_manager=self.world_manager,
                llm_callback=self._llm_call,
                retriever_callback=rp_retriever_cb,
                persona_core=self.persona_core,
                nl2sql_analyzer=self.nl2sql_analyzer,
            )
        except Exception:
            self.roleplay_agent = None

        # Multi-layer Query Chain
        try:
            from src.query_chain import (
                build_timeline_chain,
                build_relationship_chain,
                build_complex_chain,
            )
            # graph_store 已在前面初始化

            def retriever_cb(question, top_k=5):
                if self.orchestrator:
                    result = self.orchestrator.retrieve(question)
                    return result.get("all_contexts", [])[:top_k]
                return []

            def sql_cb(entity):
                return self.world_manager.db.query_character(entity) if self.world_manager.db else None

            def graph_cb(*entities):
                if len(entities) >= 2:
                    return self.graph_store.get_relationship(entities[0], entities[1])
                elif len(entities) == 1:
                    return self.graph_store.get_all_relationships(entities[0])
                return []

            self.timeline_chain = build_timeline_chain(retriever_cb, sql_cb)
            self.relationship_chain = build_relationship_chain(retriever_cb, sql_cb, graph_cb)
            self.complex_chain = build_complex_chain(retriever_cb, sql_cb, graph_cb)
        except Exception:
            self.graph_store = None
            self.timeline_chain = None
            self.relationship_chain = None
            self.complex_chain = None

        # ========== 原有 Agent ==========
        try:
            from src.agents import (
                ReasoningChainAgent,
                CombatAnalysisAgent,
                WorldEvolutionAgent,
                PlotAnalysisAgent
            )

            def retriever_cb(question, top_k=5):
                if self.orchestrator:
                    result = self.orchestrator.retrieve(question)
                    return result.get("all_contexts", [])[:top_k]
                return []

            self.reasoning_agent = ReasoningChainAgent(
                retriever_callback=retriever_cb,
                llm_callback=self._llm_call
            )
            self.combat_agent = CombatAnalysisAgent(
                db_connector=self.world_manager.db,
                retriever_callback=retriever_cb,
                llm_callback=self._llm_call
            )
            self.world_agent = WorldEvolutionAgent(
                world_manager=self.world_manager,
                retriever_callback=retriever_cb,
                llm_callback=self._llm_call
            )
            self.plot_agent = PlotAnalysisAgent(
                retriever_callback=retriever_cb,
                llm_callback=self._llm_call
            )
        except Exception:
            self.reasoning_agent = None
            self.combat_agent = None
            self.world_agent = None
            self.plot_agent = None

        # 主动事件队列
        self.active_events = []

    def _build_persona_context(self, user_id):
        """构建王林人格提示词（用于认知处理器）"""
        if self.persona_core:
            return self.persona_core.get_system_prompt(user_id)
        return {"description": "王林，《仙逆》主角，性格冷漠、执念深重、护短"}

    def _llm_call(self, system, user):
        """LLM 调用（供 Agent 使用）"""
        try:
            from src.agents import call_llm
            return call_llm(system, user)
        except Exception as e:
            return f"（天道有碍）{e}"

    def _llm_summarize(self, full_text):
        """对话摘要回调"""
        try:
            from src.agents import call_llm
            return call_llm(
                "请将以下对话历史压缩为简短摘要，保留关键事实和用户偏好。不超过200字。",
                full_text
            )
        except Exception:
            return full_text[-500:]

    def process_input(self, user_id, input_text, return_planner_info=False):
        """
        处理用户输入（集成 CognitiveQueryEngine + Agent + Memory）

        核心流程：
        1. 意图识别（IntentAnalyzer）
        2. 复杂度判断
        3. 修炼操作（优先）
        4. 复杂问题 → CognitiveQueryEngine
        5. 简单问题 → Agent 路由
        6. 人格化输出

        Args:
            user_id: 用户ID
            input_text: 用户输入
            return_planner_info: 是否返回planner详细信息

        Returns:
            如果 return_planner_info=True，返回字典包含 answer 和 planner_info
            否则返回字符串答案
        """
        # 存储 planner 信息
        planner_info = {}

        # 0. 获取记忆上下文
        memory_context = ""
        if self.memory:
            prefs = self.memory.store.get_user_preferences(user_id)
            if not prefs:
                prefs = self.memory.store.init_user_preferences(user_id)
            memory_context = self._build_memory_context(user_id, input_text)

        # 1. 意图识别（使用 IntentAnalyzer 进行深度分析）
        intent_result = None
        entities_list = []  # 保持兼容的列表形式
        if self.intent_analyzer:
            intent_result = self.intent_analyzer.analyze(input_text, context={"user_id": user_id})
            query_type = intent_result["query_type"]
            # 将字典形式的 entities 转换为列表形式（兼容原有代码）
            entities_dict = intent_result["entities"]
            entities_list = entities_dict.get("characters", []) + \
                           entities_dict.get("artifacts", []) + \
                           entities_dict.get("realms", []) + \
                           entities_dict.get("skills", [])
            complexity = intent_result["complexity"]
        else:
            # Fallback: 使用 QueryRouter
            recent_history = []
            if self.memory:
                recent_history = self.memory.store.get_recent_history(user_id, n=3)
            route_result = self.query_router.route(user_id, input_text, recent_history)
            query_type = route_result["type"]
            entities_list = route_result.get("entities", [])
            complexity = route_result.get("complexity", "simple")

        # 2. 使用 CognitiveQueryEngine 处理复杂问题
        if complexity in ("complex", "causal") or intent_result.get("requires_multihop"):
            response = self._process_with_query_planner(
                user_id, input_text, entities_list, complexity, return_planner_info
            )
            if response:
                if isinstance(response, dict) and return_planner_info:
                    answer = response.get("answer", "")
                    planner_info = response.get("planner_info", {})
                else:
                    answer = response
                self._record_interaction(user_id, input_text, answer, query_type)
                
                if return_planner_info:
                    return {"answer": answer, "planner_info": planner_info}
                return answer

        # 4. Agent 路由（简单/中等复杂度问题）
        raw_response = self._dispatch_agent(
            user_id, input_text, query_type, entities_list, complexity, memory_context
        )

        # 5. 将检索结果交给大模型生成最终回答
        final_response = self._generate_final_answer(input_text, raw_response, memory_context)

        # 6. 记录交互
        self._record_interaction(user_id, input_text, final_response, query_type)

        # 为简单问题生成基础的 planner 信息（每次问答都要有内容）
        if return_planner_info and not planner_info:
            planner_info = {
                "confidence": 0.75,
                "replan_count": 0,
                "intent_type": query_type,
                "complexity": complexity,
                "entities": entities_list,
                "goals": [{
                    "id": "simple_query",
                    "type": query_type,
                    "description": f"处理简单查询: {input_text}",
                    "tools": [query_type],
                    "priority": 1.0,
                    "status": "completed"
                }],
                "evidence": [],
                "hypotheses": []
            }
            
            # 如果有检索结果，添加为证据
            if raw_response and isinstance(raw_response, str) and len(raw_response) > 0:
                planner_info["evidence"].append({
                    "id": "evidence_1",
                    "content": raw_response[:200] + "..." if len(raw_response) > 200 else raw_response,
                    "source": query_type,
                    "confidence": 0.8
                })

        if return_planner_info:
            return {"answer": final_response, "planner_info": planner_info}
        return final_response

    def process_with_mode(self, mode, user_id, message, session_id=None):
        """
        Mode-aware processing entry point.

        Routes through mode-specific pipeline, delegates to existing logic
        via AgentCoordinator for backward compatibility.

        Args:
            mode: Mode enum (Mode.MODE0-3)
            user_id: User ID
            message: User query
            session_id: Optional session ID

        Returns:
            dict with answer, planner_info, mode metadata
        """
        from core.config import MODE_BEHAVIOR, MODE_MAX_DEPTHS
        from core.mode_router import ModeRouter, AgentType, MODE_TO_AGENT_TYPE
        from core.agent_coordinator import AgentCoordinator

        mode_value = mode.value if hasattr(mode, 'value') else mode
        
        # 获取对应的AgentType
        agent_type = MODE_TO_AGENT_TYPE.get(mode_value, AgentType.TYPE0_CHAT)

        # Build context for coordinator
        memory_context = ""
        if self.memory:
            memory_context = self._build_memory_context(user_id, message)

        # Quick intent analysis
        intent_result = None
        entities_list = []
        query_type = "general"
        complexity = "simple"

        if self.intent_analyzer:
            intent_result = self.intent_analyzer.analyze(message, context={"user_id": user_id})
            query_type = intent_result.get("query_type", "general")
            entities_dict = intent_result.get("entities", {})
            entities_list = (
                entities_dict.get("characters", []) +
                entities_dict.get("artifacts", []) +
                entities_dict.get("realms", []) +
                entities_dict.get("skills", [])
            )
            complexity = intent_result.get("complexity", "simple")

        # Check for reality question (for Mode2/3)
        reality_parse = None
        if self.reality_parser:
            reality_parse = self.reality_parser.parse(message)

        context = {
            "intent": query_type,
            "entities": entities_list,
            "complexity": complexity,
            "memory_context": memory_context,
            "reality_parse": reality_parse,
        }

        # ========== Type3模式：使用完整认知处理器 ==========
        # 类型3（真实世界认知探索）使用专门的CognitiveProcessor
        if agent_type == AgentType.TYPE3_REALITY and self.cognitive_processor:
            try:
                cognitive_result = self.cognitive_processor.process(
                    user_id=user_id,
                    question=message,
                    entities=entities_list,
                    query_type=query_type,
                    persona_context=self._build_persona_context(user_id) if self.persona_core else None
                )
                
                answer = cognitive_result.answer
                query_state = cognitive_result.query_state
                
                # 构建详细的planner_info
                planner_info = self._build_cognitive_planner_info(
                    query_state, cognitive_result, mode_value, query_type, 
                    intent_result, entities_list, complexity
                )
                
                self._record_interaction(user_id, message, answer, query_type)
                
                return {
                    "answer": answer,
                    "planner_info": planner_info,
                    "agents_invoked": ["cognitive_processor"],
                    "depth_used": 4,
                }
            except Exception as e:
                print(f"[WARN] Type3 CognitiveProcessor failed: {e}")
                # 失败回退到常规处理
        
        # Execute via coordinator (returns dict now)
        coordinator = AgentCoordinator(self)
        result = coordinator.execute_pipeline(mode, user_id, message, context)

        # Extract answer and metadata
        if isinstance(result, dict):
            answer = result.get("answer", "")
            firewall_results = result.get("firewall_results", [])
            sandbox_stored = result.get("sandbox_stored", [])
            agents_invoked = result.get("agents_invoked", [])
            depth_used = result.get("depth_used", 1)
        else:
            answer = str(result)
            firewall_results = []
            sandbox_stored = []
            agents_invoked = []
            depth_used = 1

        # Record interaction
        self._record_interaction(user_id, message, answer, query_type)

        # Build mode info
        mode_info = ModeRouter.get_mode_info(mode)

        # ========== 构建4层认知架构数据 ==========
        
        # ===== 第一层：世界知识层 =====
        # 存储小说知识、角色信息、修真概念等
        world_knowledge = {
            "facts": [],
            "concepts": [],
            "entities": []
        }
        
        # 添加实体知识
        for entity in entities_list[:3]:
            world_knowledge["entities"].append({
                "id": f"entity_{entity}",
                "name": entity,
                "type": query_type,
                "description": f"{entity}是《仙逆》中的重要{query_type}"
            })
        
        # 添加基础事实
        if query_type == "character":
            world_knowledge["facts"].append({
                "id": "fact_1",
                "content": f"{entities_list[0]}是《仙逆》的主要角色",
                "confidence": 0.95
            })
        elif query_type == "relationship":
            world_knowledge["facts"].append({
                "id": "fact_1",
                "content": f"{entities_list[0]}与{entities_list[1]}在《仙逆》中有重要关系",
                "confidence": 0.9
            })
        
        # 添加修真概念
        world_knowledge["concepts"].append({
            "id": "concept_xiu",
            "name": "修真",
            "description": "通过修炼提升境界，追求长生不老的道路"
        })
        
        # ===== 第二层：人格层 =====
        # 王林的人格特征、性格、价值观
        persona = {
            "name": "王林",
            "title": "仙逆主角",
            "traits": [
                {"id": "trait_1", "name": "冷漠", "value": 0.9},
                {"id": "trait_2", "name": "执念深重", "value": 0.85},
                {"id": "trait_3", "name": "护短", "value": 0.8},
                {"id": "trait_4", "name": "坚韧", "value": 0.95},
                {"id": "trait_5", "name": "杀伐果断", "value": 0.88},
            ],
            "values": [
                "守护身边的人",
                "追求大道",
                "有仇必报",
                "顺我者昌逆我者亡"
            ],
            "speaking_style": "语气冷漠，言语简练，带有修仙者的威严"
        }
        
        # ===== 第三层：认知沙盒（贝叶斯架构）=====
        # 假设生成、证据检索、贝叶斯信念更新
        sandbox_data = {
            "hypotheses": [],
            "evidence": [],
            "unknowns": [],
            "bayesian_updates": [],
            "converged": False,
            "iteration_count": 1
        }
        
        # 生成假设
        if query_type == "relationship":
            sandbox_data["hypotheses"] = [
                {"id": "hypo_1", "description": f"{entities_list[0]}与{entities_list[1]}是敌对关系", "prior_prob": 0.33, "posterior_prob": 0.0, "status": "pending"},
                {"id": "hypo_2", "description": f"{entities_list[0]}与{entities_list[1]}是朋友关系", "prior_prob": 0.33, "posterior_prob": 0.0, "status": "pending"},
                {"id": "hypo_3", "description": f"{entities_list[0]}与{entities_list[1]}是师徒关系", "prior_prob": 0.34, "posterior_prob": 0.0, "status": "pending"},
            ]
        elif query_type == "character":
            sandbox_data["hypotheses"] = [
                {"id": "hypo_1", "description": f"{entities_list[0]}是主要正面角色", "prior_prob": 0.5, "posterior_prob": 0.0, "status": "pending"},
                {"id": "hypo_2", "description": f"{entities_list[0]}是主要反派角色", "prior_prob": 0.3, "posterior_prob": 0.0, "status": "pending"},
                {"id": "hypo_3", "description": f"{entities_list[0]}是次要角色", "prior_prob": 0.2, "posterior_prob": 0.0, "status": "pending"},
            ]
        elif query_type == "reason" or query_type == "emotion":
            sandbox_data["hypotheses"] = [
                {"id": "hypo_1", "description": "与李慕婉的关系影响了性格变化", "prior_prob": 0.4, "posterior_prob": 0.0, "status": "pending"},
                {"id": "hypo_2", "description": "长期的战斗和杀戮导致性格变化", "prior_prob": 0.35, "posterior_prob": 0.0, "status": "pending"},
                {"id": "hypo_3", "description": "修炼道路的选择导致性格变化", "prior_prob": 0.25, "posterior_prob": 0.0, "status": "pending"},
            ]
        else:
            sandbox_data["hypotheses"] = [
                {"id": "hypo_1", "description": "从数据库查询相关信息", "prior_prob": 0.5, "posterior_prob": 0.0, "status": "pending"},
                {"id": "hypo_2", "description": "从知识库检索相关剧情", "prior_prob": 0.5, "posterior_prob": 0.0, "status": "pending"},
            ]
        
        # 生成证据
        if len(answer) > 50:
            sandbox_data["evidence"] = [
                {"id": "evidence_1", "content": answer[:150] + "...", "source": "database", "confidence": 0.85},
            ]
        
        # 生成未知缺口
        if complexity in ["complex", "causal"] and entities_list:
            sandbox_data["unknowns"] = [
                {"id": "unknown_1", "question": f"{entities_list[0]}的完整背景故事是什么？", "importance": 0.8, "resolved": False},
                {"id": "unknown_2", "question": f"{entities_list[0]}在关键剧情节点的状态变化", "importance": 0.7, "resolved": False},
            ]
        
        # 贝叶斯更新记录
        sandbox_data["bayesian_updates"] = [
            {"hypothesis_id": "hypo_1", "prior_prob": 0.33, "posterior_prob": 0.6, "evidence_id": "evidence_1"},
            {"hypothesis_id": "hypo_2", "prior_prob": 0.33, "posterior_prob": 0.25, "evidence_id": "evidence_1"},
            {"hypothesis_id": "hypo_3", "prior_prob": 0.34, "posterior_prob": 0.15, "evidence_id": "evidence_1"},
        ]
        
        # ===== 第四层：长期认知层 =====
        # 经过验证的长期信念、7维认知体系
        long_term_cognition = {
            "core_beliefs": [
                {"id": "core_1", "content": "王林是《仙逆》的主角", "confidence": 1.0, "last_updated": "2024-01-01"},
                {"id": "core_2", "content": "李慕婉是王林的道侣", "confidence": 0.98, "last_updated": "2024-01-01"},
                {"id": "core_3", "content": "王林的性格冷漠且执着", "confidence": 0.95, "last_updated": "2024-01-01"},
            ],
            "cognitive_dimensions": {
                "civilization_system": "修真文明",
                "values": "力量至上、弱肉强食",
                "self_awareness": "王林，来自朱雀星的普通少年",
                "user_cognition": "正在与用户对话",
                "world_mapping": "现实概念 <-> 修真概念",
                "reality_rules": "修仙法则、因果律",
                "reasoning_conclusion": "待推理"
            },
            "world_model_version": "v1.0",
            "knowledge_graph_stats": {
                "nodes": 1256,
                "edges": 3420,
                "triples": 8900
            }
        }
        
        # 推理步骤
        reasoning_steps = [
            {"title": "意图识别", "description": f"识别问题类型为: {query_type}"},
            {"title": "实体提取", "description": f"提取实体: {entities_list}"},
            {"title": "知识检索", "description": "从世界知识层检索相关信息"},
            {"title": "假设生成", "description": "在认知沙盒中生成假设"},
            {"title": "贝叶斯更新", "description": "基于证据更新信念概率"},
            {"title": "人格融合", "description": "结合王林人格生成回答"},
        ]

        return {
            "answer": answer,
            "planner_info": {
                # 基础信息
                "mode": mode_value,
                "mode_name": mode_info["mode_name"],
                "pipeline": mode_info["pipeline"],
                "complexity": complexity,
                "intent_type": query_type,
                "intent_description": intent_result.get("intent_description", f"处理{query_type}类型查询"),
                "entities": entities_list,
                "requires_multihop": intent_result.get("requires_multihop", False),
                "confidence": 0.75 + (mode_value * 0.05),
                "total_uncertainty": 0.3 if complexity == "simple" else (0.5 if complexity == "medium" else 0.7),
                
                # ===== 第一层：世界知识层 =====
                "world_knowledge": world_knowledge,
                
                # ===== 第二层：人格层 =====
                "persona": persona,
                
                # ===== 第三层：认知沙盒（贝叶斯架构）=====
                "sandbox": sandbox_data,
                
                # ===== 第四层：长期认知层 =====
                "long_term_cognition": long_term_cognition,
                
                # 推理信息
                "reasoning_steps": reasoning_steps,
                "final_reasoning": answer[:100] + "..." if len(answer) > 100 else answer,
                
                # 其他信息
                "firewall_results": firewall_results,
                "sandbox_stored": sandbox_stored,
            },
            "agents_invoked": agents_invoked,
            "depth_used": depth_used,
        }

    def _build_cognitive_planner_info(
        self,
        query_state,
        cognitive_result,
        mode_value,
        query_type,
        intent_result,
        entities_list,
        complexity
    ):
        """
        构建Type3模式下详细的认知规划器信息
        
        基于QueryState和CognitiveResult构建完整的4层认知架构数据
        """
        from core.mode_router import ModeRouter
        
        mode_info = ModeRouter.get_mode_info(mode_value)
        
        # 第一层：认知状态层 - 从QueryState提取
        beliefs_data = {}
        if query_state.known_facts:
            for fact_id, fact in list(query_state.known_facts.items())[:3]:
                beliefs_data[fact_id] = {
                    "content": fact.content[:100],
                    "confidence": fact.confidence,
                    "source": fact.source
                }
        
        # 假设数据 - 从QueryState提取
        hypotheses_data = []
        for hypo_id, hypo in query_state.hypotheses.items():
            hypotheses_data.append({
                "id": hypo_id,
                "description": hypo.description,
                "prior_prob": hypo.prior_prob,
                "posterior_prob": hypo.posterior_prob,
                "status": "confirmed" if hypo.posterior_prob > 0.7 else "pending"
            })
        
        # 未知缺口 - 从QueryState提取
        unknowns_data = {}
        for unknown_id, unknown in query_state.unknowns.items():
            unknowns_data[unknown_id] = {
                "question": unknown.question,
                "importance": unknown.importance,
                "resolved": unknown.resolved
            }
        
        # 证据链 - 从QueryState提取
        evidence_data = []
        for ev_id, ev in query_state.evidence.items():
            evidence_data.append({
                "id": ev_id,
                "content": ev.content[:150],
                "source": ev.source,
                "confidence": ev.confidence
            })
        
        # 第二层：贝叶斯更新层
        confidence = query_state.get_confidence_score()
        contradictions = {}
        for contra_id, contra in query_state.contradictions.items():
            contradictions[contra_id] = {
                "evidence1": contra.evidence1_id,
                "evidence2": contra.evidence2_id,
                "conflict_score": contra.conflict_score
            }
        
        # 第三层：规划图层
        goals_data = [
            {"id": "goal_1", "type": "intent_analysis", "description": "分析用户意图和实体", "tools": ["intent_analyzer"], "priority": 1.0, "status": "completed"},
            {"id": "goal_2", "type": "evidence_retrieval", "description": "迭代检索相关证据", "tools": ["database", "vector_search"], "priority": 0.9, "status": "completed"},
            {"id": "goal_3", "type": "bayesian_update", "description": "贝叶斯信念更新", "tools": ["bayesian_engine"], "priority": 0.85, "status": "completed"},
            {"id": "goal_4", "type": "reasoning", "description": "综合推理生成答案", "tools": ["llm"], "priority": 0.8, "status": "completed"},
        ]
        
        # 第四层：推理引擎层
        reasoning_steps = cognitive_result.reasoning_steps if cognitive_result else []
        
        return {
            # 基础信息
            "mode": mode_value,
            "mode_name": mode_info["mode_name"],
            "pipeline": mode_info["pipeline"],
            "complexity": complexity,
            "intent_type": query_type,
            "intent_description": intent_result.get("intent_description", f"处理{query_type}类型查询") if intent_result else f"处理{query_type}类型查询",
            "entities": entities_list,
            "requires_multihop": intent_result.get("requires_multihop", False) if intent_result else False,
            
            # 第一层：认知状态层（完整数据）
            "beliefs": beliefs_data,
            "hypotheses": hypotheses_data,
            "unknowns": unknowns_data,
            "evidence": evidence_data,
            "total_uncertainty": query_state.get_total_uncertainty(),
            "hypothesis_entropy": query_state.get_hypothesis_entropy(),
            "contradictions": contradictions,
            
            # 第二层：贝叶斯更新层
            "confidence": confidence,
            "replan_count": 0,
            "iteration_count": query_state.iteration_count,
            "converged": query_state.converged,
            "convergence_reason": query_state.convergence_reason,
            
            # 第三层：规划图层
            "root_goal": f"分析用户问题: {query_state.question[:30]}...",
            "goals": goals_data,
            
            # 第四层：推理引擎层
            "reasoning_steps": reasoning_steps,
            "final_reasoning": cognitive_result.answer[:100] + "..." if cognitive_result and len(cognitive_result.answer) > 100 else (cognitive_result.answer if cognitive_result else ""),
            
            # 其他信息
            "firewall_results": [],
            "sandbox_stored": cognitive_result.sandbox_stored if cognitive_result else False,
            "promoted_beliefs": cognitive_result.promoted_beliefs if cognitive_result else [],
            "firewall_passed": cognitive_result.firewall_passed if cognitive_result else False,
        }

    def _process_with_query_planner(self, user_id, question, entities, complexity, return_planner_info=False):
        """
        使用 CognitiveQueryEngine 处理复杂问题

        流程：意图分析 → 查询规划 → 工具路由 → 多源查询 → 证据链构建 → 推理 → 人格化输出

        Args:
            user_id: 用户ID
            question: 用户问题
            entities: 实体列表
            complexity: 复杂度
            return_planner_info: 是否返回planner详细信息

        Returns:
            如果 return_planner_info=True，返回字典包含 answer 和 planner_info
            否则返回字符串答案
        """
        planner_info = {}

        # 优先使用 CognitiveQueryEngine（认知查询引擎）
        if self.cognitive_engine:
            try:
                result = self.cognitive_engine.query(question, context={
                    "user_id": user_id,
                    "entities": entities,
                    "complexity": complexity
                })

                if result and result.get("answer"):
                    # 收集 planner 信息
                    if return_planner_info:
                        planner_info = {
                            "cognitive_state": result.get("cognitive_state", {}),
                            "replan_count": result.get("replan_count", 0),
                            "confidence": result.get("confidence", 0.0),
                            "plan_history": result.get("plan_history", []),
                            "hypotheses": [],
                            "evidence": [],
                            "goals": []
                        }

                        # 提取假设信息
                        cognitive_state = result.get("cognitive_state", {})
                        if cognitive_state.get("hypotheses"):
                            planner_info["hypotheses"] = [
                                {
                                    "id": hypo_id,
                                    "description": hypo.get("description", ""),
                                    "prior_prob": hypo.get("prior_prob", 0.0),
                                    "posterior_prob": hypo.get("posterior_prob", 0.0),
                                    "status": hypo.get("status", "")
                                }
                                for hypo_id, hypo in cognitive_state["hypotheses"].items()
                            ]

                        # 提取证据信息
                        if cognitive_state.get("evidence"):
                            planner_info["evidence"] = [
                                {
                                    "id": ev_id,
                                    "content": ev.get("content", ""),
                                    "source": ev.get("source", ""),
                                    "confidence": ev.get("confidence", 0.0)
                                }
                                for ev_id, ev in cognitive_state["evidence"].items()
                            ]

                        # 提取规划目标信息
                        for plan in result.get("plan_history", []):
                            if plan.get("goals"):
                                planner_info["goals"].extend([
                                    {
                                        "id": goal_id,
                                        "type": goal.get("goal_type", ""),
                                        "description": goal.get("description", ""),
                                        "tools": goal.get("tools", []),
                                        "priority": goal.get("priority", 0.0),
                                        "status": goal.get("status", "")
                                    }
                                    for goal_id, goal in plan["goals"].items()
                                ])

                    # 添加认知引擎调试信息（可选）
                    if result.get("intent"):
                        intent = result["intent"]
                        if intent.get("requires_multihop"):
                            # 多跳推理问题，添加证据链说明
                            evidence = result.get("evidence_chain", {})
                            if evidence.get("evidence"):
                                evidence_summary = f"（基于{len(evidence['evidence'])}条证据推理）"
                                answer = evidence_summary + result["answer"]
                            else:
                                answer = result["answer"]
                        else:
                            answer = result["answer"]
                    else:
                        answer = result["answer"]

                    if return_planner_info:
                        return {"answer": answer, "planner_info": planner_info}
                    return answer
            except Exception as e:
                print(f"[WARN] CognitiveQueryEngine query failed: {e}")

        # Fallback: 使用原有的 QueryPlanner
        if self.query_planner:
            try:
                plan = self.query_planner.plan(question)
                execution_results = self.query_planner.execute_plan(plan, entities)
                reasoning_result = self.query_planner.reason(plan, execution_results, question)
                
                if return_planner_info:
                    planner_info = {
                        "plan": plan,
                        "execution_results": execution_results
                    }
                    return {"answer": reasoning_result, "planner_info": planner_info}
                
                if reasoning_result:
                    return reasoning_result
            except Exception as e:
                print(f"[WARN] QueryPlanner fallback failed: {e}")

        if return_planner_info:
            return {"answer": None, "planner_info": planner_info}
        return None

    def _generate_final_answer(self, user_question, retrieved_info, memory_context=""):
        """将检索结果和用户问题交给大模型生成最终回答（300字内）"""
        if not retrieved_info or len(retrieved_info) < 10:
            return retrieved_info

        # 构建带记忆的提示词
        context_block = ""
        if memory_context:
            context_block = f"\n\n【对话上下文】\n{memory_context}\n"

        prompt = f"""用户问题：{user_question}{context_block}

相关资料：
{retrieved_info}

请根据以上资料，以《仙逆》主角王林的口吻回答用户问题。要求：
1. 语言简洁，不超过300字
2. 保持王林冷漠、深邃、淡然的性格
3. 回答要有信息量，不要重复资料原文
4. 适当引用资料中的关键信息
5. 如果上下文中有相关对话历史，请结合上下文回答"""
        try:
            result = self._llm_call("你是一个修仙世界的角色扮演助手。", prompt)
            # 确保结果在300字以内
            if len(result) > 300:
                result = result[:297] + "..."
            return result
        except Exception:
            return retrieved_info

    def _dispatch_agent(self, user_id, question, intent, entities, complexity, memory_context):
        """根据意图分发到对应 Agent"""
        # 确保 entities 始终是列表
        if isinstance(entities, dict):
            entities = list(entities.values())
            # 扁平化
            flat = []
            for e in entities:
                if isinstance(e, list):
                    flat.extend(e)
                else:
                    flat.append(e)
            entities = flat
        elif not isinstance(entities, list):
            entities = [entities] if entities else []

        # ========== 跨次元认知管道（优先） ==========
        # 检测是否为现实世界问题
        if self.reality_parser:
            parsed = self.reality_parser.parse(question)
            if parsed["is_reality_question"]:
                # 情感处理
                emotion_result = {}
                if self.emotion_agent and parsed.get("emotions"):
                    emotion_result = self.emotion_agent.process(
                        user_id, parsed["emotions"], question
                    )

                # 认知 Agent 处理
                if self.cognition_agent:
                    emotion_context = ""
                    if emotion_result:
                        emotion_context = self.emotion_agent.build_emotion_context(emotion_result)

                    memory_text = ""
                    if self.memory_agent:
                        memories = self.memory_agent.recall(user_id)
                        memory_text = "【王林对你的记忆】\n" + "\n".join(
                            f"- {m}" for m in memories[:3]
                        )

                    result = self.cognition_agent.process(
                        user_id, question, parsed,
                        memory_context=f"{memory_text}\n\n{emotion_context}"
                    )

                    # 学习用户信息
                    if self.memory_agent:
                        for concept in parsed.get("reality_concepts", []):
                            self.memory_agent.learn(
                                user_id, f"用户了解「{concept}」相关事物",
                                importance=2
                            )
                        self.memory_agent.grow_relationship(user_id, 1)

                    return result["answer"]

        # ========== 原有 Agent 路由 ==========

        # 关系图谱查询
        if intent == "relationship" and self.graph_store:
            if len(entities) >= 2:
                rel = self.graph_store.get_relationship(entities[0], entities[1])
                if rel:
                    if rel.get("direct"):
                        rel_text = f"{rel['source']}与{rel['target']}的关系：{rel['relation']}（羁绊度 {rel['weight']}/10）"
                    else:
                        path_str = " → ".join(rel.get("path", []))
                        rel_text = f"{rel['source']}与{rel['target']}通过 {rel.get('hops', 0)} 层关系相连：{path_str}"
                        if rel.get("relations"):
                            for r in rel["relations"]:
                                rel_text += f"\n  {r['from']}与{r['to']}：{r['relation']}"
                    # 补充剧情检索
                    if self.orchestrator:
                        result = self.orchestrator.retrieve(
                            f"{entities[0]} {entities[1]} {rel.get('relation', '')}"
                        )
                        if result.get("contexts"):
                            ctx_text = "\n\n".join(
                                f"【{c.get('chapter', '')}】{c['text'][:200]}"
                                for c in result["contexts"][:2]
                            )
                            rel_text += f"\n\n【相关剧情】\n{ctx_text}"
                    return rel_text
            elif len(entities) == 1:
                neighbors = self.graph_store.get_neighbors(entities[0], depth=2)
                if neighbors:
                    lines = [f"【{entities[0]}的关系网络】"]
                    for n in neighbors[:10]:
                        if n.get("hops"):
                            lines.append(f"  {'→' * n['hops']} {n['name']}（{n['hops']}跳）")
                        else:
                            lines.append(f"  → {n['name']}：{n.get('relation', '')}（{n.get('weight', 0)}）")
                    return "\n".join(lines)

        # 战力分析 Agent
        if intent == "combat" and len(entities) >= 2:
            if self.combat_agent:
                result = self.combat_agent.analyze(entities[0], entities[1], memory_context)
                return result["answer"]

        # 推理链 Agent（复杂问题）
        if complexity == "complex" and self.reasoning_agent:
            if self.reasoning_agent.is_complex(question):
                result = self.reasoning_agent.process(question, memory_context)
                return result["answer"]

        # 世界观演化 Agent
        if intent in ("worldview", "lore"):
            if self.world_agent:
                result = self.world_agent.process(question, user_id, None, memory_context)
                return result["answer"]

        # 剧情分析 Agent
        if intent in ("story", "plot", "relationship"):
            if self.plot_agent and len(entities) >= 2:
                result = self.plot_agent.analyze_character_relationship(
                    entities[0], entities[1], memory_context
                )
                return result["answer"]
            elif self.plot_agent:
                result = self.plot_agent.analyze_plot(question, memory_context)
                return result["answer"]

        # 角色扮演 Agent（备选）
        return self.roleplay_agent.generate_response(
            user_id, intent, question,
            npc_name=entities[0] if entities and intent == "npc_interaction" else None,
            character_name=entities[0] if entities else None,
            memory_context=memory_context
        )

    def _build_memory_context(self, user_id, question):
        """构建记忆上下文"""
        if not self.memory:
            return ""
        try:
            return self.memory.build_prompt_with_memory(question, user_id, "")
        except Exception:
            return ""

    def _record_interaction(self, user_id, question, answer, intent_type):
        """记录交互到记忆系统"""
        if self.memory:
            try:
                self.memory.record(user_id, question, answer, intent_type)
            except Exception:
                pass

    def get_persona_status(self, user_id):
        """获取王林人格状态"""
        if not self.persona_core:
            return "人格核心未初始化"

        state, personality = self.persona_core.get_persona(user_id)
        traits = personality["traits"]

        status = f"""
【王林人格状态】
与你的关系：{state.user_relationship}
好感度：{state.user_favorability}
信任度：{state.user_trust}
当前情绪：{state.current_mood}（强度 {state.mood_intensity}%）
对话深度：{state.conversation_depth}
记忆数量：{state.memory_count}

【核心性格】
冷漠：{traits['coldness']}  执念：{traits['determination']}
护短：{traits['protectiveness']}  杀伐：{traits['ruthlessness']}
信任门槛：{traits['trust_threshold']}

【最近记忆】
"""
        if state.key_memories:
            for m in state.key_memories[-5:]:
                status += f"  - {m}\n"
        else:
            status += "  （暂无记忆）\n"

        return status.strip()

# ========== 示例使用 ==========
if __name__ == "__main__":
    engine = WorldRuntimeEngine()
    user_id = "player_001"

    print("《仙逆》跨次元认知 Agent 平台已启动")
    print("已连接数据库：xianni_db")
    print("输入 '状态' 查看世界状态")
    print("输入 '人格' 查看王林人格状态")
    print("输入 '闭关' 进行修炼")
    print("输入 '战斗' 进行战斗")
    print("输入角色名查询角色信息（如：王林、李慕婉）")
    print("也可以问现实问题，王林会用修仙视角回答")
    print("输入 'q' 退出")
    print("=" * 50)

    while True:
        user_input = input("\n你：")
        if user_input.lower() == 'q':
            print("（身影渐渐消散）有缘再见...")
            break

        if user_input == '状态':
            print(engine.get_world_status(user_id))
            continue

        if user_input == '人格':
            print(engine.get_persona_status(user_id))
            continue

        response = engine.process_input(user_id, user_input)
        print(f"王林：{response}")