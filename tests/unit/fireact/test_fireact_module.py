"""Tests for FireActModule."""

import pytest
from unittest.mock import AsyncMock, Mock, patch

from openhands.events.action import Action
from openhands.events.observation.error import ErrorObservation
from openhands.fireact.fireact_module import FireActModule
from openhands.fireact.exploration_strategy import (
    ExplorationCandidate,
    ExplorationDimension,
)
from openhands.llm.llm import LLM


class TestFireActModule:
    """Test suite for FireActModule."""

    @pytest.fixture
    def mock_llm(self):
        """Create mock LLM."""
        llm = Mock(spec=LLM)
        return llm

    @pytest.fixture
    def fireact_module(self, mock_llm):
        """Create FireAct module instance."""
        return FireActModule(llm=mock_llm, max_exploration_attempts=5)

    @pytest.fixture
    def sample_observation(self):
        """Create sample error observation."""
        return ErrorObservation(content="FileNotFoundError: 'data.txt'")

    @pytest.fixture
    def sample_action(self):
        """Create sample action."""
        action = Mock(spec=Action)
        action.message = "Try to read file"
        return action

    def test_initialization(self, mock_llm):
        """Test FireAct module initialization."""
        module = FireActModule(
            llm=mock_llm,
            max_exploration_attempts=10,
            min_exploration_attempts=3,
        )

        assert module.llm == mock_llm
        assert module.max_exploration_attempts == 10
        assert module.min_exploration_attempts == 3
        assert module.failure_detector is not None
        assert module.exploration_strategy is not None
        assert module.exploration_memory is not None

    @pytest.mark.asyncio
    async def test_handle_failure_no_failure_detected(
        self, fireact_module, sample_action
    ):
        """Test handling when no failure is detected."""
        # Create observation that won't be detected as failure
        obs = Mock()
        obs.content = "Success: operation completed"

        result = await fireact_module.handle_failure(
            observation=obs,
            action=sample_action,
            state={},
            task_description="Test task",
        )

        assert result['should_explore'] is False

    @pytest.mark.asyncio
    async def test_handle_failure_starts_exploration(
        self, fireact_module, sample_observation, sample_action
    ):
        """Test that failure starts exploration."""
        result = await fireact_module.handle_failure(
            observation=sample_observation,
            action=sample_action,
            state={},
            task_description="Test task",
        )

        assert result['should_explore'] is True
        assert 'exploration_candidates' in result
        assert 'selected_candidate' in result
        assert result['reflection_triggered'] is False

        # Check exploration started
        assert fireact_module.exploration_memory.current_path is not None

    @pytest.mark.asyncio
    async def test_handle_failure_generates_candidates(
        self, fireact_module, sample_observation, sample_action
    ):
        """Test that candidates are generated."""
        result = await fireact_module.handle_failure(
            observation=sample_observation,
            action=sample_action,
            state={},
            task_description="Test task",
        )

        assert len(result['exploration_candidates']) > 0
        assert all(
            isinstance(c, ExplorationCandidate)
            for c in result['exploration_candidates']
        )

    @pytest.mark.asyncio
    async def test_handle_failure_selects_candidate(
        self, fireact_module, sample_observation, sample_action
    ):
        """Test that a candidate is selected."""
        result = await fireact_module.handle_failure(
            observation=sample_observation,
            action=sample_action,
            state={},
            task_description="Test task",
        )

        assert result['selected_candidate'] is not None
        assert isinstance(result['selected_candidate'], ExplorationCandidate)

    @pytest.mark.asyncio
    async def test_handle_failure_max_attempts_reached(
        self, fireact_module, sample_observation, sample_action
    ):
        """Test handling when max attempts reached."""
        # Record several attempts, recording outcomes to increment count
        for _ in range(5):
            result = await fireact_module.handle_failure(
                observation=sample_observation,
                action=sample_action,
                state={},
                task_description="Test task",
            )
            # Record outcome to increment total_attempts
            if result['selected_candidate']:
                fireact_module.record_outcome(
                    candidate=result['selected_candidate'],
                    action='test',
                    outcome='failure',
                    observation=sample_observation,
                )

        # Next attempt should hit max (6th attempt when max is 5)
        result = await fireact_module.handle_failure(
            observation=sample_observation,
            action=sample_action,
            state={},
            task_description="Test task",
        )

        # Should trigger reflection fallback
        assert result['reflection_triggered'] is True
        assert result['should_explore'] is False

    @pytest.mark.asyncio
    async def test_handle_failure_filters_tried_candidates(
        self, fireact_module, sample_observation, sample_action
    ):
        """Test that tried candidates are filtered."""
        # First call
        result1 = await fireact_module.handle_failure(
            observation=sample_observation,
            action=sample_action,
            state={},
            task_description="Test task",
        )

        selected1 = result1['selected_candidate']

        # Record the attempt as tried
        fireact_module.record_outcome(
            candidate=selected1,
            action='test action',
            outcome='failure',
            observation=sample_observation,
        )

        # Second call - should get different candidate or untried list
        result2 = await fireact_module.handle_failure(
            observation=sample_observation,
            action=sample_action,
            state={},
            task_description="Test task",
        )

        # The untried list should exclude what we tried
        untried_ids = [c.candidate_id for c in result2.get('untried_candidates', [])]
        if selected1.candidate_id in [
            c.candidate_id for c in result1['exploration_candidates']
        ]:
            # If it was in original list, should not be in untried
            assert selected1.candidate_id not in untried_ids

    @pytest.mark.asyncio
    async def test_trigger_reflection_fallback(
        self, fireact_module, sample_observation
    ):
        """Test reflection fallback trigger."""
        # Detect failure first
        failure = fireact_module.failure_detector.detect_enhanced_failure(
            sample_observation
        )

        result = await fireact_module._trigger_reflection_fallback(failure, {})

        assert result['should_explore'] is False
        assert result['reflection_triggered'] is True
        assert result['selected_candidate'] is None

    @pytest.mark.asyncio
    async def test_handle_exploration_exhausted(
        self, fireact_module, sample_observation
    ):
        """Test handling exhausted exploration."""
        failure = fireact_module.failure_detector.detect_enhanced_failure(
            sample_observation
        )
        fireact_module.exploration_memory.start_exploration(failure, 'Test')

        result = await fireact_module._handle_exploration_exhausted(failure, {})

        assert result['reflection_triggered'] is True
        assert fireact_module.exploration_memory.current_path.status == 'stuck'

    def test_handle_stuck_state(self, fireact_module, sample_observation):
        """Test handling stuck state."""
        # Start exploration
        failure = fireact_module.failure_detector.detect_enhanced_failure(
            sample_observation
        )
        fireact_module.exploration_memory.start_exploration(failure, 'Test')

        result = fireact_module._handle_stuck_state()

        assert result['stuck'] is True
        assert result['should_explore'] is False
        assert 'stuck_reason' in result
        assert fireact_module.exploration_memory.current_path.status == 'stuck'

    def test_record_outcome_success(self, fireact_module, sample_observation):
        """Test recording successful outcome."""
        # Start exploration
        failure = fireact_module.failure_detector.detect_enhanced_failure(
            sample_observation
        )
        fireact_module.exploration_memory.start_exploration(failure, 'Test')

        candidate = ExplorationCandidate(
            candidate_id='test_1',
            dimension=ExplorationDimension.PATH_ALTERNATIVES,
            description='Test candidate',
            rationale='Test',
        )

        # Record success
        fireact_module.record_outcome(
            candidate=candidate,
            action='find . -name "data.txt"',
            outcome='success',
            observation=sample_observation,
        )

        # Path should be marked resolved
        assert fireact_module.exploration_memory.current_path.status == 'resolved'

    def test_record_outcome_failure(self, fireact_module, sample_observation):
        """Test recording failed outcome."""
        # Start exploration
        failure = fireact_module.failure_detector.detect_enhanced_failure(
            sample_observation
        )
        fireact_module.exploration_memory.start_exploration(failure, 'Test')

        candidate = ExplorationCandidate(
            candidate_id='test_1',
            dimension=ExplorationDimension.PATH_ALTERNATIVES,
            description='Test candidate',
            rationale='Test',
        )

        # Record failure
        fireact_module.record_outcome(
            candidate=candidate,
            action='find . -name "data.txt"',
            outcome='failure',
            observation=sample_observation,
        )

        # Attempt should be recorded
        assert fireact_module.exploration_memory.current_path.total_attempts == 1
        assert fireact_module.exploration_memory.current_path.status == 'exploring'

    def test_get_recovery_rate(self, fireact_module, sample_observation):
        """Test getting recovery rate."""
        # Initially 0%
        rate = fireact_module.get_recovery_rate()
        assert rate == 0.0

        # Start and resolve one path
        failure = fireact_module.failure_detector.detect_enhanced_failure(
            sample_observation
        )
        fireact_module.exploration_memory.start_exploration(failure, 'Test 1')

        candidate = ExplorationCandidate(
            candidate_id='test_1',
            dimension=ExplorationDimension.PATH_ALTERNATIVES,
            description='Test',
            rationale='Test',
        )

        fireact_module.record_outcome(
            candidate=candidate,
            action='test',
            outcome='success',
            observation=sample_observation,
        )

        # Should be 100% (1/1 resolved)
        rate = fireact_module.get_recovery_rate()
        assert rate == 1.0

    def test_get_exploration_summary(self, fireact_module, sample_observation):
        """Test getting exploration summary."""
        # No active exploration
        summary = fireact_module.get_exploration_summary()
        assert summary['status'] == 'no_active_exploration'

        # Start exploration
        failure = fireact_module.failure_detector.detect_enhanced_failure(
            sample_observation
        )
        fireact_module.exploration_memory.start_exploration(failure, 'Test')

        candidate = ExplorationCandidate(
            candidate_id='test_1',
            dimension=ExplorationDimension.PATH_ALTERNATIVES,
            description='Test',
            rationale='Test',
        )

        fireact_module.record_outcome(
            candidate=candidate,
            action='test',
            outcome='failure',
            observation=sample_observation,
        )

        # Get summary
        summary = fireact_module.get_exploration_summary()
        assert summary['status'] == 'exploring'
        assert summary['total_attempts'] == 1
        assert 'recovery_rate' in summary

    def test_reset(self, fireact_module, sample_observation):
        """Test resetting FireAct module."""
        # Start exploration
        failure = fireact_module.failure_detector.detect_enhanced_failure(
            sample_observation
        )
        fireact_module.exploration_memory.start_exploration(failure, 'Test')

        assert fireact_module.exploration_memory.current_path is not None

        # Reset
        fireact_module.reset()

        # Should have fresh memory
        assert fireact_module.exploration_memory.current_path is None
        assert len(fireact_module.exploration_memory.path_history) == 0

    @pytest.mark.asyncio
    async def test_with_reflection_module(self, mock_llm, sample_observation, sample_action):
        """Test FireAct with ReflectionModule integration."""
        mock_reflection = Mock()
        mock_reflection.should_reflect = AsyncMock(return_value=True)

        module = FireActModule(
            llm=mock_llm,
            reflection_module=mock_reflection,
            max_exploration_attempts=2,
        )

        # Exhaust attempts
        for _ in range(2):
            result = await module.handle_failure(
                observation=sample_observation,
                action=sample_action,
                state={},
                task_description="Test",
            )
            # Record outcome to increment total_attempts
            if result['selected_candidate']:
                module.record_outcome(
                    candidate=result['selected_candidate'],
                    action='test',
                    outcome='failure',
                    observation=sample_observation,
                )

        # Next should trigger reflection (3rd attempt when max is 2)
        result = await module.handle_failure(
            observation=sample_observation,
            action=sample_action,
            state={},
            task_description="Test",
        )

        assert result['reflection_triggered'] is True

    @pytest.mark.asyncio
    async def test_exploration_summary_includes_metadata(
        self, fireact_module, sample_observation, sample_action
    ):
        """Test that exploration summary includes all metadata."""
        result = await fireact_module.handle_failure(
            observation=sample_observation,
            action=sample_action,
            state={},
            task_description="Test task",
        )

        summary = result['exploration_summary']
        assert 'path_id' in summary
        assert 'status' in summary
        assert 'total_attempts' in summary
        assert 'dimensions_tried' in summary

    @pytest.mark.asyncio
    async def test_multiple_failures_same_path(
        self, fireact_module, sample_observation, sample_action
    ):
        """Test handling multiple failures in same exploration path."""
        # First failure
        result1 = await fireact_module.handle_failure(
            observation=sample_observation,
            action=sample_action,
            state={},
            task_description="Test task",
        )

        path_id_1 = fireact_module.exploration_memory.current_path.path_id

        # Record as failure (this increments total_attempts)
        fireact_module.record_outcome(
            candidate=result1['selected_candidate'],
            action='test',
            outcome='failure',
            observation=sample_observation,
        )

        # Verify first attempt recorded
        assert fireact_module.exploration_memory.current_path.total_attempts == 1

        # Second failure - same path
        result2 = await fireact_module.handle_failure(
            observation=sample_observation,
            action=sample_action,
            state={},
            task_description="Test task",
        )

        path_id_2 = fireact_module.exploration_memory.current_path.path_id

        # Should be same path
        assert path_id_1 == path_id_2
        
        # Record second attempt
        fireact_module.record_outcome(
            candidate=result2['selected_candidate'],
            action='test2',
            outcome='failure',
            observation=sample_observation,
        )
        
        # Now should have 2 attempts
        assert fireact_module.exploration_memory.current_path.total_attempts == 2

    @pytest.mark.asyncio
    async def test_new_path_after_resolution(
        self, fireact_module, sample_observation, sample_action
    ):
        """Test that new path starts after resolution."""
        # First failure and resolution
        result1 = await fireact_module.handle_failure(
            observation=sample_observation,
            action=sample_action,
            state={},
            task_description="Test task 1",
        )

        fireact_module.record_outcome(
            candidate=result1['selected_candidate'],
            action='test',
            outcome='success',
            observation=sample_observation,
        )

        path_id_1 = fireact_module.exploration_memory.current_path.path_id

        # New failure - should start new path
        result2 = await fireact_module.handle_failure(
            observation=sample_observation,
            action=sample_action,
            state={},
            task_description="Test task 2",
        )

        path_id_2 = fireact_module.exploration_memory.current_path.path_id

        # Should be different paths
        assert path_id_1 != path_id_2
        assert len(fireact_module.exploration_memory.path_history) == 1
