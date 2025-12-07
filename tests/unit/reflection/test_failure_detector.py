"""Unit tests for FailureDetector."""

import pytest

from openhands.events.observation import CmdOutputObservation, ErrorObservation
from openhands.reflection import FailureAnalysis, FailureDetector, FailureType


@pytest.fixture
def detector():
    """Create a FailureDetector instance for testing."""
    return FailureDetector()


class TestFailureDetection:
    """Test failure detection functionality."""

    def test_detect_command_error(self, detector):
        """Test detecting command execution errors."""
        observation = CmdOutputObservation(
            content='Command output',
            command='test_command',
            exit_code=1,
            command_id=-1,
        )
        
        failure = detector.detect_failure(observation)
        
        assert failure is not None
        assert isinstance(failure, FailureAnalysis)
        assert failure.failure_type in [FailureType.COMMAND_ERROR, FailureType.UNKNOWN]

    def test_detect_syntax_error(self, detector):
        """Test detecting syntax errors."""
        observation = ErrorObservation(
            content='SyntaxError: invalid syntax at line 10'
        )
        
        failure = detector.detect_failure(observation)
        
        assert failure is not None
        assert failure.failure_type == FailureType.SYNTAX_ERROR
        assert 'SyntaxError' in failure.error_message

    def test_detect_file_not_found(self, detector):
        """Test detecting file not found errors."""
        observation = CmdOutputObservation(
            content='cat: test.txt: No such file or directory',
            command='cat test.txt',
            exit_code=1,
            command_id=-1,
        )
        
        failure = detector.detect_failure(observation)
        
        assert failure is not None
        assert failure.failure_type == FailureType.FILE_NOT_FOUND
        assert 'No such file' in failure.error_message

    def test_detect_permission_error(self, detector):
        """Test detecting permission errors."""
        observation = ErrorObservation(content='PermissionError: Access is denied')
        
        failure = detector.detect_failure(observation)
        
        assert failure is not None
        assert failure.failure_type == FailureType.PERMISSION_ERROR
        assert 'denied' in failure.error_message.lower()

    def test_detect_missing_dependency(self, detector):
        """Test detecting missing dependency errors."""
        observation = ErrorObservation(
            content='ModuleNotFoundError: No module named "requests"'
        )
        
        failure = detector.detect_failure(observation)
        
        assert failure is not None
        assert failure.failure_type == FailureType.MISSING_DEPENDENCY
        assert 'ModuleNotFoundError' in failure.error_message

    def test_detect_timeout(self, detector):
        """Test detecting timeout errors."""
        observation = ErrorObservation(content='Error: Connection timed out')
        
        failure = detector.detect_failure(observation)
        
        assert failure is not None
        assert failure.failure_type == FailureType.TIMEOUT

    def test_detect_network_error(self, detector):
        """Test detecting network errors."""
        observation = ErrorObservation(content='ConnectionError: Network is unreachable')
        
        failure = detector.detect_failure(observation)
        
        assert failure is not None
        assert failure.failure_type == FailureType.NETWORK_ERROR

    def test_no_failure_on_success(self, detector):
        """Test that no failure is detected on successful operations."""
        observation = CmdOutputObservation(
            content='Success output',
            command='test_command',
            exit_code=0,
            command_id=-1,
        )
        
        failure = detector.detect_failure(observation)
        
        assert failure is None


class TestFailureClassification:
    """Test failure classification."""

    def test_classify_syntax_error(self, detector):
        """Test classifying syntax errors."""
        error_content = 'SyntaxError: unexpected token'
        
        failure_type = detector.classify_failure(error_content)
        
        assert failure_type == FailureType.SYNTAX_ERROR

    def test_classify_permission_error(self, detector):
        """Test classifying permission errors."""
        error_content = 'Permission denied: cannot access file'
        
        failure_type = detector.classify_failure(error_content)
        
        assert failure_type == FailureType.PERMISSION_ERROR

    def test_classify_file_not_found(self, detector):
        """Test classifying file not found errors."""
        error_content = 'FileNotFoundError: file.txt does not exist'
        
        failure_type = detector.classify_failure(error_content)
        
        assert failure_type == FailureType.FILE_NOT_FOUND

    def test_classify_missing_dependency(self, detector):
        """Test classifying missing dependency errors."""
        error_content = 'ImportError: cannot import name "module"'
        
        failure_type = detector.classify_failure(error_content)
        
        assert failure_type == FailureType.MISSING_DEPENDENCY

    def test_classify_timeout(self, detector):
        """Test classifying timeout errors."""
        error_content = 'Operation timed out after 30 seconds'
        
        failure_type = detector.classify_failure(error_content)
        
        assert failure_type == FailureType.TIMEOUT

    def test_classify_unknown(self, detector):
        """Test classifying unknown errors."""
        error_content = 'Some random error message'
        
        failure_type = detector.classify_failure(error_content)
        
        assert failure_type == FailureType.UNKNOWN


class TestRecoverability:
    """Test recoverability assessment."""

    def test_recoverable_file_not_found(self, detector):
        """Test that file not found errors are recoverable."""
        failure = FailureAnalysis(
            failure_type=FailureType.FILE_NOT_FOUND,
            description='File not found',
            severity=0.5,
            recoverable=True,
            suggested_actions=[],
            error_message='',
            observation_content='',
        )
        
        assert detector.is_recoverable(failure) is True

    def test_recoverable_syntax_error(self, detector):
        """Test that syntax errors are recoverable."""
        failure = FailureAnalysis(
            failure_type=FailureType.SYNTAX_ERROR,
            description='Syntax error',
            severity=0.6,
            recoverable=True,
            suggested_actions=[],
            error_message='',
            observation_content='',
        )
        
        assert detector.is_recoverable(failure) is True

    def test_non_recoverable_permission_error(self, detector):
        """Test that permission errors are not recoverable."""
        failure = FailureAnalysis(
            failure_type=FailureType.PERMISSION_ERROR,
            description='Permission denied',
            severity=0.7,
            recoverable=False,
            suggested_actions=[],
            error_message='',
            observation_content='',
        )
        
        assert detector.is_recoverable(failure) is False

    def test_non_recoverable_network_error(self, detector):
        """Test that network errors are not recoverable."""
        failure = FailureAnalysis(
            failure_type=FailureType.NETWORK_ERROR,
            description='Network error',
            severity=0.8,
            recoverable=False,
            suggested_actions=[],
            error_message='',
            observation_content='',
        )
        
        assert detector.is_recoverable(failure) is False

    def test_non_recoverable_high_severity(self, detector):
        """Test that high severity failures are not recoverable."""
        failure = FailureAnalysis(
            failure_type=FailureType.COMMAND_ERROR,
            description='Critical error',
            severity=0.9,
            recoverable=True,
            suggested_actions=[],
            error_message='',
            observation_content='',
        )
        
        assert detector.is_recoverable(failure) is False


class TestSuggestedActions:
    """Test suggested corrective actions."""

    def test_suggestions_for_syntax_error(self, detector):
        """Test suggestions for syntax errors."""
        error_content = 'SyntaxError: invalid syntax'
        failure_type = FailureType.SYNTAX_ERROR
        
        suggestions = detector._suggest_actions(failure_type, error_content)
        
        assert len(suggestions) > 0
        assert any('syntax' in s.lower() for s in suggestions)

    def test_suggestions_for_file_not_found(self, detector):
        """Test suggestions for file not found errors."""
        error_content = 'No such file or directory'
        failure_type = FailureType.FILE_NOT_FOUND
        
        suggestions = detector._suggest_actions(failure_type, error_content)
        
        assert len(suggestions) > 0
        assert any('file' in s.lower() or 'path' in s.lower() for s in suggestions)

    def test_suggestions_for_missing_dependency(self, detector):
        """Test suggestions for missing dependency errors."""
        error_content = 'ModuleNotFoundError'
        failure_type = FailureType.MISSING_DEPENDENCY
        
        suggestions = detector._suggest_actions(failure_type, error_content)
        
        assert len(suggestions) > 0
        assert any('install' in s.lower() or 'dependency' in s.lower() for s in suggestions)


class TestFailureHistory:
    """Test failure history tracking."""

    def test_add_to_history(self, detector):
        """Test adding failures to history."""
        failure = FailureAnalysis(
            failure_type=FailureType.FILE_NOT_FOUND,
            description='File not found',
            severity=0.5,
            recoverable=True,
            suggested_actions=[],
            error_message='',
            observation_content='',
        )
        
        detector.add_to_history(failure)
        
        assert len(detector.failure_history) == 1
        assert detector.failure_history[0] == failure

    def test_detect_repeated_failures(self, detector):
        """Test detecting repeated failures of the same type."""
        failure1 = FailureAnalysis(
            failure_type=FailureType.FILE_NOT_FOUND,
            description='File not found 1',
            severity=0.5,
            recoverable=True,
            suggested_actions=[],
            error_message='',
            observation_content='',
        )
        failure2 = FailureAnalysis(
            failure_type=FailureType.FILE_NOT_FOUND,
            description='File not found 2',
            severity=0.5,
            recoverable=True,
            suggested_actions=[],
            error_message='',
            observation_content='',
        )
        
        detector.add_to_history(failure1)
        detector.add_to_history(failure2)
        
        assert detector.detect_repeated_failures() is True

    def test_no_repeated_failures_different_types(self, detector):
        """Test that different failure types are not considered repeated."""
        failure1 = FailureAnalysis(
            failure_type=FailureType.FILE_NOT_FOUND,
            description='File not found',
            severity=0.5,
            recoverable=True,
            suggested_actions=[],
            error_message='',
            observation_content='',
        )
        failure2 = FailureAnalysis(
            failure_type=FailureType.SYNTAX_ERROR,
            description='Syntax error',
            severity=0.6,
            recoverable=True,
            suggested_actions=[],
            error_message='',
            observation_content='',
        )
        
        detector.add_to_history(failure1)
        detector.add_to_history(failure2)
        
        assert detector.detect_repeated_failures() is False

    def test_no_repeated_failures_insufficient_history(self, detector):
        """Test that single failure doesn't trigger repeated detection."""
        failure = FailureAnalysis(
            failure_type=FailureType.FILE_NOT_FOUND,
            description='File not found',
            severity=0.5,
            recoverable=True,
            suggested_actions=[],
            error_message='',
            observation_content='',
        )
        
        detector.add_to_history(failure)
        
        assert detector.detect_repeated_failures() is False
