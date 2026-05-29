"""
Complexity Router - Scores queries 0-100 to route to appropriate mode.

Scoring factors:
- Entity count (0-20)
- Multi-hop reasoning (0-25)
- Causal keywords (0-20)
- Cross-world concepts (0-15)
- Timeline analysis (0-10)
- Contradiction detection (0-10)
"""
from core.config import (
    CAUSAL_KEYWORDS, CROSS_WORLD_KEYWORDS, TIMELINE_KEYWORDS,
    CONTRADICTION_KEYWORDS, MULTIHOP_KEYWORDS, MODE_THRESHOLDS, Mode,
)


def _count_entities(question: str) -> int:
    """Count named entities (heuristic: words between quotes, proper nouns)."""
    import re
    # Chinese names: 2-4 consecutive Chinese chars that look like names
    # Simple heuristic: count distinct Chinese name-like patterns
    name_pattern = re.compile(r'[一-鿿]{2,4}')
    names = set(name_pattern.findall(question))
    # Filter common non-name words
    stop_words = {"什么", "为什么", "如何", "怎么", "是否", "哪里", "多少", "哪个",
                  "这个", "那个", "我们", "他们", "知道", "告诉", "一下",
                  "一个", "一些", "一切", "一种"}
    names = names - stop_words
    return min(len(names), 5)  # cap at 5


def _score_multihop(question: str) -> int:
    """Score multi-hop reasoning need (0-25)."""
    count = sum(1 for kw in MULTIHOP_KEYWORDS if kw in question)
    return min(count * 8, 25)


def _score_causal(question: str) -> int:
    """Score causal/why-reasoning need (0-20)."""
    count = sum(1 for kw in CAUSAL_KEYWORDS if kw in question)
    return min(count * 10, 20)


def _score_cross_world(question: str) -> int:
    """Score cross-world concept need (0-15)."""
    count = sum(1 for kw in CROSS_WORLD_KEYWORDS if kw in question)
    return min(count * 8, 15)


def _score_timeline(question: str) -> int:
    """Score timeline analysis need (0-10)."""
    count = sum(1 for kw in TIMELINE_KEYWORDS if kw in question)
    return min(count * 5, 10)


def _score_contradiction(question: str) -> int:
    """Score contradiction detection need (0-10)."""
    count = sum(1 for kw in CONTRADICTION_KEYWORDS if kw in question)
    return min(count * 5, 10)


def classify_complexity(question: str, llm_callback=None) -> tuple[int, str, Mode]:
    """
    Classify query complexity.

    Returns: (score: 0-100, mode_name: str, mode: Mode)
    """
    # Entity score (0-20)
    entity_count = _count_entities(question)
    entity_score = min(entity_count * 4, 20)

    # Multi-hop (0-25)
    multihop_score = _score_multihop(question)

    # Causal (0-20)
    causal_score = _score_causal(question)

    # Cross-world (0-15)
    cross_world_score = _score_cross_world(question)

    # Timeline (0-10)
    timeline_score = _score_timeline(question)

    # Contradiction (0-10)
    contradiction_score = _score_contradiction(question)

    total = (entity_score + multihop_score + causal_score +
             cross_world_score + timeline_score + contradiction_score)
    total = min(total, 100)

    # Determine mode
    for mode_id, (low, high) in MODE_THRESHOLDS.items():
        if low <= total <= high:
            mode = Mode(mode_id)
            mode_name = {0: "Mode0-纯角色聊天", 1: "Mode1-剧情分析",
                         2: "Mode2-多世界探索", 3: "Mode3-现实认知探索"}[mode_id]
            return total, mode_name, mode

    # Fallback: if score > 100 or < 0
    if total > 80:
        return total, "Mode3-现实认知探索", Mode.MODE3
    return total, "Mode0-纯角色聊天", Mode.MODE0


def classify_for_api(question: str, llm_callback=None) -> dict:
    """Classify query for API response."""
    score, mode_name, mode = classify_complexity(question, llm_callback)
    return {
        "score": score,
        "mode": mode.value,
        "mode_name": mode_name,
        "entity_count": _count_entities(question),
    }
