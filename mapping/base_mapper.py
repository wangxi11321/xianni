"""
World Mapper - Abstract base for world-to-world concept mapping.
"""
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Optional


@dataclass
class MappedConcept:
    """Result of a concept mapping between worlds."""
    source_concept: str
    target_concept: str
    source_world: str
    target_world: str
    confidence: float
    explanation: str = ""


class WorldMapper(ABC):
    """Abstract base for world-to-world concept mapping."""

    @abstractmethod
    def source_world(self) -> str:
        """Name of the source world."""
        ...

    @abstractmethod
    def target_world(self) -> str:
        """Name of the target world."""
        ...

    @abstractmethod
    def map_concept(self, concept: str, context: Optional[dict] = None) -> Optional[MappedConcept]:
        """
        Map a concept from source world to target world.

        Args:
            concept: The concept to translate
            context: Additional context for disambiguation

        Returns:
            MappedConcept if mapping exists, None otherwise
        """
        ...

    def inverse_map(self, target_concept: str, context: Optional[dict] = None) -> Optional[MappedConcept]:
        """
        Inverse mapping: target world → source world.

        Default implementation returns None; subclasses can override.
        """
        return None
