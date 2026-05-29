"""
Belief Deduplicator - Semantic dedup for sandbox beliefs.

Uses similarity scoring to detect and merge duplicate/near-duplicate beliefs.
"""
import difflib
from typing import TYPE_CHECKING, Optional
from databases.cognition_db import CognitionDB

if TYPE_CHECKING:
    from sandbox.sandbox_manager import SandboxManager


class BeliefDeduplicator:
    """Detects and merges duplicate beliefs using semantic + lexical similarity."""

    # Similarity thresholds
    EXACT_MERGE_THRESHOLD = 0.95   # Treat as identical, merge
    SIMILAR_THRESHOLD = 0.70       # Similar enough to flag for review
    MIN_OVERLAP_CHARS = 15         # Minimum character overlap to consider

    def __init__(self, cognition_db: CognitionDB = None,
                 sandbox_manager: "SandboxManager" = None):
        self._cognition_db = cognition_db
        self._sandbox = sandbox_manager

    def check_against_longterm(self, content: str) -> Optional[dict]:
        """
        Check if a new belief is similar to any existing long-term belief.

        Returns:
            If similar: {"action": "merge"|"update", "existing_belief": dict, "similarity": float}
            If unique: None
        """
        if not self._cognition_db:
            return None

        # Keyword search to find candidates
        candidates = self._cognition_db.search_beliefs(content, limit=20)

        best_match = None
        best_score = 0.0

        for candidate in candidates:
            score = self._compute_similarity(content, candidate["content"])
            if score > best_score:
                best_score = score
                best_match = candidate

        if best_match and best_score >= self.EXACT_MERGE_THRESHOLD:
            return {
                "action": "merge",
                "existing_belief": best_match,
                "similarity": best_score,
            }
        elif best_match and best_score >= self.SIMILAR_THRESHOLD:
            return {
                "action": "update",
                "existing_belief": best_match,
                "similarity": best_score,
            }

        return None

    def check_against_sandbox(self, content: str) -> Optional[dict]:
        """
        Check if a new belief is similar to any existing sandbox belief.

        Returns:
            If similar: {"action": "merge", "existing_belief": dict, "similarity": float}
            If unique: None
        """
        if not self._sandbox:
            return None

        pending = self._sandbox.get_beliefs(status="PROPOSED") + \
                  self._sandbox.get_beliefs(status="PROBATION")

        best_match = None
        best_score = 0.0

        for belief in pending:
            score = self._compute_similarity(content, belief["content"])
            if score > best_score:
                best_score = score
                best_match = belief

        if best_match and best_score >= self.EXACT_MERGE_THRESHOLD:
            return {
                "action": "merge",
                "existing_belief": best_match,
                "similarity": best_score,
            }

        return None

    def compute_similarity(self, text1: str, text2: str) -> float:
        """Compute similarity between two texts."""
        return self._compute_similarity(text1, text2)

    def _compute_similarity(self, text1: str, text2: str) -> float:
        """Compute similarity between two texts using multiple methods."""
        # Method 1: Character-level ratio (difflib)
        char_ratio = difflib.SequenceMatcher(None, text1, text2).ratio()

        # Method 2: Word-level overlap (for Chinese, use character n-grams)
        ngram_score = self._ngram_similarity(text1, text2, n=3)

        # Method 3: Substring overlap
        overlap_score = self._overlap_score(text1, text2)

        # Weighted combination
        combined = char_ratio * 0.4 + ngram_score * 0.4 + overlap_score * 0.2
        return round(combined, 4)

    def _ngram_similarity(self, text1: str, text2: str, n: int = 3) -> float:
        """Compute n-gram based similarity for Chinese text."""
        def get_ngrams(text, n):
            return set(text[i:i+n] for i in range(len(text) - n + 1))

        ngrams1 = get_ngrams(text1, n)
        ngrams2 = get_ngrams(text2, n)

        if not ngrams1 or not ngrams2:
            return 0.0

        intersection = ngrams1 & ngrams2
        union = ngrams1 | ngrams2

        return len(intersection) / len(union) if union else 0.0

    def _overlap_score(self, text1: str, text2: str) -> float:
        """Compute longest common substring overlap."""
        if len(text1) < self.MIN_OVERLAP_CHARS or len(text2) < self.MIN_OVERLAP_CHARS:
            return 0.0

        # Find longest common substring
        longest = 0
        for i in range(len(text1)):
            for j in range(len(text2)):
                k = 0
                while i + k < len(text1) and j + k < len(text2) and \
                      text1[i + k] == text2[j + k]:
                    k += 1
                longest = max(longest, k)

        min_len = min(len(text1), len(text2))
        return longest / min_len if min_len > 0 else 0.0

    def merge_recommendation(self, new_content: str, existing: dict,
                             similarity: float) -> dict:
        """
        Generate a merge recommendation.

        Returns:
            {"action": "skip"|"merge"|"keep_both", "reason": str}
        """
        if similarity >= self.EXACT_MERGE_THRESHOLD:
            return {
                "action": "merge",
                "reason": f"高度相似({similarity:.0%})，建议合并到现有信念",
                "target_belief_id": existing.get("belief_id"),
            }
        elif similarity >= self.SIMILAR_THRESHOLD:
            return {
                "action": "keep_both",
                "reason": f"部分相似({similarity:.0%})，但角度不同，建议保留",
            }
        else:
            return {
                "action": "keep_both",
                "reason": f"相似度低({similarity:.0%})，独立信念",
            }
