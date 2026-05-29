"""
Mapping DB - SQLite storage for concept mappings and world pairs.
"""
import sqlite3
import os
from typing import Optional
from core.config import MAPPING_DB_PATH


class MappingDB:
    """Database for world-to-world concept mappings."""

    def __init__(self, db_path: str = None):
        self._db_path = db_path or str(MAPPING_DB_PATH)
        self._init_db()

    def _init_db(self):
        os.makedirs(os.path.dirname(self._db_path), exist_ok=True)
        conn = sqlite3.connect(self._db_path)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS concept_mappings (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                source_concept TEXT NOT NULL,
                target_concept TEXT NOT NULL,
                source_world TEXT NOT NULL,
                target_world TEXT NOT NULL,
                confidence REAL DEFAULT 0.8,
                explanation TEXT DEFAULT '',
                is_manual INTEGER DEFAULT 1,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(source_concept, source_world, target_world)
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS world_pairs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                source_world TEXT NOT NULL,
                target_world TEXT NOT NULL,
                mapper_class TEXT NOT NULL,
                is_active INTEGER DEFAULT 1,
                UNIQUE(source_world, target_world)
            )
        """)
        conn.commit()
        conn.close()

    def add_mapping(self, source_concept: str, target_concept: str,
                    source_world: str, target_world: str,
                    confidence: float = 0.8, explanation: str = "",
                    is_manual: bool = True) -> bool:
        """Add a concept mapping."""
        conn = sqlite3.connect(self._db_path)
        try:
            conn.execute(
                """INSERT OR REPLACE INTO concept_mappings
                   (source_concept, target_concept, source_world, target_world,
                    confidence, explanation, is_manual)
                   VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (source_concept, target_concept, source_world, target_world,
                 confidence, explanation, 1 if is_manual else 0)
            )
            conn.commit()
            return True
        except Exception:
            return False
        finally:
            conn.close()

    def get_mapping(self, source_concept: str, source_world: str,
                    target_world: str) -> Optional[dict]:
        """Get a specific mapping."""
        conn = sqlite3.connect(self._db_path)
        conn.row_factory = sqlite3.Row
        row = conn.execute(
            """SELECT * FROM concept_mappings
               WHERE source_concept = ? AND source_world = ? AND target_world = ?""",
            (source_concept, source_world, target_world)
        ).fetchone()
        conn.close()
        return dict(row) if row else None

    def get_mappings(self, source_world: str, target_world: str) -> list[dict]:
        """Get all mappings between two worlds."""
        conn = sqlite3.connect(self._db_path)
        conn.row_factory = sqlite3.Row
        rows = conn.execute(
            """SELECT * FROM concept_mappings
               WHERE source_world = ? AND target_world = ?""",
            (source_world, target_world)
        ).fetchall()
        conn.close()
        return [dict(r) for r in rows]

    def search_mappings(self, concept: str, world: str = None) -> list[dict]:
        """Search mappings by concept name."""
        conn = sqlite3.connect(self._db_path)
        conn.row_factory = sqlite3.Row
        if world:
            rows = conn.execute(
                """SELECT * FROM concept_mappings
                   WHERE (source_concept LIKE ? OR target_concept LIKE ?)
                   AND (source_world = ? OR target_world = ?)""",
                (f"%{concept}%", f"%{concept}%", world, world)
            ).fetchall()
        else:
            rows = conn.execute(
                """SELECT * FROM concept_mappings
                   WHERE source_concept LIKE ? OR target_concept LIKE ?""",
                (f"%{concept}%", f"%{concept}%")
            ).fetchall()
        conn.close()
        return [dict(r) for r in rows]

    def register_world_pair(self, source_world: str, target_world: str,
                            mapper_class: str) -> bool:
        """Register a world pair with its mapper class."""
        conn = sqlite3.connect(self._db_path)
        try:
            conn.execute(
                """INSERT OR REPLACE INTO world_pairs
                   (source_world, target_world, mapper_class)
                   VALUES (?, ?, ?)""",
                (source_world, target_world, mapper_class)
            )
            conn.commit()
            return True
        except Exception:
            return False
        finally:
            conn.close()

    def get_world_pairs(self) -> list[dict]:
        """Get all registered world pairs."""
        conn = sqlite3.connect(self._db_path)
        conn.row_factory = sqlite3.Row
        rows = conn.execute(
            "SELECT * FROM world_pairs WHERE is_active = 1"
        ).fetchall()
        conn.close()
        return [dict(r) for r in rows]

    def get_stats(self) -> dict:
        """Get mapping database statistics."""
        conn = sqlite3.connect(self._db_path)
        mappings = conn.execute("SELECT COUNT(*) FROM concept_mappings").fetchone()[0]
        pairs = conn.execute("SELECT COUNT(*) FROM world_pairs WHERE is_active = 1").fetchone()[0]
        manual = conn.execute("SELECT COUNT(*) FROM concept_mappings WHERE is_manual = 1").fetchone()[0]
        auto = conn.execute("SELECT COUNT(*) FROM concept_mappings WHERE is_manual = 0").fetchone()[0]
        conn.close()
        return {
            "total_mappings": mappings,
            "active_world_pairs": pairs,
            "manual_mappings": manual,
            "auto_mappings": auto,
        }
