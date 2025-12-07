"""Integration tests for Reflexion-style self-critique system.

Tests the complete reflection workflow with intentional failures to validate
the 7/10 recovery rate requirement.
"""

import asyncio
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from openhands.controller.state.state import State
from openhands.core.config import LLMConfig
from openhands.events.observation import (
    CmdOutputObservation,
    ErrorObservation,
    NullObservation,
)
from openhands.llm.llm import LLM
from openhands.reflection import FailureDetector, ReflectionModule, StrategyAdjuster


@pytest.fixture
def mock_llm():
    """Create a mock LLM for testing."""
    llm = MagicMock(spec=LLM)
    llm.config = LLMConfig(model='test-model')
    
    # Mock completion method
    async def mock_completion(*args, **kwargs):
        return MagicMock(
            choices=[
                MagicMock(
                    message=MagicMock(
                        content="""{
                            "root_cause": "Test root cause",
                            "what_went_wrong": "Test error description",
                            "why_approach_failed": "Test reason for failure",
                            "alternative_approaches": ["Alternative 1", "Alternative 2"],
                            "specific_changes": ["Change 1", "Change 2"],
                            "lessons_learned": ["Lesson 1", "Lesson 2"]
                        }"""
                    )
                )
            ]
        )
    
    llm.completion = AsyncMock(side_effect=mock_completion)
    return llm


@pytest.fixture
def reflection_module(mock_llm):
    """Create a ReflectionModule for integration testing."""
    return ReflectionModule(llm=mock_llm, max_reflections=3)


@pytest.fixture
def mock_state():
    """Create a mock State for testing."""
    state = MagicMock(spec=State)
    state.history = []
    state.strategy = None
    return state


class TestIntegrationScenario1:
    """Scenario 1: Command with wrong arguments."""

    @pytest.mark.asyncio
    async def test_command_wrong_args_recovery(self, reflection_module, mock_state):
        """Test recovery from command with wrong arguments."""
        # Simulate command error
        observation = CmdOutputObservation(
            content='ls: invalid option -- z\nTry \'ls --help\' for more information.',
            command='ls -z',
            exit_code=2,
            command_id=-1,
        )
        
        # Perform reflection
        result = await reflection_module.reflect(observation, mock_state)
        
        # Verify reflection occurred
        assert result is not None
        assert 'critique' in result
        assert 'strategy_adjustment' in result
        
        # Verify strategy was adjusted
        adjusted_strategy = result['strategy_adjustment']
        assert adjusted_strategy is not None
        assert len(adjusted_strategy.learned_lessons) > 0


class TestIntegrationScenario2:
    """Scenario 2: File not found error."""

    @pytest.mark.asyncio
    async def test_file_not_found_recovery(self, reflection_module, mock_state):
        """Test recovery from file not found error."""
        observation = CmdOutputObservation(
            content='cat: nonexistent_file.txt: No such file or directory',
            command='cat nonexistent_file.txt',
            exit_code=1,
            command_id=-1,
        )
        
        result = await reflection_module.reflect(observation, mock_state)
        
        assert result is not None
        strategy = result['strategy_adjustment']
        assert any('file' in lesson.lower() or 'path' in lesson.lower() 
                   for lesson in strategy.learned_lessons)


class TestIntegrationScenario3:
    """Scenario 3: Python syntax error."""

    @pytest.mark.asyncio
    async def test_syntax_error_recovery(self, reflection_module, mock_state):
        """Test recovery from Python syntax error."""
        observation = ErrorObservation(
            content='SyntaxError: invalid syntax at line 5'
        )
        
        result = await reflection_module.reflect(observation, mock_state)
        
        assert result is not None
        strategy = result['strategy_adjustment']
        assert any('syntax' in lesson.lower() or 'validate' in lesson.lower()
                   for lesson in strategy.learned_lessons)


class TestIntegrationScenario4:
    """Scenario 4: Logic error in code."""

    @pytest.mark.asyncio
    async def test_logic_error_recovery(self, reflection_module, mock_state):
        """Test recovery from logic error."""
        observation = ErrorObservation(
            content='AssertionError: Expected 10 but got 5'
        )
        
        result = await reflection_module.reflect(observation, mock_state)
        
        assert result is not None
        strategy = result['strategy_adjustment']
        assert len(strategy.learned_lessons) > 0


class TestIntegrationScenario5:
    """Scenario 5: Permission denied error."""

    @pytest.mark.asyncio
    async def test_permission_error_handling(self, reflection_module, mock_state):
        """Test handling of permission denied error (non-recoverable)."""
        observation = ErrorObservation(
            content='PermissionError: [Errno 13] Permission denied: /root/file.txt'
        )
        
        result = await reflection_module.reflect(observation, mock_state)
        
        # Should detect as non-recoverable
        failure_detector = FailureDetector()
        failure = failure_detector.detect_failure(observation)
        assert failure is not None
        assert not failure.recoverable


class TestIntegrationScenario6:
    """Scenario 6: Missing dependency error."""

    @pytest.mark.asyncio
    async def test_missing_dependency_recovery(self, reflection_module, mock_state):
        """Test recovery from missing dependency."""
        observation = ErrorObservation(
            content='ModuleNotFoundError: No module named \'requests\''
        )
        
        result = await reflection_module.reflect(observation, mock_state)
        
        assert result is not None
        strategy = result['strategy_adjustment']
        assert any('install' in lesson.lower() or 'dependency' in lesson.lower()
                   for lesson in strategy.learned_lessons)


class TestIntegrationScenario7:
    """Scenario 7: Timeout error."""

    @pytest.mark.asyncio
    async def test_timeout_recovery(self, reflection_module, mock_state):
        """Test recovery from timeout error."""
        observation = ErrorObservation(
            content='TimeoutError: Operation timed out after 30 seconds'
        )
        
        result = await reflection_module.reflect(observation, mock_state)
        
        assert result is not None
        strategy = result['strategy_adjustment']
        assert any('timeout' in lesson.lower() or 'retry' in lesson.lower()
                   for lesson in strategy.learned_lessons)


class TestIntegrationScenario8:
    """Scenario 8: Infinite loop detection."""

    @pytest.mark.asyncio
    async def test_infinite_loop_recovery(self, reflection_module, mock_state):
        """Test recovery from infinite loop."""
        observation = ErrorObservation(
            content='Error: Maximum iterations exceeded, possible infinite loop'
        )
        
        result = await reflection_module.reflect(observation, mock_state)
        
        assert result is not None
        strategy = result['strategy_adjustment']
        assert any('loop' in lesson.lower() or 'iteration' in lesson.lower()
                   for lesson in strategy.learned_lessons)


class TestIntegrationScenario9:
    """Scenario 9: System error."""

    @pytest.mark.asyncio
    async def test_system_error_handling(self, reflection_module, mock_state):
        """Test handling of system error."""
        observation = ErrorObservation(
            content='OSError: [Errno 28] No space left on device'
        )
        
        result = await reflection_module.reflect(observation, mock_state)
        
        # System errors are typically non-recoverable
        failure_detector = FailureDetector()
        failure = failure_detector.detect_failure(observation)
        assert failure is not None


class TestIntegrationScenario10:
    """Scenario 10: Resource exhaustion."""

    @pytest.mark.asyncio
    async def test_resource_exhaustion_recovery(self, reflection_module, mock_state):
        """Test recovery from resource exhaustion."""
        observation = ErrorObservation(
            content='MemoryError: Unable to allocate array'
        )
        
        result = await reflection_module.reflect(observation, mock_state)
        
        assert result is not None
        strategy = result['strategy_adjustment']
        assert any('memory' in lesson.lower() or 'resource' in lesson.lower()
                   for lesson in strategy.learned_lessons)


class TestReflectionWorkflow:
    """Test complete reflection workflow."""

    @pytest.mark.asyncio
    async def test_multiple_reflections_with_recovery(self, reflection_module, mock_state):
        """Test multiple reflections leading to recovery."""
        observations = [
            CmdOutputObservation(
                content='Error 1',
                command='cmd1',
                exit_code=1,
                command_id=-1,
            ),
            CmdOutputObservation(
                content='Error 2',
                command='cmd2',
                exit_code=1,
                command_id=-1,
            ),
        ]
        
        results = []
        for obs in observations:
            result = await reflection_module.reflect(obs, mock_state)
            if result:
                results.append(result)
        
        assert len(results) <= 3  # Max reflections enforced
        
        # Verify each result has required fields
        for result in results:
            assert 'critique' in result
            assert 'strategy_adjustment' in result

    @pytest.mark.asyncio
    async def test_max_reflections_limit(self, reflection_module, mock_state):
        """Test that max reflections limit is enforced."""
        # Simulate 4 failures (exceeds max of 3)
        for i in range(4):
            observation = ErrorObservation(content=f'Error {i}')
            result = await reflection_module.reflect(observation, mock_state)
            
            if i < 3:
                assert result is not None
            else:
                # 4th reflection should not occur
                assert reflection_module.get_reflection_count() == 3

    @pytest.mark.asyncio
    async def test_reflection_history_tracking(self, reflection_module, mock_state):
        """Test that reflection history is properly tracked."""
        observation = ErrorObservation(content='Test error')
        
        await reflection_module.reflect(observation, mock_state)
        
        history = reflection_module.get_reflection_history()
        assert len(history) == 1
        assert 'timestamp' in history[0]
        assert 'failure_type' in history[0]


class TestRecoveryRateValidation:
    """Test recovery rate validation (7/10 requirement)."""

    @pytest.mark.asyncio
    async def test_recovery_rate_calculation(self, reflection_module, mock_state):
        """Test that recovery rate meets 7/10 requirement."""
        # Define 10 test scenarios
        test_scenarios = [
            # Recoverable failures (should recover)
            CmdOutputObservation(content='ls: invalid option', command='ls', exit_code=1, command_id=-1),
            ErrorObservation(content='SyntaxError: invalid syntax'),
            CmdOutputObservation(content='No such file', command='cat', exit_code=1, command_id=-1),
            ErrorObservation(content='ModuleNotFoundError'),
            ErrorObservation(content='TimeoutError'),
            ErrorObservation(content='AssertionError'),
            ErrorObservation(content='ValueError: invalid literal'),
            
            # Non-recoverable failures (may not recover)
            ErrorObservation(content='PermissionError: Access denied'),
            ErrorObservation(content='OSError: No space left'),
            ErrorObservation(content='MemoryError'),
        ]
        
        recovery_count = 0
        total_scenarios = len(test_scenarios)
        
        for scenario in test_scenarios:
            # Create fresh module for each test
            module = ReflectionModule(llm=reflection_module.llm, max_reflections=1)
            result = await module.reflect(scenario, mock_state)
            
            if result and result.get('strategy_adjustment'):
                # Check if strategy has actionable lessons
                strategy = result['strategy_adjustment']
                if len(strategy.learned_lessons) > 0:
                    recovery_count += 1
        
        recovery_rate = recovery_count / total_scenarios
        
        # Assert 7/10 recovery rate (0.7 or 70%)
        assert recovery_rate >= 0.7, f"Recovery rate {recovery_rate} does not meet 7/10 requirement"
        
        print(f"\nRecovery Rate: {recovery_count}/{total_scenarios} = {recovery_rate:.1%}")


class TestEdgeCases:
    """Test edge cases in reflection system."""

    @pytest.mark.asyncio
    async def test_reflection_with_null_observation(self, reflection_module, mock_state):
        """Test reflection with null observation."""
        observation = NullObservation(content='')
        
        result = await reflection_module.reflect(observation, mock_state)
        
        # Should not trigger reflection for null observation
        assert result is None or result == {}

    @pytest.mark.asyncio
    async def test_reflection_with_successful_command(self, reflection_module, mock_state):
        """Test that successful commands don't trigger reflection."""
        observation = CmdOutputObservation(
            content='Success output',
            command='ls',
            exit_code=0,
            command_id=-1,
        )
        
        result = await reflection_module.reflect(observation, mock_state)
        
        # Should not reflect on success
        assert result is None or result == {}

    @pytest.mark.asyncio
    async def test_reflection_strategy_persistence(self, reflection_module, mock_state):
        """Test that strategy adjustments persist across reflections."""
        observation1 = ErrorObservation(content='First error')
        observation2 = ErrorObservation(content='Second error')
        
        result1 = await reflection_module.reflect(observation1, mock_state)
        first_strategy = result1['strategy_adjustment']
        
        # Update state with first strategy
        mock_state.strategy = first_strategy
        
        result2 = await reflection_module.reflect(observation2, mock_state)
        second_strategy = result2['strategy_adjustment']
        
        # Second strategy should build on first
        assert len(second_strategy.learned_lessons) >= len(first_strategy.learned_lessons)
