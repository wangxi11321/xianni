"""
Firewall Layer 6 - Time Stability Check.

Requires: multi-round verification, time interval validation, multi-source verification.
Ensures beliefs are stable over time before promotion.
"""
from datetime import datetime
from firewall.base import FirewallLayer, FirewallResult


class TimeStabilityFilter(FirewallLayer):
    @property
    def name(self) -> str:
        return "Layer6-时间稳定性检测"

    def check(self, content: str, context: dict) -> FirewallResult:
        """
        Check temporal stability of a belief.

        This layer evaluates whether a belief has been consistent across
        multiple rounds of conversation and time periods.

        Context keys:
        - belief_id: ID of the belief being checked
        - sandbox_db: SandboxDB instance for historical checks
        - belief_age: How long the belief has been in sandbox
        - supporting_rounds: Number of rounds supporting this belief
        """
        violations = []
        score = 0.5  # Start neutral

        sandbox_db = context.get("sandbox_db")
        belief_id = context.get("belief_id")
        supporting_rounds = context.get("supporting_rounds", 0)
        belief_age = context.get("belief_age", 0)  # In conversation turns

        # If no sandbox DB, do basic heuristic check
        if sandbox_db is None:
            # Basic time stability: check if belief is supported by multiple rounds
            if supporting_rounds >= 3:
                score += 0.3
            if supporting_rounds >= 5:
                score += 0.2

            # Check belief age
            if belief_age >= 10:
                score += 0.2

            score = min(score, 1.0)
            recommendation = "allow" if score >= 0.6 else "sandbox_only"

            return FirewallResult(
                layer=self.name, passed=score >= 0.3, score=score,
                violations=violations, recommendation=recommendation
            )

        # Full check with sandbox DB
        if belief_id:
            history = sandbox_db.get_belief_history(belief_id)

            if not history:
                violations.append("信念无历史记录，无法验证时间稳定性")
                return FirewallResult(
                    layer=self.name, passed=False, score=0.2,
                    violations=violations, recommendation="sandbox_only"
                )

            # Check consistency across history
            consistent_count = 0
            total_count = len(history)

            for entry in history:
                if entry.get("status") in ("PROPOSED", "PROBATION"):
                    consistent_count += 1

            consistency_ratio = consistent_count / total_count if total_count > 0 else 0

            if consistency_ratio >= 0.8:
                score += 0.4
            elif consistency_ratio >= 0.5:
                score += 0.1
            else:
                violations.append(f"信念历史记录不一致 (一致性: {consistency_ratio:.0%})")
                score -= 0.3

            # Check time span
            if len(history) >= 5:
                score += 0.2
            elif len(history) >= 3:
                score += 0.1

            # Check for any contradictions in history
            contradictions = sandbox_db.get_contradictions(belief_id)
            if contradictions:
                violations.append(f"发现 {len(contradictions)} 条矛盾记录")
                score -= 0.4

        score = max(score, 0.0)

        if score >= 0.7:
            recommendation = "allow"
        elif score >= 0.4:
            recommendation = "sandbox_only"
        else:
            recommendation = "flag"
            if not violations:
                violations.append("时间稳定性不足，需要更多验证轮次")

        return FirewallResult(
            layer=self.name, passed=score >= 0.3, score=score,
            violations=violations, recommendation=recommendation
        )
