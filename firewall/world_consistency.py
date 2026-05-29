"""
Firewall Layer 2 - World Consistency Check.

Prevents: world rule conflicts, lore pollution.
Checks against lore_db for contradictions with established 《仙逆》 world rules.
"""
from firewall.base import FirewallLayer, FirewallResult

# Immutable world facts from 《仙逆》 - these should never be contradicted
_IMMUTABLE_FACTS = [
    "王林是《仙逆》的主角",
    "李慕婉是王林的道侣",
    "藤化元已被王林杀死",
    "天逆珠是王林的重要法宝",
    "古神传承是王林的核心机缘之一",
    "修真国度分为四大星域",
    "境界体系：凝气→筑基→结丹→元婴→化神→婴变→问鼎→阴虚→阳实→碎涅→涅槃→天人→踏天",
    "司徒南是仙祖残魂",
    "拓森是古神怨念化身",
    "清水仙君掌握雷本源",
    "柳眉修炼灭世情道",
    "连道非是仙皇次子",
    "王林最终达到踏天境",
]


class WorldConsistencyFilter(FirewallLayer):
    @property
    def name(self) -> str:
        return "Layer2-世界观一致性"

    def check(self, content: str, context: dict) -> FirewallResult:
        violations = []
        score = 1.0

        # Check if content contradicts known immutable facts
        # This is a heuristic check - full semantic contradiction detection
        # would require LLM analysis, which is done in Layer 4
        lore_db = context.get("lore_db")
        user_message = context.get("user_message", "")
        full_text = f"{user_message}\n{content}"

        # Check for direct contradictions with immutable facts
        contradiction_patterns = [
            ("藤化元.*活着", "藤化元已被王林杀死，不应描述为活着"),
            ("李慕婉.*不是.*道侣", "李慕婉是王林的道侣，此为不可变设定"),
            ("王林.*不是.*主角", "王林是《仙逆》主角，此为不可变设定"),
            ("天逆珠.*不是.*法宝", "天逆珠是王林的重要法宝"),
        ]

        import re
        for pattern, reason in contradiction_patterns:
            if re.search(pattern, full_text):
                violations.append(reason)
                score -= 0.4

        # Check for realm system contradictions
        realm_keywords = ["境界", "修为", "实力等级", "修炼等级"]
        if any(kw in full_text for kw in realm_keywords):
            # If discussing realms, verify they mention valid realm names
            valid_realms = ["凝气", "筑基", "结丹", "元婴", "化神", "婴变",
                           "问鼎", "阴虚", "阳实", "碎涅", "涅槃", "天人", "踏天"]
            realm_mentioned = any(r in full_text for r in valid_realms)
            if not realm_mentioned:
                # May be introducing invalid realm system
                violations.append("提及境界体系但未使用《仙逆》官方境界名称")
                score -= 0.2

        score = max(score, 0.0)

        if violations:
            recommendation = "sandbox_only" if score >= 0.4 else "block"
        else:
            recommendation = "allow"

        return FirewallResult(
            layer=self.name, passed=score >= 0.3, score=score,
            violations=violations, recommendation=recommendation
        )
