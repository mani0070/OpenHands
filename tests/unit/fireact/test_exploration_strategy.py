"""Tests for ExplorationStrategy."""

import pytest

from openhands.events.observation.commands import CmdOutputObservation
from openhands.events.observation.error import ErrorObservation
from openhands.fireact.enhanced_failure_detector import (
    EnhancedFailureAnalysis,
    EnhancedFailureDetector,
    EnhancedFailureType,
)
from openhands.fireact.exploration_memory import ExplorationMemory
from openhands.fireact.exploration_strategy import (
    ExplorationCandidate,
    ExplorationDimension,
    ExplorationStrategy,
)


class TestExplorationStrategy:
    """Test suite for ExplorationStrategy."""

    @pytest.fixture
    def strategy(self):
        """Create exploration strategy instance."""
        return ExplorationStrategy()

    @pytest.fixture
    def detector(self):
        """Create failure detector instance."""
        return EnhancedFailureDetector()

    @pytest.fixture
    def memory(self):
        """Create exploration memory instance."""
        return ExplorationMemory()

    def test_command_not_found_candidates(self, strategy, detector, memory):
        """Test candidate generation for command not found errors."""
        # Create command not found observation
        obs = CmdOutputObservation(
            command='nonexistentcmd',
            content='bash: nonexistentcmd: command not found',
            command_id=1,
            exit_code=127,
        )

        # Detect failure
        failure = detector.detect_enhanced_failure(obs)

        # Generate candidates
        candidates = strategy.generate_exploration_candidates(
            failure, memory, state={}
        )

        # Verify candidates were generated
        assert len(candidates) > 0
        assert all(isinstance(c, ExplorationCandidate) for c in candidates)

        # Check for specific exploration dimensions
        dimensions = {c.dimension for c in candidates}
        assert ExplorationDimension.TOOL_ALTERNATIVES in dimensions

        # Verify candidate properties
        check_candidate = candidates[0]
        assert check_candidate.candidate_id.startswith('cmd_not_found_check_')
        assert 'nonexistentcmd' in check_candidate.description.lower()
        assert check_candidate.action_template  # Should have action template
        assert check_candidate.rationale  # Should have rationale
        assert 0 <= check_candidate.estimated_success_probability <= 1.0

        # Check for install candidate
        install_candidates = [
            c for c in candidates if 'install' in c.description.lower()
        ]
        assert len(install_candidates) > 0

    def test_invalid_command_args_candidates(self, strategy, detector, memory):
        """Test candidate generation for invalid command arguments."""
        obs = CmdOutputObservation(
            command='ls --invalid-option',
            content='ls: invalid option -- invalid-option',
            command_id=1,
            exit_code=1,
        )

        failure = detector.detect_enhanced_failure(obs)
        candidates = strategy.generate_exploration_candidates(
            failure, memory, state={}
        )

        # Verify candidates
        assert len(candidates) > 0

        # Check for help documentation candidate
        help_candidates = [c for c in candidates if 'help' in c.description.lower()]
        assert len(help_candidates) > 0

        help_candidate = help_candidates[0]
        assert ExplorationDimension.PARAMETER_VALUES == help_candidate.dimension
        assert '--help' in help_candidate.action_template

        # Check for minimal args candidate
        minimal_candidates = [
            c for c in candidates if 'minimal' in c.description.lower()
        ]
        assert len(minimal_candidates) > 0

    def test_file_not_found_candidates(self, strategy, detector, memory):
        """Test candidate generation for file not found errors."""
        obs = ErrorObservation(
            content="FileNotFoundError: [Errno 2] No such file or directory: 'missing.txt'"
        )

        failure = detector.detect_enhanced_failure(obs)
        candidates = strategy.generate_exploration_candidates(
            failure, memory, state={}
        )

        # Verify candidates
        assert len(candidates) > 0

        # Check for search candidates
        search_candidates = [c for c in candidates if 'search' in c.description.lower()]
        assert len(search_candidates) > 0

        search_candidate = search_candidates[0]
        assert ExplorationDimension.PATH_ALTERNATIVES == search_candidate.dimension
        assert 'find' in search_candidate.action_template

        # Check for glob pattern candidates
        glob_candidates = [c for c in candidates if 'glob' in c.description.lower()]
        assert len(glob_candidates) > 0

    def test_permission_denied_candidates(self, strategy, detector, memory):
        """Test candidate generation for permission denied errors."""
        obs = ErrorObservation(
            content="PermissionError: [Errno 13] Permission denied: '/etc/secret.conf'"
        )

        failure = detector.detect_enhanced_failure(obs)
        candidates = strategy.generate_exploration_candidates(
            failure, memory, state={}
        )

        # Verify candidates
        assert len(candidates) > 0

        # Check for tmp directory candidate
        tmp_candidates = [c for c in candidates if 'tmp' in c.description.lower()]
        assert len(tmp_candidates) > 0

        # Check for permission check candidate
        check_candidates = [c for c in candidates if 'check permissions' in c.description.lower()]
        assert len(check_candidates) > 0

    def test_syntax_error_candidates(self, strategy, detector, memory):
        """Test candidate generation for syntax errors."""
        obs = ErrorObservation(
            content='SyntaxError: unterminated string literal (detected at line 5)'
        )

        failure = detector.detect_enhanced_failure(obs)
        candidates = strategy.generate_exploration_candidates(
            failure, memory, state={}
        )

        # Verify candidates
        assert len(candidates) > 0

        # Check for syntax validation candidates
        validator_candidates = [c for c in candidates if 'validate' in c.description.lower() or 'validator' in c.candidate_id]
        assert len(validator_candidates) > 0

        # Check for simplified code candidates
        simplified_candidates = [c for c in candidates if 'simplified' in c.description.lower()]
        assert len(simplified_candidates) > 0

    def test_dependency_not_installed_candidates(self, strategy, detector, memory):
        """Test candidate generation for missing dependencies."""
        obs = ErrorObservation(content="ModuleNotFoundError: No module named 'requests'")

        failure = detector.detect_enhanced_failure(obs)
        candidates = strategy.generate_exploration_candidates(
            failure, memory, state={}
        )

        # Verify candidates
        assert len(candidates) > 0

        # Check for pip install candidate
        install_candidates = [
            c for c in candidates if 'pip install' in c.action_template
        ]
        assert len(install_candidates) > 0

        install_candidate = install_candidates[0]
        assert 'requests' in install_candidate.action_template
        assert install_candidate.estimated_success_probability > 0.5  # High confidence

        # Check for alternative package names
        alt_candidates = [
            c for c in candidates if 'alternative' in c.description.lower()
        ]
        assert len(alt_candidates) > 0

    def test_candidate_ranking(self, strategy, detector, memory):
        """Test that candidates are properly ranked."""
        obs = CmdOutputObservation(
            command='nonexistentcmd',
            content='bash: nonexistentcmd: command not found',
            command_id=1,
            exit_code=127,
        )

        failure = detector.detect_enhanced_failure(obs)
        candidates = strategy.generate_exploration_candidates(
            failure, memory, state={}
        )

        # Verify ranking (lower priority comes first)
        for i in range(len(candidates) - 1):
            current = candidates[i]
            next_candidate = candidates[i + 1]

            # Priority should be non-decreasing
            assert current.priority <= next_candidate.priority

            # If same priority, higher success probability should come first
            if current.priority == next_candidate.priority:
                assert (
                    current.estimated_success_probability
                    >= next_candidate.estimated_success_probability
                )

    def test_exploration_dimensions(self, strategy, detector, memory):
        """Test that different failure types map to appropriate exploration dimensions."""
        test_cases = [
            # (observation, expected_dimensions)
            (
                CmdOutputObservation(
                    command='badcmd',
                    content='command not found',
                    command_id=1,
                    exit_code=127,
                ),
                {ExplorationDimension.TOOL_ALTERNATIVES},
            ),
            (
                ErrorObservation(content="FileNotFoundError: 'file.txt'"),
                {ExplorationDimension.PATH_ALTERNATIVES},
            ),
            (
                ErrorObservation(content="ModuleNotFoundError: No module named 'pkg'"),
                {ExplorationDimension.TOOL_ALTERNATIVES},
            ),
        ]

        for obs, expected_dimensions in test_cases:
            failure = detector.detect_enhanced_failure(obs)
            candidates = strategy.generate_exploration_candidates(
                failure, memory, state={}
            )

            candidate_dimensions = {c.dimension for c in candidates}
            assert expected_dimensions.issubset(
                candidate_dimensions
            ), f'Expected {expected_dimensions} in {candidate_dimensions}'

    def test_candidate_uniqueness(self, strategy, detector, memory):
        """Test that candidates have unique IDs."""
        obs = CmdOutputObservation(
            command='badcmd',
            content='command not found',
            command_id=1,
            exit_code=127,
        )

        failure = detector.detect_enhanced_failure(obs)
        candidates = strategy.generate_exploration_candidates(
            failure, memory, state={}
        )

        # Check all candidate IDs are unique
        candidate_ids = [c.candidate_id for c in candidates]
        assert len(candidate_ids) == len(
            set(candidate_ids)
        ), 'Duplicate candidate IDs found'

    def test_generic_exploration_fallback(self, strategy, memory):
        """Test that generic exploration is used for unknown failure types."""
        from openhands.reflection.failure_detector import FailureType
        from openhands.fireact.enhanced_failure_detector import ExplorationHint
        
        # Create a failure analysis with generic type
        failure = EnhancedFailureAnalysis(
            enhanced_type=EnhancedFailureType.UNKNOWN,
            base_failure_type=FailureType.UNKNOWN,
            description='Unknown failure',
            severity=0.5,
            recoverable=True,
            failure_context={},
            exploration_hint=ExplorationHint(
                primary_suggestion='Analyze error',
                alternative_approaches=[],
                tools_to_try=[],
            ),
            failure_signature='unknown_error',
        )

        candidates = strategy.generate_exploration_candidates(
            failure, memory, state={}
        )

        # Should still generate some candidates
        assert len(candidates) > 0

        # Check for generic exploration candidates
        generic_candidates = [
            c
            for c in candidates
            if c.dimension == ExplorationDimension.APPROACH_ALTERNATIVES
        ]
        assert len(generic_candidates) > 0

    def test_candidate_properties_validation(self, strategy, detector, memory):
        """Test that all generated candidates have valid properties."""
        obs = CmdOutputObservation(
            command='badcmd',
            content='command not found',
            command_id=1,
            exit_code=127,
        )

        failure = detector.detect_enhanced_failure(obs)
        candidates = strategy.generate_exploration_candidates(
            failure, memory, state={}
        )

        for candidate in candidates:
            # Check required fields
            assert candidate.candidate_id, 'Candidate missing ID'
            assert candidate.dimension, 'Candidate missing dimension'
            assert candidate.description, 'Candidate missing description'
            assert candidate.rationale, 'Candidate missing rationale'

            # Check probability range
            assert (
                0.0 <= candidate.estimated_success_probability <= 1.0
            ), f'Invalid probability: {candidate.estimated_success_probability}'

            # Check priority is positive
            assert candidate.priority > 0, f'Invalid priority: {candidate.priority}'

    def test_context_aware_candidates(self, strategy, detector, memory):
        """Test that candidates incorporate failure context."""
        obs = ErrorObservation(
            content="FileNotFoundError: [Errno 2] No such file or directory: '/path/to/data.csv'"
        )

        failure = detector.detect_enhanced_failure(obs)
        candidates = strategy.generate_exploration_candidates(
            failure, memory, state={}
        )

        # Check that candidates reference the specific file
        file_specific = [
            c for c in candidates if 'data.csv' in c.description or 'data.csv' in c.action_template
        ]
        assert len(file_specific) > 0, 'Candidates should reference specific file from error'

    def test_multiple_exploration_paths(self, strategy, detector, memory):
        """Test that multiple exploration paths are generated for same failure."""
        obs = CmdOutputObservation(
            command='ls --invalid',
            content='ls: invalid option',
            command_id=1,
            exit_code=1,
        )

        failure = detector.detect_enhanced_failure(obs)
        candidates = strategy.generate_exploration_candidates(
            failure, memory, state={}
        )

        # Should have multiple candidates with different approaches
        assert len(candidates) >= 2, 'Should generate multiple exploration paths'

        # Candidates should offer different strategies
        descriptions = [c.description for c in candidates]
        assert len(set(descriptions)) == len(
            descriptions
        ), 'Each candidate should offer unique approach'
