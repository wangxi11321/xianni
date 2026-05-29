"""
Firewall Layer 4 - Logic Consistency Check.

Detects self-contradictions in the response using LLM-based analysis.
"""
from firewall.base import FirewallLayer, FirewallResult


class LogicConsistencyFilter(FirewallLayer):
    @property
    def name(self) -> str:
        return "Layer4-逻辑一致性"

    def check(self, content: str, context: dict) -> FirewallResult:
        """
        Check for logical contradictions in the response.
        Uses keyword heuristics for Phase 2; LLM-based check in Phase 3.
        """
        violations = []
        score = 1.0

        # Check for obvious contradictions (keyword-based)
        contradiction_pairs = [
            ("已经死了", "还活着"),
            ("不存在", "确实存在"),
            ("没有", "有"),
            ("从来", "曾经"),
            ("不可能", "可以"),
        ]

        for pos, neg in contradiction_pairs:
            if pos in content and neg in content:
                # Both sides present - potential contradiction
                # Check if they're about the same subject (simplified check)
                violations.append(f"可能存在逻辑矛盾: {pos} vs {neg}")
                score -= 0.3

        # Check for self-referential contradictions
        if "我认为" in content and "我不认为" in content:
            violations.append("自相矛盾: 同时表达肯定和否定观点")
            score -= 0.4

        # Check for number contradictions
        import re
        numbers = re.findall(r'(\d+)', content)
        if len(numbers) >= 2:
            # Same number mentioned with different values (simplified)
            pass  # Full analysis requires context understanding

        # Phase 3: Will add LLM-based contradiction detection here
        llm_callback = context.get("llm_callback")
        if llm_callback and content:
            try:
                prompt = f"""检查以下内容是否存在逻辑自相矛盾。
只回答JSON格式：{{"contradiction": true/false, "details": "如果存在矛盾则说明，否则为空"}}

内容：
{content[:1000]}"""
                result = llm_callback("你是逻辑分析专家，检查文本中的自相矛盾之处。", prompt)
                if "true" in result and "矛盾" in result:
                    violations.append(f"LLM检测到逻辑矛盾: {result}")
                    score -= 0.3
            except Exception:
                pass  # LLM check is optional

        score = max(score, 0.0)

        if violations:
            recommendation = "sandbox_only" if score >= 0.4 else "flag"
        else:
            recommendation = "allow"

        return FirewallResult(
            layer=self.name, passed=score >= 0.3, score=score,
            violations=violations, recommendation=recommendation
        )
