"""Simplified E2E smoke tests for workflow control system.

These tests validate the core integration points without full agent execution:
1. Tool registration works with workflow_mode=True
2. Workflow control observations trigger phase transitions
3. UI messages are emitted correctly
4. Sequential transitions work
"""

from unittest.mock import MagicMock

import pytest
import yaml

from openhands.agenthub.codeact_agent.codeact_agent import CodeActAgent
from openhands.controller.langgraph_controller import LangGraphController
from openhands.core.config import AgentConfig, LLMConfig
from openhands.core.config.openhands_config import OpenHandsConfig
from openhands.core.schema.agent import AgentState
from openhands.events.action import MessageAction
from openhands.events.observation import Observation
from openhands.events.stream import EventStream
from openhands.llm.llm_registry import LLMRegistry
from openhands.storage import get_file_store


class TestWorkflowControlE2ESmoke:
    """Simplified smoke tests for workflow control integration."""

    @pytest.fixture
    def simple_workflow(self):
        """Create a simple 2-phase workflow."""
        return {
            'name': 'Simple Test Workflow',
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
    def workflow_file(self, simple_workflow, tmp_path):
        """Create temporary workflow YAML file."""
        workflow_path = tmp_path / 'smoke_test_workflow.yaml'
        with open(workflow_path, 'w') as f:
            yaml.dump(simple_workflow, f)
        return str(workflow_path)

    @pytest.fixture
    def event_stream(self):
        """Create event stream."""
        file_store = get_file_store('memory', None)
        return EventStream('smoke_test', file_store)

    @pytest.fixture
    def llm_registry(self):
        """Create LLM registry."""
        config = OpenHandsConfig()
        config.set_llm_config(LLMConfig(model='gpt-4o-mini', api_key='test-key'))
        return LLMRegistry(config=config)

    @pytest.fixture
    def agent_config(self):
        """Create agent config with workflow_mode enabled."""
        return AgentConfig(workflow_mode=True)

    @pytest.fixture
    def conversation_stats(self):
        """Create mock conversation stats."""
        return MagicMock()

    def test_workflow_control_tool_registered(
        self,
        workflow_file,
        event_stream,
        llm_registry,
        agent_config,
        conversation_stats,
    ):
        """Test: workflow_control tool is registered when workflow_mode=True."""
        agent = CodeActAgent(config=agent_config, llm_registry=llm_registry)

        controller = LangGraphController(
            workflow_path=workflow_file,
            agent=agent,
            sid='smoke_registration',
            event_stream=event_stream,
            conversation_stats=conversation_stats,
        )

        # Get tools for planning phase
        tools = controller._get_tools_for_phase('planning')
        tool_names = [t.get('function', {}).get('name') for t in tools]

        # Verify workflow_control is registered
        assert 'workflow_control' in tool_names, (
            'workflow_control tool not found in tools list'
        )

        # Verify tool has correct structure
        workflow_tool = next(
            t for t in tools if t.get('function', {}).get('name') == 'workflow_control'
        )
        assert 'function' in workflow_tool
        assert 'parameters' in workflow_tool['function']
        assert 'action' in workflow_tool['function']['parameters']['properties']

    def test_observation_triggers_transition(
        self,
        workflow_file,
        event_stream,
        llm_registry,
        agent_config,
        conversation_stats,
    ):
        """Test: workflow_control observation triggers phase transition."""
        agent = CodeActAgent(config=agent_config, llm_registry=llm_registry)

        controller = LangGraphController(
            workflow_path=workflow_file,
            agent=agent,
            sid='smoke_transition',
            event_stream=event_stream,
            conversation_stats=conversation_stats,
        )

        # Verify initial state
        assert controller.current_workflow_state == 'planning'
        assert len(controller.completed_states) == 0

        # Create workflow_control observation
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

        # Handle observation
        transitioned = controller._handle_workflow_control(obs)

        # Verify transition occurred
        assert transitioned is True, 'Transition did not occur'
        assert controller.current_workflow_state == 'coding', (
            f"Expected 'coding', got '{controller.current_workflow_state}'"
        )
        assert 'planning' in controller.completed_states, (
            'Planning not in completed_states'
        )
        assert controller.workflow_memory.get('planning_complete') is True, (
            'planning_complete flag not set'
        )

    def test_human_input_sets_flag(
        self,
        workflow_file,
        event_stream,
        llm_registry,
        agent_config,
        conversation_stats,
    ):
        """Test: human_input action sets needs_input flag without transition."""
        agent = CodeActAgent(config=agent_config, llm_registry=llm_registry)

        controller = LangGraphController(
            workflow_path=workflow_file,
            agent=agent,
            sid='smoke_input',
            event_stream=event_stream,
            conversation_stats=conversation_stats,
        )

        initial_state = controller.current_workflow_state

        # Create human_input observation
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

        # Verify NO transition (state unchanged)
        assert controller.current_workflow_state == initial_state
        assert controller.workflow_memory.get('needs_input') is True

    def test_fail_action_sets_flag(
        self,
        workflow_file,
        event_stream,
        llm_registry,
        agent_config,
        conversation_stats,
    ):
        """Test: fail action sets phase_failed flag."""
        agent = CodeActAgent(config=agent_config, llm_registry=llm_registry)

        controller = LangGraphController(
            workflow_path=workflow_file,
            agent=agent,
            sid='smoke_fail',
            event_stream=event_stream,
            conversation_stats=conversation_stats,
        )

        # Create fail observation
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

        # Verify failure flag set
        assert controller.workflow_memory.get('planning_failed') is True

    def test_sequential_transitions(
        self,
        workflow_file,
        event_stream,
        llm_registry,
        agent_config,
        conversation_stats,
    ):
        """Test: sequential transitions work correctly (planning -> coding -> end)."""
        agent = CodeActAgent(config=agent_config, llm_registry=llm_registry)

        controller = LangGraphController(
            workflow_path=workflow_file,
            agent=agent,
            sid='smoke_sequential',
            event_stream=event_stream,
            conversation_stats=conversation_stats,
        )

        # Step 1: Complete planning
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

        # Step 2: Complete coding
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

        # Verify workflow finished
        assert controller.state.agent_state == AgentState.FINISHED
        assert len(controller.completed_states) == 2
        assert 'planning' in controller.completed_states
        assert 'coding' in controller.completed_states

    def test_ui_messages_emitted(
        self,
        workflow_file,
        event_stream,
        llm_registry,
        agent_config,
        conversation_stats,
    ):
        """Test: UI messages are emitted for workflow events."""
        agent = CodeActAgent(config=agent_config, llm_registry=llm_registry)

        controller = LangGraphController(
            workflow_path=workflow_file,
            agent=agent,
            sid='smoke_ui',
            event_stream=event_stream,
            conversation_stats=conversation_stats,
        )

        initial_events = list(event_stream.get_events())
        initial_event_count = len(initial_events)

        # Create workflow_control observation
        obs = Observation(
            content='Phase complete',
            extras={
                'workflow_control_result': {
                    'action': 'complete',
                    'message': 'All done',
                    'next_phase': None,
                    'error': None,
                }
            },
        )

        controller._handle_workflow_control(obs)

        # Verify new events were emitted
        final_events = list(event_stream.get_events())
        final_event_count = len(final_events)
        assert final_event_count > initial_event_count, 'No new events emitted'

        # Verify transition message exists
        transition_messages = [
            e
            for e in final_events[initial_event_count:]
            if isinstance(e, MessageAction) and 'Transition' in e.content
        ]
        assert len(transition_messages) > 0, 'No transition message found'

    def test_override_transition(
        self,
        workflow_file,
        event_stream,
        llm_registry,
        agent_config,
        conversation_stats,
    ):
        """Test: next_phase override enables direct transitions."""
        agent = CodeActAgent(config=agent_config, llm_registry=llm_registry)

        controller = LangGraphController(
            workflow_path=workflow_file,
            agent=agent,
            sid='smoke_override',
            event_stream=event_stream,
            conversation_stats=conversation_stats,
        )

        # Create observation with next_phase override
        obs = Observation(
            content='Emergency skip',
            extras={
                'workflow_control_result': {
                    'action': 'complete',
                    'message': 'Skipping to coding',
                    'next_phase': 'coding',  # Override
                    'error': None,
                }
            },
        )

        controller._handle_workflow_control(obs)

        # Verify direct transition to override phase
        assert controller.current_workflow_state == 'coding'
        assert 'planning' in controller.completed_states
