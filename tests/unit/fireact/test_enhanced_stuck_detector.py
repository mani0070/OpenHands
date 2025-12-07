"""Tests for EnhancedStuckDetector."""

import pytest

from openhands.controller.state.state import State
from openhands.events.observation.error import ErrorObservation
from openhands.fireact.enhanced_failure_detector import (
    EnhancedFailureDetector,
    EnhancedFailureType,
)
from openhands.fireact.enhanced_stuck_detector import EnhancedStuckDetector
from openhands.fireact.exploration_memory import ExplorationMemory
from openhands.fireact.exploration_strategy import (
    ExplorationCandidate,
    ExplorationDimension,
)


class TestEnhancedStuckDetector:
    """Test suite for EnhancedStuckDetector."""

    @pytest.fixture
    def state(self):
        """Create a test state."""
        return State(inputs={}, max_iterations=100)

    @pytest.fixture
    def detector(self):
        """Create failure detector."""
        return EnhancedFailureDetector()

    @pytest.fixture
    def memory(self):
        """Create exploration memory."""
        return ExplorationMemory()

    @pytest.fixture
    def stuck_detector(self, state, detector, memory):
        """Create enhanced stuck detector."""
        return EnhancedStuckDetector(
            state=state, failure_detector=detector, exploration_memory=memory
        )

    def test_initialization(self, state, detector, memory):
        """Test enhanced stuck detector initialization."""
        stuck = EnhancedStuckDetector(
            state=state, failure_detector=detector, exploration_memory=memory
        )

        assert stuck.state == state
        assert stuck.failure_detector == detector
        assert stuck.exploration_memory == memory
        assert stuck.exploration_stuck_analysis is None

    def test_not_stuck_initially(self, stuck_detector):
        """Test that detector doesn't report stuck initially."""
        assert not stuck_detector.is_stuck()

    def test_repeated_failure_type_detection(self, stuck_detector, detector, memory):
        """Test detection of repeated same failure type."""
        # Start exploration
        obs = ErrorObservation(content="FileNotFoundError: 'file.txt'")
        failure = detector.detect_enhanced_failure(obs)
        memory.start_exploration(failure, 'Test task')

        # Create candidate
        candidate = ExplorationCandidate(
            candidate_id='test_1',
            dimension=ExplorationDimension.PATH_ALTERNATIVES,
            description='Try path 1',
            rationale='Test',
        )

        # Record 4 failed attempts with same failure type
        for i in range(4):
            new_failure = detector.detect_enhanced_failure(obs)
            candidate.candidate_id = f'test_{i}'
            memory.record_attempt(
                candidate=candidate,
                action=f'attempt {i}',
                outcome='failure',
                outcome_details='failed',
                failure_context={},
                new_failure=new_failure,
            )

        # Should detect stuck
        assert stuck_detector._is_stuck_repeated_failure_type()

    def test_not_stuck_with_few_failures(self, stuck_detector, detector, memory):
        """Test that few failures don't trigger stuck detection."""
        obs = ErrorObservation(content="FileNotFoundError: 'file.txt'")
        failure = detector.detect_enhanced_failure(obs)
        memory.start_exploration(failure, 'Test task')

        candidate = ExplorationCandidate(
            candidate_id='test_1',
            dimension=ExplorationDimension.PATH_ALTERNATIVES,
            description='Try path 1',
            rationale='Test',
        )

        # Only 2 failures - not enough
        for i in range(2):
            new_failure = detector.detect_enhanced_failure(obs)
            candidate.candidate_id = f'test_{i}'
            memory.record_attempt(
                candidate=candidate,
                action=f'attempt {i}',
                outcome='failure',
                outcome_details='failed',
                failure_context={},
                new_failure=new_failure,
            )

        # Should NOT be stuck
        assert not stuck_detector._is_stuck_repeated_failure_type()

    def test_exploration_exhausted_detection(self, stuck_detector, detector, memory):
        """Test detection of exhausted exploration."""
        obs = ErrorObservation(content="FileNotFoundError: 'file.txt'")
        failure = detector.detect_enhanced_failure(obs)
        memory.start_exploration(failure, 'Test task')

        # Create candidates with different dimensions
        dimensions = [
            ExplorationDimension.PATH_ALTERNATIVES,
            ExplorationDimension.TOOL_ALTERNATIVES,
            ExplorationDimension.APPROACH_ALTERNATIVES,
        ]

        # Record 8 failed attempts across 3 dimensions
        for i in range(8):
            candidate = ExplorationCandidate(
                candidate_id=f'test_{i}',
                dimension=dimensions[i % 3],
                description=f'Try option {i}',
                rationale='Test',
            )
            memory.record_attempt(
                candidate=candidate,
                action=f'attempt {i}',
                outcome='failure',
                outcome_details='failed',
                failure_context={},
            )

        # Should detect exhaustion (8 attempts, 3 dimensions, 0% success)
        assert stuck_detector._is_stuck_exploration_exhausted()

    def test_not_exhausted_with_successes(self, stuck_detector, detector, memory):
        """Test that successes prevent exhaustion detection."""
        obs = ErrorObservation(content="FileNotFoundError: 'file.txt'")
        failure = detector.detect_enhanced_failure(obs)
        memory.start_exploration(failure, 'Test task')

        candidate = ExplorationCandidate(
            candidate_id='test',
            dimension=ExplorationDimension.PATH_ALTERNATIVES,
            description='Try option',
            rationale='Test',
        )

        # Record 4 failures and 4 successes
        for i in range(8):
            candidate.candidate_id = f'test_{i}'
            outcome = 'success' if i % 2 == 0 else 'failure'
            memory.record_attempt(
                candidate=candidate,
                action=f'attempt {i}',
                outcome=outcome,
                outcome_details='result',
                failure_context={},
            )

        # Should NOT be exhausted (50% success rate)
        assert not stuck_detector._is_stuck_exploration_exhausted()

    def test_no_progress_detection(self, stuck_detector, detector, memory):
        """Test detection of no progress."""
        obs = ErrorObservation(content="FileNotFoundError: 'file.txt'")
        failure = detector.detect_enhanced_failure(obs)
        memory.start_exploration(failure, 'Test task')

        candidate = ExplorationCandidate(
            candidate_id='test',
            dimension=ExplorationDimension.PATH_ALTERNATIVES,
            description='Try option',
            rationale='Test',
        )

        # Record 10 failed attempts
        for i in range(10):
            candidate.candidate_id = f'test_{i}'
            memory.record_attempt(
                candidate=candidate,
                action=f'attempt {i}',
                outcome='failure',
                outcome_details='failed',
                failure_context={},
            )

        # Should detect no progress
        assert stuck_detector._is_stuck_no_progress()

    def test_not_stuck_with_recent_success(self, stuck_detector, detector, memory):
        """Test that recent success prevents no-progress detection."""
        obs = ErrorObservation(content="FileNotFoundError: 'file.txt'")
        failure = detector.detect_enhanced_failure(obs)
        memory.start_exploration(failure, 'Test task')

        candidate = ExplorationCandidate(
            candidate_id='test',
            dimension=ExplorationDimension.PATH_ALTERNATIVES,
            description='Try option',
            rationale='Test',
        )

        # Record 9 failures, then 1 success
        for i in range(10):
            candidate.candidate_id = f'test_{i}'
            outcome = 'success' if i == 9 else 'failure'
            memory.record_attempt(
                candidate=candidate,
                action=f'attempt {i}',
                outcome=outcome,
                outcome_details='result',
                failure_context={},
            )

        # Should NOT detect no progress (has recent success)
        assert not stuck_detector._is_stuck_no_progress()

    def test_get_stuck_reason(self, stuck_detector, detector, memory):
        """Test getting stuck reason."""
        obs = ErrorObservation(content="FileNotFoundError: 'file.txt'")
        failure = detector.detect_enhanced_failure(obs)
        memory.start_exploration(failure, 'Test task')

        candidate = ExplorationCandidate(
            candidate_id='test',
            dimension=ExplorationDimension.PATH_ALTERNATIVES,
            description='Try option',
            rationale='Test',
        )

        # Create stuck condition
        for i in range(10):
            candidate.candidate_id = f'test_{i}'
            memory.record_attempt(
                candidate=candidate,
                action=f'attempt {i}',
                outcome='failure',
                outcome_details='failed',
                failure_context={},
            )

        # Trigger stuck detection
        stuck_detector.is_stuck()

        reason = stuck_detector.get_stuck_reason()
        assert 'stuck' in reason.lower() or 'progress' in reason.lower()

    def test_should_trigger_reflection_exhausted(
        self, stuck_detector, detector, memory
    ):
        """Test reflection trigger on exhaustion."""
        obs = ErrorObservation(content="FileNotFoundError: 'file.txt'")
        failure = detector.detect_enhanced_failure(obs)
        memory.start_exploration(failure, 'Test task')

        # Create exhausted condition
        dimensions = [
            ExplorationDimension.PATH_ALTERNATIVES,
            ExplorationDimension.TOOL_ALTERNATIVES,
            ExplorationDimension.APPROACH_ALTERNATIVES,
        ]

        for i in range(8):
            candidate = ExplorationCandidate(
                candidate_id=f'test_{i}',
                dimension=dimensions[i % 3],
                description=f'Option {i}',
                rationale='Test',
            )
            memory.record_attempt(
                candidate=candidate,
                action=f'attempt {i}',
                outcome='failure',
                outcome_details='failed',
                failure_context={},
            )

        # Trigger stuck detection
        stuck_detector.is_stuck()

        # Should trigger reflection
        assert stuck_detector.should_trigger_reflection()

    def test_should_trigger_reflection_repeated_failures(
        self, stuck_detector, detector, memory
    ):
        """Test reflection trigger on repeated failures."""
        obs = ErrorObservation(content="FileNotFoundError: 'file.txt'")
        failure = detector.detect_enhanced_failure(obs)
        memory.start_exploration(failure, 'Test task')

        candidate = ExplorationCandidate(
            candidate_id='test',
            dimension=ExplorationDimension.PATH_ALTERNATIVES,
            description='Try option',
            rationale='Test',
        )

        # Record 4 same failures
        for i in range(4):
            new_failure = detector.detect_enhanced_failure(obs)
            candidate.candidate_id = f'test_{i}'
            memory.record_attempt(
                candidate=candidate,
                action=f'attempt {i}',
                outcome='failure',
                outcome_details='failed',
                failure_context={},
                new_failure=new_failure,
            )

        # Trigger stuck detection
        stuck_detector.is_stuck()

        # Should trigger reflection
        assert stuck_detector.should_trigger_reflection()

    def test_analyze_failure_pattern(self, stuck_detector, detector, memory):
        """Test failure pattern analysis."""
        obs = ErrorObservation(content="FileNotFoundError: 'file.txt'")
        failure = detector.detect_enhanced_failure(obs)
        memory.start_exploration(failure, 'Test task')

        candidate = ExplorationCandidate(
            candidate_id='test',
            dimension=ExplorationDimension.PATH_ALTERNATIVES,
            description='Try option',
            rationale='Test',
        )

        # Record 3 failures of same type, 1 success
        for i in range(4):
            new_failure = None
            if i < 3:  # First 3 are failures
                new_failure = detector.detect_enhanced_failure(obs)
            outcome = 'failure' if i < 3 else 'success'

            candidate.candidate_id = f'test_{i}'
            memory.record_attempt(
                candidate=candidate,
                action=f'attempt {i}',
                outcome=outcome,
                outcome_details='result',
                failure_context={},
                new_failure=new_failure,
            )

        # Analyze pattern
        pattern = stuck_detector.analyze_failure_pattern()

        assert pattern['has_pattern'] is True
        assert pattern['failure_count'] == 3
        assert pattern['total_attempts'] == 4
        assert pattern['success_count'] == 1
        assert len(pattern['dimensions_tried']) > 0

    def test_no_pattern_with_few_attempts(self, stuck_detector, detector, memory):
        """Test no pattern detection with few attempts."""
        obs = ErrorObservation(content="FileNotFoundError: 'file.txt'")
        failure = detector.detect_enhanced_failure(obs)
        memory.start_exploration(failure, 'Test task')

        candidate = ExplorationCandidate(
            candidate_id='test_1',
            dimension=ExplorationDimension.PATH_ALTERNATIVES,
            description='Try option',
            rationale='Test',
        )

        # Only 2 attempts
        memory.record_attempt(
            candidate=candidate,
            action='attempt 1',
            outcome='failure',
            outcome_details='failed',
            failure_context={},
        )

        pattern = stuck_detector.analyze_failure_pattern()
        assert pattern['has_pattern'] is False

    def test_no_memory_graceful_handling(self, state, detector):
        """Test graceful handling when no exploration memory."""
        stuck = EnhancedStuckDetector(state=state, failure_detector=detector)

        # Should not crash without memory
        assert not stuck.is_stuck()
        assert not stuck._is_exploration_stuck()
        assert not stuck.should_trigger_reflection()

        pattern = stuck.analyze_failure_pattern()
        assert pattern['has_pattern'] is False

    def test_exploration_stuck_updates_analysis(self, stuck_detector, detector, memory):
        """Test that exploration stuck updates analysis object."""
        obs = ErrorObservation(content="FileNotFoundError: 'file.txt'")
        failure = detector.detect_enhanced_failure(obs)
        memory.start_exploration(failure, 'Test task')

        candidate = ExplorationCandidate(
            candidate_id='test',
            dimension=ExplorationDimension.PATH_ALTERNATIVES,
            description='Try option',
            rationale='Test',
        )

        # Create stuck condition
        for i in range(10):
            candidate.candidate_id = f'test_{i}'
            memory.record_attempt(
                candidate=candidate,
                action=f'attempt {i}',
                outcome='failure',
                outcome_details='failed',
                failure_context={},
            )

        # Trigger stuck detection
        is_stuck = stuck_detector.is_stuck()

        # Should have analysis
        assert stuck_detector.exploration_stuck_analysis is not None
        if is_stuck:
            assert stuck_detector.exploration_stuck_analysis.is_exploration_stuck
