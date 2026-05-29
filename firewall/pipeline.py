"""
Firewall Pipeline - Chains multiple firewall layers with short-circuit on block.
"""
from firewall.base import FirewallLayer, FirewallResult


class FirewallPipeline:
    """Executes firewall layers in sequence, short-circuits on block."""

    def __init__(self, layers: list[FirewallLayer]):
        self._layers = layers

    def check_input(self, content: str, context: dict,
                    active_count: int = None) -> list[FirewallResult]:
        """
        Run input through active firewall layers.

        Args:
            content: Input text to check
            context: Additional context for firewall layers
            active_count: Number of layers to activate (None = all)

        Returns:
            List of FirewallResults
        """
        results = []
        layers_to_run = self._layers[:active_count] if active_count is not None else self._layers

        for layer in layers_to_run:
            result = layer.check(content, context)
            results.append(result)
            if result.is_blocking:
                break  # Short-circuit

        return results

    def check_output(self, content: str, context: dict,
                     active_count: int = None) -> list[FirewallResult]:
        """Run output through firewall layers."""
        return self.check_input(content, context, active_count)

    @staticmethod
    def is_blocked(results: list[FirewallResult]) -> bool:
        """Check if any result is blocking."""
        return any(r.is_blocking for r in results)

    @staticmethod
    def get_blocking_results(results: list[FirewallResult]) -> list[FirewallResult]:
        """Get all blocking results."""
        return [r for r in results if r.is_blocking]


def build_firewall_pipeline() -> FirewallPipeline:
    """Build the complete 6-layer firewall pipeline."""
    from firewall.input_quality import InputQualityFilter
    from firewall.world_consistency import WorldConsistencyFilter
    from firewall.persona_consistency import PersonaConsistencyFilter
    from firewall.logic_consistency import LogicConsistencyFilter
    from firewall.long_term_value import LongTermValueFilter
    from firewall.time_stability import TimeStabilityFilter

    return FirewallPipeline([
        InputQualityFilter(),
        WorldConsistencyFilter(),
        PersonaConsistencyFilter(),
        LogicConsistencyFilter(),
        LongTermValueFilter(),
        TimeStabilityFilter(),
    ])
