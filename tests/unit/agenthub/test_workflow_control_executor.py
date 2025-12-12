"""Tests for workflow_control tool execution in CodeActAgent."""

import json
from unittest.mock import MagicMock

from litellm import ModelResponse

from openhands.agenthub.codeact_agent.codeact_agent import CodeActAgent
from openhands.controller.state.state import State
from openhands.core.config import AgentConfig, LLMConfig
from openhands.events.event import EventSource
from openhands.events.observation import Observation
from openhands.llm.llm_registry import LLMRegistry


def create_workflow_control_response(
    action: str, message: str, **kwargs
) -> ModelResponse:
    """Helper function to create a mock response with workflow_control tool call."""
    arguments = {'action': action, 'message': message}
    arguments.update(kwargs)

    return ModelResponse(
        id='mock-id',
        choices=[
            {
                'message': {
                    'tool_calls': [
                        {
                            'function': {
                                'name': 'workflow_control',
                                'arguments': json.dumps(arguments),
                            },
                            'id': 'mock-tool-call-id',
                            'type': 'function',
                        }
                    ],
                    'content': 'Workflow action',
                    'role': 'assistant',
                },
                'index': 0,
                'finish_reason': 'tool_calls',
            }
        ],
    )


class TestWorkflowControlExecutor:
    """Test workflow_control tool execution."""

    def test_workflow_control_complete_execution(self):
        """Test executing workflow_control with 'complete' action."""
        # Setup agent with workflow mode
        config = AgentConfig()
        config.workflow_mode = True

        # Setup LLM registry and mock LLM
        llm_registry = MagicMock(spec=LLMRegistry)
        llm_mock = MagicMock()
        llm_mock.config = LLMConfig(model='gpt-4')
        llm_mock.is_caching_prompt_active = MagicMock(return_value=False)
        llm_mock.vision_is_active = MagicMock(return_value=False)

        llm_registry.get_llm.return_value = llm_mock

        agent = CodeActAgent(config=config, llm_registry=llm_registry)

        # Mock LLM response with workflow_control tool call
        # Must mock after agent initialization
        mock_response = create_workflow_control_response('complete', 'Phase done')
        agent.llm.completion = MagicMock(return_value=mock_response)

        state = State()
        state.history = []

        # Add a mock initial user message to state
        from openhands.events.action import MessageAction

        initial_message = MessageAction(content='Start workflow')
        initial_message._source = EventSource.USER
        state.history.append(initial_message)

        result = agent.step(state)

        # Check observation contains workflow_control result
        assert isinstance(result, Observation)
        assert result.is_workflow_control()

        wf_result = result.get_workflow_control_result()
        assert wf_result['action'] == 'complete'
        assert wf_result['message'] == 'Phase done'
        assert wf_result['next_phase'] is None
        assert wf_result['error'] is None

    def test_workflow_control_human_input_execution(self):
        """Test executing workflow_control with 'human_input' action."""
        config = AgentConfig()
        config.workflow_mode = True

        # Setup LLM registry and mock LLM
        llm_registry = MagicMock(spec=LLMRegistry)
        llm_mock = MagicMock()
        llm_mock.config = LLMConfig(model='gpt-4')
        llm_mock.is_caching_prompt_active = MagicMock(return_value=False)
        llm_mock.vision_is_active = MagicMock(return_value=False)

        llm_registry.get_llm.return_value = llm_mock

        agent = CodeActAgent(config=config, llm_registry=llm_registry)

        # Mock LLM response with workflow_control tool call for human input
        # Must mock after agent initialization
        mock_response = create_workflow_control_response(
            'human_input', 'Need clarification'
        )
        agent.llm.completion = MagicMock(return_value=mock_response)

        state = State()
        state.history = []

        # Add a mock initial user message to state
        from openhands.events.action import MessageAction

        initial_message = MessageAction(content='Start workflow')
        initial_message._source = EventSource.USER
        state.history.append(initial_message)

        result = agent.step(state)

        # Check observation
        assert isinstance(result, Observation)
        assert result.is_workflow_control()

        wf_result = result.get_workflow_control_result()
        assert wf_result['action'] == 'human_input'
        assert wf_result['message'] == 'Need clarification'

    def test_workflow_control_fail_execution(self):
        """Test executing workflow_control with 'fail' action."""
        config = AgentConfig()
        config.workflow_mode = True

        # Setup LLM registry and mock LLM
        llm_registry = MagicMock(spec=LLMRegistry)
        llm_mock = MagicMock()
        llm_mock.config = LLMConfig(model='gpt-4')
        llm_mock.is_caching_prompt_active = MagicMock(return_value=False)
        llm_mock.vision_is_active = MagicMock(return_value=False)

        llm_registry.get_llm.return_value = llm_mock

        agent = CodeActAgent(config=config, llm_registry=llm_registry)

        # Mock LLM response with workflow_control tool call for failure
        # Must mock after agent initialization
        mock_response = create_workflow_control_response(
            'fail', 'Cannot proceed', error_details='Missing dependencies'
        )
        agent.llm.completion = MagicMock(return_value=mock_response)

        state = State()
        state.history = []

        # Add a mock initial user message to state
        from openhands.events.action import MessageAction

        initial_message = MessageAction(content='Start workflow')
        initial_message._source = EventSource.USER
        state.history.append(initial_message)

        result = agent.step(state)

        # Check observation
        assert isinstance(result, Observation)
        assert result.is_workflow_control()

        wf_result = result.get_workflow_control_result()
        assert wf_result['action'] == 'fail'
        assert wf_result['message'] == 'Cannot proceed'
        assert wf_result['error'] == 'Missing dependencies'
