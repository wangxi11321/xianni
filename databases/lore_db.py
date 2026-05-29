"""
Lore DB - Wrapper around existing MySQL database connector.

Provides read access to the static 《仙逆》 world knowledge.
"""
from core.config import LORE_DB_URL


class LoreDB:
    """Wrapper around existing DatabaseConnector for lore access."""

    def __init__(self, db_connector=None):
        """
        Args:
            db_connector: Existing DatabaseConnector instance (from world_engine)
                         If None, creates a new one.
        """
        if db_connector:
            self._connector = db_connector
        else:
            try:
                from src.world_engine import DatabaseConnector
                self._connector = DatabaseConnector()
            except Exception:
                self._connector = None

    def query_character(self, name: str) -> dict | None:
        """Query character by name."""
        if not self._connector:
            return None
        return self._connector.query_character(name)

    def query_all_characters(self) -> dict:
        """Query all characters."""
        if not self._connector:
            return {}
        return self._connector.query_all_characters()

    def query_artifact(self, name: str = None) -> list | dict | None:
        """Query artifact info."""
        if not self._connector:
            return None
        return self._connector.query_artifact(name)

    def query_skill(self, name: str = None) -> list | dict | None:
        """Query skill info."""
        if not self._connector:
            return None
        return self._connector.query_skill(name)

    def query_realm(self, name: str = None) -> list | None:
        """Query realm info."""
        if not self._connector:
            return None
        return self._connector.query_realm(name)

    def query_combat(self, attacker_id=None, defender_id=None) -> list | None:
        """Query combat records."""
        if not self._connector:
            return None
        return self._connector.query_combat(attacker_id, defender_id)

    def query_realm_history(self, char_id=None) -> list | None:
        """Query realm history."""
        if not self._connector:
            return None
        return self._connector.query_realm_history(char_id)

    def query_character_full(self, name: str) -> dict | None:
        """Full character info including realm history and combat records."""
        if not self._connector:
            return None
        return self._connector.query_character_full(name)

    def execute_sql(self, sql: str) -> list:
        """Execute custom SQL query."""
        if not self._connector:
            return []
        return self._connector.execute_sql(sql)

    def search_beliefs(self, keywords: str, limit: int = 10) -> list[dict]:
        """
        Search lore for beliefs matching keywords.
        Used by VerificationEngine and BeliefDeduplicator.
        """
        if not self._connector:
            return []
        # Search across character, artifact, skill, realm tables
        results = []
        escaped = keywords.replace("'", "''")[:50]
        for table, cols in [
            ("xianni_character", ["name", "alias", "personality", "background", "relation_to_wanglin"]),
            ("xianni_artifact", ["name", "description_power", "origin"]),
            ("xianni_skill", ["name", "description", "source"]),
            ("xianni_realm", ["realm_name", "description"]),
        ]:
            for col in cols:
                try:
                    rows = self._connector.execute_sql(
                        f"SELECT * FROM {table} WHERE {col} LIKE '%{escaped}%' LIMIT {limit}"
                    )
                    for row in rows:
                        results.append({
                            "belief_id": f"lore_{table}_{row.get('id', 0)}",
                            "content": str(row.get(col, ""))[:200],
                            "source": table,
                        })
                except Exception:
                    pass
            if results:
                break  # Stop at first matching table
        return results[:limit]
