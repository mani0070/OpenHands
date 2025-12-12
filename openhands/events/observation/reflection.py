"""Reflection observation for agent self-critique results."""

from dataclasses import dataclass, field

from openhands.events.observation.observation import Observation


@dataclass
class ReflectionObservation(Observation):
    """Observation containing reflection and self-critique results."""

    critique: str = ''
    strategy_adjustment: dict = field(default_factory=dict)
    reflection_count: int = 0
    learned_lessons: list[str] = field(default_factory=list)
    failure_type: str = ''
    recoverable: bool = True

    @property
    def message(self) -> str:
        """Return a human-readable message for the observation."""
        return f'🔄 Reflection #{self.reflection_count}: {self.critique[:200]}...'

    def __str__(self) -> str:
        """String representation of the reflection observation."""
        return f'**ReflectionObservation (Reflection #{self.reflection_count})**\n{self.critique}'
