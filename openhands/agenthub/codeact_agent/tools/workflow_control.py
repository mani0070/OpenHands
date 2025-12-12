"""Workflow control tool for multi-agent orchestration.

This tool allows agents to signal phase completion, request human input,
or fail a phase in multi-agent workflows managed by LangGraphController.
"""

import dataclasses
from typing import Literal

from openhands.core.logger import openhands_logger as logger


@dataclasses.dataclass
class WorkflowControlResult:
    """Result from a workflow control action."""

    action: Literal['complete', 'fail', 'human_input']
    message: str
    next_phase: str | None = None
    error: str | None = None


def mark_phase_complete(
    summary: str, next_phase: str | None = None
) -> WorkflowControlResult:
    """Mark the current workflow phase as complete.

    Args:
        summary: Brief summary of what was accomplished in this phase
        next_phase: Optional override for next phase (default: follows workflow)

    Returns:
        WorkflowControlResult indicating success

    Example:
        # At end of planning phase
        mark_phase_complete(
            summary="Created detailed implementation plan with 5 tasks",
            next_phase=None  # Follow workflow definition
        )
    """
    logger.info(
        f'[WorkflowControl] Phase marked complete: {summary}',
        extra={'next_phase': next_phase},
    )

    return WorkflowControlResult(
        action='complete', message=summary, next_phase=next_phase
    )


def request_human_input(question: str) -> WorkflowControlResult:
    """Request human intervention in the workflow.

    Args:
        question: The question or clarification needed from the user

    Returns:
        WorkflowControlResult indicating human input needed

    Example:
        request_human_input(
            "Should I use REST API or GraphQL for the backend?"
        )
    """
    logger.info(f'[WorkflowControl] Human input requested: {question}')

    return WorkflowControlResult(action='human_input', message=question)


def fail_phase(reason: str, error_details: str | None = None) -> WorkflowControlResult:
    """Mark the current phase as failed.

    Args:
        reason: Why the phase failed
        error_details: Optional detailed error information

    Returns:
        WorkflowControlResult indicating failure

    Example:
        fail_phase(
            reason="Cannot proceed without database schema",
            error_details="schema.sql file missing from repository"
        )
    """
    logger.warning(
        f'[WorkflowControl] Phase failed: {reason}',
        extra={'error_details': error_details},
    )

    return WorkflowControlResult(action='fail', message=reason, error=error_details)


# Tool specification for LLM - using ChatCompletionToolParam format for consistency
from litellm import ChatCompletionToolParam, ChatCompletionToolParamFunctionChunk

WORKFLOW_CONTROL_SPEC = ChatCompletionToolParam(
    type='function',
    function=ChatCompletionToolParamFunctionChunk(
        name='workflow_control',
        description=(
            'Control multi-agent workflow execution. Use this tool to:\n'
            '- Mark your current phase as complete when finished\n'
            '- Request human input when clarification is needed\n'
            '- Fail the phase if you encounter blocking issues\n\n'
            'This tool is ONLY available in multi-agent workflows.'
        ),
        parameters={
            'type': 'object',
            'properties': {
                'action': {
                    'type': 'string',
                    'enum': ['complete', 'fail', 'human_input'],
                    'description': 'The workflow control action to perform',
                },
                'message': {
                    'type': 'string',
                    'description': (
                        'For complete: Summary of accomplishments\n'
                        'For fail: Reason for failure\n'
                        'For human_input: Question for user'
                    ),
                },
                'next_phase': {
                    'type': 'string',
                    'description': 'Optional: Override next phase (default: follow workflow)',
                },
                'error_details': {
                    'type': 'string',
                    'description': 'Optional: Detailed error info for failures',
                },
            },
            'required': ['action', 'message'],
        },
    ),
)


def workflow_control(
    action: Literal['complete', 'fail', 'human_input'],
    message: str,
    next_phase: str | None = None,
    error_details: str | None = None,
) -> WorkflowControlResult:
    """Execute a workflow control action.

    This is the main entry point called by the LLM via tool invocation.

    Args:
        action: Which action to perform
        message: Context message for the action
        next_phase: Optional phase override
        error_details: Optional error details

    Returns:
        WorkflowControlResult with action outcome
    """
    if action == 'complete':
        return mark_phase_complete(message, next_phase)
    elif action == 'fail':
        return fail_phase(message, error_details)
    elif action == 'human_input':
        return request_human_input(message)
    else:
        raise ValueError(f'Unknown workflow action: {action}')
