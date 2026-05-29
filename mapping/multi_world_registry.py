"""
Multi-World Registry - Registry of world-to-world mappers.

Supports registering multiple world pairs and finding the appropriate mapper
for any source→target world combination.
"""
from typing import Optional
from mapping.base_mapper import WorldMapper, MappedConcept


class MultiWorldRegistry:
    """Registry for world-to-world concept mappers."""

    def __init__(self):
        self._mappers: dict[tuple[str, str], WorldMapper] = {}
        self._worlds: set[str] = set()

    def register(self, mapper: WorldMapper):
        """Register a world mapper."""
        key = (mapper.source_world(), mapper.target_world())
        self._mappers[key] = mapper
        self._worlds.add(mapper.source_world())
        self._worlds.add(mapper.target_world())

    def get_mapper(self, source: str, target: str) -> Optional[WorldMapper]:
        """Get the mapper for a source→target world pair."""
        return self._mappers.get((source, target))

    def has_mapper(self, source: str, target: str) -> bool:
        """Check if a mapper exists for this world pair."""
        return (source, target) in self._mappers

    def get_worlds(self) -> set[str]:
        """Get all registered world names."""
        return self._worlds.copy()

    def get_registered_pairs(self) -> list[tuple[str, str]]:
        """Get all registered world pairs."""
        return list(self._mappers.keys())

    def map_concept(self, concept: str, source: str, target: str,
                    context: Optional[dict] = None) -> Optional[MappedConcept]:
        """
        Map a concept through the appropriate mapper.

        If direct mapper doesn't exist, try to find a path through intermediate worlds.
        """
        # Direct mapping
        mapper = self.get_mapper(source, target)
        if mapper:
            return mapper.map_concept(concept, context)

        # Try reverse mapping (swap source/target)
        reverse_mapper = self.get_mapper(target, source)
        if reverse_mapper:
            return reverse_mapper.inverse_map(concept, context)

        # Try chained mapping through intermediate worlds
        return self._find_chain_mapping(concept, source, target, context)

    def _find_chain_mapping(self, concept: str, source: str, target: str,
                            context: Optional[dict] = None) -> Optional[MappedConcept]:
        """Try to find a chain of mappings through intermediate worlds."""
        # Look for: source → intermediate → target
        for (s1, t1), mapper1 in self._mappers.items():
            if s1 != source:
                continue
            # Found first leg: source → t1
            result1 = mapper1.map_concept(concept, context)
            if not result1:
                continue

            # Now look for: t1 → target
            for (s2, t2), mapper2 in self._mappers.items():
                if s2 != t1 or t2 != target:
                    continue

                result2 = mapper2.map_concept(result1.target_concept, context)
                if result2:
                    return MappedConcept(
                        source_concept=concept,
                        target_concept=result2.target_concept,
                        source_world=source,
                        target_world=target,
                        confidence=result1.confidence * result2.confidence,
                        explanation=f"链式映射: {source} → {t1} → {target}: {result1.explanation}; {result2.explanation}",
                    )

        return None
