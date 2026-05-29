"""
Sandbox Belief - Complete data structure for sandbox belief candidates.

Includes verification history, evidence tracking, and contradiction detection.
"""
import uuid
import time
import json
from dataclasses import dataclass, field
from typing import Optional

from cognition.belief_types import CognitionDimension


class BeliefStatus:
    PROPOSED = "PROPOSED"
    PROBATION = "PROBATION"
    PROMOTED = "PROMOTED"
    REJECTED = "REJECTED"


@dataclass
class VerificationRecord:
    """Record of a single verification round."""
    round_num: int
    timestamp: float
    evidence_for: list[str] = field(default_factory=list)      # evidence IDs that support
    evidence_against: list[str] = field(default_factory=list)   # evidence IDs that contradict
    confidence_before: float = 0.0
    confidence_after: float = 0.0
    contradiction_with: list[str] = field(default_factory=list)  # conflicting belief IDs
    llm_review: Optional[str] = None  # LLM's assessment
    verdict: str = "pass"  # pass | fail | inconclusive

    def to_json(self) -> str:
        return json.dumps({
            "round_num": self.round_num,
            "timestamp": self.timestamp,
            "evidence_for": self.evidence_for,
            "evidence_against": self.evidence_against,
            "confidence_before": self.confidence_before,
            "confidence_after": self.confidence_after,
            "contradiction_with": self.contradiction_with,
            "llm_review": self.llm_review,
            "verdict": self.verdict,
        })

    @classmethod
    def from_json(cls, json_str: str) -> "VerificationRecord":
        d = json.loads(json_str)
        return cls(**d)


@dataclass
class SandboxBelief:
    """A belief candidate in the cognitive sandbox undergoing verification."""
    belief_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    content: str = ""
    dimension: CognitionDimension = CognitionDimension.INFERENCE
    sub_dimension: Optional[str] = None
    source: str = "auto_extracted"  # auto_extracted | user_manual | cross_world_map
    source_session_id: str = ""
    confidence: float = 0.5
    status: str = BeliefStatus.PROPOSED
    created_at: float = field(default_factory=time.time)
    last_verified_at: float = 0.0
    verification_turns: int = 0
    evidence_for: list[str] = field(default_factory=list)
    evidence_against: list[str] = field(default_factory=list)
    contradiction_beliefs: list[str] = field(default_factory=list)
    verification_history: list[VerificationRecord] = field(default_factory=list)
    promoted_at: Optional[float] = None
    rejection_reason: str = ""
    metadata: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "belief_id": self.belief_id,
            "content": self.content,
            "dimension": self.dimension.value if isinstance(self.dimension, CognitionDimension) else self.dimension,
            "sub_dimension": self.sub_dimension or "",
            "source": self.source,
            "source_session_id": self.source_session_id,
            "confidence": self.confidence,
            "status": self.status,
            "created_at": self.created_at,
            "last_verified_at": self.last_verified_at,
            "verification_turns": self.verification_turns,
            "evidence_for": json.dumps(self.evidence_for),
            "evidence_against": json.dumps(self.evidence_against),
            "contradiction_beliefs": json.dumps(self.contradiction_beliefs),
            "verification_history": json.dumps(
                [v.to_json() for v in self.verification_history]
            ),
            "promoted_at": self.promoted_at or 0,
            "rejection_reason": self.rejection_reason,
            "metadata": json.dumps(self.metadata),
        }

    @classmethod
    def from_dict(cls, data: dict) -> "SandboxBelief":
        dimension_val = data.get("dimension", "inference")
        if isinstance(dimension_val, str):
            dimension_val = CognitionDimension(dimension_val)

        history_json = data.get("verification_history", "[]")
        history_list = json.loads(history_json) if isinstance(history_json, str) else history_json
        history = [
            VerificationRecord.from_json(v) if isinstance(v, str) else VerificationRecord(**v)
            for v in history_list
        ]

        return cls(
            belief_id=data["belief_id"],
            content=data["content"],
            dimension=dimension_val,
            sub_dimension=data.get("sub_dimension") or None,
            source=data.get("source", "auto_extracted"),
            source_session_id=data.get("source_session_id", ""),
            confidence=data.get("confidence", 0.5),
            status=data.get("status", BeliefStatus.PROPOSED),
            created_at=data.get("created_at", 0),
            last_verified_at=data.get("last_verified_at", 0),
            verification_turns=data.get("verification_turns", 0),
            evidence_for=json.loads(data.get("evidence_for", "[]")) if isinstance(data.get("evidence_for"), str) else data.get("evidence_for", []),
            evidence_against=json.loads(data.get("evidence_against", "[]")) if isinstance(data.get("evidence_against"), str) else data.get("evidence_against", []),
            contradiction_beliefs=json.loads(data.get("contradiction_beliefs", "[]")) if isinstance(data.get("contradiction_beliefs"), str) else data.get("contradiction_beliefs", []),
            verification_history=history,
            promoted_at=data.get("promoted_at", 0) or None,
            rejection_reason=data.get("rejection_reason", ""),
            metadata=json.loads(data.get("metadata", "{}")) if isinstance(data.get("metadata"), str) else data.get("metadata", {}),
        )

    def apply_verification(self, record: VerificationRecord):
        """Apply a verification round's results to update confidence and state."""
        self.confidence_before = record.confidence_before = self.confidence
        self.verification_turns += 1
        self.last_verified_at = time.time()

        # Update evidence lists
        for eid in record.evidence_for:
            if eid not in self.evidence_for:
                self.evidence_for.append(eid)
        for eid in record.evidence_against:
            if eid not in self.evidence_against:
                self.evidence_against.append(eid)
        for bid in record.contradiction_with:
            if bid not in self.contradiction_beliefs:
                self.contradiction_beliefs.append(bid)

        # Adjust confidence: +0.1 per supporting evidence, -0.15 per contradicting
        delta = len(record.evidence_for) * 0.1 - len(record.evidence_against) * 0.15
        # LLM review bonus/penalty
        if record.llm_review:
            if "支持" in record.llm_review or "合理" in record.llm_review:
                delta += 0.05
            elif "矛盾" in record.llm_review or "不合理" in record.llm_review:
                delta -= 0.1

        self.confidence = max(0.0, min(1.0, self.confidence + delta))
        record.confidence_after = self.confidence

        self.verification_history.append(record)

    def summary(self) -> dict:
        return {
            "belief_id": self.belief_id,
            "content": self.content[:100],
            "dimension": self.dimension.value if isinstance(self.dimension, CognitionDimension) else self.dimension,
            "confidence": round(self.confidence, 3),
            "status": self.status,
            "verification_turns": self.verification_turns,
            "evidence_for": len(self.evidence_for),
            "evidence_against": len(self.evidence_against),
            "contradictions": len(self.contradiction_beliefs),
        }
