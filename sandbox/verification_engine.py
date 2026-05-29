"""
Verification Engine - Multi-round evidence-based verification for sandbox beliefs.

Each verification round:
1. Retrieve supporting/contradicting evidence from lore_db, vector_db, graph_db
2. Check for contradictions with existing long-term beliefs
3. LLM review of the belief's合理性
4. Adjust confidence based on findings
"""
import time
import json
from typing import Optional
from sandbox.belief_proposal import SandboxBelief, VerificationRecord
from databases.cognition_db import CognitionDB
from cognition.belief_types import CognitionDimension


class VerificationEngine:
    """Multi-round verification engine for sandbox beliefs."""

    def __init__(self, cognition_db: CognitionDB = None,
                 lore_db=None, orchestrator=None, graph_store=None,
                 llm_callback=None):
        self._cognition_db = cognition_db
        self._lore_db = lore_db
        self._orchestrator = orchestrator
        self._graph_store = graph_store
        self._llm = llm_callback

    def verify(self, belief: SandboxBelief) -> VerificationRecord:
        """
        Run one round of verification for a sandbox belief.

        Returns:
            VerificationRecord with evidence and confidence delta
        """
        record = VerificationRecord(
            round_num=belief.verification_turns + 1,
            timestamp=time.time(),
            confidence_before=belief.confidence,
        )

        # Step 1: Check contradictions with long-term beliefs
        contradictions = self._check_contradictions(belief)
        record.contradiction_with = [b["belief_id"] for b in contradictions]
        if contradictions:
            record.evidence_against.extend([
                f"contradict:{b['belief_id']}" for b in contradictions
            ])

        # Step 2: Search for supporting evidence
        support_evidence = self._search_supporting_evidence(belief)
        record.evidence_for.extend([f"support:{eid}" for eid in support_evidence])

        # Step 3: Search for contradicting evidence
        contradict_evidence = self._search_contradicting_evidence(belief)
        record.evidence_against.extend([f"contradict:{eid}" for eid in contradict_evidence])

        # Step 4: LLM review (if available)
        if self._llm:
            record.llm_review = self._llm_review(belief)

        # Step 5: Determine verdict
        score_delta = len(record.evidence_for) * 0.1 - len(record.evidence_against) * 0.15
        if record.llm_review:
            if "支持" in record.llm_review or "合理" in record.llm_review:
                score_delta += 0.05
            elif "矛盾" in record.llm_review or "不合理" in record.llm_review:
                score_delta -= 0.1

        new_confidence = belief.confidence + score_delta
        new_confidence = max(0.0, min(1.0, new_confidence))
        record.confidence_after = new_confidence

        if new_confidence >= belief.confidence:
            record.verdict = "pass"
        elif new_confidence < 0.3:
            record.verdict = "fail"
        else:
            record.verdict = "inconclusive"

        return record

    def _check_contradictions(self, belief: SandboxBelief) -> list[dict]:
        """Check for contradictions with existing long-term beliefs."""
        if not self._cognition_db:
            return []

        # Check within the same dimension first
        contradictions = self._cognition_db.find_contradictions(
            belief.content, dimension=belief.dimension
        )

        # Also check cross-dimension
        all_beliefs = self._cognition_db.get_beliefs(limit=50)
        for b in all_beliefs:
            if b["belief_id"] in [c["belief_id"] for c in contradictions]:
                continue
            # Check explicit contradiction links
            linked = self._cognition_db.get_linked_beliefs(
                b["belief_id"], relation="contradicts"
            )
            if any(l["belief_id"] == belief.belief_id for l in linked):
                contradictions.append(b)

        return contradictions

    def _search_supporting_evidence(self, belief: SandboxBelief) -> list[str]:
        """Search for evidence supporting the belief."""
        evidence_ids = []

        # Keyword search in lore
        if self._lore_db:
            # Extract keywords from belief content (simple: first 20 chars)
            keywords = belief.content[:20]
            results = self._lore_db.search_beliefs(keywords)
            if results:
                evidence_ids.append(f"lore:{len(results)}_results")

        # Vector search (if orchestrator available)
        if self._orchestrator:
            try:
                result = self._orchestrator.retrieve(belief.content)
                if result and result.get("contexts"):
                    ctx_count = len(result["contexts"])
                    evidence_ids.append(f"vector:{ctx_count}_matches")
            except Exception:
                pass

        # Graph search (for relationship-related beliefs)
        if self._graph_store and belief.dimension in (
            CognitionDimension.CIVILIZATION,
            CognitionDimension.INFERENCE,
        ):
            try:
                # Extract potential entity names (simple heuristic)
                import re
                names = re.findall(r'[一-鿿]{2,4}', belief.content)
                for name in names[:2]:
                    neighbors = self._graph_store.get_neighbors(name, depth=1)
                    if neighbors:
                        evidence_ids.append(f"graph:{name}_{len(neighbors)}_relations")
            except Exception:
                pass

        return evidence_ids

    def _search_contradicting_evidence(self, belief: SandboxBelief) -> list[str]:
        """Search for evidence contradicting the belief."""
        evidence_ids = []

        # Check lore_db for contradictory facts
        if self._lore_db and belief.dimension in (
            CognitionDimension.INFERENCE,
            CognitionDimension.CIVILIZATION,
        ):
            # Look for negation patterns
            negation_keywords = ["不", "非", "无", "没有", "未", "否"]
            negated_query = ""
            for kw in negation_keywords:
                if kw not in belief.content:
                    # Try adding negation
                    negated_query = belief.content.replace("是", f"{kw}是", 1)
                    if negated_query != belief.content:
                        break

            if negated_query:
                results = self._lore_db.search_beliefs(negated_query[:20])
                if results:
                    evidence_ids.append(f"lore_neg:{len(results)}_results")

        return evidence_ids

    def _llm_review(self, belief: SandboxBelief) -> str:
        """
        Ask LLM to review the belief's合理性.

        Returns:
            Assessment string: "合理，支持" / "矛盾，反对" / "不确定"
        """
        prompt = f"""请评估以下认知信念是否合理、是否与《仙逆》原著设定矛盾。

信念内容：{belief.content}
认知维度：{belief.dimension.value if isinstance(belief.dimension, CognitionDimension) else belief.dimension}

请从以下角度评估：
1. 是否与《仙逆》原著设定矛盾？
2. 逻辑上是否自洽？
3. 作为长期认知是否有价值？

只回答一句话，包含"支持"/"矛盾"/"不确定"之一，并简短说明理由。"""

        try:
            result = self._llm("你是《仙逆》世界观审核专家，评估认知信念的合理性。", prompt)
            return result[:200]  # Truncate
        except Exception:
            return None

    def get_verification_status(self, belief: SandboxBelief) -> dict:
        """Get a summary of a belief's verification status."""
        total_evidence = len(belief.evidence_for) + len(belief.evidence_against)
        contradictions = len(belief.contradiction_beliefs)

        return {
            "belief_id": belief.belief_id,
            "content": belief.content[:80],
            "confidence": round(belief.confidence, 3),
            "status": belief.status,
            "verification_turns": belief.verification_turns,
            "evidence_for": len(belief.evidence_for),
            "evidence_against": len(belief.evidence_against),
            "contradictions": contradictions,
            "needs_verification": belief.status in ("PROPOSED", "PROBATION"),
            "ready_for_promotion": (
                belief.status == "PROBATION"
                and belief.confidence >= 0.85
                and belief.verification_turns >= 5
                and contradictions == 0
            ),
            "risk_of_rejection": (
                belief.confidence < 0.4
                or (belief.verification_turns >= 20 and belief.confidence < 0.5)
            ),
        }
