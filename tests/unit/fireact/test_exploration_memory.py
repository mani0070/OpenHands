"""Tests for ExplorationMemory."""

import pytest
from datetime import datetime

from openhands.events.observation.error import ErrorObservation
from openhands.fireact.enhanced_failure_detector import (
    EnhancedFailureDetector,
    EnhancedFailureType,
)
from openhands.fireact.exploration_memory import (
    ExplorationAttempt,
    ExplorationMemory,
    ExplorationPath,
)
from openhands.fireact.exploration_strategy import (
    ExplorationCandidate,
    ExplorationDimension,
)


class TestExplorationMemory:
    """Test suite for ExplorationMemory."""

    @pytest.fixture
    def memory(self):
        """Create exploration memory instance."""
        return ExplorationMemory()

    @pytest.fixture
    def detector(self):
        """Create failure detector instance."""
        return EnhancedFailureDetector()

    @pytest.fixture
    def sample_failure(self, detector):
        """Create a sample failure analysis."""
        obs = ErrorObservation(content="FileNotFoundError: 'data.txt'")
        return detector.detect_enhanced_failure(obs)

    @pytest.fixture
    def sample_candidate(self):
        """Create a sample exploration candidate."""
        return ExplorationCandidate(
            candidate_id='test_candidate_1',
            dimension=ExplorationDimension.PATH_ALTERNATIVES,
            description='Search for file in workspace',
            action_template='find . -name "data.txt"',
            rationale='File might be in different location',
            estimated_success_probability=0.7,
            priority=1,
        )

    def test_start_exploration(self, memory, sample_failure):
        """Test starting a new exploration path."""
        # Initially no current path
        assert memory.current_path is None

        # Start exploration
        memory.start_exploration(sample_failure, 'Find missing file')

        # Verify path created
        assert memory.current_path is not None
        assert memory.current_path.task_description == 'Find missing file'
        assert memory.current_path.status == 'exploring'
        assert memory.current_path.total_attempts == 0
        assert len(memory.current_path.attempts) == 0

        # Check initial failure stored
        initial_failure = memory.current_path.initial_failure
        assert initial_failure['enhanced_type'] == sample_failure.enhanced_type.value
        assert initial_failure['failure_signature'] == sample_failure.failure_signature

    def test_record_attempt(self, memory, sample_failure, sample_candidate):
        """Test recording an exploration attempt."""
        # Start exploration
        memory.start_exploration(sample_failure, 'Test task')

        # Record attempt
        attempt = memory.record_attempt(
            candidate=sample_candidate,
            action='find . -name "data.txt"',
            outcome='success',
            outcome_details='File found in /tmp/data.txt',
            failure_context={'file_name': 'data.txt'},
        )

        # Verify attempt recorded
        assert attempt is not None
        assert attempt.candidate_id == 'test_candidate_1'
        assert attempt.outcome == 'success'
        assert attempt.exploration_dimension == ExplorationDimension.PATH_ALTERNATIVES

        # Verify added to current path
        assert memory.current_path.total_attempts == 1
        assert len(memory.current_path.attempts) == 1
        assert memory.current_path.attempts[0] == attempt

    def test_has_tried_detection(self, memory, sample_failure, sample_candidate):
        """Test detection of already-tried candidates."""
        memory.start_exploration(sample_failure, 'Test task')

        # Initially not tried
        assert not memory.has_tried(
            sample_candidate, {'file_name': 'data.txt'}
        )

        # Record attempt
        memory.record_attempt(
            candidate=sample_candidate,
            action='find . -name "data.txt"',
            outcome='failure',
            outcome_details='File not found',
            failure_context={'file_name': 'data.txt'},
        )

        # Now should detect as tried
        assert memory.has_tried(
            sample_candidate, {'file_name': 'data.txt'}
        )

    def test_get_untried_candidates(self, memory, sample_failure):
        """Test filtering untried candidates."""
        memory.start_exploration(sample_failure, 'Test task')

        # Create multiple candidates
        candidates = [
            ExplorationCandidate(
                candidate_id='candidate_1',
                dimension=ExplorationDimension.PATH_ALTERNATIVES,
                description='Option 1',
                rationale='Test',
            ),
            ExplorationCandidate(
                candidate_id='candidate_2',
                dimension=ExplorationDimension.TOOL_ALTERNATIVES,
                description='Option 2',
                rationale='Test',
            ),
            ExplorationCandidate(
                candidate_id='candidate_3',
                dimension=ExplorationDimension.APPROACH_ALTERNATIVES,
                description='Option 3',
                rationale='Test',
            ),
        ]

        # Initially all untried
        untried = memory.get_untried_candidates(candidates)
        assert len(untried) == 3

        # Try first candidate
        memory.record_attempt(
            candidate=candidates[0],
            action='test action',
            outcome='failure',
            outcome_details='failed',
            failure_context={'file_name': 'data.txt'},
        )

        # Now should have 2 untried
        untried = memory.get_untried_candidates(candidates)
        assert len(untried) == 2
        assert candidates[0] not in untried
        assert candidates[1] in untried
        assert candidates[2] in untried

    def test_mark_resolved(self, memory, sample_failure, sample_candidate):
        """Test marking exploration path as resolved."""
        memory.start_exploration(sample_failure, 'Test task')

        # Record successful attempt
        attempt = memory.record_attempt(
            candidate=sample_candidate,
            action='find . -name "data.txt"',
            outcome='success',
            outcome_details='File found',
            failure_context={'file_name': 'data.txt'},
        )

        # Mark as resolved
        memory.mark_resolved(attempt.attempt_id)

        # Verify status
        assert memory.current_path.status == 'resolved'
        assert memory.current_path.resolution_attempt_id == attempt.attempt_id
        assert memory.current_path.completed_at is not None

    def test_mark_stuck(self, memory, sample_failure):
        """Test marking exploration path as stuck."""
        memory.start_exploration(sample_failure, 'Test task')

        # Mark as stuck
        memory.mark_stuck('Exhausted all exploration options')

        # Verify status
        assert memory.current_path.status == 'stuck'
        assert memory.current_path.completed_at is not None

    def test_get_successful_patterns(self, memory, detector):
        """Test retrieving successful exploration patterns."""
        # Create first failure
        obs1 = ErrorObservation(content="FileNotFoundError: 'file1.txt'")
        failure1 = detector.detect_enhanced_failure(obs1)

        memory.start_exploration(failure1, 'Task 1')

        # Record successful attempt
        candidate1 = ExplorationCandidate(
            candidate_id='success_candidate',
            dimension=ExplorationDimension.PATH_ALTERNATIVES,
            description='Search workspace',
            rationale='Test',
        )

        memory.record_attempt(
            candidate=candidate1,
            action='find . -name "file1.txt"',
            outcome='success',
            outcome_details='Found',
            failure_context={'file_name': 'file1.txt'},
        )

        memory.mark_resolved('test_id')

        # Start new exploration with same failure type
        obs2 = ErrorObservation(content="FileNotFoundError: 'file2.txt'")
        failure2 = detector.detect_enhanced_failure(obs2)

        memory.start_exploration(failure2, 'Task 2')

        # Get successful patterns (use the actual detected failure type)
        patterns = memory.get_successful_patterns(
            failure1.enhanced_type
        )

        # Should find the successful attempt from previous path
        assert len(patterns) > 0
        assert any(p.candidate_id == 'success_candidate' for p in patterns)

    def test_calculate_recovery_rate(self, memory, sample_failure, sample_candidate):
        """Test recovery rate calculation."""
        # Initially 0% (no paths)
        assert memory.calculate_recovery_rate() == 0.0

        # Create first path - resolved
        memory.start_exploration(sample_failure, 'Task 1')
        memory.record_attempt(
            candidate=sample_candidate,
            action='test',
            outcome='success',
            outcome_details='ok',
            failure_context={},
        )
        memory.mark_resolved('test_id')

        # Should be 100% (1/1 resolved)
        assert memory.calculate_recovery_rate() == 1.0

        # Create second path - stuck
        memory.start_exploration(sample_failure, 'Task 2')
        memory.record_attempt(
            candidate=sample_candidate,
            action='test',
            outcome='failure',
            outcome_details='failed',
            failure_context={},
        )
        memory.mark_stuck('Out of options')

        # Should be 50% (1/2 resolved)
        assert memory.calculate_recovery_rate() == 0.5

    def test_get_exploration_summary(self, memory, sample_failure, sample_candidate):
        """Test getting exploration summary."""
        # No active exploration
        summary = memory.get_exploration_summary()
        assert summary['status'] == 'no_active_exploration'

        # Start exploration
        memory.start_exploration(sample_failure, 'Test task')

        # Record multiple attempts
        memory.record_attempt(
            candidate=sample_candidate,
            action='attempt 1',
            outcome='failure',
            outcome_details='failed',
            failure_context={},
        )

        memory.record_attempt(
            candidate=sample_candidate,
            action='attempt 2',
            outcome='success',
            outcome_details='success',
            failure_context={},
        )

        # Get summary
        summary = memory.get_exploration_summary()

        assert summary['status'] == 'exploring'
        assert summary['total_attempts'] == 2
        assert summary['successful_attempts'] == 1
        assert summary['failed_attempts'] == 1
        assert ExplorationDimension.PATH_ALTERNATIVES.value in summary['dimensions_tried']

    def test_dimension_success_rate(self, memory, sample_failure):
        """Test tracking success rate per dimension."""
        memory.start_exploration(sample_failure, 'Test task')

        # Record attempts with different dimensions
        path_candidate = ExplorationCandidate(
            candidate_id='path_1',
            dimension=ExplorationDimension.PATH_ALTERNATIVES,
            description='Path option',
            rationale='Test',
        )

        tool_candidate = ExplorationCandidate(
            candidate_id='tool_1',
            dimension=ExplorationDimension.TOOL_ALTERNATIVES,
            description='Tool option',
            rationale='Test',
        )

        # PATH_ALTERNATIVES: 2 successes, 1 failure
        memory.record_attempt(
            candidate=path_candidate,
            action='test',
            outcome='success',
            outcome_details='ok',
            failure_context={},
        )

        path_candidate.candidate_id = 'path_2'
        memory.record_attempt(
            candidate=path_candidate,
            action='test',
            outcome='success',
            outcome_details='ok',
            failure_context={},
        )

        path_candidate.candidate_id = 'path_3'
        memory.record_attempt(
            candidate=path_candidate,
            action='test',
            outcome='failure',
            outcome_details='failed',
            failure_context={},
        )

        # TOOL_ALTERNATIVES: 1 success
        memory.record_attempt(
            candidate=tool_candidate,
            action='test',
            outcome='success',
            outcome_details='ok',
            failure_context={},
        )

        # Check success rates
        path_rate = memory.get_dimension_success_rate(ExplorationDimension.PATH_ALTERNATIVES)
        assert path_rate == pytest.approx(2/3, rel=0.01)  # 2 successes out of 3

        tool_rate = memory.get_dimension_success_rate(ExplorationDimension.TOOL_ALTERNATIVES)
        assert tool_rate == 1.0  # 1 success out of 1

    def test_multiple_exploration_paths(self, memory, detector):
        """Test handling multiple exploration paths."""
        # First path
        obs1 = ErrorObservation(content="FileNotFoundError: 'file1.txt'")
        failure1 = detector.detect_enhanced_failure(obs1)
        memory.start_exploration(failure1, 'Task 1')

        candidate1 = ExplorationCandidate(
            candidate_id='c1',
            dimension=ExplorationDimension.PATH_ALTERNATIVES,
            description='Option 1',
            rationale='Test',
        )

        memory.record_attempt(
            candidate=candidate1,
            action='test',
            outcome='success',
            outcome_details='ok',
            failure_context={},
        )
        memory.mark_resolved('test')

        # Verify first path in history
        assert len(memory.path_history) == 0  # Current path not yet in history

        # Second path
        obs2 = ErrorObservation(content="ImportError: No module named 'missing'")
        failure2 = detector.detect_enhanced_failure(obs2)
        memory.start_exploration(failure2, 'Task 2')

        # First path should now be in history
        assert len(memory.path_history) == 1
        assert memory.path_history[0].task_description == 'Task 1'

        # Current path should be the new one
        assert memory.current_path.task_description == 'Task 2'

    def test_failure_outcome_tracking(self, memory, sample_failure, sample_candidate):
        """Test tracking outcomes per failure signature."""
        memory.start_exploration(sample_failure, 'Test task')

        # Record multiple attempts
        memory.record_attempt(
            candidate=sample_candidate,
            action='test1',
            outcome='failure',
            outcome_details='failed',
            failure_context={},
        )

        sample_candidate.candidate_id = 'candidate_2'
        memory.record_attempt(
            candidate=sample_candidate,
            action='test2',
            outcome='success',
            outcome_details='success',
            failure_context={},
        )

        sample_candidate.candidate_id = 'candidate_3'
        memory.record_attempt(
            candidate=sample_candidate,
            action='test3',
            outcome='failure',
            outcome_details='failed',
            failure_context={},
        )

        # Check outcome map
        failure_sig = sample_failure.failure_signature
        assert failure_sig in memory.failure_outcome_map
        outcomes = memory.failure_outcome_map[failure_sig]
        assert 'success' in outcomes
        assert outcomes.count('failure') == 2
        assert outcomes.count('success') == 1

    def test_context_similarity_matching(self, memory, sample_failure):
        """Test context similarity matching for deduplication."""
        memory.start_exploration(sample_failure, 'Test task')

        candidate1 = ExplorationCandidate(
            candidate_id='test_cmd',
            dimension=ExplorationDimension.COMMAND_ALTERNATIVES,
            description='Try command',
            rationale='Test',
        )

        # Record with specific context
        memory.record_attempt(
            candidate=candidate1,
            action='ls -la',
            outcome='failure',
            outcome_details='failed',
            failure_context={'command_name': 'ls', 'file_name': 'data.txt'},
        )

        # Should detect as tried with same context
        assert memory.has_tried(
            candidate1,
            {'command_name': 'ls', 'file_name': 'data.txt'}
        )

        # Should NOT detect as tried with different context
        assert not memory.has_tried(
            candidate1,
            {'command_name': 'find', 'file_name': 'other.txt'}
        )
