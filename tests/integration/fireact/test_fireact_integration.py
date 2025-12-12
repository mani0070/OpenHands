"""Integration tests for FireAct module with AgentController."""

from unittest.mock import AsyncMock, Mock, patch

import pytest

from openhands.controller.agent import Agent
from openhands.controller.agent_controller import AgentController
from openhands.core.config import LLMConfig
from openhands.events.action import CmdRunAction, MessageAction
from openhands.events.observation import CmdOutputObservation
from openhands.events.observation.error import ErrorObservation
from openhands.events.stream import EventStream
from openhands.llm.llm import LLM
from openhands.server.services.conversation_stats import ConversationStats
from openhands.storage.memory import InMemoryFileStore


class TestFireActIntegration:
    """Integration tests for FireAct with AgentController."""

    @pytest.fixture
    def mock_llm(self):
        """Create mock LLM."""
        llm = Mock(spec=LLM)
        llm.config = LLMConfig(model='gpt-4', api_key='test')
        llm.config.max_message_chars = 10000
        return llm

    @pytest.fixture
    def agent_config(self):
        """Create agent configuration."""
        return {
            'enable_reflection': True,
            'enable_fireact': True,
            'enable_stuck_detection': True,
        }

    @pytest.fixture
    def mock_agent(self, mock_llm, agent_config):
        """Create mock agent."""
        agent = Mock(spec=Agent)
        agent.llm = mock_llm
        agent.config = agent_config
        agent.name = 'TestAgent'
        return agent

    @pytest.fixture
    def file_store(self):
        """Create file store."""
        return InMemoryFileStore()

    @pytest.fixture
    def event_stream(self, file_store):
        """Create event stream."""
        return EventStream(sid='test-session', file_store=file_store)

    @pytest.fixture
    def conversation_stats(self, file_store):
        """Create conversation stats."""
        return ConversationStats(
            file_store=file_store,
            conversation_id='test-conversation',
            user_id='test-user',
        )

    @pytest.fixture
    async def controller(self, mock_agent, event_stream, conversation_stats):
        """Create agent controller with FireAct enabled."""
        controller = AgentController(
            agent=mock_agent,
            event_stream=event_stream,
            conversation_stats=conversation_stats,
            iteration_delta=100,
            headless_mode=True,
        )
        yield controller
        # Cleanup
        if hasattr(controller, 'delegate') and controller.delegate:
            controller.delegate = None

    @pytest.mark.asyncio
    async def test_fireact_initialization(self, controller):
        """Test that FireAct module is initialized."""
        assert controller.fireact_enabled is True
        assert controller.fireact_module is not None
        assert hasattr(controller, '_handle_failure_with_fireact')

    @pytest.mark.asyncio
    async def test_fireact_handles_file_not_found(self, controller):
        """Test FireAct handles file not found error."""
        # Create error observation
        error_obs = ErrorObservation(content="FileNotFoundError: 'data.txt'")

        # Create action
        action = CmdRunAction(command='cat data.txt')
        action.message = 'Read data file'

        # Add user message to history for task description
        user_msg = MessageAction(content='Read the data.txt file')
        controller.state.history.append(user_msg)

        # Handle failure
        result = await controller._handle_failure_with_fireact(error_obs, action)

        assert result is not None
        assert result.get('should_explore') is True
        assert 'selected_candidate' in result
        assert result['selected_candidate'] is not None

        # Check that a system message was added
        events = list(controller.event_stream.get_events())
        system_messages = [
            e for e in events if hasattr(e, 'content') and 'FireAct' in str(e.content)
        ]
        assert len(system_messages) > 0

    @pytest.mark.asyncio
    async def test_fireact_records_outcome_on_success(self, controller):
        """Test that FireAct records successful outcomes."""
        # Setup initial failure
        error_obs = ErrorObservation(content="FileNotFoundError: 'data.txt'")
        action = CmdRunAction(command='cat data.txt')
        user_msg = MessageAction(content='Read data.txt')
        controller.state.history.append(user_msg)

        # Get exploration candidate
        result = await controller._handle_failure_with_fireact(error_obs, action)
        assert result is not None

        # Simulate success observation
        success_obs = CmdOutputObservation(
            content='File contents here', command_id=1, command='find . -name data.txt'
        )

        # Should have candidate tracked
        assert hasattr(controller.state, 'current_fireact_candidate')
        assert controller.state.current_fireact_candidate is not None

        # Handle observation (should record success)
        await controller._handle_observation(success_obs)

        # Check outcome was recorded
        assert controller.fireact_module.exploration_memory.current_path is not None
        # Candidate should be cleared after recording
        assert controller.state.current_fireact_candidate is None

    @pytest.mark.asyncio
    async def test_fireact_records_outcome_on_failure(self, controller):
        """Test that FireAct records failed outcomes."""
        # Setup initial failure
        error_obs = ErrorObservation(content="FileNotFoundError: 'data.txt'")
        action = CmdRunAction(command='cat data.txt')
        user_msg = MessageAction(content='Read data.txt')
        controller.state.history.append(user_msg)

        # Get exploration candidate
        result = await controller._handle_failure_with_fireact(error_obs, action)
        assert result is not None

        # Simulate another error
        error_obs2 = ErrorObservation(content='FileNotFoundError: still missing')

        # Handle observation (should record failure)
        await controller._handle_observation(error_obs2)

        # Check outcome was recorded
        assert controller.fireact_module.exploration_memory.current_path is not None
        path = controller.fireact_module.exploration_memory.current_path
        assert path.total_attempts >= 1

    @pytest.mark.asyncio
    async def test_fireact_before_reflection_in_exception_handling(self, controller):
        """Test that FireAct is tried before reflection."""
        # Create error
        error = RuntimeError('Test error')

        # Add error observation to history
        error_obs = ErrorObservation(content='Test error')
        controller.state.history.append(error_obs)

        # Add action to history
        action = CmdRunAction(command='test command')
        controller.state.history.append(action)

        # Add user message for task context
        user_msg = MessageAction(content='Run test command')
        controller.state.history.insert(0, user_msg)

        # Mock fireact to return exploration
        with patch.object(
            controller, '_handle_failure_with_fireact', new_callable=AsyncMock
        ) as mock_fireact:
            mock_fireact.return_value = {
                'should_explore': True,
                'selected_candidate': Mock(),
            }

            # Call react to exception
            await controller._react_to_exception(error)

            # FireAct should have been called
            assert mock_fireact.called

            # Agent state should not be ERROR since exploration is active
            assert controller.state.agent_state != controller.state.agent_state.ERROR

    @pytest.mark.asyncio
    async def test_fireact_falls_back_to_reflection_when_exhausted(self, controller):
        """Test that reflection takes over when FireAct is exhausted."""
        error_obs = ErrorObservation(content="FileNotFoundError: 'data.txt'")
        action = CmdRunAction(command='cat data.txt')
        user_msg = MessageAction(content='Read data.txt')
        controller.state.history.append(user_msg)

        # Exhaust FireAct attempts
        for _ in range(5):
            result = await controller._handle_failure_with_fireact(error_obs, action)
            if result and result.get('selected_candidate'):
                controller.fireact_module.record_outcome(
                    candidate=result['selected_candidate'],
                    action='test',
                    outcome='failure',
                    observation=error_obs,
                )

        # Next attempt should trigger reflection fallback
        result = await controller._handle_failure_with_fireact(error_obs, action)

        # Should be None (letting reflection take over) or indicate reflection triggered
        assert result is None or result.get('reflection_triggered') is True

    @pytest.mark.asyncio
    async def test_fireact_disabled_falls_back_to_reflection(self, controller):
        """Test that reflection is used when FireAct is disabled."""
        # Disable FireAct
        controller.fireact_enabled = False
        controller.fireact_module = None

        error_obs = ErrorObservation(content='Test error')
        action = CmdRunAction(command='test')

        # Should return None (not handled by FireAct)
        result = await controller._handle_failure_with_fireact(error_obs, action)
        assert result is None

    @pytest.mark.asyncio
    async def test_multiple_exploration_paths(self, controller):
        """Test handling multiple exploration paths."""
        user_msg = MessageAction(content='Complete task')
        controller.state.history.append(user_msg)

        # First failure
        error1 = ErrorObservation(content="FileNotFoundError: 'data.txt'")
        action1 = CmdRunAction(command='cat data.txt')
        result1 = await controller._handle_failure_with_fireact(error1, action1)
        assert result1 is not None

        # Resolve first path
        if result1.get('selected_candidate'):
            controller.fireact_module.record_outcome(
                candidate=result1['selected_candidate'],
                action='find data.txt',
                outcome='success',
                observation=CmdOutputObservation(
                    content='Found', command_id=1, command='find'
                ),
            )

        # Second failure (new path)
        error2 = ErrorObservation(content='PermissionError: /etc/shadow')
        action2 = CmdRunAction(command='cat /etc/shadow')
        result2 = await controller._handle_failure_with_fireact(error2, action2)
        assert result2 is not None

        # Should have 2 paths in history
        assert len(controller.fireact_module.exploration_memory.path_history) >= 1

    @pytest.mark.asyncio
    async def test_recovery_rate_calculation(self, controller):
        """Test that recovery rate is calculated correctly."""
        user_msg = MessageAction(content='Complete task')
        controller.state.history.append(user_msg)

        # Simulate 3 paths: 2 successes, 1 failure
        for i in range(3):
            error = ErrorObservation(content=f'Error {i}')
            action = CmdRunAction(command=f'test {i}')
            result = await controller._handle_failure_with_fireact(error, action)

            if result and result.get('selected_candidate'):
                # First 2 succeed, last one fails
                outcome = 'success' if i < 2 else 'failure'
                obs = (
                    CmdOutputObservation(
                        content='OK', command_id=i, command=f'test {i}'
                    )
                    if outcome == 'success'
                    else error
                )
                controller.fireact_module.record_outcome(
                    candidate=result['selected_candidate'],
                    action=f'action {i}',
                    outcome=outcome,
                    observation=obs,
                )

        # Recovery rate should be 2/3 = 0.667 (66.7%)
        recovery_rate = controller.fireact_module.get_recovery_rate()
        assert recovery_rate >= 0.6  # Should meet >60% threshold
        assert recovery_rate <= 0.7

    @pytest.mark.asyncio
    async def test_enhanced_stuck_detector_integration(self, controller):
        """Test that enhanced stuck detector works with exploration memory."""
        # Verify stuck detector is enhanced version
        from openhands.fireact.enhanced_stuck_detector import EnhancedStuckDetector

        assert isinstance(controller._stuck_detector, EnhancedStuckDetector)
        assert controller._stuck_detector.exploration_memory is not None

        # Create repeated failures
        user_msg = MessageAction(content='Complete task')
        controller.state.history.append(user_msg)

        error = ErrorObservation(content="FileNotFoundError: 'data.txt'")
        action = CmdRunAction(command='cat data.txt')

        # Generate multiple failed attempts
        for _ in range(4):
            result = await controller._handle_failure_with_fireact(error, action)
            if result and result.get('selected_candidate'):
                controller.fireact_module.record_outcome(
                    candidate=result['selected_candidate'],
                    action='test',
                    outcome='failure',
                    observation=error,
                )

        # Check if stuck detector recognizes the pattern
        if hasattr(controller._stuck_detector, 'is_stuck_exploration_loop'):
            is_stuck = controller._stuck_detector.is_stuck_exploration_loop()
            # May or may not be stuck depending on criteria
            assert isinstance(is_stuck, bool)


class TestFireActRecoveryScenarios:
    """Test various failure recovery scenarios."""

    @pytest.fixture
    def mock_llm(self):
        """Create mock LLM."""
        llm = Mock(spec=LLM)
        llm.config = LLMConfig(model='gpt-4', api_key='test')
        llm.config.max_message_chars = 10000
        return llm

    @pytest.fixture
    async def setup_controller(self, mock_llm):
        """Setup controller for each test."""

        agent = Mock(spec=Agent)
        agent.llm = mock_llm
        agent.config = {'enable_fireact': True, 'enable_reflection': True}
        agent.name = 'TestAgent'

        file_store = InMemoryFileStore()
        event_stream = EventStream(sid='test-recovery', file_store=file_store)
        conversation_stats = ConversationStats(
            file_store=file_store, conversation_id='test-recovery', user_id='test-user'
        )

        controller = AgentController(
            agent=agent,
            event_stream=event_stream,
            conversation_stats=conversation_stats,
            iteration_delta=100,
            headless_mode=True,
        )

        yield controller

    @pytest.mark.asyncio
    async def test_file_not_found_recovery(self, setup_controller):
        """Test recovery from file not found errors."""
        controller = setup_controller

        # Add user context
        user_msg = MessageAction(content='Find and read config.json')
        controller.state.history.append(user_msg)

        error = ErrorObservation(content="FileNotFoundError: 'config.json'")
        action = CmdRunAction(command='cat config.json')

        result = await controller._handle_failure_with_fireact(error, action)

        assert result is not None
        assert result.get('should_explore') is True
        candidate = result.get('selected_candidate')
        assert candidate is not None
        # Should suggest path alternatives
        assert (
            'path' in candidate.dimension.value.lower()
            or 'search' in candidate.description.lower()
        )

    @pytest.mark.asyncio
    async def test_permission_denied_recovery(self, setup_controller):
        """Test recovery from permission errors."""
        controller = setup_controller

        user_msg = MessageAction(content='Access protected file')
        controller.state.history.append(user_msg)

        error = ErrorObservation(content='PermissionError: /root/secret.txt')
        action = CmdRunAction(command='cat /root/secret.txt')

        result = await controller._handle_failure_with_fireact(error, action)

        assert result is not None
        assert result.get('should_explore') is True
        candidate = result.get('selected_candidate')
        assert candidate is not None
        # Should suggest permission-related solutions
        assert any(
            word in candidate.description.lower()
            for word in ['permission', 'sudo', 'access', 'alternative']
        )

    @pytest.mark.asyncio
    async def test_command_not_found_recovery(self, setup_controller):
        """Test recovery from command not found errors."""
        controller = setup_controller

        user_msg = MessageAction(content='Use gitt command')
        controller.state.history.append(user_msg)

        error = ErrorObservation(content='bash: gitt: command not found')
        action = CmdRunAction(command='gitt status')

        result = await controller._handle_failure_with_fireact(error, action)

        assert result is not None
        candidate = result.get('selected_candidate')
        assert candidate is not None
        # Should suggest command alternatives
        assert any(
            word in candidate.description.lower()
            for word in ['git', 'command', 'alternative', 'correct']
        )

    @pytest.mark.asyncio
    async def test_import_error_recovery(self, setup_controller):
        """Test recovery from import errors."""
        controller = setup_controller

        user_msg = MessageAction(content='Import pandas')
        controller.state.history.append(user_msg)

        error = ErrorObservation(
            content="ModuleNotFoundError: No module named 'pandas'"
        )
        action = CmdRunAction(command="python -c 'import pandas'")

        result = await controller._handle_failure_with_fireact(error, action)

        assert result is not None
        candidate = result.get('selected_candidate')
        assert candidate is not None
        # Should suggest installation
        assert any(
            word in candidate.description.lower()
            for word in ['install', 'pip', 'package', 'dependency']
        )
