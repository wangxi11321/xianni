"""
Cognition DB V2 - Multi-dimension long-term belief storage.

Supports:
- 7 cognition dimensions (civilization, values, self, user, world_mapping, reality, inference)
- Belief linking (supports / contradicts)
- Confidence decay for unverified beliefs
- Semantic search via Milvus (if available)
- User-specific cognition indexing
"""
import sqlite3
import json
import time
import os
from typing import Optional
from core.config import COGNITION_DB_PATH
from cognition.belief_types import CognitionDimension


class CognitionDB:
    """Multi-dimension long-term cognition belief storage."""

    # Confidence decay rate per day without verification
    DECAY_RATE = 0.01
    DECAY_MIN = 0.3

    def __init__(self, db_path: str = None):
        self._db_path = db_path or str(COGNITION_DB_PATH)
        self._init_db()

    def _init_db(self):
        os.makedirs(os.path.dirname(self._db_path), exist_ok=True)
        conn = sqlite3.connect(self._db_path)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS beliefs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                belief_id TEXT UNIQUE NOT NULL,
                dimension TEXT NOT NULL,
                sub_dimension TEXT DEFAULT '',
                content TEXT NOT NULL,
                confidence REAL DEFAULT 0.9,
                sources TEXT DEFAULT '[]',
                evidence_count INTEGER DEFAULT 0,
                verification_rounds INTEGER DEFAULT 1,
                created_at REAL DEFAULT 0,
                last_verified_at REAL DEFAULT 0,
                metadata TEXT DEFAULT '{}'
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS belief_links (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                source_belief_id TEXT NOT NULL,
                target_belief_id TEXT NOT NULL,
                relation TEXT NOT NULL,  -- 'supports' or 'contradicts'
                UNIQUE(source_belief_id, target_belief_id, relation)
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS user_cognition (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id TEXT NOT NULL,
                belief_id TEXT NOT NULL,
                content TEXT NOT NULL,
                confidence REAL DEFAULT 0.5,
                created_at REAL DEFAULT 0,
                last_updated REAL DEFAULT 0,
                UNIQUE(user_id, belief_id)
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS hypotheses (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                hypo_id TEXT UNIQUE NOT NULL,
                session_id TEXT DEFAULT '',
                description TEXT NOT NULL,
                prior_prob REAL DEFAULT 0.5,
                posterior_prob REAL DEFAULT 0.5,
                status TEXT DEFAULT 'pending',
                created_at REAL DEFAULT 0
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS cognitive_sessions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id TEXT UNIQUE NOT NULL,
                user_id TEXT NOT NULL,
                mode INTEGER DEFAULT 0,
                question TEXT NOT NULL,
                hypotheses TEXT DEFAULT '{}',
                evidence TEXT DEFAULT '{}',
                conclusion TEXT DEFAULT '',
                started_at REAL DEFAULT 0
            )
        """)
        conn.commit()
        conn.close()

    # ========== Core belief CRUD ==========

    def store_belief(self, belief_id: str, content: str,
                     dimension: CognitionDimension,
                     sub_dimension: str = None,
                     confidence: float = 0.9,
                     sources: list = None,
                     evidence_count: int = 0,
                     verification_rounds: int = 1,
                     metadata: dict = None) -> str:
        """Store a promoted belief in long-term cognition."""
        conn = sqlite3.connect(self._db_path)
        now = time.time()
        conn.execute(
            """INSERT OR REPLACE INTO beliefs
               (belief_id, dimension, sub_dimension, content, confidence,
                sources, evidence_count, verification_rounds,
                created_at, last_verified_at, metadata)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (belief_id, dimension.value if isinstance(dimension, CognitionDimension) else dimension,
             sub_dimension or "", content, confidence,
             json.dumps(sources or []), evidence_count, verification_rounds,
             now, now, json.dumps(metadata or {}))
        )
        conn.commit()
        conn.close()
        return belief_id

    def update_belief_confidence(self, belief_id: str, confidence: float,
                                 increment_verification: bool = False):
        """Update a belief's confidence and optionally increment verification count."""
        conn = sqlite3.connect(self._db_path)
        now = time.time()
        if increment_verification:
            conn.execute(
                """UPDATE beliefs
                   SET confidence = ?, verification_rounds = verification_rounds + 1,
                       last_verified_at = ?
                   WHERE belief_id = ?""",
                (confidence, now, belief_id)
            )
        else:
            conn.execute(
                "UPDATE beliefs SET confidence = ?, last_verified_at = ? WHERE belief_id = ?",
                (confidence, now, belief_id)
            )
        conn.commit()
        conn.close()

    def get_belief(self, belief_id: str) -> Optional[dict]:
        """Get a single belief by ID."""
        conn = sqlite3.connect(self._db_path)
        conn.row_factory = sqlite3.Row
        row = conn.execute(
            "SELECT * FROM beliefs WHERE belief_id = ?", (belief_id,)
        ).fetchone()
        conn.close()
        if row:
            d = dict(row)
            d["sources"] = json.loads(d["sources"])
            d["metadata"] = json.loads(d["metadata"])
            return d
        return None

    def get_beliefs(self, dimension: CognitionDimension = None,
                    limit: int = 100) -> list[dict]:
        """Get beliefs, optionally filtered by dimension."""
        conn = sqlite3.connect(self._db_path)
        conn.row_factory = sqlite3.Row
        if dimension:
            dim_val = dimension.value if isinstance(dimension, CognitionDimension) else dimension
            rows = conn.execute(
                "SELECT * FROM beliefs WHERE dimension = ? ORDER BY confidence DESC LIMIT ?",
                (dim_val, limit)
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM beliefs ORDER BY last_verified_at DESC LIMIT ?",
                (limit,)
            ).fetchall()
        conn.close()
        return self._parse_belief_rows(rows)

    def search_beliefs(self, keyword: str, dimension: CognitionDimension = None,
                       limit: int = 20) -> list[dict]:
        """Search beliefs by keyword, optionally filtered by dimension."""
        conn = sqlite3.connect(self._db_path)
        conn.row_factory = sqlite3.Row
        if dimension:
            dim_val = dimension.value if isinstance(dimension, CognitionDimension) else dimension
            rows = conn.execute(
                """SELECT * FROM beliefs
                   WHERE content LIKE ? AND dimension = ?
                   ORDER BY confidence DESC LIMIT ?""",
                (f"%{keyword}%", dim_val, limit)
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM beliefs WHERE content LIKE ? ORDER BY confidence DESC LIMIT ?",
                (f"%{keyword}%", limit)
            ).fetchall()
        conn.close()
        return self._parse_belief_rows(rows)

    def _parse_belief_rows(self, rows) -> list[dict]:
        results = []
        for r in rows:
            d = dict(r)
            d["sources"] = json.loads(d["sources"])
            d["metadata"] = json.loads(d["metadata"])
            results.append(d)
        return results

    # ========== Belief linking ==========

    def link_beliefs(self, source_id: str, target_id: str, relation: str):
        """Link two beliefs: relation = 'supports' or 'contradicts'."""
        conn = sqlite3.connect(self._db_path)
        try:
            conn.execute(
                """INSERT OR IGNORE INTO belief_links
                   (source_belief_id, target_belief_id, relation)
                   VALUES (?, ?, ?)""",
                (source_id, target_id, relation)
            )
            conn.commit()
        finally:
            conn.close()

    def get_linked_beliefs(self, belief_id: str, relation: str = None) -> list[dict]:
        """Get beliefs linked to this one."""
        conn = sqlite3.connect(self._db_path)
        conn.row_factory = sqlite3.Row
        if relation:
            rows = conn.execute(
                """SELECT b.*, bl.relation as link_relation
                   FROM belief_links bl
                   JOIN beliefs b ON b.belief_id = bl.target_belief_id
                   WHERE bl.source_belief_id = ? AND bl.relation = ?""",
                (belief_id, relation)
            ).fetchall()
        else:
            rows = conn.execute(
                """SELECT b.*, bl.relation as link_relation
                   FROM belief_links bl
                   JOIN beliefs b ON b.belief_id = bl.target_belief_id
                   WHERE bl.source_belief_id = ?""",
                (belief_id,)
            ).fetchall()
        conn.close()
        results = []
        for r in rows:
            d = dict(r)
            d["sources"] = json.loads(d["sources"])
            d["metadata"] = json.loads(d["metadata"])
            results.append(d)
        return results

    def find_contradictions(self, content: str, dimension: CognitionDimension = None) -> list[dict]:
        """Find existing beliefs that may contradict the given content.

        Uses keyword-based heuristic. Full semantic check requires Milvus.
        """
        # Look for beliefs containing antonym pairs
        contradiction_keywords = {
            "是": ["不是", "非", "无"],
            "有": ["没有", "无"],
            "能": ["不能", "无法"],
            "应该": ["不应该", "不必"],
            "好": ["不好", "坏"],
            "支持": ["反对", "不支持"],
            "增加": ["减少", "降低"],
            "提高": ["降低", "下降"],
        }

        candidates = self.get_beliefs(dimension=dimension, limit=50)
        contradictions = []

        for belief in candidates:
            b_content = belief["content"]
            # Simple overlap check
            if any(b_content[:20] in content or content[:20] in b_content for _ in [1]):
                # Check for contradiction patterns
                for pos_word, neg_words in contradiction_keywords.items():
                    if pos_word in content:
                        for neg in neg_words:
                            if neg in b_content:
                                contradictions.append(belief)
                                break
                    if pos_word in b_content:
                        for neg in neg_words:
                            if neg in content:
                                contradictions.append(belief)
                                break

        return contradictions

    # ========== Confidence decay ==========

    def apply_decay(self, days_threshold: int = 30) -> list[str]:
        """Apply confidence decay to beliefs not verified within threshold days.

        Returns list of belief IDs that were decayed.
        """
        now = time.time()
        threshold_seconds = days_threshold * 86400
        decayed = []

        conn = sqlite3.connect(self._db_path)
        rows = conn.execute(
            "SELECT belief_id, confidence, last_verified_at FROM beliefs"
        ).fetchall()

        for row in rows:
            belief_id, confidence, last_verified = row
            age = now - last_verified
            if age > threshold_seconds:
                days_since = age / 86400
                decay = days_since * self.DECAY_RATE
                new_confidence = max(self.DECAY_MIN, confidence - decay)
                conn.execute(
                    "UPDATE beliefs SET confidence = ? WHERE belief_id = ?",
                    (new_confidence, belief_id)
                )
                decayed.append(belief_id)

        conn.commit()
        conn.close()
        return decayed

    # ========== User cognition ==========

    def store_user_cognition(self, user_id: str, belief_id: str, content: str,
                             confidence: float = 0.5):
        """Store cognition about a specific user."""
        conn = sqlite3.connect(self._db_path)
        now = time.time()
        conn.execute(
            """INSERT OR REPLACE INTO user_cognition
               (user_id, belief_id, content, confidence, created_at, last_updated)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (user_id, belief_id, content, confidence, now, now)
        )
        conn.commit()
        conn.close()

    def get_user_cognition(self, user_id: str) -> list[dict]:
        """Get all cognition about a user."""
        conn = sqlite3.connect(self._db_path)
        conn.row_factory = sqlite3.Row
        rows = conn.execute(
            "SELECT * FROM user_cognition WHERE user_id = ? ORDER BY last_updated DESC",
            (user_id,)
        ).fetchall()
        conn.close()
        return [dict(r) for r in rows]

    def search_user_cognition(self, user_id: str, keyword: str) -> list[dict]:
        """Search cognition about a user."""
        conn = sqlite3.connect(self._db_path)
        conn.row_factory = sqlite3.Row
        rows = conn.execute(
            "SELECT * FROM user_cognition WHERE user_id = ? AND content LIKE ? ORDER BY confidence DESC",
            (user_id, f"%{keyword}%")
        ).fetchall()
        conn.close()
        return [dict(r) for r in rows]

    # ========== Sessions & hypotheses ==========

    def store_session(self, session_id: str, user_id: str, mode: int,
                      question: str, hypotheses: dict = None,
                      evidence: dict = None, conclusion: str = ""):
        """Store a cognitive session record."""
        conn = sqlite3.connect(self._db_path)
        now = time.time()
        conn.execute(
            """INSERT OR REPLACE INTO cognitive_sessions
               (session_id, user_id, mode, question, hypotheses, evidence, conclusion, started_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (session_id, user_id, mode, question,
             json.dumps(hypotheses or {}), json.dumps(evidence or {}),
             conclusion, now)
        )
        conn.commit()
        conn.close()

    def store_hypothesis(self, hypo_id: str, session_id: str, description: str,
                         prior_prob: float = 0.5, status: str = "pending"):
        """Store a hypothesis."""
        conn = sqlite3.connect(self._db_path)
        now = time.time()
        conn.execute(
            """INSERT OR REPLACE INTO hypotheses
               (hypo_id, session_id, description, prior_prob, posterior_prob, status, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (hypo_id, session_id, description, prior_prob, prior_prob, status, now)
        )
        conn.commit()
        conn.close()

    def update_hypothesis(self, hypo_id: str, posterior_prob: float, status: str = None):
        """Update a hypothesis posterior probability."""
        conn = sqlite3.connect(self._db_path)
        if status:
            conn.execute(
                "UPDATE hypotheses SET posterior_prob = ?, status = ? WHERE hypo_id = ?",
                (posterior_prob, status, hypo_id)
            )
        else:
            conn.execute(
                "UPDATE hypotheses SET posterior_prob = ? WHERE hypo_id = ?",
                (posterior_prob, hypo_id)
            )
        conn.commit()
        conn.close()

    # ========== Semantic search (Milvus) ==========

    def search_beliefs_semantic(self, query: str, top_k: int = 5) -> list[dict]:
        """Search beliefs using Milvus semantic similarity (if available).

        Falls back to keyword search if Milvus is not configured.
        """
        try:
            from retriever import VectorRetriever
            # Use existing Milvus infrastructure for semantic search
            # This would require a Milvus collection for beliefs
            # For now, fall back to keyword search
            return self.search_beliefs(query, limit=top_k)
        except ImportError:
            return self.search_beliefs(query, limit=top_k)

    # ========== Stats ==========

    def get_stats(self) -> dict:
        """Get cognition database statistics."""
        conn = sqlite3.connect(self._db_path)
        total = conn.execute("SELECT COUNT(*) FROM beliefs").fetchone()[0]
        sessions = conn.execute("SELECT COUNT(*) FROM cognitive_sessions").fetchone()[0]
        hypotheses = conn.execute("SELECT COUNT(*) FROM hypotheses").fetchone()[0]
        links = conn.execute("SELECT COUNT(*) FROM belief_links").fetchone()[0]
        user_cog = conn.execute("SELECT COUNT(*) FROM user_cognition").fetchone()[0]
        avg_conf = conn.execute("SELECT AVG(confidence) FROM beliefs").fetchone()[0] or 0

        # Per-dimension counts
        dim_counts = {}
        rows = conn.execute("SELECT dimension, COUNT(*) as c FROM beliefs GROUP BY dimension").fetchall()
        for row in rows:
            dim_counts[row[0]] = row[1]

        conn.close()
        return {
            "total_beliefs": total,
            "total_sessions": sessions,
            "total_hypotheses": hypotheses,
            "total_links": links,
            "user_cognition_entries": user_cog,
            "average_confidence": round(avg_conf, 3),
            "by_dimension": dim_counts,
        }

    def get_beliefs_by_dimension(self) -> dict:
        """Get all beliefs grouped by dimension."""
        conn = sqlite3.connect(self._db_path)
        conn.row_factory = sqlite3.Row
        rows = conn.execute("SELECT * FROM beliefs ORDER BY dimension, confidence DESC").fetchall()
        conn.close()

        grouped = {}
        for r in rows:
            d = dict(r)
            d["sources"] = json.loads(d["sources"])
            d["metadata"] = json.loads(d["metadata"])
            dim = d["dimension"]
            if dim not in grouped:
                grouped[dim] = []
            grouped[dim].append(d)
        return grouped
