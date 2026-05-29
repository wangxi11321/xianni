"""
Promotion Engine - Verification-turn-based promotion decisions.

Decision rules:
- PROPOSED → PROBATION: confidence >= 0.7 + 2 verification rounds
- PROBATION → PROMOTED: confidence >= 0.85 + 5 rounds + 3 evidence + no contradictions
- ANY → REJECTED: contradiction with confirmed belief, confidence < 0.3, or 20+ turns with low confidence
"""
from sandbox.belief_proposal import BeliefStatus


class PromotionEngine:
    """Evaluates sandbox beliefs and decides promotion/rejection."""

    # Thresholds
    PROBATION_MIN_CONFIDENCE = 0.7
    PROBATION_MIN_ROUNDS = 2

    PROMOTION_MIN_CONFIDENCE = 0.85
    PROMOTION_MIN_ROUNDS = 5
    PROMOTION_MIN_EVIDENCE = 3

    REJECTION_MAX_TURNS = 20
    REJECTION_LOW_CONFIDENCE = 0.5
    IMMEDIATE_REJECTION_THRESHOLD = 0.3

    def evaluate(self, belief, firewall_results: list = None) -> dict:
        """
        Evaluate a SandboxBelief and determine what action to take.

        Args:
            belief: SandboxBelief instance or dict
            firewall_results: Optional list of FirewallResult objects

        Returns:
            {"action": str, "reason": str, "details": dict}
        """
        # Normalize input
        if hasattr(belief, 'status'):
            # SandboxBelief object
            status = belief.status
            confidence = belief.confidence
            verification_turns = belief.verification_turns
            evidence_count = len(belief.evidence_for)
            contradiction_count = len(belief.contradiction_beliefs)
            belief_id = belief.belief_id
        else:
            # Dict
            status = belief.get("status", BeliefStatus.PROPOSED)
            confidence = belief.get("confidence", 0.5)
            verification_turns = belief.get("verification_turns", 0)
            evidence_count = belief.get("evidence_count", 0)
            contradiction_count = len(belief.get("contradiction_beliefs", []))
            belief_id = belief.get("belief_id", "")

        # Check firewall blocks first
        if firewall_results:
            blocked = [r for r in firewall_results if getattr(r, 'is_blocking', False)]
            if blocked:
                reasons = [f"{r.layer}: {', '.join(r.violations)}" for r in blocked]
                return {
                    "action": "reject",
                    "reason": f"防火墙拦截: {'; '.join(reasons)}",
                    "details": {"blocked_layers": [r.layer for r in blocked]},
                }

        # Immediate rejection (very low confidence)
        if confidence < self.IMMEDIATE_REJECTION_THRESHOLD:
            return {
                "action": "reject",
                "reason": f"置信度过低({confidence:.2f} < {self.IMMEDIATE_REJECTION_THRESHOLD})",
                "details": {"confidence": confidence},
            }

        # Rejection: contradictions with confirmed beliefs
        if contradiction_count > 0:
            return {
                "action": "reject",
                "reason": f"与{contradiction_count}条已确认信念矛盾",
                "details": {"contradiction_count": contradiction_count},
            }

        # PROBATION → PROMOTED
        if status == BeliefStatus.PROBATION:
            if (confidence >= self.PROMOTION_MIN_CONFIDENCE and
                verification_turns >= self.PROMOTION_MIN_ROUNDS and
                evidence_count >= self.PROMOTION_MIN_EVIDENCE):
                return {
                    "action": "promote",
                    "reason": (
                        f"满足晋升条件: 置信度{confidence:.2f}≥{self.PROMOTION_MIN_CONFIDENCE}, "
                        f"验证{verification_turns}轮≥{self.PROMOTION_MIN_ROUNDS}, "
                        f"证据{evidence_count}条≥{self.PROMOTION_MIN_EVIDENCE}"
                    ),
                    "details": {
                        "confidence": confidence,
                        "verification_turns": verification_turns,
                        "evidence_count": evidence_count,
                    },
                }

        # PROPOSED → PROBATION
        if status == BeliefStatus.PROPOSED:
            if (confidence >= self.PROBATION_MIN_CONFIDENCE and
                verification_turns >= self.PROBATION_MIN_ROUNDS):
                return {
                    "action": "probation",
                    "reason": (
                        f"置信度{confidence:.2f}≥{self.PROBATION_MIN_CONFIDENCE}, "
                        f"验证{verification_turns}轮≥{self.PROBATION_MIN_ROUNDS}"
                    ),
                    "details": {"confidence": confidence, "verification_turns": verification_turns},
                }

        # Rejection: too many turns with low confidence
        if (verification_turns >= self.REJECTION_MAX_TURNS and
            confidence < self.REJECTION_LOW_CONFIDENCE):
            return {
                "action": "reject",
                "reason": (
                    f"验证{verification_turns}轮后置信度仍低({confidence:.2f}<{self.REJECTION_LOW_CONFIDENCE})"
                ),
                "details": {
                    "verification_turns": verification_turns,
                    "confidence": confidence,
                },
            }

        # Rejection: confidence dropped below threshold during probation
        if status == BeliefStatus.PROBATION and confidence < 0.4:
            return {
                "action": "reject",
                "reason": f"观察期间置信度降至{confidence:.2f}(<0.4)",
                "details": {"confidence": confidence},
            }

        return {
            "action": "no_change",
            "reason": f"条件未满足 (status={status}, confidence={confidence:.2f}, turns={verification_turns})",
            "details": {
                "confidence": confidence,
                "verification_turns": verification_turns,
                "evidence_count": evidence_count,
                "contradiction_count": contradiction_count,
            },
        }
