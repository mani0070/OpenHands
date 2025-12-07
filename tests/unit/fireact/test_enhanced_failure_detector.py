"""Unit tests for EnhancedFailureDetector."""

import pytest

from openhands.events.observation import ErrorObservation
from openhands.events.observation.commands import CmdOutputObservation
from openhands.fireact.enhanced_failure_detector import (
    EnhancedFailureDetector,
    EnhancedFailureType,
)


@pytest.fixture
def detector():
    """Create an EnhancedFailureDetector instance for testing."""
    return EnhancedFailureDetector()


class TestEnhancedFailureDetection:
    """Test enhanced failure detection."""

    def test_detect_command_not_found(self, detector):
        """Test detecting command not found errors."""
        observation = CmdOutputObservation(
            content='bash: foobar: command not found',
            command='foobar',
            exit_code=127,
            command_id=-1,
        )

        failure = detector.detect_enhanced_failure(observation)

        assert failure is not None
        assert failure.enhanced_type == EnhancedFailureType.COMMAND_NOT_FOUND
        assert 'foobar' in failure.failure_context.get('command', '')

    def test_detect_invalid_command_args(self, detector):
        """Test detecting invalid command arguments."""
        observation = CmdOutputObservation(
            content='ls: invalid option -- z\nTry \'ls --help\' for more information.',
            command='ls -z',
            exit_code=2,
            command_id=-1,
        )

        failure = detector.detect_enhanced_failure(observation)

        assert failure is not None
        assert failure.enhanced_type == EnhancedFailureType.COMMAND_INVALID_ARGS
        assert 'ls' in failure.failure_context.get('command_name', '')

    def test_detect_file_not_found(self, detector):
        """Test detecting file not found errors."""
        observation = ErrorObservation(
            content='FileNotFoundError: No such file or directory: \'/path/to/file.txt\''
        )

        failure = detector.detect_enhanced_failure(observation)

        assert failure is not None
        assert failure.enhanced_type in [
            EnhancedFailureType.FILE_NOT_FOUND_WRONG_PATH,
            EnhancedFailureType.FILE_NOT_FOUND_NOT_EXISTS,
        ]

    def test_detect_permission_denied(self, detector):
        """Test detecting permission denied errors."""
        observation = ErrorObservation(
            content='PermissionError: Permission denied: \'/protected/file.txt\''
        )

        failure = detector.detect_enhanced_failure(observation)

        assert failure is not None
        assert failure.enhanced_type == EnhancedFailureType.FILE_PERMISSION_DENIED

    def test_detect_syntax_error_missing_quote(self, detector):
        """Test detecting syntax error with missing quote."""
        observation = ErrorObservation(
            content='SyntaxError: unterminated string literal (detected at line 10)'
        )

        failure = detector.detect_enhanced_failure(observation)

        assert failure is not None
        assert failure.enhanced_type == EnhancedFailureType.SYNTAX_ERROR_MISSING_QUOTE

    def test_detect_import_error(self, detector):
        """Test detecting import/dependency errors."""
        observation = ErrorObservation(
            content='ModuleNotFoundError: No module named \'numpy\''
        )

        failure = detector.detect_enhanced_failure(observation)

        assert failure is not None
        assert failure.enhanced_type == EnhancedFailureType.DEPENDENCY_IMPORT_ERROR
        assert failure.failure_context.get('module_name') == 'numpy'

    def test_exploration_hints_generated(self, detector):
        """Test that exploration hints are generated."""
        observation = CmdOutputObservation(
            content='command not found: kubectl',
            command='kubectl',
            exit_code=127,
            command_id=-1,
        )

        failure = detector.detect_enhanced_failure(observation)

        assert failure is not None
        assert failure.exploration_hint is not None
        assert len(failure.exploration_hint.search_space) > 0
        assert len(failure.exploration_hint.priority_order) > 0

    def test_failure_context_parsing(self, detector):
        """Test that failure context is properly parsed."""
        observation = CmdOutputObservation(
            content='File not found: test.py',
            command='cat test.py',
            exit_code=1,
            command_id=-1,
        )

        failure = detector.detect_enhanced_failure(observation)

        assert failure is not None
        assert 'command' in failure.failure_context
        assert 'cat test.py' in failure.failure_context['command']

    def test_failure_signature_generation(self, detector):
        """Test that unique failure signatures are generated."""
        observation1 = CmdOutputObservation(
            content='command not found: git',
            command='git',
            exit_code=127,
            command_id=-1,
        )

        observation2 = CmdOutputObservation(
            content='command not found: docker',
            command='docker',
            exit_code=127,
            command_id=-1,
        )

        failure1 = detector.detect_enhanced_failure(observation1)
        failure2 = detector.detect_enhanced_failure(observation2)

        assert failure1 is not None
        assert failure2 is not None
        assert failure1.failure_signature != failure2.failure_signature

    def test_no_failure_on_success(self, detector):
        """Test that successful observations are not flagged as failures."""
        observation = CmdOutputObservation(
            content='Success: File created',
            command='touch file.txt',
            exit_code=0,
            command_id=-1,
        )

        failure = detector.detect_enhanced_failure(observation)

        assert failure is None
