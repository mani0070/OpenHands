"""Failure detection and classification for agent actions."""

import re
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field

from openhands.events.observation import ErrorObservation, Observation
from openhands.events.observation.commands import CmdOutputObservation


class FailureType(Enum):
    """Types of failures the agent can encounter."""

    COMMAND_ERROR = "command_error"
    SYNTAX_ERROR = "syntax_error"
    LOGIC_ERROR = "logic_error"
    TIMEOUT = "timeout"
    INFINITE_LOOP = "infinite_loop"
    INCORRECT_OUTPUT = "incorrect_output"
    MISSING_DEPENDENCY = "missing_dependency"
    PERMISSION_ERROR = "permission_error"
    FILE_NOT_FOUND = "file_not_found"
    NETWORK_ERROR = "network_error"
    UNKNOWN = "unknown"


class FailureAnalysis(BaseModel):
    """Analysis of a detected failure."""

    failure_type: FailureType
    description: str
    context: dict[str, Any] = Field(default_factory=dict)
    severity: float = Field(ge=0.0, le=1.0)  # 0.0 to 1.0
    recoverable: bool
    suggested_actions: list[str] = Field(default_factory=list)
    error_message: str = ""
    observation_content: str = ""


class FailureDetector:
    """Detects and classifies agent failures."""

    # Patterns for detecting specific error types
    SYNTAX_ERROR_PATTERNS = [
        r"SyntaxError",
        r"IndentationError",
        r"TabError",
        r"unexpected token",
        r"invalid syntax",
    ]

    PERMISSION_ERROR_PATTERNS = [
        r"Permission denied",
        r"PermissionError",
        r"Access is denied",
        r"Operation not permitted",
    ]

    FILE_NOT_FOUND_PATTERNS = [
        r"FileNotFoundError",
        r"No such file or directory",
        r"cannot find",
        r"does not exist",
    ]

    MISSING_DEPENDENCY_PATTERNS = [
        r"ModuleNotFoundError",
        r"ImportError",
        r"No module named",
        r"cannot import",
        r"command not found",
    ]

    NETWORK_ERROR_PATTERNS = [
        r"ConnectionError",
        r"TimeoutError",
        r"Connection refused",
        r"Network is unreachable",
        r"Unable to connect",
    ]

    def __init__(self):
        """Initialize the failure detector."""
        self.failure_history: list[FailureAnalysis] = []

    def detect_failure(self, observation: Observation) -> FailureAnalysis | None:
        """
        Detect if observation indicates a failure.

        Args:
            observation: The observation to analyze

        Returns:
            FailureAnalysis if failure detected, None otherwise
        """
        # Check for explicit error observations
        if isinstance(observation, ErrorObservation):
            return self._analyze_error_observation(observation)

        # Check for command failures
        if isinstance(observation, CmdOutputObservation):
            if observation.exit_code != 0:
                return self._analyze_command_failure(observation)

        # Check for other failure indicators in content
        if hasattr(observation, "content") and observation.content:
            content = str(observation.content)
            if self._contains_error_indicators(content):
                return self._analyze_content_failure(observation, content)

        return None

    def classify_failure(self, error_content: str) -> FailureType:
        """
        Classify the type of failure based on error content.

        Args:
            error_content: The error message or output

        Returns:
            FailureType enum value
        """
        error_lower = error_content.lower()

        # Check syntax errors
        for pattern in self.SYNTAX_ERROR_PATTERNS:
            if re.search(pattern, error_content, re.IGNORECASE):
                return FailureType.SYNTAX_ERROR

        # Check permission errors
        for pattern in self.PERMISSION_ERROR_PATTERNS:
            if re.search(pattern, error_content, re.IGNORECASE):
                return FailureType.PERMISSION_ERROR

        # Check file not found errors
        for pattern in self.FILE_NOT_FOUND_PATTERNS:
            if re.search(pattern, error_content, re.IGNORECASE):
                return FailureType.FILE_NOT_FOUND

        # Check missing dependency errors
        for pattern in self.MISSING_DEPENDENCY_PATTERNS:
            if re.search(pattern, error_content, re.IGNORECASE):
                return FailureType.MISSING_DEPENDENCY

        # Check network errors
        for pattern in self.NETWORK_ERROR_PATTERNS:
            if re.search(pattern, error_content, re.IGNORECASE):
                return FailureType.NETWORK_ERROR

        # Check timeout
        if "timeout" in error_lower or "timed out" in error_lower:
            return FailureType.TIMEOUT

        return FailureType.UNKNOWN

    def is_recoverable(self, failure_analysis: FailureAnalysis) -> bool:
        """
        Determine if a failure is recoverable.

        Args:
            failure_analysis: The failure analysis to evaluate

        Returns:
            True if recoverable, False otherwise
        """
        # Non-recoverable failure types
        non_recoverable = {
            FailureType.PERMISSION_ERROR,
            FailureType.NETWORK_ERROR,
        }

        if failure_analysis.failure_type in non_recoverable:
            return False

        # High severity failures are typically not recoverable
        if failure_analysis.severity > 0.8:
            return False

        return True

    def _analyze_error_observation(
        self, observation: ErrorObservation
    ) -> FailureAnalysis:
        """Analyze an ErrorObservation."""
        error_content = str(observation.content)
        failure_type = self.classify_failure(error_content)

        return FailureAnalysis(
            failure_type=failure_type,
            description=f"Error observation: {failure_type.value}",
            context={"observation_type": "ErrorObservation"},
            severity=0.7,
            recoverable=self._is_type_recoverable(failure_type),
            suggested_actions=self._suggest_actions(failure_type, error_content),
            error_message=error_content,
            observation_content=error_content,
        )

    def _analyze_command_failure(
        self, observation: CmdOutputObservation
    ) -> FailureAnalysis:
        """Analyze a failed command execution."""
        content = str(observation.content)
        exit_code = observation.exit_code
        failure_type = self.classify_failure(content)

        severity = 0.5 if exit_code == 1 else 0.7

        return FailureAnalysis(
            failure_type=failure_type,
            description=f"Command failed with exit code {exit_code}",
            context={
                "exit_code": exit_code,
                "command": getattr(observation, "command", "unknown"),
            },
            severity=severity,
            recoverable=True,
            suggested_actions=self._suggest_actions(failure_type, content),
            error_message=content,
            observation_content=content,
        )

    def _analyze_content_failure(
        self, observation: Observation, content: str
    ) -> FailureAnalysis:
        """Analyze failures detected in observation content."""
        failure_type = self.classify_failure(content)

        return FailureAnalysis(
            failure_type=failure_type,
            description=f"Failure detected in observation content: {failure_type.value}",
            context={"observation_type": type(observation).__name__},
            severity=0.5,
            recoverable=True,
            suggested_actions=self._suggest_actions(failure_type, content),
            error_message=content,
            observation_content=content,
        )

    def _contains_error_indicators(self, content: str) -> bool:
        """Check if content contains error indicators."""
        error_keywords = [
            "error",
            "failed",
            "exception",
            "traceback",
            "fatal",
            "critical",
        ]
        content_lower = content.lower()
        return any(keyword in content_lower for keyword in error_keywords)

    def _is_type_recoverable(self, failure_type: FailureType) -> bool:
        """Check if a failure type is generally recoverable."""
        non_recoverable = {
            FailureType.PERMISSION_ERROR,
            FailureType.NETWORK_ERROR,
        }
        return failure_type not in non_recoverable

    def _suggest_actions(
        self, failure_type: FailureType, error_content: str
    ) -> list[str]:
        """Suggest corrective actions based on failure type."""
        suggestions = {
            FailureType.SYNTAX_ERROR: [
                "Review the code syntax carefully",
                "Check for missing parentheses, brackets, or quotes",
                "Verify proper indentation",
                "Use a linter to identify syntax issues",
            ],
            FailureType.FILE_NOT_FOUND: [
                "Verify the file path is correct",
                "Check if the file exists using ls or find",
                "Consider creating the file if it should exist",
                "Use absolute paths instead of relative paths",
            ],
            FailureType.MISSING_DEPENDENCY: [
                "Install the missing dependency",
                "Check if the module name is correct",
                "Verify the package is in the correct environment",
                "Update import statements if module name changed",
            ],
            FailureType.PERMISSION_ERROR: [
                "Check file/directory permissions",
                "Consider using sudo if appropriate",
                "Verify you have necessary access rights",
                "Contact administrator for access",
            ],
            FailureType.COMMAND_ERROR: [
                "Verify command syntax and arguments",
                "Check command documentation",
                "Test command with simpler arguments first",
                "Ensure command is available in PATH",
            ],
            FailureType.TIMEOUT: [
                "Increase timeout limit if appropriate",
                "Optimize the operation for better performance",
                "Break down into smaller operations",
                "Check for blocking operations",
            ],
        }

        return suggestions.get(
            failure_type, ["Analyze the error message", "Try alternative approach"]
        )

    def add_to_history(self, failure: FailureAnalysis) -> None:
        """Add failure to history for pattern detection."""
        self.failure_history.append(failure)

    def detect_repeated_failures(self, window: int = 5) -> bool:
        """
        Detect if the same type of failure is repeating.

        Args:
            window: Number of recent failures to check

        Returns:
            True if repeated failures detected
        """
        if len(self.failure_history) < 2:
            return False

        recent = self.failure_history[-window:]
        if len(recent) < 2:
            return False

        # Check if all recent failures are of the same type
        first_type = recent[0].failure_type
        return all(f.failure_type == first_type for f in recent)
