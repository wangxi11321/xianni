"""
Firewall Base - Abstract firewall layer and result types.
"""
from dataclasses import dataclass, field
from abc import ABC, abstractmethod


@dataclass
class FirewallResult:
    """Result of a single firewall layer check."""
    layer: str
    passed: bool
    score: float = 1.0          # 0-1 confidence score
    violations: list[str] = field(default_factory=list)
    recommendation: str = "allow"  # allow | flag | block | sandbox_only

    @property
    def is_blocking(self) -> bool:
        return self.recommendation == "block"


class FirewallLayer(ABC):
    """Abstract base for all firewall layers."""

    @property
    @abstractmethod
    def name(self) -> str:
        """Human-readable layer name."""
        ...

    @abstractmethod
    def check(self, content: str, context: dict) -> FirewallResult:
        """
        Run firewall check.

        Args:
            content: The text to check (input or output)
            context: Additional context (mode, user_id, lore info, etc.)

        Returns:
            FirewallResult with pass/fail and recommendation
        """
        ...
