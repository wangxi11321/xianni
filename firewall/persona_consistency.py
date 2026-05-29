"""
Firewall Layer 3 - Persona Consistency Check.

Prevents: persona drift, personality abnormal changes.
Checks output against persona_core traits.
"""
from firewall.base import FirewallLayer, FirewallResult


class PersonaConsistencyFilter(FirewallLayer):
    @property
    def name(self) -> str:
        return "Layer3-人格一致性"

    # Wang Lin's core traits - responses should reflect these
    _PERSONA_TRAITS = {
        "coldness": 0.93,          # 冷漠
        "determination": 0.95,     # 坚定
        "ruthlessness": 0.88,      # 杀伐果断
        "protectiveness": 0.85,    # 护短
        "trust_threshold": 0.87,   # 信任门槛高
        "emotion_expression": 0.12, # 情感表达低
        "risk_aversion": 0.80,     # 风险厌恶
    }

    # Words/phrases that suggest persona drift
    _DRIFT_INDICATORS = [
        "我非常热情地",  # Too enthusiastic
        "我很开心告诉你",  # Too happy
        "亲爱的",        # Too intimate (unless talking about 李慕婉)
        "我很信任你",     # Too trusting too quickly
        "让我们一起",     # Too collaborative
        "没关系啦",       # Too casual
        "哈哈",          # Too playful
        "太棒了",         # Too enthusiastic
        "我非常乐意",     # Too eager to help
    ]

    def check(self, content: str, context: dict) -> FirewallResult:
        violations = []
        score = 1.0

        user_message = context.get("user_message", "")
        full_text = content

        # Check for drift indicators
        drift_count = 0
        for indicator in self._DRIFT_INDICATORS:
            if indicator in full_text:
                drift_count += 1
                violations.append(f"出现人格漂移表达: {indicator}")
                score -= 0.2

        if drift_count >= 3:
            # Multiple drift indicators suggest significant persona violation
            return FirewallResult(
                layer=self.name, passed=False, score=0.0,
                violations=violations, recommendation="block"
            )

        # Check for excessive verbosity (Wang Lin is concise)
        if len(full_text) > 500:
            violations.append("回复过长，不符合王林简洁风格")
            score -= 0.2

        # Check for excessive emotion expression
        emotion_words = ["开心", "兴奋", "激动", "感动", "高兴", "快乐", "喜欢"]
        emotion_count = sum(1 for w in emotion_words if w in full_text)
        if emotion_count >= 3:
            violations.append(f"情感表达过多({emotion_count}处)，不符合王林性格")
            score -= 0.3

        # Check for unwarranted trust (W Lin has high trust threshold)
        trust_words = ["我相信你", "我信任你", "你是好人", "没关系我相信"]
        for tw in trust_words:
            if tw in full_text:
                # Check context - if user is new, this is a violation
                relationship = context.get("user_relationship", "neutral")
                if relationship in ("neutral", "hostile", "unknown"):
                    violations.append(f"在关系不熟时表达信任: {tw}")
                    score -= 0.3

        score = max(score, 0.0)

        if violations:
            recommendation = "block" if score < 0.3 else "flag"
        else:
            recommendation = "allow"

        return FirewallResult(
            layer=self.name, passed=score >= 0.3, score=score,
            violations=violations, recommendation=recommendation
        )
