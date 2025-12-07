"""Chain-of-Thought reasoning module for OpenHands."""

from dataclasses import dataclass
from enum import Enum
from typing import Any

from openhands.core.logger import openhands_logger as logger


class TaskComplexity(Enum):
    """Task complexity levels."""

    LOW = 'low'  # Simple, single-step tasks
    MEDIUM = 'medium'  # Multi-step but straightforward
    HIGH = 'high'  # Complex, requires careful reasoning
    VERY_HIGH = 'very_high'  # Highly complex, needs extensive CoT


@dataclass
class ComplexityIndicators:
    """Signals that indicate task complexity."""

    multi_step_required: bool = False
    requires_file_search: bool = False
    recent_failures: int = 0
    nested_conditions: bool = False
    external_dependencies: bool = False
    unclear_requirements: bool = False

    def to_list(self) -> list[str]:
        """Convert to human-readable list."""
        indicators = []
        if self.multi_step_required:
            indicators.append('Multi-step task requiring coordination')
        if self.requires_file_search:
            indicators.append('Needs to search/analyze multiple files')
        if self.recent_failures > 0:
            indicators.append(
                f'Recent failures ({self.recent_failures}) suggest difficulty'
            )
        if self.nested_conditions:
            indicators.append('Complex conditional logic required')
        if self.external_dependencies:
            indicators.append('Depends on external systems or unclear state')
        if self.unclear_requirements:
            indicators.append('Requirements are ambiguous or incomplete')
        return indicators


@dataclass
class CoTStep:
    """A single step in a chain of thought."""

    step_number: int
    reasoning: str
    conclusion: str
    confidence: float  # 0.0-1.0


@dataclass
class ValidationResult:
    """Result of thought quality validation."""

    is_valid: bool
    issues: list[str]
    suggestions: list[str]
    confidence_score: float


class CoTReasoningModule:
    """
    Module for Chain-of-Thought reasoning.
    Determines when to use CoT and helps structure reasoning.
    """

    def __init__(
        self,
        complexity_threshold: TaskComplexity = TaskComplexity.MEDIUM,
        require_validation: bool = True,
    ):
        """
        Initialize CoT reasoning module.

        Args:
            complexity_threshold: Minimum complexity to trigger CoT
            require_validation: Whether to validate thought quality
        """
        self.complexity_threshold = complexity_threshold
        self.require_validation = require_validation

    def assess_complexity(
        self,
        task_description: str,
        recent_failures: int = 0,
        state: Any = None,
    ) -> tuple[TaskComplexity, ComplexityIndicators]:
        """
        Assess task complexity to determine if CoT is needed.

        Args:
            task_description: Description of the task
            recent_failures: Number of recent failed attempts
            state: Current agent state

        Returns:
            Tuple of (complexity level, indicators)
        """
        indicators = ComplexityIndicators(recent_failures=recent_failures)

        # Analyze task description
        task_lower = task_description.lower()

        # Check for multi-step indicators
        multi_step_keywords = [
            'then',
            'after',
            'first',
            'next',
            'finally',
            'multiple',
            'several',
            'and then',
        ]
        if any(keyword in task_lower for keyword in multi_step_keywords):
            indicators.multi_step_required = True

        # Check for file search requirements
        search_keywords = ['find', 'search', 'locate', 'look for', 'identify', 'all']
        if any(keyword in task_lower for keyword in search_keywords):
            indicators.requires_file_search = True

        # Check for conditional logic
        conditional_keywords = [
            'if',
            'depending',
            'based on',
            'when',
            'unless',
            'whether',
        ]
        if any(keyword in task_lower for keyword in conditional_keywords):
            indicators.nested_conditions = True

        # Check for external dependencies
        external_keywords = [
            'api',
            'server',
            'database',
            'network',
            'remote',
            'service',
        ]
        if any(keyword in task_lower for keyword in external_keywords):
            indicators.external_dependencies = True

        # Check for unclear requirements
        unclear_keywords = [
            'might',
            'maybe',
            'possibly',
            'not sure',
            'unclear',
            'complex',
            'difficult',
        ]
        if any(keyword in task_lower for keyword in unclear_keywords):
            indicators.unclear_requirements = True

        # Calculate complexity level
        complexity_score = 0
        if indicators.multi_step_required:
            complexity_score += 1
        if indicators.requires_file_search:
            complexity_score += 1
        if indicators.recent_failures > 0:
            complexity_score += min(indicators.recent_failures, 2)
        if indicators.nested_conditions:
            complexity_score += 1
        if indicators.external_dependencies:
            complexity_score += 1
        if indicators.unclear_requirements:
            complexity_score += 2

        # Map score to complexity level
        if complexity_score <= 1:
            complexity = TaskComplexity.LOW
        elif complexity_score <= 3:
            complexity = TaskComplexity.MEDIUM
        elif complexity_score <= 5:
            complexity = TaskComplexity.HIGH
        else:
            complexity = TaskComplexity.VERY_HIGH

        logger.info(
            f'Task complexity assessed: {complexity.value} '
            f'(score: {complexity_score}, indicators: {len(indicators.to_list())})'
        )

        return complexity, indicators

    def should_use_cot(
        self,
        task_description: str,
        recent_failures: int = 0,
        state: Any = None,
        force: bool = False,
    ) -> tuple[bool, ComplexityIndicators]:
        """
        Determine if Chain-of-Thought reasoning should be used.

        Args:
            task_description: Task to evaluate
            recent_failures: Number of recent failures
            state: Current agent state
            force: Force CoT regardless of complexity

        Returns:
            Tuple of (should_use_cot, indicators)
        """
        if force:
            # Always use CoT when forced
            _, indicators = self.assess_complexity(
                task_description, recent_failures, state
            )
            return True, indicators

        complexity, indicators = self.assess_complexity(
            task_description, recent_failures, state
        )

        # Use CoT if complexity meets or exceeds threshold
        complexity_values = {
            TaskComplexity.LOW: 0,
            TaskComplexity.MEDIUM: 1,
            TaskComplexity.HIGH: 2,
            TaskComplexity.VERY_HIGH: 3,
        }

        should_use = (
            complexity_values[complexity]
            >= complexity_values[self.complexity_threshold]
        )

        # Always use CoT after multiple failures
        if recent_failures >= 2:
            should_use = True

        return should_use, indicators

    def validate_thought_quality(
        self,
        thought: str,
        required_elements: list[str] | None = None,
    ) -> ValidationResult:
        """
        Validate the quality of a chain-of-thought reasoning.

        Args:
            thought: The thought text to validate
            required_elements: Elements that should be present

        Returns:
            ValidationResult with validation details
        """
        issues = []
        suggestions = []

        # Check minimum length
        if len(thought.strip()) < 50:
            issues.append('Thought is too brief for meaningful reasoning')
            suggestions.append(
                'Provide more detailed reasoning (at least 50 characters)'
            )

        # Check for structure
        structure_markers = [
            'step',
            'first',
            'then',
            'next',
            'because',
            'therefore',
            'however',
        ]
        if not any(marker in thought.lower() for marker in structure_markers):
            issues.append('Thought lacks clear structure or logical flow')
            suggestions.append('Break down reasoning into clear steps')

        # Check for required elements
        if required_elements:
            for element in required_elements:
                if element.lower() not in thought.lower():
                    issues.append(f'Missing required consideration: {element}')
                    suggestions.append(f'Address: {element}')

        # Check for decision/conclusion
        decision_markers = [
            'therefore',
            'conclusion',
            'decision',
            'will',
            'should',
            'plan to',
            'going to',
        ]
        if not any(word in thought.lower() for word in decision_markers):
            issues.append('No clear conclusion or decision stated')
            suggestions.append('End with a clear decision or next action')

        # Calculate confidence score
        confidence_score = 1.0
        confidence_score -= len(issues) * 0.2
        confidence_score = max(0.0, min(1.0, confidence_score))

        is_valid = len(issues) == 0 or confidence_score >= 0.6

        return ValidationResult(
            is_valid=is_valid,
            issues=issues,
            suggestions=suggestions,
            confidence_score=confidence_score,
        )

    def extract_reasoning_steps(self, thought: str) -> list[CoTStep]:
        """
        Extract structured steps from a chain-of-thought.

        Args:
            thought: The thought text

        Returns:
            List of CoTStep objects
        """
        # Simple extraction - can be enhanced with LLM parsing
        steps = []
        lines = thought.split('\n')

        current_step = 1
        current_reasoning = []

        for line in lines:
            line = line.strip()
            if not line:
                continue

            # Detect step markers
            step_markers = [
                'step',
                'first',
                'second',
                'third',
                'next',
                'then',
                'finally',
            ]
            if any(marker in line.lower() for marker in step_markers):
                if current_reasoning:
                    # Save previous step
                    steps.append(
                        CoTStep(
                            step_number=current_step,
                            reasoning=' '.join(current_reasoning),
                            conclusion='',
                            confidence=0.8,
                        )
                    )
                    current_step += 1
                    current_reasoning = []

                current_reasoning.append(line)
            else:
                current_reasoning.append(line)

        # Add final step
        if current_reasoning:
            steps.append(
                CoTStep(
                    step_number=current_step,
                    reasoning=' '.join(current_reasoning),
                    conclusion='',
                    confidence=0.8,
                )
            )

        return (
            steps
            if steps
            else [
                CoTStep(
                    step_number=1,
                    reasoning=thought,
                    conclusion='',
                    confidence=0.7,
                )
            ]
        )
