#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Reality Parser + Concept Mapper
- 解析现实世界的概念、事件、问题
- 将现实概念映射到修仙世界观
- 构建跨次元认知桥梁
"""
import os
import json
import re
from typing import Optional

from dotenv import load_dotenv
load_dotenv()

os.environ['NO_PROXY'] = '*'
os.environ['http_proxy'] = ''
os.environ['https_proxy'] = ''


# ==================== 现实→修仙概念映射表 ====================

# 现实概念到修仙世界观的映射
REALITY_TO_CULTIVATION = {
    # 社会关系
    "老板": {"cultivation": "宗门长老/宗主", "explanation": "掌管一方、发号施令之人"},
    "领导": {"cultivation": "上位修士/宗门高层", "explanation": "地位尊崇、掌控资源"},
    "同事": {"cultivation": "同门师兄弟", "explanation": "同处一地、共同修行"},
    "朋友": {"cultivation": "道友/知己", "explanation": "志同道合之人"},
    "敌人": {"cultivation": "仇家/宿敌", "explanation": "因果纠缠、势不两立"},
    "老师": {"cultivation": "师尊/引路人", "explanation": "传道授业解惑"},
    "学生": {"cultivation": "弟子/后辈", "explanation": "受教之人"},
    "父母": {"cultivation": "血脉至亲", "explanation": "养育之恩、血脉相连"},
    "孩子": {"cultivation": "血脉传承/后代", "explanation": "生命延续"},
    "竞争对手": {"cultivation": "道争者/宿敌", "explanation": "争夺机缘、大道之争"},

    # 工作/学习
    "工作": {"cultivation": "修行/历练", "explanation": "日复一日的修炼"},
    "考试": {"cultivation": "宗门考核/天劫", "explanation": "检验修为之关"},
    "面试": {"cultivation": "宗门招收弟子", "explanation": "检验资质之关"},
    "升职": {"cultivation": "境界突破", "explanation": "修为精进、地位提升"},
    "加班": {"cultivation": "闭关苦修", "explanation": "耗费心神、日夜不歇"},
    "工资": {"cultivation": "修炼资源/灵石", "explanation": "赖以修行之资"},
    "项目": {"cultivation": "修行任务/宗门任务", "explanation": "需完成之事"},
    "deadline": {"cultivation": "天劫降临之期/宗门大限", "explanation": "时限紧迫"},
    "KPI": {"cultivation": "宗门贡献/修行考核", "explanation": "衡量修行成效"},

    # 情感/心理
    "压力": {"cultivation": "道心负担/心魔", "explanation": "内心重负"},
    "焦虑": {"cultivation": "心境不稳/躁动", "explanation": "心神不宁"},
    "快乐": {"cultivation": "心境通达/顿悟", "explanation": "心中明朗"},
    "悲伤": {"cultivation": "道心受损/执念", "explanation": "心中伤痛"},
    "愤怒": {"cultivation": "杀意/怒火", "explanation": "心中愤慨"},
    "迷茫": {"cultivation": "道心不明/修行方向不明", "explanation": "前路未卜"},
    "自信": {"cultivation": "道心坚定", "explanation": "内心笃定"},
    "孤独": {"cultivation": "独行修行", "explanation": "无人相伴"},

    # 生活场景
    "学校": {"cultivation": "修仙宗门/学院", "explanation": "修行问道之地"},
    "公司": {"cultivation": "宗门/势力", "explanation": "聚集修行之所"},
    "城市": {"cultivation": "修真城/修仙界", "explanation": "修士聚集之地"},
    "医院": {"cultivation": "丹阁/疗伤圣地", "explanation": "治病疗伤之所"},
    "家": {"cultivation": "洞府/道场", "explanation": "安身之所"},
    "旅行": {"cultivation": "游历/历练", "explanation": "行走四方、增长见识"},
    "网络": {"cultivation": "神识网络/天机阁", "explanation": "信息传递之道"},
    "手机": {"cultivation": "传讯玉简", "explanation": "远程通讯之法"},
    "电脑": {"cultivation": "天机镜/推演之法", "explanation": "计算推演之器"},
    "AI": {"cultivation": "器灵/天道分身", "explanation": "非人之智"},
    "互联网": {"cultivation": "天机网络/万界互联", "explanation": "万界相通之道"},

    # 自然/科学
    "重力": {"cultivation": "天地威压/重力法则", "explanation": "天地之力"},
    "能量": {"cultivation": "灵力/元气", "explanation": "天地精华"},
    "时间": {"cultivation": "岁月/天道流转", "explanation": "光阴似箭"},
    "空间": {"cultivation": "虚空/界域", "explanation": "天地之间"},
    "死亡": {"cultivation": "身死道消/陨落", "explanation": "生命终结"},
    "重生": {"cultivation": "涅槃重生/转世", "explanation": "死而复生"},
    "命运": {"cultivation": "天道/因果", "explanation": "冥冥注定"},
    "运气": {"cultivation": "机缘/气运", "explanation": "天道眷顾"},

    # 情感关系
    "恋爱": {"cultivation": "情缘/道侣", "explanation": "男女之情"},
    "结婚": {"cultivation": "结为道侣/双修", "explanation": "百年好合"},
    "分手": {"cultivation": "情缘断/道心裂痕", "explanation": "缘尽于此"},
    "暗恋": {"cultivation": "痴情/单相思", "explanation": "情愫暗生"},

    # 社会现象
    "内卷": {"cultivation": "大道之争/资源争夺", "explanation": "修士之间竞争激烈"},
    "躺平": {"cultivation": "无为而治/放下执念", "explanation": "不争不抢"},
    "摸鱼": {"cultivation": "偷懒/心不在焉", "explanation": "修行不专心"},
    "996": {"cultivation": "日夜苦修/宗门压榨", "explanation": "无休止地劳作"},
    "房价": {"cultivation": "洞府灵脉价格", "explanation": "安身之所代价高昂"},
    "经济": {"cultivation": "灵石流通/修仙界经济", "explanation": "资源分配之道"},
    "战争": {"cultivation": "界域大战/宗门之战", "explanation": "修士之间的杀伐"},
    "和平": {"cultivation": "天道平衡/万界安宁", "explanation": "无战事之世"},
    "权力": {"cultivation": "修为境界/宗门地位", "explanation": "掌控之力"},
    "金钱": {"cultivation": "灵石/修炼资源", "explanation": "通用之资"},
}


# ==================== 现实解析器 ====================

class RealityParser:
    """
    解析现实世界的输入
    从用户的问题中提取：
    - 是否涉及现实世界概念
    - 提取关键实体和情感
    - 判断问题类型（纯修仙 / 纯现实 / 混合）
    """

    def __init__(self, concept_map=None):
        self.concept_map = concept_map or REALITY_TO_CULTIVATION
        self._compiled_patterns = {}

    def parse(self, text: str) -> dict:
        """
        解析用户输入

        Returns:
            {
                "query_type": "cultivation_only" | "reality_only" | "mixed",
                "reality_concepts": [list of detected reality concepts],
                "cultivation_concepts": [list of detected cultivation concepts],
                "entities": [list of named entities],
                "emotions": [list of detected emotions],
                "mapped_concepts": {reality: cultivation_mapping},
                "is_reality_question": bool,
                "original_text": str
            }
        """
        result = {
            "query_type": "cultivation_only",
            "reality_concepts": [],
            "cultivation_concepts": [],
            "entities": [],
            "emotions": [],
            "mapped_concepts": {},
            "is_reality_question": False,
            "original_text": text,
        }

        # 检测现实概念
        for concept, mapping in self.concept_map.items():
            if concept in text:
                result["reality_concepts"].append(concept)
                result["mapped_concepts"][concept] = mapping

        # 检测修仙概念
        cultivation_keywords = [
            "修炼", "境界", "突破", "灵力", "灵力", "灵力", "法宝",
            "功法", "神通", "元婴", "化神", "凝气", "筑基", "结丹",
            "王林", "李慕婉", "朱雀星", "仙逆", "修士", "天道",
            "道心", "灵气", "神识", "洞府", "宗门", "灵石"
        ]
        for kw in cultivation_keywords:
            if kw in text:
                result["cultivation_concepts"].append(kw)

        # 检测情感关键词
        emotion_keywords = {
            "开心": "joy", "快乐": "joy", "高兴": "joy",
            "难过": "sadness", "伤心": "sadness", "悲伤": "sadness",
            "生气": "anger", "愤怒": "anger", "恼火": "anger",
            "害怕": "fear", "恐惧": "fear", "担心": "fear",
            "焦虑": "anxiety", "压力": "anxiety", "紧张": "anxiety",
            "迷茫": "confusion", "困惑": "confusion",
            "孤独": "loneliness",
            "爱": "love", "喜欢": "love",
        }
        for kw, emotion in emotion_keywords.items():
            if kw in text:
                result["emotions"].append(emotion)

        # 提取命名实体（中文人名）
        name_pattern = re.compile(r'[一-龥]{2,4}')
        all_names = name_pattern.findall(text)
        # 过滤掉已知的修仙概念词
        exclude = set(cultivation_keywords) | set(self.concept_map.keys())
        result["entities"] = [n for n in all_names if n not in exclude and len(n) >= 2]

        # 判断查询类型
        if result["reality_concepts"] and result["cultivation_concepts"]:
            result["query_type"] = "mixed"
            result["is_reality_question"] = True
        elif result["reality_concepts"]:
            result["query_type"] = "reality_only"
            result["is_reality_question"] = True

        return result


# ==================== 概念映射器 ====================

class ConceptMapper:
    """
    将现实概念映射到修仙世界观
    生成修仙视角的理解和回答框架
    """

    def __init__(self, concept_map=None):
        self.concept_map = concept_map or REALITY_TO_CULTIVATION

    def map_concepts(self, reality_concepts: list) -> list:
        """将现实概念列表映射为修仙概念"""
        mapped = []
        for concept in reality_concepts:
            if concept in self.concept_map:
                mapped.append({
                    "reality": concept,
                    "cultivation": self.concept_map[concept]["cultivation"],
                    "explanation": self.concept_map[concept]["explanation"],
                })
            else:
                # 对于未映射的概念，用通用规则
                mapped.append({
                    "reality": concept,
                    "cultivation": self._infer_cultivation(concept),
                    "explanation": "以修仙视角理解",
                })
        return mapped

    def _infer_cultivation(self, concept: str) -> str:
        """推断现实概念对应的修仙解释"""
        # 通用推断规则
        if any(c in concept for c in ["科技", "技术", "科学"]):
            return "神通/奇术"
        if any(c in concept for c in ["法律", "规则", "制度"]):
            return "天道法则/宗门规矩"
        if any(c in concept for c in ["教育", "学习", "知识"]):
            return "修行/悟道/传承"
        if any(c in concept for c in ["医疗", "健康", "疾病"]):
            return "疗伤/丹药/心魔"
        if any(c in concept for c in ["交通", "出行", "旅行"]):
            return "传送阵/御剑飞行"
        if any(c in concept for c in ["饮食", "食物"]):
            return "灵果/灵丹/辟谷"
        if any(c in concept for c in ["天气", "气候"]):
            return "天地异象/灵气变化"
        return f"世间百态（{concept}）"

    def build_cultivation_prompt(self, original_question: str, mapped_concepts: list,
                                 persona_system_prompt: str = "") -> str:
        """
        构建修仙视角的理解提示词

        Args:
            original_question: 用户的原始问题
            mapped_concepts: 映射后的修仙概念列表
            persona_system_prompt: 人格系统提示词

        Returns:
            可用于 LLM 的提示词
        """
        if not mapped_concepts:
            return original_question

        concept_explanations = []
        for mc in mapped_concepts:
            concept_explanations.append(
                f"「{mc['reality']}」→ 在修仙世界可理解为「{mc['cultivation']}」（{mc['explanation']}）"
            )

        prompt = f"""你以王林的视角，用修仙世界观来理解以下问题。

【概念转换】
{chr(10).join(concept_explanations)}

【原问题】
{original_question}

请用修仙世界的逻辑和语言来理解和回答这个问题。
将现实世界的概念自然融入修仙语境，但不需要刻意解释映射过程。"""

        if persona_system_prompt:
            prompt = f"{persona_system_prompt}\n\n{prompt}"

        return prompt
