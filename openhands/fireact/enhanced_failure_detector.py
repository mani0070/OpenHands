"""Enhanced failure detection with fine-grained categorization for FireAct exploration."""

import re
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field

from openhands.core.logger import openhands_logger as logger
from openhands.events.observation import ErrorObservation, Observation
from openhands.events.observation.commands import CmdOutputObservation
from openhands.reflection.failure_detector import (
    FailureAnalysis,
    FailureDetector,
    FailureType,
)


class EnhancedFailureType(Enum):
    """Fine-grained failure types for exploration."""

    # Command errors (subdivided)
    COMMAND_NOT_FOUND = 'command_not_found'
    COMMAND_INVALID_ARGS = 'command_invalid_args'
    COMMAND_TIMEOUT = 'command_timeout'
    COMMAND_EXIT_ERROR = 'command_exit_error'

    # File errors (subdivided)
    FILE_NOT_FOUND_WRONG_PATH = 'file_not_found_wrong_path'
    FILE_NOT_FOUND_NOT_EXISTS = 'file_not_found_not_exists'
    FILE_PERMISSION_DENIED = 'file_permission_denied'
    FILE_ALREADY_EXISTS = 'file_already_exists'
    FILE_IS_DIRECTORY = 'file_is_directory'

    # Syntax errors (subdivided)
    SYNTAX_ERROR_MISSING_QUOTE = 'syntax_error_missing_quote'
    SYNTAX_ERROR_INDENTATION = 'syntax_error_indentation'
    SYNTAX_ERROR_INVALID_CHAR = 'syntax_error_invalid_char'
    SYNTAX_ERROR_UNCLOSED_BRACKET = 'syntax_error_unclosed_bracket'

    # Logic errors
    LOGIC_ERROR_WRONG_ALGORITHM = 'logic_error_wrong_algorithm'
    LOGIC_ERROR_INFINITE_LOOP = 'logic_error_infinite_loop'
    LOGIC_ERROR_OFF_BY_ONE = 'logic_error_off_by_one'

    # Dependency errors
    DEPENDENCY_NOT_INSTALLED = 'dependency_not_installed'
    DEPENDENCY_VERSION_CONFLICT = 'dependency_version_conflict'
    DEPENDENCY_IMPORT_ERROR = 'dependency_import_error'

    # Network errors
    NETWORK_CONNECTION_REFUSED = 'network_connection_refused'
    NETWORK_TIMEOUT = 'network_timeout'
    NETWORK_DNS_FAILURE = 'network_dns_failure'

    # Resource errors
    RESOURCE_DISK_FULL = 'resource_disk_full'
    RESOURCE_MEMORY_ERROR = 'resource_memory_error'
    RESOURCE_PROCESS_LIMIT = 'resource_process_limit'

    # Existing from Reflexion
    UNKNOWN = 'unknown'


class ExplorationHint(BaseModel):
    """Hints for exploring alternatives based on failure."""

    search_space: list[str] = Field(
        default_factory=list, description='What dimensions to explore'
    )
    constraints: list[str] = Field(
        default_factory=list, description='What to avoid'
    )
    priority_order: list[str] = Field(
        default_factory=list, description='What to try first'
    )
    max_attempts: int = Field(default=5, description='Max exploration attempts')


class EnhancedFailureAnalysis(BaseModel):
    """Extended failure analysis with exploration hints."""

    # Core failure info (from base FailureAnalysis)
    base_failure_type: FailureType
    description: str
    severity: float = Field(ge=0.0, le=1.0)
    recoverable: bool
    suggested_actions: list[str] = Field(default_factory=list)
    error_message: str = ''
    observation_content: str = ''

    # Enhanced fields
    enhanced_type: EnhancedFailureType
    exploration_hint: ExplorationHint = Field(default_factory=ExplorationHint)
    failure_context: dict[str, Any] = Field(
        default_factory=dict, description='Parsed context (e.g., file path, command args)'
    )
    similar_past_failures: list[str] = Field(
        default_factory=list, description='IDs of similar failures'
    )
    failure_signature: str = Field(
        default='', description='Unique signature for similarity matching'
    )


class EnhancedFailureDetector(FailureDetector):
    """Enhanced detector with fine-grained categorization."""

    # Enhanced patterns for fine-grained detection
    COMMAND_NOT_FOUND_PATTERNS = [
        r'command not found',
        r'not found',
        r'No such file or directory.*command',
        r'is not recognized',
    ]

    INVALID_ARGS_PATTERNS = [
        r'invalid option',
        r'unrecognized option',
        r'illegal option',
        r'unknown flag',
        r'invalid argument',
        r'too many arguments',
        r'too few arguments',
    ]

    FILE_WRONG_PATH_PATTERNS = [
        r'No such file or directory: [\'"]?(/[^\'"]+)',
        r'cannot find.*: [\'"]?([^\'"]+)',
    ]

    FILE_PERMISSION_PATTERNS = [
        r'Permission denied.*: [\'"]?([^\'"]+)',
        r'PermissionError.*: [\'"]?([^\'"]+)',
    ]

    FILE_ALREADY_EXISTS_PATTERNS = [
        r'File exists: [\'"]?([^\'"]+)',
        r'FileExistsError.*: [\'"]?([^\'"]+)',
    ]

    MISSING_QUOTE_PATTERNS = [
        r'unterminated string literal',
        r'EOL while scanning string literal',
        r'unclosed string',
    ]

    INDENTATION_PATTERNS = [
        r'IndentationError',
        r'unexpected indent',
        r'unindent does not match',
    ]

    IMPORT_ERROR_PATTERNS = [
        r'ModuleNotFoundError.*: [\'"]?([^\'"]+)',
        r'ImportError.*: [\'"]?([^\'"]+)',
        r'cannot import.*from [\'"]?([^\'"]+)',
    ]

    def __init__(self):
        """Initialize the enhanced failure detector."""
        super().__init__()
        self.failure_signatures: dict[str, EnhancedFailureAnalysis] = {}

    def detect_enhanced_failure(
        self, observation: Observation
    ) -> EnhancedFailureAnalysis | None:
        """
        Detect and categorize failure with exploration hints.

        Args:
            observation: The observation to analyze

        Returns:
            EnhancedFailureAnalysis if failure detected, None otherwise
        """
        # First use base detector
        base_failure = self.detect_failure(observation)
        if not base_failure:
            return None

        # Enhance the failure analysis
        enhanced_type = self._classify_enhanced_type(observation, base_failure)
        failure_context = self.parse_failure_context(observation, enhanced_type)
        exploration_hint = self.generate_exploration_hint(
            enhanced_type, failure_context
        )

        # Create enhanced analysis
        enhanced = EnhancedFailureAnalysis(
            base_failure_type=base_failure.failure_type,
            description=base_failure.description,
            severity=base_failure.severity,
            recoverable=base_failure.recoverable,
            suggested_actions=base_failure.suggested_actions,
            error_message=base_failure.error_message,
            observation_content=base_failure.observation_content,
            enhanced_type=enhanced_type,
            exploration_hint=exploration_hint,
            failure_context=failure_context,
            failure_signature=self._generate_signature(enhanced_type, failure_context),
        )

        # Find similar failures
        enhanced.similar_past_failures = self.find_similar_failures(enhanced)

        # Store for future similarity matching
        self.failure_signatures[enhanced.failure_signature] = enhanced

        logger.info(
            f'Enhanced failure detected: {enhanced_type.value} (base: {base_failure.failure_type.value})'
        )

        return enhanced

    def _classify_enhanced_type(
        self, observation: Observation, base_failure: FailureAnalysis
    ) -> EnhancedFailureType:
        """Classify failure into fine-grained enhanced type."""
        content = str(
            getattr(observation, 'content', '') or base_failure.observation_content
        )

        # Check for command not found first (exit code 127 or specific messages)
        if isinstance(observation, CmdOutputObservation):
            if observation.exit_code == 127 or any(
                pattern in content.lower()
                for pattern in ['command not found', 'not found', 'not recognized']
            ):
                return EnhancedFailureType.COMMAND_NOT_FOUND

        # Check for invalid arguments (exit code 2 with invalid/unrecognized option)
        if isinstance(observation, CmdOutputObservation):
            if observation.exit_code in [1, 2] and any(
                pattern in content.lower()
                for pattern in [
                    'invalid option',
                    'unrecognized option',
                    'illegal option',
                    'unknown flag',
                ]
            ):
                return EnhancedFailureType.COMMAND_INVALID_ARGS

        # Command errors
        if base_failure.failure_type == FailureType.COMMAND_ERROR:
            for pattern in self.COMMAND_NOT_FOUND_PATTERNS:
                if re.search(pattern, content, re.IGNORECASE):
                    return EnhancedFailureType.COMMAND_NOT_FOUND

            for pattern in self.INVALID_ARGS_PATTERNS:
                if re.search(pattern, content, re.IGNORECASE):
                    return EnhancedFailureType.COMMAND_INVALID_ARGS

            if 'timeout' in content.lower() or 'timed out' in content.lower():
                return EnhancedFailureType.COMMAND_TIMEOUT

            return EnhancedFailureType.COMMAND_EXIT_ERROR

        # File errors
        elif base_failure.failure_type == FailureType.FILE_NOT_FOUND:
            for pattern in self.FILE_WRONG_PATH_PATTERNS:
                if re.search(pattern, content, re.IGNORECASE):
                    return EnhancedFailureType.FILE_NOT_FOUND_WRONG_PATH

            return EnhancedFailureType.FILE_NOT_FOUND_NOT_EXISTS

        elif base_failure.failure_type == FailureType.PERMISSION_ERROR:
            return EnhancedFailureType.FILE_PERMISSION_DENIED

        # Syntax errors
        elif base_failure.failure_type == FailureType.SYNTAX_ERROR:
            for pattern in self.MISSING_QUOTE_PATTERNS:
                if re.search(pattern, content, re.IGNORECASE):
                    return EnhancedFailureType.SYNTAX_ERROR_MISSING_QUOTE

            for pattern in self.INDENTATION_PATTERNS:
                if re.search(pattern, content, re.IGNORECASE):
                    return EnhancedFailureType.SYNTAX_ERROR_INDENTATION

            if 'bracket' in content.lower() or 'paren' in content.lower():
                return EnhancedFailureType.SYNTAX_ERROR_UNCLOSED_BRACKET

            return EnhancedFailureType.SYNTAX_ERROR_INVALID_CHAR

        # Dependency errors
        elif base_failure.failure_type == FailureType.MISSING_DEPENDENCY:
            for pattern in self.IMPORT_ERROR_PATTERNS:
                if re.search(pattern, content, re.IGNORECASE):
                    return EnhancedFailureType.DEPENDENCY_IMPORT_ERROR

            if 'version' in content.lower() or 'conflict' in content.lower():
                return EnhancedFailureType.DEPENDENCY_VERSION_CONFLICT

            return EnhancedFailureType.DEPENDENCY_NOT_INSTALLED

        # Network errors
        elif base_failure.failure_type == FailureType.NETWORK_ERROR:
            if 'refused' in content.lower():
                return EnhancedFailureType.NETWORK_CONNECTION_REFUSED
            elif 'timeout' in content.lower():
                return EnhancedFailureType.NETWORK_TIMEOUT
            elif 'dns' in content.lower() or 'resolve' in content.lower():
                return EnhancedFailureType.NETWORK_DNS_FAILURE

        # Timeout
        elif base_failure.failure_type == FailureType.TIMEOUT:
            return EnhancedFailureType.COMMAND_TIMEOUT

        # Logic errors
        elif base_failure.failure_type == FailureType.LOGIC_ERROR:
            if 'loop' in content.lower():
                return EnhancedFailureType.LOGIC_ERROR_INFINITE_LOOP
            return EnhancedFailureType.LOGIC_ERROR_WRONG_ALGORITHM

        return EnhancedFailureType.UNKNOWN

    def parse_failure_context(
        self, observation: Observation, failure_type: EnhancedFailureType
    ) -> dict[str, Any]:
        """
        Extract structured context from failure (paths, args, etc.).

        Args:
            observation: The failure observation
            failure_type: The enhanced failure type

        Returns:
            Dictionary with parsed context
        """
        context: dict[str, Any] = {}
        content = str(getattr(observation, 'content', ''))

        # Extract file paths
        if 'FILE' in failure_type.value.upper():
            path_match = re.search(
                r'[\'"]?([/\w\-_.]+\.[a-zA-Z]+)[\'"]?', content
            )
            if path_match:
                context['file_path'] = path_match.group(1)
                context['file_dir'] = '/'.join(path_match.group(1).split('/')[:-1])
                context['file_name'] = path_match.group(1).split('/')[-1]

        # Extract command info
        if isinstance(observation, CmdOutputObservation):
            context['command'] = getattr(observation, 'command', '')
            context['exit_code'] = getattr(observation, 'exit_code', -1)

            # Parse command parts
            if context['command']:
                parts = context['command'].split()
                context['command_name'] = parts[0] if parts else ''
                context['command_args'] = parts[1:] if len(parts) > 1 else []

        # Extract module/package names for imports
        if 'DEPENDENCY' in failure_type.value.upper():
            module_match = re.search(
                r"No module named ['\"]([^'\"]+)['\"]", content
            )
            if module_match:
                context['module_name'] = module_match.group(1)
            else:
                import_match = re.search(
                    r"cannot import.*from ['\"]([^'\"]+)['\"]", content
                )
                if import_match:
                    context['module_name'] = import_match.group(1)

        # Extract line numbers for syntax errors
        if 'SYNTAX' in failure_type.value.upper():
            line_match = re.search(r'line (\d+)', content)
            if line_match:
                context['line_number'] = int(line_match.group(1))

        return context

    def generate_exploration_hint(
        self, failure_type: EnhancedFailureType, context: dict[str, Any]
    ) -> ExplorationHint:
        """
        Generate exploration hints based on failure type.

        Args:
            failure_type: The enhanced failure type
            context: Parsed failure context

        Returns:
            ExplorationHint with guidance for exploration
        """
        hint = ExplorationHint()

        if failure_type == EnhancedFailureType.COMMAND_NOT_FOUND:
            hint.search_space = ['command_alternatives', 'path_search']
            hint.constraints = ['avoid_same_command']
            hint.priority_order = [
                'check_if_command_installed',
                'try_similar_commands',
                'install_command',
            ]
            hint.max_attempts = 4

        elif failure_type == EnhancedFailureType.COMMAND_INVALID_ARGS:
            hint.search_space = ['parameter_values', 'command_alternatives']
            hint.constraints = ['avoid_same_args']
            hint.priority_order = [
                'check_help_documentation',
                'try_minimal_args',
                'try_corrected_syntax',
            ]
            hint.max_attempts = 5

        elif failure_type in [
            EnhancedFailureType.FILE_NOT_FOUND_WRONG_PATH,
            EnhancedFailureType.FILE_NOT_FOUND_NOT_EXISTS,
        ]:
            hint.search_space = ['path_alternatives', 'tool_alternatives']
            hint.constraints = ['avoid_same_path']
            hint.priority_order = [
                'search_with_find',
                'try_glob_patterns',
                'check_parent_dirs',
                'create_file_if_needed',
            ]
            hint.max_attempts = 6

        elif failure_type == EnhancedFailureType.FILE_PERMISSION_DENIED:
            hint.search_space = ['tool_alternatives', 'path_alternatives']
            hint.constraints = ['avoid_sudo', 'avoid_same_location']
            hint.priority_order = [
                'try_tmp_directory',
                'try_alternative_tools',
                'copy_to_accessible_location',
            ]
            hint.max_attempts = 4

        elif failure_type in [
            EnhancedFailureType.SYNTAX_ERROR_MISSING_QUOTE,
            EnhancedFailureType.SYNTAX_ERROR_INDENTATION,
            EnhancedFailureType.SYNTAX_ERROR_UNCLOSED_BRACKET,
        ]:
            hint.search_space = ['approach_alternatives', 'tool_alternatives']
            hint.constraints = ['validate_syntax_first']
            hint.priority_order = [
                'use_syntax_validator',
                'try_simplified_version',
                'execute_line_by_line',
            ]
            hint.max_attempts = 4

        elif failure_type in [
            EnhancedFailureType.DEPENDENCY_NOT_INSTALLED,
            EnhancedFailureType.DEPENDENCY_IMPORT_ERROR,
        ]:
            hint.search_space = ['tool_alternatives', 'parameter_values']
            hint.constraints = ['check_version_compatibility']
            hint.priority_order = [
                'install_with_package_manager',
                'try_alternative_package_names',
                'use_builtin_alternatives',
            ]
            hint.max_attempts = 5

        elif failure_type == EnhancedFailureType.COMMAND_TIMEOUT:
            hint.search_space = ['approach_alternatives', 'parameter_values']
            hint.constraints = ['avoid_long_running_ops']
            hint.priority_order = [
                'break_into_chunks',
                'optimize_query',
                'run_in_background',
            ]
            hint.max_attempts = 3

        else:
            # Default hints
            hint.search_space = ['approach_alternatives']
            hint.constraints = []
            hint.priority_order = ['analyze_error', 'try_different_approach']
            hint.max_attempts = 5

        return hint

    def find_similar_failures(
        self, current_failure: EnhancedFailureAnalysis
    ) -> list[str]:
        """
        Find similar failures in history using semantic matching.

        Args:
            current_failure: The current failure to match

        Returns:
            List of similar failure signatures
        """
        similar = []

        for sig, past_failure in self.failure_signatures.items():
            if sig == current_failure.failure_signature:
                continue

            # Same enhanced type
            if past_failure.enhanced_type == current_failure.enhanced_type:
                # Check context similarity
                similarity_score = self._calculate_context_similarity(
                    current_failure.failure_context, past_failure.failure_context
                )

                if similarity_score > 0.7:  # 70% similarity threshold
                    similar.append(sig)

        logger.info(f'Found {len(similar)} similar past failures')
        return similar

    def _calculate_context_similarity(
        self, context1: dict[str, Any], context2: dict[str, Any]
    ) -> float:
        """Calculate similarity between two failure contexts."""
        if not context1 or not context2:
            return 0.0

        common_keys = set(context1.keys()) & set(context2.keys())
        if not common_keys:
            return 0.0

        matching_values = sum(
            1 for key in common_keys if context1[key] == context2[key]
        )

        return matching_values / len(common_keys)

    def _generate_signature(
        self, failure_type: EnhancedFailureType, context: dict[str, Any]
    ) -> str:
        """Generate unique signature for failure."""
        signature_parts = [failure_type.value]

        # Add relevant context to signature
        if 'command_name' in context:
            signature_parts.append(f"cmd:{context['command_name']}")
        if 'file_name' in context:
            signature_parts.append(f"file:{context['file_name']}")
        if 'module_name' in context:
            signature_parts.append(f"module:{context['module_name']}")

        return '|'.join(signature_parts)
