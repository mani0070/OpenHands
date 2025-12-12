"""Workflow control observation for multi-agent orchestration."""

from dataclasses import dataclass
from typing import Literal

from openhands.core.schema import ObservationType
from openhands.events.observation.observation import Observation


@dataclass
class WorkflowControlObservation(Observation):
    """Observation representing the result of a workflow control action.

    This observation is returned when an agent calls the workflow_control tool
    to signal phase completion, request input, or fail a phase.

    Attributes:
        workflow_action: The type of workflow action performed
        workflow_message: Context message for the action
        next_phase: Optional override for next phase
        error_details: Optional error details for failures
        observation: The observation type
    """

    workflow_action: Literal['complete', 'fail', 'human_input'] = 'complete'
    workflow_message: str = ''
    next_phase: str | None = None
    error_details: str | None = None
    observation: str = ObservationType.WORKFLOW_CONTROL

    def __post_init__(self):
        """Ensure workflow_control_result is in extras for controller detection."""
        if 'workflow_control_result' not in self.extras:
            self.extras['workflow_control_result'] = {
                'action': self.workflow_action,
                'message': self.workflow_message,
                'next_phase': self.next_phase,
                'error': self.error_details,
            }

    @property
    def message(self) -> str:
        return f'Workflow {self.workflow_action}: {self.workflow_message}'
