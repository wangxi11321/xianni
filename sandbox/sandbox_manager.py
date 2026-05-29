"""
Sandbox Manager V2 - Integrates the full cognitive pipeline.

Pipeline: BeliefExtractor → BeliefDeduplicator → Sandbox Storage →
          VerificationEngine → PromotionEngine → CognitionDB
"""
import sqlite3
import time
import os
from typing import Optional

from sandbox.belief_proposal import SandboxBelief, BeliefStatus, VerificationRecord
from sandbox.belief_extractor import BeliefExtractor
from sandbox.belief_deduplicator import BeliefDeduplicator
from sandbox.verification_engine import VerificationEngine
from sandbox.promotion_engine import PromotionEngine
from databases.cognition_db import CognitionDB
from core.config import SANDBOX_DB_PATH


class SandboxManager:
    """Full cognitive sandbox pipeline manager."""

    def __init__(self, cognition_db: CognitionDB = None,
                 lore_db=None, orchestrator=None, graph_store=None,
                 llm_callback=None, db_path: str = None):
        self._db_path = db_path or str(SANDBOX_DB_PATH)
        self._init_db()

        # Initialize sub-components (lazy)
        self._cognition_db = cognition_db
        self._lore_db = lore_db
        self._orchestrator = orchestrator
        self._graph_store = graph_store
        self._llm_callback = llm_callback

        self._extractor = None
        self._deduplicator = None
        self._verifier = None
        self._promoter = None

    def _init_db(self):
        """Initialize sandbox database with full schema."""
        os.makedirs(os.path.dirname(self._db_path), exist_ok=True)
        conn = sqlite3.connect(self._db_path)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS sandbox_beliefs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                belief_id TEXT UNIQUE NOT NULL,
                content TEXT NOT NULL,
                dimension TEXT DEFAULT 'inference',
                sub_dimension TEXT DEFAULT '',
                source TEXT DEFAULT 'auto_extracted',
                source_session_id TEXT DEFAULT '',
                confidence REAL DEFAULT 0.5,
                status TEXT DEFAULT 'PROPOSED',
                created_at REAL DEFAULT 0,
                last_verified_at REAL DEFAULT 0,
                verification_turns INTEGER DEFAULT 0,
                evidence_for TEXT DEFAULT '[]',
                evidence_against TEXT DEFAULT '[]',
                contradiction_beliefs TEXT DEFAULT '[]',
                verification_history TEXT DEFAULT '[]',
                promoted_at REAL DEFAULT 0,
                rejection_reason TEXT DEFAULT '',
                metadata TEXT DEFAULT '{}'
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS promotion_log (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                belief_id TEXT NOT NULL,
                action TEXT NOT NULL,
                reason TEXT DEFAULT '',
                triggered_by TEXT DEFAULT '',
                timestamp REAL DEFAULT 0
            )
        """)
        conn.commit()
        conn.close()

    # ========== Lazy initialization ==========

    def _ensure_extractor(self):
        if self._extractor is None and self._llm_callback:
            self._extractor = BeliefExtractor(self._llm_callback)

    def _ensure_deduplicator(self):
        if self._deduplicator is None:
            self._deduplicator = BeliefDeduplicator(
                cognition_db=self._cognition_db,
                sandbox_manager=self,
            )

    def _ensure_verifier(self):
        if self._verifier is None:
            self._verifier = VerificationEngine(
                cognition_db=self._cognition_db,
                lore_db=self._lore_db,
                orchestrator=self._orchestrator,
                graph_store=self._graph_store,
                llm_callback=self._llm_callback,
            )

    def _ensure_promoter(self):
        if self._promoter is None:
            self._promoter = PromotionEngine()

    # ========== Pipeline: Extract → Dedup → Store → Verify → Promote ==========

    def process_conversation(self, conversation: str, session_id: str = "") -> dict:
        """
        Full pipeline: extract beliefs from conversation → dedup → store → verify.

        Called at the end of Mode2/3 conversations.

        Returns:
            {"extracted": int, "stored": int, "promoted": list, "rejected": list}
        """
        self._ensure_extractor()
        if not self._extractor:
            return {"extracted": 0, "stored": 0, "promoted": [], "rejected": []}

        # Step 1: Extract beliefs
        candidates = self._extractor.extract(conversation)
        for c in candidates:
            c.source_session_id = session_id

        # Step 2: Dedup + Store
        stored_ids = []
        for candidate in candidates:
            result = self.add_candidate(candidate)
            if result["stored"]:
                stored_ids.append(result["belief_id"])

        # Step 3: Verify all stored beliefs
        promoted = []
        rejected = []
        for bid in stored_ids:
            verification_result = self.verify_belief(bid)
            if verification_result.get("action") == "promote":
                promoted.append(bid)
            elif verification_result.get("action") == "reject":
                rejected.append(bid)

        return {
            "extracted": len(candidates),
            "stored": len(stored_ids),
            "promoted": promoted,
            "rejected": rejected,
        }

    def add_candidate(self, candidate) -> dict:
        """
        Add a belief candidate through dedup → store pipeline.

        Args:
            candidate: BeliefCandidate instance

        Returns:
            {"stored": bool, "belief_id": str, "action": "new"|"merged"|"skipped"}
        """
        self._ensure_deduplicator()

        # Check against long-term beliefs
        longterm_check = self._deduplicator.check_against_longterm(candidate.content)
        if longterm_check and longterm_check["action"] == "merge":
            # Merge into existing long-term belief (increment evidence)
            existing_id = longterm_check["existing_belief"]["belief_id"]
            if self._cognition_db:
                self._cognition_db.update_belief_confidence(
                    existing_id,
                    min(1.0, longterm_check["existing_belief"]["confidence"] + 0.05),
                    increment_verification=True,
                )
            return {"stored": True, "belief_id": existing_id, "action": "merged_into_longterm"}

        # Check against sandbox beliefs
        sandbox_check = self._deduplicator.check_against_sandbox(candidate.content)
        if sandbox_check and sandbox_check["action"] == "merge":
            # Merge into existing sandbox belief
            existing_id = sandbox_check["existing_belief"]["belief_id"]
            self.add_evidence(existing_id, "merged_from_duplicate")
            self.increment_probation_turns(existing_id)
            return {"stored": True, "belief_id": existing_id, "action": "merged_into_sandbox"}

        # New belief - create and store
        belief = SandboxBelief(
            content=candidate.content,
            dimension=candidate.dimension,
            sub_dimension=candidate.sub_dimension,
            source=candidate.source_type,
            source_session_id=candidate.source_session_id,
            confidence=candidate.initial_confidence,
            metadata=candidate.metadata,
        )
        return self.propose(belief)

    def propose(self, belief: SandboxBelief) -> dict:
        """Store a new sandbox belief."""
        conn = sqlite3.connect(self._db_path)
        data = belief.to_dict()
        try:
            conn.execute(
                """INSERT INTO sandbox_beliefs
                   (belief_id, content, dimension, sub_dimension, source,
                    source_session_id, confidence, status, created_at,
                    evidence_for, evidence_against, contradiction_beliefs,
                    verification_history, metadata)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (data["belief_id"], data["content"], data["dimension"],
                 data["sub_dimension"], data["source"], data["source_session_id"],
                 data["confidence"], data["status"], data["created_at"],
                 data["evidence_for"], data["evidence_against"],
                 data["contradiction_beliefs"], data["verification_history"],
                 data["metadata"])
            )
            conn.commit()
            return {"stored": True, "belief_id": belief.belief_id, "action": "new"}
        except sqlite3.IntegrityError:
            return {"stored": False, "belief_id": belief.belief_id, "action": "duplicate"}
        finally:
            conn.close()

    def add_evidence(self, belief_id: str, evidence: str):
        """Add supporting evidence to a sandbox belief."""
        conn = sqlite3.connect(self._db_path)
        row = conn.execute(
            "SELECT evidence_for FROM sandbox_beliefs WHERE belief_id = ?",
            (belief_id,)
        ).fetchone()
        if row:
            import json
            evidence_list = json.loads(row[0]) if row[0] else []
            if evidence not in evidence_list:
                evidence_list.append(evidence)
            conn.execute(
                "UPDATE sandbox_beliefs SET evidence_for = ? WHERE belief_id = ?",
                (json.dumps(evidence_list), belief_id)
            )
            conn.commit()
        conn.close()

    def increment_probation_turns(self, belief_id: str):
        """Increment verification turn counter and potentially transition to PROBATION."""
        conn = sqlite3.connect(self._db_path)
        conn.execute(
            """UPDATE sandbox_beliefs
               SET verification_turns = verification_turns + 1,
                   last_verified_at = ?,
                   status = CASE WHEN status = 'PROPOSED' THEN 'PROBATION' ELSE status END
               WHERE belief_id = ?""",
            (time.time(), belief_id)
        )
        conn.commit()
        conn.close()

    def verify_belief(self, belief_id: str) -> dict:
        """
        Run one verification round on a sandbox belief, then check promotion.

        Returns:
            {"action": str, "reason": str, "record": VerificationRecord}
        """
        belief = self.get_belief(belief_id)
        if not belief or belief.get("status") in ("PROMOTED", "REJECTED"):
            return {"action": "no_change", "reason": "Belief not in sandbox"}

        sb = SandboxBelief.from_dict(belief)

        # Run verification
        self._ensure_verifier()
        if not self._verifier:
            return {"action": "no_change", "reason": "Verifier not available"}

        record = self._verifier.verify(sb)

        # Apply verification results
        sb.apply_verification(record)

        # Persist updates
        self._save_belief(sb)

        # Check promotion
        self._ensure_promoter()
        decision = self._promoter.evaluate(sb)

        # Execute decision
        if decision["action"] == "promote":
            self._promote_to_cognition(sb, decision["reason"])
        elif decision["action"] == "reject":
            self.reject(belief_id, decision["reason"])
        elif decision["action"] == "probation":
            conn = sqlite3.connect(self._db_path)
            conn.execute(
                "UPDATE sandbox_beliefs SET status = 'PROBATION' WHERE belief_id = ?",
                (belief_id,)
            )
            conn.commit()
            conn.close()

        return {
            "action": decision["action"],
            "reason": decision["reason"],
            "record": record,
        }

    def _save_belief(self, belief: SandboxBelief):
        """Persist sandbox belief updates."""
        conn = sqlite3.connect(self._db_path)
        data = belief.to_dict()
        conn.execute(
            """UPDATE sandbox_beliefs
               SET content = ?, dimension = ?, sub_dimension = ?,
                   confidence = ?, status = ?, last_verified_at = ?,
                   verification_turns = ?, evidence_for = ?, evidence_against = ?,
                   contradiction_beliefs = ?, verification_history = ?,
                   promoted_at = ?, rejection_reason = ?, metadata = ?
               WHERE belief_id = ?""",
            (data["content"], data["dimension"], data["sub_dimension"],
             data["confidence"], data["status"], data["last_verified_at"],
             data["verification_turns"], data["evidence_for"], data["evidence_against"],
             data["contradiction_beliefs"], data["verification_history"],
             data["promoted_at"], data["rejection_reason"], data["metadata"],
             data["belief_id"])
        )
        conn.commit()
        conn.close()

    def _promote_to_cognition(self, belief: SandboxBelief, reason: str):
        """Promote a sandbox belief to long-term cognition."""
        if not self._cognition_db:
            print(f"[SandboxManager] No cognition_db available for promotion")
            return

        self._cognition_db.store_belief(
            belief_id=belief.belief_id,
            content=belief.content,
            dimension=belief.dimension,
            sub_dimension=belief.sub_dimension,
            confidence=belief.confidence,
            sources=[belief.source_session_id] if belief.source_session_id else [],
            evidence_count=len(belief.evidence_for),
            verification_rounds=belief.verification_turns,
            metadata=belief.metadata,
        )

        # Update sandbox status
        belief.status = BeliefStatus.PROMOTED
        belief.promoted_at = time.time()
        self._save_belief(belief)

        # Log promotion
        self._log_promotion(belief.belief_id, "promote", reason, "verification_complete")

        # Link with related beliefs
        if self._cognition_db:
            contradictions = self._cognition_db.find_contradictions(belief.content)
            for c in contradictions:
                self._cognition_db.link_beliefs(
                    belief.belief_id, c["belief_id"], "contradicts"
                )

    def _log_promotion(self, belief_id: str, action: str, reason: str, triggered_by: str):
        """Log a promotion/rejection action."""
        conn = sqlite3.connect(self._db_path)
        conn.execute(
            """INSERT INTO promotion_log (belief_id, action, reason, triggered_by, timestamp)
               VALUES (?, ?, ?, ?, ?)""",
            (belief_id, action, reason, triggered_by, time.time())
        )
        conn.commit()
        conn.close()

    # ========== CRUD operations ==========

    def get_belief(self, belief_id: str) -> Optional[dict]:
        """Get a single sandbox belief."""
        conn = sqlite3.connect(self._db_path)
        conn.row_factory = sqlite3.Row
        row = conn.execute(
            "SELECT * FROM sandbox_beliefs WHERE belief_id = ?",
            (belief_id,)
        ).fetchone()
        conn.close()
        return dict(row) if row else None

    def get_beliefs(self, status: str = None, dimension: str = None) -> list[dict]:
        """Get sandbox beliefs with optional filters."""
        conn = sqlite3.connect(self._db_path)
        conn.row_factory = sqlite3.Row

        query = "SELECT * FROM sandbox_beliefs WHERE 1=1"
        params = []

        if status:
            query += " AND status = ?"
            params.append(status)
        if dimension:
            query += " AND dimension = ?"
            params.append(dimension)

        query += " ORDER BY created_at DESC"

        rows = conn.execute(query, params).fetchall()
        conn.close()
        return [dict(r) for r in rows]

    def reject(self, belief_id: str, reason: str = ""):
        """Reject a sandbox belief."""
        conn = sqlite3.connect(self._db_path)
        now = time.time()
        conn.execute(
            """UPDATE sandbox_beliefs
               SET status = 'REJECTED', rejection_reason = ?
               WHERE belief_id = ?""",
            (reason, belief_id)
        )
        self._log_promotion(belief_id, "reject", reason, "rejection")
        conn.commit()
        conn.close()

    def get_pending_count(self) -> int:
        """Get count of pending (PROPOSED/PROBATION) beliefs."""
        conn = sqlite3.connect(self._db_path)
        count = conn.execute(
            "SELECT COUNT(*) FROM sandbox_beliefs WHERE status IN ('PROPOSED', 'PROBATION')"
        ).fetchone()[0]
        conn.close()
        return count

    def get_stats(self) -> dict:
        """Get sandbox statistics."""
        conn = sqlite3.connect(self._db_path)
        conn.row_factory = sqlite3.Row
        stats = {}
        for status in [BeliefStatus.PROPOSED, BeliefStatus.PROBATION,
                        BeliefStatus.PROMOTED, BeliefStatus.REJECTED]:
            count = conn.execute(
                "SELECT COUNT(*) as c FROM sandbox_beliefs WHERE status = ?",
                (status,)
            ).fetchone()["c"]
            stats[status] = count
        conn.close()
        return stats

    def process_pending_beliefs(self) -> list[dict]:
        """
        Batch verify all pending sandbox beliefs.

        Called periodically or after each conversation.
        Returns list of verification results.
        """
        pending = self.get_beliefs(status="PROPOSED") + self.get_beliefs(status="PROBATION")
        results = []
        for b in pending:
            result = self.verify_belief(b["belief_id"])
            results.append({
                "belief_id": b["belief_id"],
                "content": b["content"][:80],
                "action": result["action"],
                "reason": result["reason"],
            })
        return results
