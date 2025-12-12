"""Tests for workflow control tool."""

import pytest

from openhands.agenthub.codeact_agent.tools.workflow_control import (
    WORKFLOW_CONTROL_SPEC,
    fail_phase,
    mark_phase_complete,
    request_human_input,
    workflow_control,
)


class TestWorkflowControlFunctions:
    """Test individual workflow control functions."""

    def test_mark_phase_complete_basic(self):
        """Test marking phase complete with summary only."""
        result = mark_phase_complete('Planning finished')

        assert result.action == 'complete'
        assert result.message == 'Planning finished'
        assert result.next_phase is None
        assert result.error is None

    def test_mark_phase_complete_with_override(self):
        """Test marking phase complete with next phase override."""
        result = mark_phase_complete('Emergency fix needed', next_phase='hotfix')

        assert result.action == 'complete'
        assert result.next_phase == 'hotfix'

    def test_request_human_input(self):
        """Test requesting human input."""
        result = request_human_input('Which database?')

        assert result.action == 'human_input'
        assert result.message == 'Which database?'

    def test_fail_phase_basic(self):
        """Test failing phase with reason only."""
        result = fail_phase('Missing dependencies')

        assert result.action == 'fail'
        assert result.message == 'Missing dependencies'
        assert result.error is None

    def test_fail_phase_with_details(self):
        """Test failing phase with error details."""
        result = fail_phase(
            'Build failed', error_details='CompileError: missing import'
        )

        assert result.action == 'fail'
        assert result.message == 'Build failed'
        assert result.error == 'CompileError: missing import'


class TestWorkflowControlDispatcher:
    """Test the main workflow_control dispatcher."""

    def test_dispatch_complete(self):
        """Test dispatching complete action."""
        result = workflow_control('complete', 'Done')

        assert result.action == 'complete'
        assert result.message == 'Done'

    def test_dispatch_fail(self):
        """Test dispatching fail action."""
        result = workflow_control('fail', 'Error', error_details='Details')

        assert result.action == 'fail'
        assert result.error == 'Details'

    def test_dispatch_human_input(self):
        """Test dispatching human_input action."""
        result = workflow_control('human_input', 'Question?')

        assert result.action == 'human_input'
        assert result.message == 'Question?'

    def test_dispatch_invalid_action(self):
        """Test dispatching invalid action raises error."""
        with pytest.raises(ValueError, match='Unknown workflow action'):
            workflow_control('invalid_action', 'Test')


class TestWorkflowControlSpec:
    """Test the tool specification."""

    def test_spec_structure(self):
        """Test the tool spec has required fields."""
        assert 'name' in WORKFLOW_CONTROL_SPEC
        assert 'description' in WORKFLOW_CONTROL_SPEC
        assert 'parameters' in WORKFLOW_CONTROL_SPEC
        assert WORKFLOW_CONTROL_SPEC['name'] == 'workflow_control'

    def test_spec_parameters(self):
        """Test the parameter schema."""
        params = WORKFLOW_CONTROL_SPEC['parameters']
        props = params['properties']

        # Required parameters
        assert 'action' in props
        assert 'message' in props
        assert params['required'] == ['action', 'message']

        # Optional parameters
        assert 'next_phase' in props
        assert 'error_details' in props

        # Action enum
        assert props['action']['enum'] == ['complete', 'fail', 'human_input']
