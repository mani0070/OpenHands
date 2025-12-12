from dataclasses import dataclass, field

from openhands.events.event import Event


@dataclass
class Observation(Event):
    """Base class for observations from the environment.

    Attributes:
        content: The content of the observation. For large observations,
                this might be truncated when stored.
        extras: Optional dictionary for additional metadata (keyword-only).
    """

    content: str
    extras: dict = field(default_factory=dict, kw_only=True)

    def is_workflow_control(self) -> bool:
        """Check if this observation contains workflow control result."""
        return 'workflow_control_result' in self.extras

    def get_workflow_control_result(self) -> dict | None:
        """Get workflow control result if present."""
        return self.extras.get('workflow_control_result')
