#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
《仙逆》修仙世界数据库初始化脚本
创建完整的世界状态、用户、NPC、事件、因果等表结构
"""
import pymysql

# MySQL 配置
DB_CONFIG = {
    'host': 'localhost',
    'user': 'root',
    'password': '123456',
    'charset': 'utf8mb4'
}

# 创建所有表的 SQL
CREATE_TABLES_SQL = """
-- 世界状态表
CREATE TABLE IF NOT EXISTS world_state (
    id INT PRIMARY KEY AUTO_INCREMENT,
    current_era VARCHAR(100) NOT NULL COMMENT '当前时代',
    spiritual_density INT NOT NULL COMMENT '灵气浓度(0-100)',
    active_wars TEXT COMMENT '进行中的战争',
    major_events TEXT COMMENT '重大事件',
    heavenly_rule VARCHAR(100) COMMENT '天道规则',
    world_stability INT NOT NULL COMMENT '世界稳定度(0-100)',
    last_updated TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 用户修炼档案表
CREATE TABLE IF NOT EXISTS user_cultivation_profile (
    user_id VARCHAR(50) PRIMARY KEY COMMENT '用户ID',
    realm VARCHAR(50) NOT NULL COMMENT '当前境界',
    spirit_root VARCHAR(50) NOT NULL COMMENT '灵根类型',
    dao_heart INT NOT NULL DEFAULT 50 COMMENT '道心(0-100)',
    karma INT NOT NULL DEFAULT 0 COMMENT '因果值',
    faction VARCHAR(100) DEFAULT '无' COMMENT '所属宗门',
    combat_power INT NOT NULL DEFAULT 100 COMMENT '战力值',
    current_location VARCHAR(100) NOT NULL COMMENT '当前位置',
    current_arc VARCHAR(100) NOT NULL COMMENT '当前剧情阶段',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- NPC状态表
CREATE TABLE IF NOT EXISTS npc_state (
    npc_name VARCHAR(50) PRIMARY KEY COMMENT 'NPC名称',
    timeline_stage VARCHAR(100) NOT NULL COMMENT '时间线阶段',
    emotion VARCHAR(50) NOT NULL COMMENT '当前情绪',
    relationship_with_user VARCHAR(50) NOT NULL COMMENT '与用户关系',
    combat_intent INT NOT NULL DEFAULT 0 COMMENT '战斗意图(0-100)',
    current_goal VARCHAR(200) COMMENT '当前目标',
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 事件触发表
CREATE TABLE IF NOT EXISTS event_trigger (
    id INT PRIMARY KEY AUTO_INCREMENT,
    trigger_type VARCHAR(50) NOT NULL COMMENT '触发类型',
    condition VARCHAR(200) NOT NULL COMMENT '触发条件',
    target_event VARCHAR(100) NOT NULL COMMENT '目标事件',
    priority INT NOT NULL DEFAULT 1 COMMENT '优先级',
    enabled BOOLEAN NOT NULL DEFAULT TRUE COMMENT '是否启用'
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 因果关系表
CREATE TABLE IF NOT EXISTS karma_relation (
    id INT PRIMARY KEY AUTO_INCREMENT,
    source VARCHAR(50) NOT NULL COMMENT '因果来源',
    target VARCHAR(50) NOT NULL COMMENT '因果目标',
    karma_type VARCHAR(50) NOT NULL COMMENT '因果类型(好感/怨恨/因果)',
    intensity INT NOT NULL DEFAULT 10 COMMENT '强度',
    unresolved BOOLEAN NOT NULL DEFAULT TRUE COMMENT '是否未解决',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 修炼日志表
CREATE TABLE IF NOT EXISTS cultivation_log (
    id INT PRIMARY KEY AUTO_INCREMENT,
    user_id VARCHAR(50) NOT NULL COMMENT '用户ID',
    action_type VARCHAR(50) NOT NULL COMMENT '行为类型',
    gain_exp INT NOT NULL DEFAULT 0 COMMENT '获得经验',
    dao_comprehension INT NOT NULL DEFAULT 0 COMMENT '悟道点',
    karma_change INT NOT NULL DEFAULT 0 COMMENT '因果变化',
    description TEXT COMMENT '详细描述',
    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_user_id (user_id),
    INDEX idx_timestamp (timestamp)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 宗门需求表
CREATE TABLE IF NOT EXISTS faction_requirement (
    faction_name VARCHAR(100) PRIMARY KEY COMMENT '宗门名称',
    min_realm VARCHAR(50) NOT NULL COMMENT '最低境界',
    min_spirit_root VARCHAR(50) COMMENT '最低灵根要求',
    min_power INT NOT NULL DEFAULT 0 COMMENT '最低战力',
    description TEXT COMMENT '宗门描述'
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 世界事件日志表
CREATE TABLE IF NOT EXISTS world_event_log (
    id INT PRIMARY KEY AUTO_INCREMENT,
    event_name VARCHAR(100) NOT NULL COMMENT '事件名称',
    event_type VARCHAR(50) COMMENT '事件类型',
    trigger_condition VARCHAR(200) COMMENT '触发条件',
    affected_users TEXT COMMENT '受影响用户',
    world_effect TEXT COMMENT '世界影响',
    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
"""

# 初始化数据
INSERT_DATA_SQL = """
-- 初始化世界状态
INSERT INTO world_state (current_era, spiritual_density, active_wars, major_events, heavenly_rule, world_stability)
VALUES ('仙罡纪年', 85, '["界内界外大战"]', '["王林踏天", "李慕婉复活"]', '逆道', 70)
ON DUPLICATE KEY UPDATE current_era='仙罡纪年';

-- 初始化NPC状态
INSERT INTO npc_state (npc_name, timeline_stage, emotion, relationship_with_user, combat_intent, current_goal) VALUES
('王林', '踏天境', '平静', '中立', 0, '守护李慕婉'),
('李慕婉', '复活', '温柔', '友好', 0, '陪伴王林'),
('司徒南', '仙祖残魂', '狂傲', '中立', 10, '寻找机缘'),
('藤化元', '死亡', '怨恨', '敌对', 100, '复仇'),
('许立国', '跟随王林', '谄媚', '友好', 5, '讨好王林'),
('清水仙君', '雷本源', '冷漠', '中立', 30, '寻找妹妹'),
('周佚', '痴情道', '痴情', '中立', 0, '守护青霜'),
('拓森', '古神怨念', '暴虐', '敌对', 100, '夺回身体'),
('柳眉', '灭世情道', '痴情', '复杂', 0, '守护周茹'),
('连道非', '仙皇次子', '疯癫', '友好', 50, '跟随大哥');

-- 初始化事件触发
INSERT INTO event_trigger (trigger_type, condition, target_event, priority) VALUES
('realm', 'user_realm>=筑基期', '宗门试炼', 1),
('karma', 'karma<0', '心魔降临', 2),
('favorability', 'favorability>80', '李慕婉剧情', 1),
('power', 'combat_power>500', '王林注意', 1),
('dao', 'dao_heart<30', '道心崩坏', 2),
('location', 'current_location=赵国', '青牛镇奇遇', 3);

-- 初始化宗门需求
INSERT INTO faction_requirement (faction_name, min_realm, min_spirit_root, min_power, description) VALUES
('恒岳派', '筑基期', '木灵根', 200, '赵国名门正派，以剑法闻名'),
('云天宗', '结丹期', '任意灵根', 500, '朱雀星大宗，李慕婉所在宗门'),
('雨之仙宗', '元婴期', '变异灵根', 1000, '王林曾担任宗主的宗门'),
('罗天联盟', '化神期', '任意灵根', 2000, '罗天星域顶级势力');
"""

def init_database():
    try:
        # 连接 MySQL
        conn = pymysql.connect(**DB_CONFIG)
        cursor = conn.cursor()
        
        # 创建数据库
        cursor.execute("CREATE DATABASE IF NOT EXISTS xianni_world")
        cursor.execute("USE xianni_world")
        
        # 创建所有表
        for sql in CREATE_TABLES_SQL.split(';'):
            sql = sql.strip()
            if sql:
                cursor.execute(sql)
        
        # 插入初始化数据
        for sql in INSERT_DATA_SQL.split(';'):
            sql = sql.strip()
            if sql:
                cursor.execute(sql)
        
        conn.commit()
        print("✅ 数据库初始化完成！")
        print("已创建以下表：")
        print("  - world_state (世界状态表)")
        print("  - user_cultivation_profile (用户修炼档案表)")
        print("  - npc_state (NPC状态表)")
        print("  - event_trigger (事件触发表)")
        print("  - karma_relation (因果关系表)")
        print("  - cultivation_log (修炼日志表)")
        print("  - faction_requirement (宗门需求表)")
        print("  - world_event_log (世界事件日志表)")
        
    except pymysql.Error as e:
        print(f"❌ 数据库操作失败: {e}")
    finally:
        if conn:
            conn.close()

if __name__ == "__main__":
    init_database()