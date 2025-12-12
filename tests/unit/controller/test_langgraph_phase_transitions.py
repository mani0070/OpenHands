"""Tests for phase transitions in LangGraphController."""

from unittest.mock import MagicMock

import pytest
import yaml

from openhands.controller.langgraph_controller import LangGraphController
from openhands.core.schema.agent import AgentState
from openhands.events.observation import Observation


class TestLangGraphPhaseTransitions:
    """Test workflow control-triggered phase transitions."""

    @pytest.fixture
    def sample_workflow(self):
        """Simple workflow for testing."""
        return {
            'name': 'Test Workflow',
            'agents': [
                {
                    'name': 'planner',
                    'role': 'Planner',
                    'tools': ['think', 'workflow_control'],
                },
                {
                    'name': 'coder',
                    'role': 'Coder',
                    'tools': ['execute_bash', 'workflow_control'],
                },
            ],
            'workflow': {
                'start': 'planning',
                'states': {
                    'planning': {
                        'agent': 'planner',
                        'transitions': [
                            {'condition': 'planning_complete', 'next': 'coding'}
                        ],
                    },
                    'coding': {
                        'agent': 'coder',
                        'transitions': [
                            {'condition': 'coding_complete', 'next': 'end'}
                        ],
                    },
                },
            },
        }

    @pytest.fixture
    def controller(self, sample_workflow, tmp_path):
        """Create controller with mocked dependencies."""
        workflow_file = tmp_path / 'test_workflow.yaml'
        with open(workflow_file, 'w') as f:
            yaml.dump(sample_workflow, f)

        # Mock agent
        mock_agent = MagicMock()
        mock_agent.config = MagicMock()
        mock_agent.config.workflow_mode = True
        mock_agent.prompt_manager = MagicMock()
        mock_agent.tools = []

        # Mock event stream
        event_stream = MagicMock()
        event_stream.get_latest_event_id = MagicMock(return_value=0)
        event_stream.add_event = MagicMock()

        # Mock conversation stats
        conversation_stats = MagicMock()

        controller = LangGraphController(
            workflow_path=str(workflow_file),
            agent=mock_agent,
            sid='test',
            event_stream=event_stream,
            conversation_stats=conversation_stats,
        )

        return controller

    def test_complete_action_triggers_transition(self, controller):
        """Test that 'complete' action triggers phase transition."""
        # Create workflow control observation
        obs = Observation(
            content='Phase complete',
            extras={
                'workflow_control_result': {
                    'action': 'complete',
                    'message': 'Planning finished',
                    'next_phase': None,
                    'error': None,
                }
            },
        )

        initial_phase = controller.current_workflow_state
        assert initial_phase == 'planning'

        # Handle workflow control
        transitioned = controller._handle_workflow_control(obs)

        assert transitioned is True
        assert controller.current_workflow_state == 'coding'
        assert 'planning' in controller.completed_states
        assert controller.workflow_memory.get('planning_complete') is True

    def test_complete_with_override_transitions_directly(self, controller):
        """Test that next_phase override works."""
        obs = Observation(
            content='Phase complete',
            extras={
                'workflow_control_result': {
                    'action': 'complete',
                    'message': 'Emergency override',
                    'next_phase': 'coding',
                    'error': None,
                }
            },
        )

        initial_phase = controller.current_workflow_state
        assert initial_phase == 'planning'

        transitioned = controller._handle_workflow_control(obs)

        assert transitioned is True
        assert controller.current_workflow_state == 'coding'
        assert 'planning' in controller.completed_states

    def test_human_input_sets_flag(self, controller):
        """Test that 'human_input' action sets workflow flag."""
        obs = Observation(
            content='Need input',
            extras={
                'workflow_control_result': {
                    'action': 'human_input',
                    'message': 'Which database?',
                    'next_phase': None,
                    'error': None,
                }
            },
        )

        controller._handle_workflow_control(obs)

        assert controller.workflow_memory.get('needs_input') is True

        # Check that message was emitted to event stream
        controller.event_stream.add_event.assert_called()
        call_args = controller.event_stream.add_event.call_args[0]
        message_content = call_args[0].content
        assert 'Human Input Needed' in message_content
        assert 'Which database?' in message_content

    def test_fail_action_sets_failed_flag(self, controller):
        """Test that 'fail' action marks phase as failed."""
        obs = Observation(
            content='Phase failed',
            extras={
                'workflow_control_result': {
                    'action': 'fail',
                    'message': 'Build error',
                    'next_phase': None,
                    'error': 'CompileError',
                }
            },
        )

        controller._handle_workflow_control(obs)

        assert controller.workflow_memory.get('planning_failed') is True

        # Check that failure message was emitted
        controller.event_stream.add_event.assert_called()
        call_args = controller.event_stream.add_event.call_args[0]
        message_content = call_args[0].content
        assert 'Phase Failed' in message_content
        assert 'Build error' in message_content
        assert 'CompileError' in message_content

    def test_non_workflow_control_observation_returns_false(self, controller):
        """Test that regular observations don't trigger workflow control."""
        obs = Observation(content='Regular observation')

        transitioned = controller._handle_workflow_control(obs)

        assert transitioned is False
        assert controller.current_workflow_state == 'planning'

    def test_transition_to_state_emits_message(self, controller):
        """Test that direct state transition emits UI message."""
        controller._transition_to_state('coding')

        assert controller.current_workflow_state == 'coding'
        assert 'planning' in controller.completed_states

        # Check that transition message was emitted
        controller.event_stream.add_event.assert_called()
        call_args = controller.event_stream.add_event.call_args[0]
        message_content = call_args[0].content
        assert 'Phase Transition' in message_content
        assert 'coding' in message_content

    def test_complete_from_coding_to_end(self, controller):
        """Test completing the final phase."""
        # First transition to coding
        controller._transition_to_state('coding')

        # Create completion observation for coding phase
        obs = Observation(
            content='Coding complete',
            extras={
                'workflow_control_result': {
                    'action': 'complete',
                    'message': 'Implementation done',
                    'next_phase': None,
                    'error': None,
                }
            },
        )

        controller._handle_workflow_control(obs)

        # Should mark coding as complete and transition to end
        assert controller.workflow_memory.get('coding_complete') is True
        # After transitioning to 'end', agent state should be FINISHED
        assert controller.state.agent_state == AgentState.FINISHED

    def test_sequential_phase_transitions(self, controller):
        """Test multiple sequential phase transitions."""
        # Complete planning phase
        obs1 = Observation(
            content='Planning done',
            extras={
                'workflow_control_result': {
                    'action': 'complete',
                    'message': 'Requirements gathered',
                    'next_phase': None,
                    'error': None,
                }
            },
        )

        controller._handle_workflow_control(obs1)
        assert controller.current_workflow_state == 'coding'
        assert len(controller.completed_states) == 1

        # Complete coding phase
        obs2 = Observation(
            content='Coding done',
            extras={
                'workflow_control_result': {
                    'action': 'complete',
                    'message': 'Code written',
                    'next_phase': None,
                    'error': None,
                }
            },
        )

        controller._handle_workflow_control(obs2)
        assert len(controller.completed_states) == 2
        assert controller.state.agent_state == AgentState.FINISHED
