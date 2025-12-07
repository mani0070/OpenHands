"""Exploration strategy generation for FireAct."""

from enum import Enum
from typing import Any

from pydantic import BaseModel, Field

from openhands.core.logger import openhands_logger as logger
from openhands.fireact.enhanced_failure_detector import (
    EnhancedFailureAnalysis,
    EnhancedFailureType,
)
from openhands.llm.llm import LLM


class ExplorationDimension(Enum):
    """Dimensions along which to explore."""

    PARAMETER_VALUES = 'parameter_values'  # Try different argument values
    COMMAND_ALTERNATIVES = 'command_alternatives'  # Try different commands
    PATH_ALTERNATIVES = 'path_alternatives'  # Try different paths
    TOOL_ALTERNATIVES = 'tool_alternatives'  # Try different tools
    APPROACH_ALTERNATIVES = 'approach_alternatives'  # Try different algorithms
    SEQUENCE_ALTERNATIVES = 'sequence_alternatives'  # Try different step ordering


class ExplorationCandidate(BaseModel):
    """A candidate alternative approach to try."""

    candidate_id: str = Field(default='', description='Unique identifier')
    dimension: ExplorationDimension
    description: str
    action_template: str = Field(
        default='', description='Template for generating action'
    )
    rationale: str = Field(default='', description='Why this might work')
    estimated_success_probability: float = Field(
        default=0.5, ge=0.0, le=1.0, description='Estimated success probability'
    )
    priority: int = Field(default=5, description='Lower = higher priority')


class ExplorationStrategy:
    """Generates exploration strategies based on failure type."""

    def __init__(self, llm: LLM | None = None):
        """
        Initialize exploration strategy generator.

        Args:
            llm: Optional LLM for generating creative alternatives
        """
        self.llm = llm

    def generate_exploration_candidates(
        self,
        failure_analysis: EnhancedFailureAnalysis,
        exploration_memory: Any,  # Forward reference to ExplorationMemory
        state: Any,
    ) -> list[ExplorationCandidate]:
        """
        Generate ranked list of exploration candidates.

        Args:
            failure_analysis: The enhanced failure analysis
            exploration_memory: Memory of what's been tried
            state: Current agent state

        Returns:
            Ordered list of exploration candidates (highest priority first)
        """
        candidates: list[ExplorationCandidate] = []

        # Generate failure-type-specific candidates
        failure_type = failure_analysis.enhanced_type

        if failure_type in [
            EnhancedFailureType.COMMAND_NOT_FOUND,
            EnhancedFailureType.COMMAND_INVALID_ARGS,
            EnhancedFailureType.COMMAND_EXIT_ERROR,
        ]:
            candidates.extend(
                self._explore_command_error(failure_analysis, exploration_memory)
            )

        elif failure_type in [
            EnhancedFailureType.FILE_NOT_FOUND_WRONG_PATH,
            EnhancedFailureType.FILE_NOT_FOUND_NOT_EXISTS,
        ]:
            candidates.extend(
                self._explore_file_not_found(failure_analysis, exploration_memory)
            )

        elif failure_type == EnhancedFailureType.FILE_PERMISSION_DENIED:
            candidates.extend(
                self._explore_permission_error(failure_analysis, exploration_memory)
            )

        elif failure_type in [
            EnhancedFailureType.SYNTAX_ERROR_MISSING_QUOTE,
            EnhancedFailureType.SYNTAX_ERROR_INDENTATION,
            EnhancedFailureType.SYNTAX_ERROR_INVALID_CHAR,
            EnhancedFailureType.SYNTAX_ERROR_UNCLOSED_BRACKET,
        ]:
            candidates.extend(
                self._explore_syntax_error(failure_analysis, exploration_memory)
            )

        elif failure_type in [
            EnhancedFailureType.DEPENDENCY_NOT_INSTALLED,
            EnhancedFailureType.DEPENDENCY_IMPORT_ERROR,
        ]:
            candidates.extend(
                self._explore_missing_dependency(failure_analysis, exploration_memory)
            )

        else:
            # Generic exploration
            candidates.extend(
                self._explore_generic(failure_analysis, exploration_memory)
            )

        # Rank candidates
        candidates = self.rank_candidates(candidates, exploration_memory)

        logger.info(f'Generated {len(candidates)} exploration candidates')
        return candidates

    def _explore_command_error(
        self,
        failure: EnhancedFailureAnalysis,
        memory: Any,
    ) -> list[ExplorationCandidate]:
        """Generate exploration candidates for command errors."""
        candidates = []
        context = failure.failure_context

        command = context.get('command_name', '')

        if failure.enhanced_type == EnhancedFailureType.COMMAND_NOT_FOUND:
            # Try to find or install command
            candidates.append(
                ExplorationCandidate(
                    candidate_id=f'cmd_not_found_check_{command}',
                    dimension=ExplorationDimension.TOOL_ALTERNATIVES,
                    description=f'Check if {command} is installed',
                    action_template=f'which {command} || command -v {command}',
                    rationale='Verify command availability in PATH',
                    estimated_success_probability=0.3,
                    priority=1,
                )
            )

            candidates.append(
                ExplorationCandidate(
                    candidate_id=f'cmd_not_found_install_{command}',
                    dimension=ExplorationDimension.TOOL_ALTERNATIVES,
                    description=f'Install {command} if missing',
                    action_template=f'# Try installing: pip install {command} or apt-get install {command}',
                    rationale='Command might need installation',
                    estimated_success_probability=0.5,
                    priority=2,
                )
            )

        elif failure.enhanced_type == EnhancedFailureType.COMMAND_INVALID_ARGS:
            # Try help documentation
            candidates.append(
                ExplorationCandidate(
                    candidate_id=f'cmd_invalid_help_{command}',
                    dimension=ExplorationDimension.PARAMETER_VALUES,
                    description=f'Check {command} help documentation',
                    action_template=f'{command} --help',
                    rationale='Learn correct usage from help',
                    estimated_success_probability=0.7,
                    priority=1,
                )
            )

            # Try minimal args
            candidates.append(
                ExplorationCandidate(
                    candidate_id=f'cmd_invalid_minimal_{command}',
                    dimension=ExplorationDimension.PARAMETER_VALUES,
                    description=f'Try {command} with minimal arguments',
                    action_template=f'{command} <minimal_args>',
                    rationale='Simplify to essential arguments only',
                    estimated_success_probability=0.6,
                    priority=2,
                )
            )

        return candidates

    def _explore_file_not_found(
        self,
        failure: EnhancedFailureAnalysis,
        memory: Any,
    ) -> list[ExplorationCandidate]:
        """Generate exploration candidates for file not found."""
        candidates = []
        context = failure.failure_context

        file_name = context.get('file_name', '')
        file_path = context.get('file_path', '')

        # Search for file
        candidates.append(
            ExplorationCandidate(
                candidate_id=f'file_not_found_search_{file_name}',
                dimension=ExplorationDimension.PATH_ALTERNATIVES,
                description=f'Search for {file_name} in workspace',
                action_template=f'find . -name "{file_name}" -type f',
                rationale='File might exist in different location',
                estimated_success_probability=0.7,
                priority=1,
            )
        )

        # Try glob patterns
        if file_name:
            candidates.append(
                ExplorationCandidate(
                    candidate_id=f'file_not_found_glob_{file_name}',
                    dimension=ExplorationDimension.PATH_ALTERNATIVES,
                    description=f'Try glob pattern for {file_name}',
                    action_template=f'ls -la **/*{file_name}* 2>/dev/null || true',
                    rationale='File name might have variations',
                    estimated_success_probability=0.5,
                    priority=2,
                )
            )

        # Check parent directory
        if file_path:
            parent_dir = '/'.join(file_path.split('/')[:-1])
            candidates.append(
                ExplorationCandidate(
                    candidate_id=f'file_not_found_parent_{file_name}',
                    dimension=ExplorationDimension.PATH_ALTERNATIVES,
                    description='List contents of parent directory',
                    action_template=f'ls -la {parent_dir}',
                    rationale='See what files exist in parent directory',
                    estimated_success_probability=0.6,
                    priority=2,
                )
            )

        # Create file if it should exist
        candidates.append(
            ExplorationCandidate(
                candidate_id=f'file_not_found_create_{file_name}',
                dimension=ExplorationDimension.APPROACH_ALTERNATIVES,
                description=f'Create {file_name} if needed',
                action_template=f'touch {file_path}',
                rationale='File might need to be created',
                estimated_success_probability=0.4,
                priority=4,
            )
        )

        return candidates

    def _explore_permission_error(
        self,
        failure: EnhancedFailureAnalysis,
        memory: Any,
    ) -> list[ExplorationCandidate]:
        """Generate exploration candidates for permission errors."""
        candidates = []
        context = failure.failure_context

        file_path = context.get('file_path', '')

        # Try tmp directory
        candidates.append(
            ExplorationCandidate(
                candidate_id='permission_error_tmp',
                dimension=ExplorationDimension.PATH_ALTERNATIVES,
                description='Use /tmp directory instead',
                action_template='# Perform operation in /tmp',
                rationale='Tmp directory typically has write access',
                estimated_success_probability=0.8,
                priority=1,
            )
        )

        # Check current permissions
        if file_path:
            candidates.append(
                ExplorationCandidate(
                    candidate_id=f'permission_error_check_{file_path}',
                    dimension=ExplorationDimension.TOOL_ALTERNATIVES,
                    description=f'Check permissions on {file_path}',
                    action_template=f'ls -la {file_path}',
                    rationale='Understanding current permissions',
                    estimated_success_probability=0.9,
                    priority=2,
                )
            )

        # Try alternative tools
        candidates.append(
            ExplorationCandidate(
                candidate_id='permission_error_tool_alt',
                dimension=ExplorationDimension.TOOL_ALTERNATIVES,
                description='Use alternative tool with different permissions',
                action_template='# Try alternative approach',
                rationale='Different tools may have different permission requirements',
                estimated_success_probability=0.6,
                priority=3,
            )
        )

        return candidates

    def _explore_syntax_error(
        self,
        failure: EnhancedFailureAnalysis,
        memory: Any,
    ) -> list[ExplorationCandidate]:
        """Generate exploration candidates for syntax errors."""
        candidates = []

        # Use syntax validator
        candidates.append(
            ExplorationCandidate(
                candidate_id='syntax_error_validator',
                dimension=ExplorationDimension.TOOL_ALTERNATIVES,
                description='Validate syntax before execution',
                action_template='# Use python -m py_compile or similar',
                rationale='Catch syntax errors before execution',
                estimated_success_probability=0.8,
                priority=1,
            )
        )

        # Try simplified version
        candidates.append(
            ExplorationCandidate(
                candidate_id='syntax_error_simplified',
                dimension=ExplorationDimension.APPROACH_ALTERNATIVES,
                description='Try simplified version of code',
                action_template='# Simplify to minimal working version',
                rationale='Simpler code has fewer syntax issues',
                estimated_success_probability=0.7,
                priority=2,
            )
        )

        # Execute line by line
        candidates.append(
            ExplorationCandidate(
                candidate_id='syntax_error_line_by_line',
                dimension=ExplorationDimension.SEQUENCE_ALTERNATIVES,
                description='Execute code line by line',
                action_template='# Break into single lines',
                rationale='Isolate the problematic line',
                estimated_success_probability=0.6,
                priority=3,
            )
        )

        return candidates

    def _explore_missing_dependency(
        self,
        failure: EnhancedFailureAnalysis,
        memory: Any,
    ) -> list[ExplorationCandidate]:
        """Generate exploration candidates for missing dependencies."""
        candidates = []
        context = failure.failure_context

        module_name = context.get('module_name', '')

        # Install with pip
        if module_name:
            candidates.append(
                ExplorationCandidate(
                    candidate_id=f'dependency_install_pip_{module_name}',
                    dimension=ExplorationDimension.TOOL_ALTERNATIVES,
                    description=f'Install {module_name} with pip',
                    action_template=f'pip install {module_name}',
                    rationale='Module needs to be installed',
                    estimated_success_probability=0.8,
                    priority=1,
                )
            )

            # Try alternative package names
            candidates.append(
                ExplorationCandidate(
                    candidate_id=f'dependency_alt_name_{module_name}',
                    dimension=ExplorationDimension.PARAMETER_VALUES,
                    description=f'Try alternative name for {module_name}',
                    action_template=f'# Try common alternatives: {module_name}-python, python-{module_name}',
                    rationale='Package name might differ from import name',
                    estimated_success_probability=0.6,
                    priority=2,
                )
            )

        # Use builtin alternatives
        candidates.append(
            ExplorationCandidate(
                candidate_id='dependency_builtin_alt',
                dimension=ExplorationDimension.APPROACH_ALTERNATIVES,
                description='Use built-in alternative if available',
                action_template='# Check for stdlib alternatives',
                rationale='Standard library might have equivalent functionality',
                estimated_success_probability=0.5,
                priority=3,
            )
        )

        return candidates

    def _explore_generic(
        self,
        failure: EnhancedFailureAnalysis,
        memory: Any,
    ) -> list[ExplorationCandidate]:
        """Generate generic exploration candidates."""
        candidates = []

        candidates.append(
            ExplorationCandidate(
                candidate_id='generic_analyze',
                dimension=ExplorationDimension.APPROACH_ALTERNATIVES,
                description='Analyze error message carefully',
                action_template='# Review error details',
                rationale='Understanding the error is first step',
                estimated_success_probability=0.5,
                priority=1,
            )
        )

        candidates.append(
            ExplorationCandidate(
                candidate_id='generic_alternative',
                dimension=ExplorationDimension.APPROACH_ALTERNATIVES,
                description='Try completely different approach',
                action_template='# Consider alternative strategy',
                rationale='Current approach may be fundamentally flawed',
                estimated_success_probability=0.4,
                priority=3,
            )
        )

        return candidates

    def rank_candidates(
        self,
        candidates: list[ExplorationCandidate],
        memory: Any,
    ) -> list[ExplorationCandidate]:
        """
        Rank candidates by estimated success probability and priority.

        Args:
            candidates: List of candidates to rank
            memory: Exploration memory for historical success rates

        Returns:
            Ranked list of candidates
        """
        # Sort by priority first (lower is better), then by success probability (higher is better)
        ranked = sorted(
            candidates,
            key=lambda c: (c.priority, -c.estimated_success_probability),
        )

        return ranked
