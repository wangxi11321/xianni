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
    print("Warning: SQLAlchemy not available, using backup character data")

# ========== 备选内置角色数据（MySQL不可用时使用） ==========
BACKUP_CHARACTER_DATA = {
    '王林': {'name': '王林', 'alias': '铁柱、王麻子、许木、魔道子', 'gender': '男', 
            'relation_to_wanglin': '本人', 'race': '人族 + 古神', 'personality': '偏执、护短、杀伐果断、执念极深',
            'background': '赵国青牛镇凡人，获天逆珠开启逆修之路'},
    '李慕婉': {'name': '李慕婉', 'alias': '婉儿', 'gender': '女', 
              'relation_to_wanglin': '一生挚爱/道侣', 'race': '人族', 'personality': '温柔、执着、痴情、道心纯粹',
              'background': '云天宗弟子，王林一生挚爱'},
    '司徒南': {'name': '司徒南', 'alias': '司徒', 'gender': '男', 
              'relation_to_wanglin': '引路人/生死兄弟', 'race': '仙祖残魂', 'personality': '狂傲、玩世不恭、护短',
              'background': '王林引路人，本命伙伴'},
    '清水仙君': {'name': '清水仙君', 'alias': '清水、师兄', 'gender': '男', 
                'relation_to_wanglin': '同门师兄/靠山', 'race': '仙帝后裔', 'personality': '冷漠、嗜杀（疯癫时）、护短',
                'background': '王林师兄，拥有雷之本源'},
    '周佚': {'name': '周佚', 'alias': '周逸、痴情道', 'gender': '男', 
            'relation_to_wanglin': '生死兄弟', 'race': '人族', 'personality': '痴情、儒雅、固执',
            'background': '为守护青霜尸身修成痴情道本源'},
    '许立国': {'name': '许立国', 'alias': '许爷爷、魔头', 'gender': '男', 
              'relation_to_wanglin': '仆人/跟班', 'race': '元婴散仙(鬼修)', 'personality': '狡猾、贪生怕死、忠心',
              'background': '被王林炼化誓言的散仙'},
    '藤化元': {'name': '藤化元', 'alias': '藤老怪', 'gender': '男', 
              'relation_to_wanglin': '灭族仇人', 'race': '人族', 'personality': '阴狠、自私、残忍',
              'background': '赵国第一修士，灭王林全族'},
    '柳眉': {'name': '柳眉', 'alias': '柳眉仙子、灭世情道', 'gender': '女', 
            'relation_to_wanglin': '红颜知己 / 周茹之母', 'race': '人族', 'personality': '温柔痴情、偏执疯狂',
            'background': '朱雀星云天宗弟子，李慕婉的师妹'},
    '连道非': {'name': '连道非', 'alias': '疯子、二爷', 'gender': '男', 
              'relation_to_wanglin': '恩友', 'race': '仙皇之子', 'personality': '疯癫、纯真、实力恐怖',
              'background': '仙皇次子，认王林为大哥'},
    '拓森': {'name': '拓森', 'alias': '古神涂司之忆', 'gender': '男', 
            'relation_to_wanglin': '宿敌', 'race': '古神(怨念)', 'personality': '暴虐、疯狂、渴望自由',
            'background': '古神涂司的恶念化身'}
}

# ========== 数据库表结构定义 ==========

# 世界状态表
WORLD_STATE_SCHEMA = {
    "current_era": "仙罡纪年",
    "spiritual_density": 85,
    "active_wars": ["界内界外大战"],
    "major_events": ["王林踏天", "李慕婉复活"],
    "heavenly_rule": "逆道",
    "world_stability": 70
}

# 用户修炼档案表
USER_CULTIVATION_PROFILE_SCHEMA = {
    "user_id": "",
    "realm": "凝气期",
    "spirit_root": "变异灵根",
    "dao_heart": 75,
    "karma": 120,
    "faction": "无",
    "combat_power": 100,
    "current_location": "赵国青牛镇",
    "current_arc": "初入修真"
}

# NPC状态表
NPC_STATE_SCHEMA = {
    "npc_name": "",
    "timeline_stage": "",
    "emotion": "",
    "relationship_with_user": "",
    "combat_intent": 0,
    "current_goal": ""
}

# 事件触发表
EVENT_TRIGGER_SCHEMA = [
    {"condition": "user_realm>=筑基", "target_event": "宗门试炼", "priority": 1},
    {"condition": "karma<0", "target_event": "心魔降临", "priority": 2},
    {"condition": "favorability>80", "target_event": "李慕婉剧情", "priority": 1},
    {"condition": "combat_power>500", "target_event": "王林注意", "priority": 1},
    {"condition": "dao_heart<30", "target_event": "道心崩坏", "priority": 2}
]

# 因果关系表
KARMA_RELATION_SCHEMA = {
    "source": "",
    "target": "",
    "karma_type": "",
    "intensity": 0,
    "unresolved": True
}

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
    
    def query_character(self, character_name):
        """查询角色信息"""
        if not self.engine:
            # MySQL不可用，返回备选数据
            return BACKUP_CHARACTER_DATA.get(character_name)
        
        try:
            with self.engine.connect() as conn:
                result = conn.execute(
                    text("SELECT * FROM xianni_character WHERE name = :name"),
                    {"name": character_name}
                )
                row = result.fetchone()
                if row:
                    # 获取列名并构建字典
                    columns = result.keys()
                    return dict(zip(columns, row))
                return None
        except Exception as e:
            print(f"[ERROR] 查询失败: {e}")
            return BACKUP_CHARACTER_DATA.get(character_name)
    
    def query_all_characters(self):
        """查询所有角色"""
        if not self.engine:
            return BACKUP_CHARACTER_DATA
        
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
            return BACKUP_CHARACTER_DATA
    
    def search_character_by_relation(self, relation):
        """按与王林的关系查询角色"""
        if not self.engine:
            return [char for char in BACKUP_CHARACTER_DATA.values() 
                    if relation in char.get('relation_to_wanglin', '')]
        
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
            return [char for char in BACKUP_CHARACTER_DATA.values() 
                    if relation in char.get('relation_to_wanglin', '')]
    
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
            return BACKUP_CHARACTER_DATA.get(character_name)
        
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
    """世界状态管理器"""
    
    def __init__(self):
        self.world_state = WORLD_STATE_SCHEMA.copy()
        self.user_profiles = {}
        self.npc_states = {}
        self.event_triggers = EVENT_TRIGGER_SCHEMA.copy()
        self.karma_relations = []
        self.cultivation_logs = []
        
        # 初始化数据库连接
        self.db = DatabaseConnector()
        
        # 从数据库加载角色信息并初始化NPC状态
        self._init_npc_states()
    
    def _init_npc_states(self):
        """初始化NPC状态（从数据库加载角色信息）"""
        # 从数据库获取所有角色
        characters = self.db.query_all_characters()
        
        # 为每个角色创建NPC状态
        self.npc_states = {}
        
        # 定义各角色的初始状态
        character_states = {
            "王林": {
                "timeline_stage": "踏天境",
                "emotion": "平静",
                "relationship_with_user": "中立",
                "combat_intent": 0,
                "current_goal": "守护李慕婉"
            },
            "李慕婉": {
                "timeline_stage": "复活",
                "emotion": "温柔",
                "relationship_with_user": "友好",
                "combat_intent": 0,
                "current_goal": "陪伴王林"
            },
            "司徒南": {
                "timeline_stage": "仙祖残魂",
                "emotion": "狂傲",
                "relationship_with_user": "中立",
                "combat_intent": 10,
                "current_goal": "寻找机缘"
            },
            "藤化元": {
                "timeline_stage": "死亡",
                "emotion": "怨恨",
                "relationship_with_user": "敌对",
                "combat_intent": 100,
                "current_goal": "复仇"
            },
            "许立国": {
                "timeline_stage": "跟随王林",
                "emotion": "谄媚",
                "relationship_with_user": "友好",
                "combat_intent": 5,
                "current_goal": "讨好王林"
            },
            "清水仙君": {
                "timeline_stage": "雷本源",
                "emotion": "冷漠",
                "relationship_with_user": "中立",
                "combat_intent": 30,
                "current_goal": "寻找妹妹"
            },
            "周佚": {
                "timeline_stage": "痴情道",
                "emotion": "痴情",
                "relationship_with_user": "中立",
                "combat_intent": 0,
                "current_goal": "守护青霜"
            },
            "拓森": {
                "timeline_stage": "古神怨念",
                "emotion": "暴虐",
                "relationship_with_user": "敌对",
                "combat_intent": 100,
                "current_goal": "夺回身体"
            },
            "柳眉": {
                "timeline_stage": "灭世情道",
                "emotion": "痴情",
                "relationship_with_user": "复杂",
                "combat_intent": 0,
                "current_goal": "守护周茹"
            },
            "连道非": {
                "timeline_stage": "仙皇次子",
                "emotion": "疯癫",
                "relationship_with_user": "友好",
                "combat_intent": 50,
                "current_goal": "跟随大哥"
            }
        }
        
        # 为数据库中的每个角色创建状态
        for char_name in characters.keys():
            if char_name in character_states:
                self.npc_states[char_name] = character_states[char_name]
            else:
                # 默认状态
                self.npc_states[char_name] = {
                    "timeline_stage": "未知",
                    "emotion": "平静",
                    "relationship_with_user": "中立",
                    "combat_intent": 0,
                    "current_goal": "修行"
                }
    
    def get_world_state(self):
        """获取世界状态"""
        return self.world_state
    
    def update_world_state(self, key, value):
        """更新世界状态"""
        if key in self.world_state:
            self.world_state[key] = value
    
    def create_user_profile(self, user_id):
        """创建用户修炼档案"""
        profile = USER_CULTIVATION_PROFILE_SCHEMA.copy()
        profile["user_id"] = user_id
        profile["realm"] = self._random_realm()
        profile["spirit_root"] = self._random_spirit_root()
        self.user_profiles[user_id] = profile
        return profile
    
    def _random_realm(self):
        """随机初始境界"""
        realms = ["凝气期", "筑基期", "结丹期"]
        return random.choice(realms)
    
    def _random_spirit_root(self):
        """随机灵根"""
        roots = ["金灵根", "木灵根", "水灵根", "火灵根", "土灵根", 
                 "变异灵根", "双灵根", "三灵根", "五灵根"]
        weights = [5, 5, 5, 5, 5, 2, 8, 15, 55]
        return random.choices(roots, weights=weights)[0]
    
    def get_user_profile(self, user_id):
        """获取用户修炼档案"""
        if user_id not in self.user_profiles:
            return self.create_user_profile(user_id)
        return self.user_profiles[user_id]
    
    def update_user_profile(self, user_id, updates):
        """更新用户修炼档案"""
        profile = self.get_user_profile(user_id)
        profile.update(updates)
        return profile
    
    def get_npc_state(self, npc_name):
        """获取NPC状态"""
        return self.npc_states.get(npc_name, None)
    
    def update_npc_state(self, npc_name, updates):
        """更新NPC状态"""
        if npc_name in self.npc_states:
            self.npc_states[npc_name].update(updates)
    
    def add_karma_relation(self, source, target, karma_type, intensity=10):
        """添加因果关系"""
        relation = KARMA_RELATION_SCHEMA.copy()
        relation.update({
            "source": source,
            "target": target,
            "karma_type": karma_type,
            "intensity": intensity
        })
        self.karma_relations.append(relation)
    
    def get_karma_relations(self, target):
        """获取与目标相关的因果关系"""
        return [r for r in self.karma_relations if r["target"] == target]
    
    def add_cultivation_log(self, user_id, action_type, gain_exp=0, dao_comprehension=0, karma_change=0):
        """添加修炼日志"""
        log = {
            "user_id": user_id,
            "action_type": action_type,
            "gain_exp": gain_exp,
            "dao_comprehension": dao_comprehension,
            "karma_change": karma_change,
            "timestamp": datetime.now().isoformat()
        }
        self.cultivation_logs.append(log)
        return log
    
    def query_character_info(self, character_name):
        """从数据库查询角色详细信息"""
        return self.db.query_character(character_name)
    
    def query_artifact_info(self, artifact_name):
        """从数据库查询法宝详细信息"""
        return self.db.query_artifact(artifact_name)
    
    def query_skill_info(self, skill_name):
        """从数据库查询功法详细信息"""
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
            from retriever import classify_intent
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

class CultivationEngine:
    """修炼引擎"""
    
    REALM_LEVELS = [
        "凝气期", "筑基期", "结丹期", "元婴期", "化神期", 
        "婴变期", "问鼎期", "阴虚期", "阳实期",
        "窥涅期", "净涅期", "碎涅期",
        "天人衰劫期", "空涅期", "空灵期", "空劫期",
        "踏天境"
    ]
    
    def __init__(self, world_manager):
        self.world_manager = world_manager
    
    def meditate(self, user_id, hours=1):
        """闭关修炼"""
        profile = self.world_manager.get_user_profile(user_id)
        exp_gain = hours * 10 * (self._get_spirit_root_multiplier(profile["spirit_root"]))
        dao_gain = hours * 2
        
        profile["combat_power"] += int(exp_gain)
        
        # 检查突破
        new_realm = self._check_breakthrough(profile)
        if new_realm:
            profile["realm"] = new_realm
        
        self.world_manager.add_cultivation_log(
            user_id, "闭关修炼", 
            gain_exp=int(exp_gain), 
            dao_comprehension=dao_gain
        )
        
        return {
            "action": "meditate",
            "exp_gain": int(exp_gain),
            "dao_gain": dao_gain,
            "new_realm": new_realm if new_realm else profile["realm"],
            "message": f"你闭关{hours}小时，感悟天地灵气..."
        }
    
    def _get_spirit_root_multiplier(self, spirit_root):
        """灵根倍数"""
        multipliers = {
            "五灵根": 0.5,
            "三灵根": 0.8,
            "双灵根": 1.2,
            "变异灵根": 1.5,
            "金灵根": 1.0,
            "木灵根": 1.0,
            "水灵根": 1.0,
            "火灵根": 1.0,
            "土灵根": 1.0
        }
        return multipliers.get(spirit_root, 1.0)
    
    def _check_breakthrough(self, profile):
        """检查突破"""
        current_index = self.REALM_LEVELS.index(profile["realm"])
        power_threshold = (current_index + 1) * 200
        
        if profile["combat_power"] >= power_threshold and current_index < len(self.REALM_LEVELS) - 1:
            return self.REALM_LEVELS[current_index + 1]
        return None
    
    def fight(self, user_id, enemy_power):
        """战斗"""
        profile = self.world_manager.get_user_profile(user_id)
        result = self._calculate_battle(profile, enemy_power)
        
        if result["victory"]:
            profile["combat_power"] += result["exp_gain"]
            profile["karma"] += result["karma_gain"]
            
            # 检查突破
            new_realm = self._check_breakthrough(profile)
            if new_realm:
                profile["realm"] = new_realm
                result["breakthrough"] = new_realm
        else:
            profile["dao_heart"] = max(0, profile["dao_heart"] - 10)
        
        self.world_manager.add_cultivation_log(
            user_id, "战斗",
            gain_exp=result["exp_gain"],
            karma_change=result["karma_gain"]
        )
        
        return result
    
    def _calculate_battle(self, profile, enemy_power):
        """计算战斗结果"""
        user_power = profile["combat_power"]
        realm_bonus = self._get_realm_bonus(profile["realm"])
        dao_bonus = profile["dao_heart"] / 100
        
        total_power = user_power * (1 + realm_bonus + dao_bonus)
        
        if total_power > enemy_power:
            return {
                "victory": True,
                "exp_gain": int(enemy_power * 0.5),
                "karma_gain": random.randint(5, 15),
                "message": "战斗胜利！"
            }
        else:
            return {
                "victory": False,
                "exp_gain": int(enemy_power * 0.2),
                "karma_gain": -5,
                "message": "战斗失败..."
            }
    
    def _get_realm_bonus(self, realm):
        """境界加成"""
        index = self.REALM_LEVELS.index(realm)
        return index * 0.1

class EventEngine:
    """事件引擎"""
    
    def __init__(self, world_manager):
        self.world_manager = world_manager
    
    def check_events(self, user_id):
        """检查触发事件"""
        profile = self.world_manager.get_user_profile(user_id)
        triggers = self.world_manager.event_triggers
        triggered_events = []
        
        for trigger in triggers:
            if self._check_condition(profile, trigger["condition"]):
                triggered_events.append({
                    "event": trigger["target_event"],
                    "priority": trigger["priority"]
                })
        
        # 按优先级排序
        triggered_events.sort(key=lambda x: x["priority"])
        return triggered_events
    
    def _check_condition(self, profile, condition):
        """检查条件"""
        if "user_realm>=" in condition:
            target_realm = condition.split(">=")[1]
            return self._realm_compare(profile["realm"], target_realm) >= 0
        elif "karma<" in condition:
            target_karma = int(condition.split("<")[1])
            return profile["karma"] < target_karma
        elif "combat_power>" in condition:
            target_power = int(condition.split(">")[1])
            return profile["combat_power"] > target_power
        return False
    
    def _realm_compare(self, realm1, realm2):
        """比较境界"""
        levels = CultivationEngine.REALM_LEVELS
        idx1 = levels.index(realm1) if realm1 in levels else -1
        idx2 = levels.index(realm2) if realm2 in levels else -1
        return idx1 - idx2
    
    def trigger_event(self, event_name, user_id):
        """触发事件"""
        handlers = {
            "宗门试炼": self._handle_clan_trial,
            "心魔降临": self._handle_demon_trial,
            "李慕婉剧情": self._handle_li_muwan,
            "王林注意": self._handle_wanglin_notice,
            "道心崩坏": self._handle_dao_break
        }
        
        if event_name in handlers:
            return handlers[event_name](user_id)
        return {"event": event_name, "message": f"事件触发：{event_name}"}
    
    def _handle_clan_trial(self, user_id):
        """宗门试炼事件"""
        profile = self.world_manager.get_user_profile(user_id)
        profile["faction"] = "恒岳派"
        return {
            "event": "宗门试炼",
            "message": "（宗门使者降临）汝资质尚可，可入我恒岳派试炼！",
            "effect": {"faction": "恒岳派"}
        }
    
    def _handle_demon_trial(self, user_id):
        """心魔降临事件"""
        profile = self.world_manager.get_user_profile(user_id)
        profile["dao_heart"] = max(0, profile["dao_heart"] - 20)
        return {
            "event": "心魔降临",
            "message": "（心魔滋生）汝道心不稳，当心入魔！",
            "effect": {"dao_heart": -20}
        }
    
    def _handle_li_muwan(self, user_id):
        """李慕婉剧情事件"""
        return {
            "event": "李慕婉剧情",
            "message": "（李慕婉嫣然一笑）公子，好久不见..."
        }
    
    def _handle_wanglin_notice(self, user_id):
        """王林注意事件"""
        npc_state = self.world_manager.get_npc_state("王林")
        if npc_state:
            npc_state["relationship_with_user"] = "关注"
            npc_state["combat_intent"] = 20
        return {
            "event": "王林注意",
            "message": "（王林目光扫过）汝...有点意思。",
            "effect": {"王林关系": "关注"}
        }
    
    def _handle_dao_break(self, user_id):
        """道心崩坏事件"""
        profile = self.world_manager.get_user_profile(user_id)
        profile["realm"] = "凝气期"
        return {
            "event": "道心崩坏",
            "message": "（道心破碎）一朝顿悟成空...",
            "effect": {"realm": "凝气期"}
        }

class KarmaSystem:
    """因果系统"""
    
    def __init__(self, world_manager):
        self.world_manager = world_manager
    
    def calculate_karma_effect(self, user_id):
        """计算因果效果"""
        relations = self.world_manager.get_karma_relations(user_id)
        effects = []
        
        for relation in relations:
            if relation["karma_type"] == "好感":
                effects.append(f"{relation['source']}对你的好感+{relation['intensity']}")
            elif relation["karma_type"] == "怨恨":
                effects.append(f"{relation['source']}对你的怨恨+{relation['intensity']}")
            elif relation["karma_type"] == "因果":
                effects.append(f"因果纠缠：{relation['source']}")
        
        return effects
    
    def add_karmic_debt(self, source, target, intensity=10):
        """添加因果债务"""
        self.world_manager.add_karma_relation(source, target, "因果", intensity)
    
    def resolve_karma(self, user_id, target):
        """化解因果"""
        relations = self.world_manager.get_karma_relations(user_id)
        for r in relations:
            if r["source"] == target and r["unresolved"]:
                r["unresolved"] = False
                return f"你与{target}的因果已解"
        return "无因果可解"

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
        profile = self.world_manager.get_user_profile(user_id)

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

        # 根据查询类型传递不同参数
        if query_type == "character_query":
            return handler(profile, question, character_name, memory_context)
        elif query_type == "npc_interaction":
            return handler(profile, question, npc_name, memory_context)
        return handler(profile, question, None, memory_context)

    def _build_persona_context(self, user_id):
        """构建王林人格提示词"""
        if self.persona_core:
            return self.persona_core.get_system_prompt(user_id)
        return ""

    def _llm_response(self, profile, question, npc_name=None, context_prefix="", memory_context=""):
        """检索 + LLM 生成回答"""
        user_id = profile.get("user_id", "default")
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
    
    def _handle_character_query(self, profile, question, character_name):
        """角色查询 - 从数据库获取信息（支持多表联查）"""
        
        # 使用 NL2SQL 分析是否需要多表联查
        if self.nl2sql_analyzer:
            analysis = self.nl2sql_analyzer.analyze(question)
            tables = analysis.get("tables_needed", [])
            is_multi = analysis.get("is_multi_table", False)
            
            # 如果需要多表联查
            if is_multi and "xianni_character" in tables:
                full_info = self.world_manager.query_character_full(character_name)
                if full_info:
                    return self._format_multi_table_response(full_info, question)
        
        # 单表查询（原有逻辑）
        char_info = self.world_manager.query_character_info(character_name)
        
        if not char_info:
            return f"（眉头微蹙）{character_name}？不曾听闻。"
        
        # 从数据库结果中提取信息
        name = char_info.get('name', character_name)
        alias = char_info.get('alias', '')
        relation = char_info.get('relation_to_wanglin', '')
        race = char_info.get('race', '')
        personality = char_info.get('personality', '')
        background = char_info.get('background', '')
        
        # 构建回答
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
        
        # 添加境界历史
        if realm_history:
            realms = [r.get('realm_name', '') for r in realm_history if r.get('realm_name')]
            if realms:
                response += f"\n\n【修炼历程】{' → '.join(realms[:5])}"
                if len(realms) > 5:
                    response += f" ... (共{len(realms)}重境界)"
        
        # 添加战斗记录
        if combat_records:
            victories = sum(1 for r in combat_records if '胜' in str(r.get('result', '')))
            response += f"\n\n【战斗记录】共{len(combat_records)}场战斗，胜{victories}场"
        
        if background:
            response += f"\n\n{background}"
        
        return response
    
    def _handle_story(self, profile, question, npc_name, memory_context=""):
        """剧情查询"""
        return self._llm_response(profile, question, npc_name,
                                  context_prefix="你是《仙逆》剧情分析专家，基于原文参考回答剧情相关问题。",
                                  memory_context=memory_context)

    def _handle_relationship(self, profile, question, npc_name, memory_context=""):
        """关系查询"""
        karma_effects = KarmaSystem(self.world_manager).calculate_karma_effect(profile["user_id"])
        karma_text = ""
        if karma_effects:
            karma_text = f"\n\n因果纠缠：\n" + "\n".join(karma_effects)
        return self._llm_response(profile, question, npc_name,
                                  context_prefix=f"你是《仙逆》角色关系分析专家{karma_text}。分析角色间的关系。",
                                  memory_context=memory_context)

    def _handle_realm(self, profile, question, npc_name, memory_context=""):
        """境界查询"""
        return f"（扫了你一眼）汝当前境界：{profile['realm']}，战力：{profile['combat_power']}"

    def _handle_combat(self, profile, question, npc_name, memory_context=""):
        """战力查询"""
        return self._llm_response(profile, question, npc_name,
                                  context_prefix="你是《仙逆》战力分析专家，基于原文参考和角色信息分析战力。",
                                  memory_context=memory_context)

    def _handle_lore(self, profile, question, npc_name, memory_context=""):
        """世界规则"""
        return self._llm_response(profile, question, npc_name,
                                  context_prefix="你是《仙逆》世界观守护者，基于原文参考回答天道规则相关问题。",
                                  memory_context=memory_context)

    def _handle_emotion(self, profile, question, npc_name, memory_context=""):
        """情绪分析"""
        return self._llm_response(profile, question, npc_name,
                                  context_prefix="基于原文参考，分析角色情感和态度。",
                                  memory_context=memory_context)

    def _handle_cultivation(self, profile, question, npc_name, memory_context=""):
        """修炼指导"""
        return self._llm_response(profile, question, npc_name,
                                  context_prefix=f"你是修炼导师。用户当前境界：{profile['realm']}，灵根：{profile['spirit_root']}，道心：{profile['dao_heart']}。基于原文参考给予修炼指导。",
                                  memory_context=memory_context)

    def _handle_faction_join(self, profile, question, npc_name, memory_context=""):
        """加入宗门"""
        if "恒岳派" in question:
            if self._can_join_clan(profile, "恒岳派"):
                return self._llm_response(profile, question, npc_name,
                                          context_prefix="宗门使者同意用户加入恒岳派。生成加入场景的剧情回复。",
                                          memory_context=memory_context)
            return self._llm_response(profile, question, npc_name,
                                      context_prefix="宗门使者拒绝用户加入恒岳派，因为修为太低。生成拒绝场景的剧情回复。",
                                      memory_context=memory_context)
        return self._llm_response(profile, question, npc_name,
                                  context_prefix="用户想加入宗门，生成相关剧情回复。",
                                  memory_context=memory_context)
    
    def _handle_artifact_query(self, profile, question, artifact_name):
        """法宝查询 - 从数据库获取信息"""
        # 从问题中提取法宝名称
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
    
    def _handle_skill_query(self, profile, question, skill_name):
        """功法查询 - 从数据库获取信息"""
        # 从问题中提取功法名称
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
    
    def _can_join_clan(self, profile, clan):
        """检查是否可以加入宗门"""
        requirements = {
            "恒岳派": {"min_realm": "筑基期", "min_power": 200}
        }
        
        req = requirements.get(clan)
        if not req:
            return True
        
        levels = CultivationEngine.REALM_LEVELS
        current_idx = levels.index(profile["realm"])
        min_idx = levels.index(req["min_realm"])
        
        return current_idx >= min_idx and profile["combat_power"] >= req["min_power"]
    
    def _handle_npc_interaction(self, profile, question, npc_name, memory_context=""):
        """NPC互动"""
        npc_state = self.world_manager.get_npc_state(npc_name)
        if not npc_state:
            return f"（眉头微蹙）{npc_name}？不曾听闻。"

        return self._llm_response(profile, question, npc_name,
                                  context_prefix=f"用户正在与{npc_name}互动。{npc_name}当前情绪：{npc_state.get('emotion', '')}，与用户关系：{npc_state.get('relationship_with_user', '')}。请根据角色状态生成互动回复。",
                                  memory_context=memory_context)

    def _handle_general(self, profile, question, npc_name, memory_context=""):
        """通用对话"""
        return self._llm_response(profile, question, npc_name,
                                  memory_context=memory_context)

class WorldRuntimeEngine:
    """世界运行引擎 - 核心调度器（集成 Agent + Memory + 统一检索）"""

    def __init__(self):
        self.world_manager = WorldStateManager()
        self.cultivation_engine = CultivationEngine(self.world_manager)
        self.event_engine = EventEngine(self.world_manager)
        self.karma_system = KarmaSystem(self.world_manager)

        # 初始化统一检索编排器
        try:
            from retriever import RetrieverOrchestrator
            self.orchestrator = RetrieverOrchestrator(
                db_connector=self.world_manager.db
            )
        except Exception:
            self.orchestrator = None

        # 初始化 GraphStore（需要较早初始化，供其他组件使用）
        try:
            from graph_store import GraphStore
            self.graph_store = GraphStore()
        except Exception:
            self.graph_store = None

        # 初始化 NL2SQL 分析器
        self.nl2sql_analyzer = NL2SQLAnalyzer(llm_callback=self._llm_call)

        # 初始化 CognitiveQueryEngine（认知查询引擎 - 真正核心）
        try:
            from query_planner import CognitiveQueryEngine, IntentAnalyzer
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

        # 初始化 QueryPlanner（保留兼容接口，内部委托给CognitiveQueryEngine）
        try:
            from query_planner import QueryPlanner
            self.query_planner = QueryPlanner(
                world_manager=self.world_manager,
                llm_callback=self._llm_call,
                orchestrator=self.orchestrator,
                graph_store=self.graph_store
            )
        except Exception as e:
            print(f"[WARN] QueryPlanner init failed: {e}")
            self.query_planner = None

        # 初始化记忆管理器
        try:
            from memory import MemoryManager
            self.memory = MemoryManager(llm_callback=self._llm_summarize)
        except Exception:
            self.memory = None

        # ========== 跨次元认知 Agent 体系 ==========

        # Persona Core - 人格核心
        try:
            from persona_core import PersonaCore
            self.persona_core = PersonaCore()
        except Exception:
            self.persona_core = None

        # Reality Parser + Concept Mapper
        try:
            from concept_mapper import RealityParser, ConceptMapper
            self.reality_parser = RealityParser()
            self.concept_mapper = ConceptMapper()
        except Exception:
            self.reality_parser = None
            self.concept_mapper = None

        # Cognitive Agents
        try:
            from cognitive_agents import CognitionAgent, EmotionAgent, MemoryAgent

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
            from query_chain import (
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
            from agents import (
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

    def _llm_call(self, system, user):
        """LLM 调用（供 Agent 使用）"""
        try:
            from agents import call_llm
            return call_llm(system, user)
        except Exception as e:
            return f"（天道有碍）{e}"

    def _llm_summarize(self, full_text):
        """对话摘要回调"""
        try:
            from agents import call_llm
            return call_llm(
                "请将以下对话历史压缩为简短摘要，保留关键事实和用户偏好。不超过200字。",
                full_text
            )
        except Exception:
            return full_text[-500:]

    def process_input(self, user_id, input_text):
        """
        处理用户输入（集成 CognitiveQueryEngine + Agent + Memory）

        核心流程：
        1. 意图识别（IntentAnalyzer）
        2. 复杂度判断
        3. 修炼操作（优先）
        4. 复杂问题 → CognitiveQueryEngine
        5. 简单问题 → Agent 路由
        6. 人格化输出
        """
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

        # 2. 修炼操作（优先处理）
        if query_type in ("cultivation", "combat"):
            if "闭关" in input_text:
                result = self.cultivation_engine.meditate(user_id)
                response = f"【闭关修炼】{result['message']}\n获得{result['exp_gain']}战力，{result['dao_gain']}悟道点"
                if result.get("new_realm"):
                    response += f"\n突破！当前境界：{result['new_realm']}"
                self._record_interaction(user_id, input_text, response, query_type)
                return response
            elif "战斗" in input_text:
                enemy_power = random.randint(50, 200)
                result = self.cultivation_engine.fight(user_id, enemy_power)
                response = f"【战斗】{result['message']}"
                if result["victory"]:
                    response += f"\n获得{result['exp_gain']}战力，{result['karma_gain']}因果点"
                else:
                    response += f"\n道心受损-10"
                if result.get("breakthrough"):
                    response += f"\n突破！当前境界：{result['breakthrough']}"
                self._record_interaction(user_id, input_text, response, query_type)
                return response

        # 3. 使用 CognitiveQueryEngine 处理复杂问题
        if complexity in ("complex", "causal") or intent_result.get("requires_multihop"):
            response = self._process_with_query_planner(
                user_id, input_text, entities_list, complexity
            )
            if response:
                self._record_interaction(user_id, input_text, response, query_type)
                return response

        # 4. Agent 路由（简单/中等复杂度问题）
        raw_response = self._dispatch_agent(
            user_id, input_text, query_type, entities_list, complexity, memory_context
        )

        # 5. 将检索结果交给大模型生成最终回答
        final_response = self._generate_final_answer(input_text, raw_response)

        # 6. 记录交互
        self._record_interaction(user_id, input_text, final_response, query_type)

        return final_response

    def _process_with_query_planner(self, user_id, question, entities, complexity):
        """
        使用 CognitiveQueryEngine 处理复杂问题

        流程：意图分析 → 查询规划 → 工具路由 → 多源查询 → 证据链构建 → 推理 → 人格化输出
        """
        # 优先使用 CognitiveQueryEngine（认知查询引擎）
        if self.cognitive_engine:
            try:
                result = self.cognitive_engine.query(question, context={
                    "user_id": user_id,
                    "entities": entities,
                    "complexity": complexity
                })

                if result and result.get("answer"):
                    # 添加认知引擎调试信息（可选）
                    if result.get("intent"):
                        intent = result["intent"]
                        if intent.get("requires_multihop"):
                            # 多跳推理问题，添加证据链说明
                            evidence = result.get("evidence_chain", {})
                            if evidence.get("evidence"):
                                evidence_summary = f"（基于{len(evidence['evidence'])}条证据推理）"
                                return evidence_summary + result["answer"]
                    return result["answer"]
            except Exception as e:
                print(f"[WARN] CognitiveQueryEngine query failed: {e}")

        # Fallback: 使用原有的 QueryPlanner
        if self.query_planner:
            try:
                plan = self.query_planner.plan(question)
                execution_results = self.query_planner.execute_plan(plan, entities)
                reasoning_result = self.query_planner.reason(plan, execution_results, question)
                if reasoning_result:
                    return reasoning_result
            except Exception as e:
                print(f"[WARN] QueryPlanner fallback failed: {e}")

        return None

    def _generate_final_answer(self, user_question, retrieved_info):
        """将检索结果和用户问题交给大模型生成最终回答（300字内）"""
        if not retrieved_info or len(retrieved_info) < 10:
            return retrieved_info

        prompt = f"""用户问题：{user_question}

相关资料：
{retrieved_info}

请根据以上资料，以《仙逆》主角王林的口吻回答用户问题。要求：
1. 语言简洁，不超过300字
2. 保持王林冷漠、深邃、淡然的性格
3. 回答要有信息量，不要重复资料原文
4. 适当引用资料中的关键信息"""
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
        profile = self.world_manager.get_user_profile(user_id)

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
                result = self.world_agent.process(question, user_id, profile, memory_context)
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


    def get_world_status(self, user_id):
        """获取世界状态摘要"""
        world_state = self.world_manager.get_world_state()
        profile = self.world_manager.get_user_profile(user_id)

        status = f"""
【世界状态】
时代：{world_state['current_era']}
灵气浓度：{world_state['spiritual_density']}%
世界稳定度：{world_state['world_stability']}%
当前大战：{', '.join(world_state['active_wars'])}
重大事件：{', '.join(world_state['major_events'])}

【你的状态】
境界：{profile['realm']}
灵根：{profile['spirit_root']}
战力：{profile['combat_power']}
道心：{profile['dao_heart']}
因果：{profile['karma']}
宗门：{profile['faction']}
位置：{profile['current_location']}
        """.strip()

        return status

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