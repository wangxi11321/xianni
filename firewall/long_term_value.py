"""
Firewall Layer 5 - Long-term Value Filter.

Evaluates whether a piece of information is worth entering long-term cognition.
"""
import re
from firewall.base import FirewallLayer, FirewallResult


class LongTermValueFilter(FirewallLayer):
    @property
    def name(self) -> str:
        return "Layer5-长期价值评估"

    # Patterns that indicate valuable information worth remembering
    _VALUE_INDICATORS = [
        # Facts about characters
        r'.*是.*的.*',           # X 是 Y 的 Z (relationship fact)
        # World rules
        r'.*规则.*', r'.*天道.*', r'.*法则.*',
        # Causal relationships
        r'.*导致.*', r'.*因此.*', r'.*所以.*',
        # Cross-world mappings
        r'.*相当于.*', r'.*类似于.*',
        # User preferences (learned over time)
        r'.*喜欢.*', r'.*偏好.*', r'.*经常.*',
    ]

    # Patterns that indicate low-value information
    _LOW_VALUE_INDICATORS = [
        r'^你好', r'^再见', r'^谢谢',
        r'^嗯', r'^哦', r'^啊',
        r'^随便', r'^不知道',
    ]

    def check(self, content: str, context: dict) -> FirewallResult:
        violations = []
        score = 0.5  # Start neutral
        value_signals = 0

        # Check value indicators
        for pattern in self._VALUE_INDICATORS:
            if re.search(pattern, content):
                value_signals += 1

        # Check low value indicators
        is_low_value = False
        for pattern in self._LOW_VALUE_INDICATORS:
            if re.search(pattern, content):
                is_low_value = True
                break

        if is_low_value:
            return FirewallResult(
                layer=self.name, passed=False, score=0.1,
                violations=["低价值信息，不值得进入长期认知"],
                recommendation="block"
            )

        # Score based on value signals
        score += value_signals * 0.15
        score = min(score, 1.0)

        # Check source type from context
        source = context.get("source_type", "unknown")
        if source == "verified_lore":
            score = min(score + 0.2, 1.0)
        elif source == "user_statement":
            # User claims need more verification
            score -= 0.1
        elif source == "cross_world_mapping":
            # Cross-world mappings are inherently interesting
            score += 0.1

        # Check if this is a repeated claim (more evidence = more value)
        repeat_count = context.get("repeat_count", 0)
        score += min(repeat_count * 0.05, 0.2)

        score = max(score, 0.0)

        if score >= 0.7:
            recommendation = "allow"
        elif score >= 0.4:
            recommendation = "sandbox_only"
        else:
            recommendation = "flag"
            violations.append("长期认知价值较低")

        return FirewallResult(
            layer=self.name, passed=score >= 0.3, score=score,
            violations=violations, recommendation=recommendation
        )
