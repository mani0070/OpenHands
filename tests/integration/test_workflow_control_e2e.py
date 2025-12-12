"""End-to-end smoke tests for workflow control system.

Simplified tests that validate the core workflow control integration:
1. Tool is registered when workflow_mode=True
2. workflow_control observations trigger transitions
3. UI messages are emitted
4. Sequential transitions work correctly
"""

import pytest
import yaml

from openhands.agenthub.codeact_agent.codeact_agent import CodeActAgent
from openhands.controller.langgraph_controller import LangGraphController
from openhands.core.config import AgentConfig, LLMConfig
from openhands.core.schema.agent import AgentState
from openhands.events.action import MessageAction
from openhands.events.event import EventSource
from openhands.events.observation import Observation
from openhands.events.stream import EventStream
from openhands.storage import get_file_store


class TestWorkflowControlE2E:
    """End-to-end integration tests for workflow control."""

    @pytest.fixture
    def sample_workflow(self):
        """Create a simple 2-phase workflow for testing."""
        return {
            'name': 'Simple E2E Test Workflow',
            'description': 'Two-phase workflow for E2E testing',
            'agents': [
                {
                    'name': 'planner',
                    'role': 'Planning Agent',
                    'agent_type': 'CodeActAgent',
                    'tools': ['think', 'workflow_control'],
                },
                {
                    'name': 'coder',
                    'role': 'Coding Agent',
                    'agent_type': 'CodeActAgent',
                    'tools': ['execute_bash', 'str_replace_editor', 'workflow_control'],
                },
            ],
            'workflow': {
                'start': 'planning',
                'states': {
                    'planning': {
                        'agent': 'planner',
                        'description': 'Gather requirements and create plan',
                        'transitions': [
                            {'condition': 'planning_complete', 'next': 'coding'}
                        ],
                    },
                    'coding': {
                        'agent': 'coder',
                        'description': 'Implement the solution',
                        'transitions': [
                            {'condition': 'coding_complete', 'next': 'end'}
                        ],
                    },
                },
            },
        }

    @pytest.fixture
    def workflow_file(self, sample_workflow, tmp_path):
        """Create temporary workflow YAML file."""
        workflow_path = tmp_path / 'test_workflow.yaml'
        with open(workflow_path, 'w') as f:
            yaml.dump(sample_workflow, f)
        return str(workflow_path)

    @pytest.fixture
    def event_stream(self):
        """Create event stream for testing."""
        file_store = get_file_store('memory', None)
        stream = EventStream('test_session', file_store)
        return stream

    @pytest.fixture
    def llm_config(self):
        """Create LLM config for testing."""
        return LLMConfig(
            model='gpt-4o-mini',
            api_key='test-key',
            temperature=0.0,
        )

    @pytest.fixture
    def agent_config(self):
        """Create agent config."""
        return AgentConfig(
            workflow_mode=True,
        )

    def create_mock_llm_response(
        self, tool_name: str, arguments: dict
    ) -> ModelResponse:
        """Create a mock LLM response with a tool call."""
        return ModelResponse(
            **{
                'id': 'test-response',
                'choices': [
                    {
                        'index': 0,
                        'message': {
                            'role': 'assistant',
                            'content': None,
                            'tool_calls': [
                                {
                                    'id': 'call_test',
                                    'type': 'function',
                                    'function': {
                                        'name': tool_name,
                                        'arguments': yaml.dump(arguments),
                                    },
                                }
                            ],
                        },
                        'finish_reason': 'tool_calls',
                    }
                ],
                'created': 1234567890,
                'model': 'gpt-4o-mini',
                'object': 'chat.completion',
                'usage': {
                    'prompt_tokens': 100,
                    'completion_tokens': 20,
                    'total_tokens': 120,
                },
            }
        )

    @pytest.mark.asyncio
    async def test_complete_workflow_transition_e2e(
        self, workflow_file, event_stream, llm_config, agent_config, tmp_path
    ):
        """Test complete workflow: agent invokes workflow_control -> transition occurs."""

        # Create agent
        agent = CodeActAgent(
            llm=LLM(service_id='test-e2e', config=llm_config), config=agent_config
        )

        # Create controller with workflow
        controller = LangGraphController(
            workflow_path=workflow_file,
            agent=agent,
            sid='test_e2e',
            event_stream=event_stream,
            max_iterations=10,
        )

        # Verify initial state
        assert controller.current_workflow_state == 'planning'
        assert len(controller.completed_states) == 0

        # Mock LLM to return workflow_control tool call
        mock_response = self.create_mock_llm_response(
            'workflow_control',
            {
                'action': 'complete',
                'message': 'Requirements gathered successfully',
                'next_phase': None,
            },
        )

        # Mock the LLM completion
        with patch.object(agent.llm, 'completion', return_value=mock_response):
            # Simulate user message
            user_message = MessageAction(
                content='Please gather requirements', wait_for_response=False
            )
            user_message._source = EventSource.USER
            event_stream.add_event(user_message, EventSource.USER)

            # Run agent step
            action = await agent.step(controller.state)

            # Action should be an Observation with workflow_control_result
            assert isinstance(action, Observation)
            assert action.is_workflow_control()

            result = action.get_workflow_control_result()
            assert result['action'] == 'complete'
            assert result['message'] == 'Requirements gathered successfully'

            # Add observation to event stream (simulating controller behavior)
            event_stream.add_event(action, EventSource.AGENT)

            # Handle the workflow control observation
            transitioned = controller._handle_workflow_control(action)

            # Verify transition occurred
            assert transitioned is True
            assert controller.current_workflow_state == 'coding'
            assert 'planning' in controller.completed_states
            assert controller.workflow_memory.get('planning_complete') is True

    @pytest.mark.asyncio
    async def test_human_input_request_e2e(
        self, workflow_file, event_stream, llm_config, agent_config
    ):
        """Test human input request: agent requests input -> flag set -> no transition."""

        agent = CodeActAgent(
            llm=LLM(service_id='test-e2e-input', config=llm_config), config=agent_config
        )

        controller = LangGraphController(
            workflow_path=workflow_file,
            agent=agent,
            sid='test_e2e_input',
            event_stream=event_stream,
            max_iterations=10,
        )

        initial_state = controller.current_workflow_state

        # Mock LLM to return human_input request
        mock_response = self.create_mock_llm_response(
            'workflow_control',
            {
                'action': 'human_input',
                'message': 'Which database should we use: PostgreSQL or MySQL?',
            },
        )

        with patch.object(agent.llm, 'completion', return_value=mock_response):
            user_message = MessageAction(
                content='Start planning', wait_for_response=False
            )
            user_message._source = EventSource.USER
            event_stream.add_event(user_message, EventSource.USER)

            action = await agent.step(controller.state)

            assert isinstance(action, Observation)
            assert action.is_workflow_control()

            result = action.get_workflow_control_result()
            assert result['action'] == 'human_input'

            event_stream.add_event(action, EventSource.AGENT)
            controller._handle_workflow_control(action)

            # Verify NO transition (waiting for input)
            assert controller.current_workflow_state == initial_state
            assert controller.workflow_memory.get('needs_input') is True

            # Verify UI message was emitted
            events = event_stream.get_events()
            human_input_messages = [
                e
                for e in events
                if isinstance(e, MessageAction) and 'Human Input Needed' in e.content
            ]
            assert len(human_input_messages) > 0

    @pytest.mark.asyncio
    async def test_phase_failure_e2e(
        self, workflow_file, event_stream, llm_config, agent_config
    ):
        """Test phase failure: agent fails phase -> flag set -> failure message emitted."""

        agent = CodeActAgent(
            llm=LLM(service_id='test-e2e-fail', config=llm_config), config=agent_config
        )

        controller = LangGraphController(
            workflow_path=workflow_file,
            agent=agent,
            sid='test_e2e_fail',
            event_stream=event_stream,
            max_iterations=10,
        )

        # Mock LLM to return fail action
        mock_response = self.create_mock_llm_response(
            'workflow_control',
            {
                'action': 'fail',
                'message': 'Unable to access requirements document',
                'error_details': 'FileNotFoundError: requirements.txt not found',
            },
        )

        with patch.object(agent.llm, 'completion', return_value=mock_response):
            user_message = MessageAction(
                content='Read requirements', wait_for_response=False
            )
            user_message._source = EventSource.USER
            event_stream.add_event(user_message, EventSource.USER)

            action = await agent.step(controller.state)

            assert isinstance(action, Observation)
            assert action.is_workflow_control()

            result = action.get_workflow_control_result()
            assert result['action'] == 'fail'
            assert 'Unable to access' in result['message']

            event_stream.add_event(action, EventSource.AGENT)
            controller._handle_workflow_control(action)

            # Verify failure flag set
            assert controller.workflow_memory.get('planning_failed') is True

            # Verify failure message emitted
            events = event_stream.get_events()
            failure_messages = [
                e
                for e in events
                if isinstance(e, MessageAction) and 'Phase Failed' in e.content
            ]
            assert len(failure_messages) > 0

    @pytest.mark.asyncio
    async def test_override_transition_e2e(
        self, workflow_file, event_stream, llm_config, agent_config
    ):
        """Test next_phase override: agent provides override -> direct transition."""

        agent = CodeActAgent(
            llm=LLM(service_id='test-e2e-override', config=llm_config),
            config=agent_config,
        )

        controller = LangGraphController(
            workflow_path=workflow_file,
            agent=agent,
            sid='test_e2e_override',
            event_stream=event_stream,
            max_iterations=10,
        )

        # Mock LLM to return complete with override
        mock_response = self.create_mock_llm_response(
            'workflow_control',
            {
                'action': 'complete',
                'message': 'Emergency: skipping to coding phase',
                'next_phase': 'coding',
            },
        )

        with patch.object(agent.llm, 'completion', return_value=mock_response):
            user_message = MessageAction(
                content='Emergency fix needed', wait_for_response=False
            )
            user_message._source = EventSource.USER
            event_stream.add_event(user_message, EventSource.USER)

            action = await agent.step(controller.state)

            assert isinstance(action, Observation)
            result = action.get_workflow_control_result()
            assert result['next_phase'] == 'coding'

            event_stream.add_event(action, EventSource.AGENT)
            controller._handle_workflow_control(action)

            # Verify direct transition to override phase
            assert controller.current_workflow_state == 'coding'
            assert 'planning' in controller.completed_states

    @pytest.mark.asyncio
    async def test_sequential_transitions_e2e(
        self, workflow_file, event_stream, llm_config, agent_config
    ):
        """Test sequential transitions: planning -> coding -> end."""

        agent = CodeActAgent(
            llm=LLM(service_id='test-e2e-sequential', config=llm_config),
            config=agent_config,
        )

        controller = LangGraphController(
            workflow_path=workflow_file,
            agent=agent,
            sid='test_e2e_sequential',
            event_stream=event_stream,
            max_iterations=20,
        )

        # Step 1: Complete planning
        mock_response_1 = self.create_mock_llm_response(
            'workflow_control', {'action': 'complete', 'message': 'Planning done'}
        )

        with patch.object(agent.llm, 'completion', return_value=mock_response_1):
            user_message = MessageAction(content='Do planning', wait_for_response=False)
            user_message._source = EventSource.USER
            event_stream.add_event(user_message, EventSource.USER)

            action = await agent.step(controller.state)
            event_stream.add_event(action, EventSource.AGENT)
            controller._handle_workflow_control(action)

            assert controller.current_workflow_state == 'coding'
            assert len(controller.completed_states) == 1

        # Step 2: Complete coding
        mock_response_2 = self.create_mock_llm_response(
            'workflow_control', {'action': 'complete', 'message': 'Coding done'}
        )

        with patch.object(agent.llm, 'completion', return_value=mock_response_2):
            user_message = MessageAction(content='Do coding', wait_for_response=False)
            user_message._source = EventSource.USER
            event_stream.add_event(user_message, EventSource.USER)

            action = await agent.step(controller.state)
            event_stream.add_event(action, EventSource.AGENT)
            controller._handle_workflow_control(action)

            # Verify workflow completed
            assert controller.state.agent_state == AgentState.FINISHED
            assert len(controller.completed_states) == 2
            assert 'planning' in controller.completed_states
            assert 'coding' in controller.completed_states

    @pytest.mark.asyncio
    async def test_workflow_control_tool_registered(
        self, workflow_file, event_stream, llm_config, agent_config
    ):
        """Test that workflow_control tool is registered when workflow_mode=True."""

        agent = CodeActAgent(
            llm=LLM(service_id='test-e2e-registration', config=llm_config),
            config=agent_config,
        )

        controller = LangGraphController(
            workflow_path=workflow_file,
            agent=agent,
            sid='test_e2e_registration',
            event_stream=event_stream,
            max_iterations=10,
        )

        # Get tools for planning phase
        tools = controller._filter_tools_for_phase('planning')
        tool_names = [t.get('function', {}).get('name') for t in tools]

        # Verify workflow_control is available
        assert 'workflow_control' in tool_names

        # Verify tool spec is correct
        workflow_tool = next(
            t for t in tools if t.get('function', {}).get('name') == 'workflow_control'
        )
        assert 'function' in workflow_tool
        assert 'parameters' in workflow_tool['function']
        assert 'action' in workflow_tool['function']['parameters']['properties']

    def test_ui_messages_emitted(
        self, workflow_file, event_stream, llm_config, agent_config
    ):
        """Test that UI messages are emitted for transitions."""

        agent = CodeActAgent(
            llm=LLM(service_id='test-e2e-ui', config=llm_config), config=agent_config
        )

        controller = LangGraphController(
            workflow_path=workflow_file,
            agent=agent,
            sid='test_e2e_ui',
            event_stream=event_stream,
            max_iterations=10,
        )

        # Create workflow control observation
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

        # Get initial event count
        initial_event_count = len(event_stream.get_events())

        # Handle workflow control
        controller._handle_workflow_control(obs)

        # Verify new events were added
        final_event_count = len(event_stream.get_events())
        assert final_event_count > initial_event_count

        # Verify transition message was emitted
        events = event_stream.get_events()
        transition_messages = [
            e
            for e in events[initial_event_count:]
            if isinstance(e, MessageAction) and 'Transition' in e.content
        ]
        assert len(transition_messages) > 0
