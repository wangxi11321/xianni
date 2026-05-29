#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""修复 MySQL 角色数据编码"""
from sqlalchemy import create_engine, text

engine = create_engine('mysql+pymysql://root:123456@localhost/xianni?charset=utf8mb4')

with engine.connect() as conn:
    conn.execute(text('DELETE FROM xianni_character'))
    conn.commit()
    print('已清空表')

    chars = [
        ('王林', '铁柱、王麻子、许木', '男', '本人', '人族+古神', '偏执、护短、杀伐果断、执念极深', '赵国青牛镇凡人，获天逆珠开启逆修之路'),
        ('李慕婉', '婉儿', '女', '一生挚爱/道侣', '人族', '温柔、执着、痴情、道心纯粹', '云天宗弟子，王林一生挚爱'),
        ('司徒南', '司徒', '男', '引路人/生死兄弟', '仙祖残魂', '狂傲、玩世不恭、护短', '王林引路人，本命伙伴'),
        ('清水仙君', '清水、师兄', '男', '同门师兄/靠山', '仙帝后裔', '冷漠、嗜杀（疯癫时）、护短', '王林师兄，拥有雷之本源'),
        ('周佚', '周逸、痴情道', '男', '生死兄弟', '人族', '痴情、儒雅、固执', '为守护青霜尸身修成痴情道本源'),
        ('许立国', '许爷爷、魔头', '男', '仆人/跟班', '元婴散仙(鬼修)', '狡猾、贪生怕死、忠心', '被王林炼化誓言的散仙'),
        ('藤化元', '藤老怪', '男', '灭族仇人', '人族', '阴狠、自私、残忍', '赵国第一修士，灭王林全族'),
        ('柳眉', '柳眉仙子、灭世情道', '女', '红颜知己/周茹之母', '人族', '温柔痴情、偏执疯狂', '朱雀星云天宗弟子，李慕婉的师妹'),
        ('连道非', '疯子、二爷', '男', '恩友', '仙皇之子', '疯癫、纯真、实力恐怖', '仙皇次子，认王林为大哥'),
        ('拓森', '古神涂司之忆', '男', '宿敌', '古神(怨念)', '暴虐、疯狂、渴望自由', '古神涂司的恶念化身'),
    ]

    for c in chars:
        conn.execute(text(
            "INSERT INTO xianni_character (name, alias, gender, relation_to_wanglin, race, personality, background) "
            "VALUES (:name, :alias, :gender, :rel, :race, :per, :bg)"
        ), {
            'name': c[0], 'alias': c[1], 'gender': c[2], 'rel': c[3],
            'race': c[4], 'per': c[5], 'bg': c[6]
        })
    conn.commit()
    print(f'已插入 {len(chars)} 条数据')

    # 验证
    r = conn.execute(text('SELECT name, personality FROM xianni_character'))
    for row in r:
        print(f'  {row[0]}: {row[1]}')
