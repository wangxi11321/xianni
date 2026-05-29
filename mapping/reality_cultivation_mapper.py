"""
Reality ↔ Cultivation Mapper.

Adapts the existing concept_mapper.py into a WorldMapper plugin.
Maps real-world concepts to 《仙逆》 cultivation equivalents.
"""
from typing import Optional
from mapping.base_mapper import WorldMapper, MappedConcept


# Original mapping dictionary from concept_mapper.py (preserved)
REALITY_TO_CULTIVATION = {
    "老板": ("宗门长老/宗主", "管理资源分配和下属修炼"),
    "领导": ("宗门长辈/太上长老", "宗门决策者"),
    "同事": ("同门师兄弟", "同修一道的人"),
    "工作": ("修炼/宗门任务", "每日修行或执行宗门差事"),
    "加班": ("闭关修炼", "延长修炼时间"),
    "KPI": ("宗门贡献点", "衡量弟子贡献的标准"),
    "考核": ("宗门大比/试炼", "检验弟子实力的方式"),
    "升职": ("境界突破/晋升执事", "修为提升"),
    "工资": ("修炼资源/灵石", "修炼所需的资源分配"),
    "项目": ("宗门任务/秘境探索", "需要完成的具体事项"),
    "deadline": ("秘境关闭时限/天劫到来", "必须在时限内完成"),
    "考试": ("宗门考核/问道", "检验修行成果"),
    "竞争": ("宗门大比/夺宝", "与其他修士竞争资源"),
    "压力": ("心魔/天劫", "修炼中需要克服的阻碍"),
    "AI": ("器灵/阵灵", "器物中诞生的意识"),
    "网络": ("神识网络/传讯阵", "信息传递的方式"),
    "互联网": ("万界传讯网络", "跨地域通讯"),
    "社交媒体": ("天机阁/万界通识", "信息传播平台"),
    "医生": ("炼丹师/治疗系修士", "擅长治愈之道"),
    "老师": ("传道长老/师尊", "传授功法之人"),
    "学生": ("外门弟子/记名弟子", "学习修炼之人"),
    "公司": ("宗门/势力", "组织实体"),
    "创业": ("建立散修势力/开宗立派", "创建自己的势力"),
    "投资": ("培养弟子/投资天才", "投入资源获取未来回报"),
    "战争": ("宗门大战/正魔之战", "势力之间的冲突"),
    "政治": ("宗门博弈/势力制衡", "各方势力的角力"),
    "朋友": ("道友/知己", "志同道合之人"),
    "敌人": ("仇敌/魔道修士", "对立之人"),
    "家庭": ("血脉/家族", "血缘关系"),
    "爱情": ("道侣之情", "修真界的情感纽带"),
    "婚姻": ("结为道侣", "修行伴侣的契约"),
    "死亡": ("身死道消/兵解", "修士的终结"),
    "重生": ("夺舍重生/轮回", "再次获得生命"),
    "记忆": ("神识印记/魂道", "保留的记忆"),
    "知识": ("功法传承/大道感悟", "修炼知识"),
    "技术": ("功法/神通", "技能和方法"),
    "法律": ("天道规则/宗门戒律", "不可违抗的规则"),
    "道德": ("道心/因果", "行为准则"),
    "自由": ("逍遥大道", "不受束缚"),
    "权力": ("宗门话语权/修为威压", "影响力"),
    "财富": ("灵石/法宝/天材地宝", "修炼资源"),
    "健康": ("修为稳固/道基", "身心状态"),
    "时间管理": ("闭关节奏/修炼规划", "时间分配"),
    "团队合作": ("阵法配合/宗门协作", "协同作战"),
    "沟通": ("神识传音/论道", "交流方式"),
    "创新": ("自创功法/悟道", "新的修炼方式"),
    "风险": ("走火入魔/天劫", "修炼中的危险"),
}


class RealityCultivationMapper(WorldMapper):
    """Maps real-world concepts to 《仙逆》 cultivation equivalents."""

    def source_world(self) -> str:
        return "现实"

    def target_world(self) -> str:
        return "仙逆"

    def map_concept(self, concept: str, context: Optional[dict] = None) -> Optional[MappedConcept]:
        """Map a real-world concept to its cultivation equivalent."""
        # Exact match
        if concept in REALITY_TO_CULTIVATION:
            target, explanation = REALITY_TO_CULTIVATION[concept]
            return MappedConcept(
                source_concept=concept,
                target_concept=target,
                source_world=self.source_world(),
                target_world=self.target_world(),
                confidence=0.95,
                explanation=explanation,
            )

        # Fuzzy match: check if concept contains any known key
        for key, (target, explanation) in REALITY_TO_CULTIVATION.items():
            if key in concept or concept in key:
                return MappedConcept(
                    source_concept=concept,
                    target_concept=target,
                    source_world=self.source_world(),
                    target_world=self.target_world(),
                    confidence=0.7,
                    explanation=f"模糊匹配: {key} → {target}. {explanation}",
                )

        return None

    def inverse_map(self, target_concept: str, context: Optional[dict] = None) -> Optional[MappedConcept]:
        """Map cultivation concept back to real-world equivalent."""
        for key, (target, explanation) in REALITY_TO_CULTIVATION.items():
            if target in target_concept or target_concept in target:
                return MappedConcept(
                    source_concept=target_concept,
                    target_concept=key,
                    source_world=self.target_world(),
                    target_world=self.source_world(),
                    confidence=0.7,
                    explanation=f"逆向映射: {target_concept} → {key}",
                )
        return None
