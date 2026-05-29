"""
Session DB - Wrapper around existing memory and persona SQLite databases.

Handles session-scoped data: conversation history, user preferences, persona state.
"""
import sqlite3
from core.config import MEMORY_DB_PATH, PERSONA_DB_PATH


class SessionDB:
    """Wrapper around existing memory.db and persona_core.db."""

    def __init__(self, memory_manager=None, persona_core=None):
        """
        Args:
            memory_manager: Existing MemoryManager instance
            persona_core: Existing PersonaCore instance
        """
        self._memory = memory_manager
        self._persona = persona_core

    def get_recent_history(self, user_id: str, n: int = 5) -> list:
        """Get recent conversation history."""
        if self._memory and self._memory.store:
            return self._memory.store.get_recent_history(user_id, n=n)
        return []

    def get_user_preferences(self, user_id: str) -> dict | None:
        """Get user preferences."""
        if self._memory and self._memory.store:
            return self._memory.store.get_user_preferences(user_id)
        return None

    def record_interaction(self, user_id: str, question: str, answer: str, intent: str):
        """Record a conversation turn."""
        if self._memory:
            try:
                self._memory.record(user_id, question, answer, intent)
            except Exception:
                pass

    def build_memory_context(self, user_id: str, question: str) -> str:
        """Build memory context for current query."""
        if self._memory:
            try:
                return self._memory.build_prompt_with_memory(question, user_id, "")
            except Exception:
                return ""
        return ""

    def get_persona_state(self, user_id: str) -> str:
        """Get persona status string."""
        if not self._persona:
            return "人格核心未初始化"
        try:
            state, personality = self._persona.get_persona(user_id)
            traits = personality["traits"]
            return (
                f"关系: {state.user_relationship}, "
                f"好感度: {state.user_favorability}, "
                f"情绪: {state.current_mood}"
            )
        except Exception:
            return "人格状态获取失败"

    def get_system_prompt(self, user_id: str) -> str:
        """Get persona system prompt."""
        if self._persona:
            return self._persona.get_system_prompt(user_id)
        return ""
