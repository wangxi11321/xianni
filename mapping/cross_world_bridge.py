"""
Cross-World Bridge - Translates queries and answers between world frames.

For queries like "What if 王林 was in the Naruto world?":
1. Extract concepts from the question
2. Translate concepts to the target world frame
3. Process the translated question
4. Translate the answer back to the user's frame
"""
import re
from typing import Optional
from mapping.multi_world_registry import MultiWorldRegistry
from mapping.base_mapper import MappedConcept


class CrossWorldBridge:
    """Bridges concepts between different fictional worlds."""

    def __init__(self, registry: MultiWorldRegistry):
        self._registry = registry

    def translate_query(self, question: str, source_world: str,
                        target_world: str) -> tuple[str, list[MappedConcept]]:
        """
        Translate concepts in a question from source world to target world.

        Returns:
            (translated_question, list_of_mapped_concepts)
        """
        # Try direct mapper first
        mapper = self._registry.get_mapper(source_world, target_world)
        if not mapper:
            return question, []

        # Extract potential concepts from the question
        # Simple approach: find known concepts in the text
        mapped_concepts = []

        # For reality→cultivation: extract known reality concepts
        # This uses a simplified keyword scan; full NER would be in Phase 3
        from mapping.reality_cultivation_mapper import REALITY_TO_CULTIVATION

        for key, (target, explanation) in REALITY_TO_CULTIVATION.items():
            if key in question:
                mc = MappedConcept(
                    source_concept=key,
                    target_concept=target,
                    source_world=source_world,
                    target_world=target_world,
                    confidence=0.95,
                    explanation=explanation,
                )
                mapped_concepts.append(mc)

        if not mapped_concepts:
            return question, []

        # Replace concepts in question
        translated = question
        for mc in mapped_concepts:
            translated = translated.replace(mc.source_concept, mc.target_concept)

        return translated, mapped_concepts

    def translate_answer(self, answer: str, source_world: str,
                         target_world: str) -> str:
        """
        Translate answer concepts back to user's frame of reference.

        For now, the answer stays in the target world frame (cultivation).
        In Phase 3, this will do bidirectional translation.
        """
        # Check if inverse mapping is available
        mapper = self._registry.get_mapper(target_world, source_world)
        if not mapper:
            return answer

        # Simple inverse translation
        # In practice, we'd want to add a framing sentence like:
        # "用你世界的理解，相当于..."
        return answer

    def bridge_concept(self, concept: str, from_world: str,
                       to_world: str) -> Optional[MappedConcept]:
        """Bridge a single concept between two worlds."""
        return self._registry.map_concept(concept, from_world, to_world)
