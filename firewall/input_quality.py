"""
Firewall Layer 1 - Input Quality Filter.

Filters: garbage input, repeated input, meaningless text.
"""
import re
from firewall.base import FirewallLayer, FirewallResult


class InputQualityFilter(FirewallLayer):
    @property
    def name(self) -> str:
        return "Layer1-输入质量过滤"

    # Gibberish patterns: random characters, excessive symbols
    _GIBBERISH_SYMBOLS = re.compile(r'[^一-鿿　-〿＀-￯\w\s]{10,}')
    _EXCESSIVE_REPEATS = re.compile(r'(.)\1{8,}')
    _EMPTY_OR_WHITESPACE = re.compile(r'^\s*$')

    def check(self, content: str, context: dict) -> FirewallResult:
        if not content or not content.strip():
            return FirewallResult(
                layer=self.name, passed=False, score=0.0,
                violations=["空输入"], recommendation="block"
            )

        violations = []
        score = 1.0

        # Check whitespace only
        if self._EMPTY_OR_WHITESPACE.match(content):
            violations.append("纯空白输入")
            return FirewallResult(
                layer=self.name, passed=False, score=0.0,
                violations=violations, recommendation="block"
            )

        # Check gibberish symbols
        if self._GIBBERISH_SYMBOLS.search(content):
            violations.append("包含大量无意义符号")
            score -= 0.5

        # Check excessive repeats
        if self._EXCESSIVE_REPEATS.search(content):
            violations.append("包含过度重复内容")
            score -= 0.3

        # Check very short meaningful input (1-2 chars)
        stripped = content.strip()
        if len(stripped) <= 1 and not stripped.isalpha():
            violations.append("输入过短，无法识别意图")
            score -= 0.3

        # Check recent duplicate (from context)
        recent_questions = context.get("recent_questions", [])
        for prev in recent_questions[-5:]:
            if stripped == prev.strip():
                violations.append("与最近输入完全重复")
                score -= 0.2
                break

        score = max(score, 0.0)

        if violations:
            recommendation = "block" if score < 0.3 else "flag"
        else:
            recommendation = "allow"

        return FirewallResult(
            layer=self.name, passed=score >= 0.3, score=score,
            violations=violations, recommendation=recommendation
        )
