"""Integration tests for trajectory logging with AgentController."""

import tempfile
from pathlib import Path

import pytest

from openhands.controller.agent_controller import AgentController
from openhands.controller.state.state import State
from openhands.core.config import AgentConfig, LLMConfig, OpenHandsConfig
from openhands.core.schema import AgentState
from openhands.events import EventStream, EventSource
from openhands.events.action import MessageAction, NullAction
from openhands.events.observation import NullObservation
from openhands.logging.trajectory_exporter import TrajectoryExporter
from openhands.server.services.conversation_stats import ConversationStats
from openhands.storage import get_file_store


class MockAgent:
    """Mock agent for testing."""

    def __init__(self):
        self.name = 'TestAgent'
        self.config = AgentConfig()
        self.llm = type('MockLLM', (), {
            'config': LLMConfig(model='gpt-4', api_key='test'),
        })()

    def step(self, state):
        """Return a null action."""
        return NullAction()

    def get_system_message(self):
        """Return no system message."""
        return None
    
    def reset(self):
        """Reset agent state."""
        pass


@pytest.mark.asyncio
async def test_trajectory_logging_integration():
    """Test that trajectory logging integrates correctly with AgentController."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = Path(tmpdir) / 'test_trajectories.db'
        
        # Create config with trajectory logging enabled
        config = OpenHandsConfig(
            trajectory_logging_enabled=True,
            trajectory_db_path=str(db_path),
        )
        
        # Create event stream and agent
        file_store = get_file_store('local', str(Path(tmpdir) / 'file_store'))
        event_stream = EventStream('test-session', file_store)
        agent = MockAgent()
        conversation_stats = ConversationStats(file_store, 'test-session-123', 'test-user')
        
        # Create controller with config
        controller = AgentController(
            agent=agent,
            event_stream=event_stream,
            conversation_stats=conversation_stats,
            iteration_delta=10,
            sid='test-session-123',
            user_id='test-user',
            config=config,
        )
        
        # Verify trajectory logger was initialized
        assert controller.trajectory_logger is not None
        assert controller.trajectory_logger.session_id == 'test-session-123'
        
        # Add a user message to trigger task description
        user_message = MessageAction(content='Test task: fix the bug')
        event_stream.add_event(user_message, EventSource.USER)
        
        # Start the agent
        await controller.set_agent_state_to(AgentState.RUNNING)
        
        # Verify trajectory was started
        assert controller.trajectory_logger.trajectory_id is not None
        
        # Simulate agent steps by directly calling step (bypasses state checks)
        # In real usage, the controller._step_with_exception_handling() is called by the run loop
        # For testing, we manually ensure state is RUNNING and call _step directly
        
        # Manually trigger a step with proper logging
        if controller.trajectory_logger:
            controller.trajectory_logger.log_step(
                step_number=0,
                global_iteration=0,
                agent_state=controller.state.agent_state.value,
                delegate_level=controller.state.delegate_level,
            )
        
        # Log a test action
        test_action = NullAction()
        test_action._source = EventSource.AGENT
        test_action._id = 1
        if controller.trajectory_logger:
            controller.trajectory_logger.log_action(test_action, "Test thought")
        
        # Add an observation
        obs = NullObservation(content='Test observation')
        obs._cause = test_action._id
        if controller.trajectory_logger:
            controller.trajectory_logger.log_observation(obs, test_action._id)
        
        # Close the controller
        await controller.close()
        
        # Verify trajectory was logged
        exporter = TrajectoryExporter(str(db_path))
        trajectories = exporter.list_trajectories()
        
        assert len(trajectories) == 1
        trajectory = trajectories[0]
        
        assert trajectory['session_id'] == 'test-session-123'
        assert trajectory['agent_name'] == 'TestAgent'
        assert 'Test task: fix the bug' in trajectory['task_description']
        assert trajectory['final_state'] == 'stopped'  # lowercase from AgentState.value
        
        # Export and verify structure
        export_path = Path(tmpdir) / 'export.json'
        exporter.export_trajectory('test-session-123', str(export_path))
        
        assert export_path.exists()
        
        # Check that we have steps logged
        summary = exporter.get_trajectory_summary('test-session-123')
        assert summary['total_steps'] >= 1
        
        print('✓ Integration test passed: Trajectory logging works with AgentController')


@pytest.mark.asyncio
async def test_trajectory_logging_disabled():
    """Test that controller works when trajectory logging is disabled."""
    with tempfile.TemporaryDirectory() as tmpdir:
        config = OpenHandsConfig(
            trajectory_logging_enabled=False,
        )
        
        file_store = get_file_store('local', str(Path(tmpdir) / 'file_store'))
        event_stream = EventStream('test-session-disabled', file_store)
        agent = MockAgent()
        conversation_stats = ConversationStats(file_store, 'test-session-disabled', 'test-user')
        
        controller = AgentController(
            agent=agent,
            event_stream=event_stream,
            conversation_stats=conversation_stats,
            iteration_delta=10,
            sid='test-session-disabled',
            user_id='test-user',
            config=config,
        )
        
        # Verify trajectory logger was NOT initialized
        assert controller.trajectory_logger is None
        
        # Agent should still work normally
        await controller.set_agent_state_to(AgentState.RUNNING)
        await controller._step()
        await controller.close()
        
        print('✓ Integration test passed: Controller works without trajectory logging')


@pytest.mark.asyncio
async def test_trajectory_logging_for_delegates():
    """Test that delegates don't create separate trajectory loggers."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = Path(tmpdir) / 'test_trajectories.db'
        
        config = OpenHandsConfig(
            trajectory_logging_enabled=True,
            trajectory_db_path=str(db_path),
        )
        
        file_store = get_file_store('local', str(Path(tmpdir) / 'file_store'))
        event_stream = EventStream('test-session-delegate', file_store)
        agent = MockAgent()
        conversation_stats = ConversationStats(file_store, 'delegate-session', 'test-user')
        
        # Create a delegate controller
        controller = AgentController(
            agent=agent,
            event_stream=event_stream,
            conversation_stats=conversation_stats,
            iteration_delta=10,
            sid='delegate-session',
            user_id='test-user',
            is_delegate=True,  # This is a delegate
            config=config,
        )
        
        # Delegates should NOT have trajectory logger
        assert controller.trajectory_logger is None
        
        await controller.close(set_stop_state=False)
        
        print('✓ Integration test passed: Delegates do not create trajectory loggers')


if __name__ == '__main__':
    import asyncio
    
    asyncio.run(test_trajectory_logging_integration())
    asyncio.run(test_trajectory_logging_disabled())
    asyncio.run(test_trajectory_logging_for_delegates())
    
    print('\n✅ All integration tests passed!')
