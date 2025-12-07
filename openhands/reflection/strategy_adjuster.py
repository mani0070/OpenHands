"""Strategy adjustment based on self-critique and learned lessons."""

from typing import Any

from pydantic import BaseModel, Field

from openhands.reflection.failure_detector import FailureType


class Strategy(BaseModel):
    """Agent strategy configuration based on reflections."""

    approach: str = 'default'
    tools_to_use: list[str] = Field(default_factory=list)
    tools_to_avoid: list[str] = Field(default_factory=list)
    constraints: list[str] = Field(default_factory=list)
    learned_lessons: list[str] = Field(default_factory=list)
    alternative_approaches: list[str] = Field(default_factory=list)
    context: dict[str, Any] = Field(default_factory=dict)

    def to_prompt_context(self) -> str:
        """Convert strategy to prompt context string."""
        parts = []

        if self.approach and self.approach != 'default':
            parts.append(f'Approach: {self.approach}')

        if self.tools_to_use:
            parts.append(f"Preferred tools: {', '.join(self.tools_to_use)}")

        if self.tools_to_avoid:
            parts.append(f"Tools to avoid: {', '.join(self.tools_to_avoid)}")

        if self.constraints:
            parts.append('Constraints:')
            for constraint in self.constraints:
                parts.append(f'  - {constraint}')

        if self.learned_lessons:
            parts.append('Learned lessons:')
            for lesson in self.learned_lessons:
                parts.append(f'  - {lesson}')

        if self.alternative_approaches:
            parts.append('Alternative approaches to consider:')
            for approach in self.alternative_approaches:
                parts.append(f'  - {approach}')

        return '\n'.join(parts) if parts else 'No specific strategy constraints.'


class StrategyAdjuster:
    """Adjusts agent strategy based on reflections and failures."""

    def __init__(self):
        """Initialize the strategy adjuster."""
        pass

    def adjust_from_critique(
        self, critique: str, current_strategy: Strategy, failure_type: FailureType
    ) -> Strategy:
        """
        Adjust strategy based on self-critique.

        Args:
            critique: The self-critique text
            current_strategy: Current strategy configuration
            failure_type: Type of failure that triggered reflection

        Returns:
            Updated strategy
        """
        # Create a new strategy based on current one
        new_strategy = Strategy(
            approach=current_strategy.approach,
            tools_to_use=current_strategy.tools_to_use.copy(),
            tools_to_avoid=current_strategy.tools_to_avoid.copy(),
            constraints=current_strategy.constraints.copy(),
            learned_lessons=current_strategy.learned_lessons.copy(),
            alternative_approaches=current_strategy.alternative_approaches.copy(),
            context=current_strategy.context.copy(),
        )

        # Extract lessons from critique
        lesson = self._extract_lesson_from_critique(critique, failure_type)
        if lesson:
            new_strategy.learned_lessons.append(lesson)

        # Adjust strategy based on failure type
        self._apply_failure_specific_adjustments(new_strategy, failure_type, critique)

        # Suggest alternative approaches
        alternatives = self._suggest_alternative_approach(failure_type, critique)
        if alternatives:
            new_strategy.alternative_approaches.extend(alternatives)

        return new_strategy

    def apply_learned_lesson(self, strategy: Strategy, lesson: str) -> Strategy:
        """
        Apply a learned lesson to strategy.

        Args:
            strategy: Current strategy
            lesson: Lesson to apply

        Returns:
            Updated strategy
        """
        if lesson not in strategy.learned_lessons:
            strategy.learned_lessons.append(lesson)
        return strategy

    def suggest_alternative_approach(
        self, failed_approach: str, failure_type: FailureType
    ) -> str:
        """
        Suggest alternative approach based on failed attempt.

        Args:
            failed_approach: Description of the approach that failed
            failure_type: Type of failure encountered

        Returns:
            Suggested alternative approach
        """
        alternatives = self._suggest_alternative_approach(failure_type, failed_approach)
        return alternatives[0] if alternatives else 'Try a different approach'

    def _extract_lesson_from_critique(
        self, critique: str, failure_type: FailureType
    ) -> str:
        """Extract key lesson from critique text."""
        # In a real implementation, this could use LLM or NLP to extract lessons
        # For now, we'll create a simple lesson based on failure type
        lessons = {
            FailureType.SYNTAX_ERROR: 'Always validate syntax before execution',
            FailureType.FILE_NOT_FOUND: 'Verify file existence before operations',
            FailureType.MISSING_DEPENDENCY: 'Check dependencies before running code',
            FailureType.COMMAND_ERROR: 'Validate command arguments before execution',
            FailureType.PERMISSION_ERROR: 'Check permissions before file operations',
            FailureType.TIMEOUT: 'Break down long operations into smaller steps',
        }

        base_lesson = lessons.get(
            failure_type, 'Learn from errors and adjust approach'
        )

        # Add context from critique if it contains specific insights
        if 'should have' in critique.lower():
            return f'{base_lesson}. From critique: {critique[:100]}'

        return base_lesson

    def _apply_failure_specific_adjustments(
        self, strategy: Strategy, failure_type: FailureType, critique: str
    ) -> None:
        """Apply adjustments specific to failure type."""
        if failure_type == FailureType.SYNTAX_ERROR:
            if 'validate' not in [c.lower() for c in strategy.constraints]:
                strategy.constraints.append(
                    'Validate code syntax before execution using appropriate tools'
                )

        elif failure_type == FailureType.FILE_NOT_FOUND:
            if 'check file' not in [c.lower() for c in strategy.constraints]:
                strategy.constraints.append(
                    'Always verify file existence with ls or test before operations'
                )

        elif failure_type == FailureType.MISSING_DEPENDENCY:
            if 'check dependencies' not in [c.lower() for c in strategy.constraints]:
                strategy.constraints.append(
                    'Verify all dependencies are installed before importing'
                )

        elif failure_type == FailureType.COMMAND_ERROR:
            if 'test commands' not in [c.lower() for c in strategy.constraints]:
                strategy.constraints.append(
                    'Test commands with --help or --dry-run first when available'
                )

        elif failure_type == FailureType.PERMISSION_ERROR:
            if 'check permissions' not in [c.lower() for c in strategy.constraints]:
                strategy.constraints.append(
                    'Check file permissions before attempting modifications'
                )

    def _suggest_alternative_approach(
        self, failure_type: FailureType, context: str
    ) -> list[str]:
        """Suggest alternative approaches based on failure type."""
        alternatives_map = {
            FailureType.SYNTAX_ERROR: [
                'Use a linter to check syntax before execution',
                'Write code incrementally and test each part',
                'Use an IDE or editor with syntax highlighting',
            ],
            FailureType.FILE_NOT_FOUND: [
                'Use find or locate to search for the file',
                'Create the file if it should exist',
                'Use wildcards or glob patterns to match similar files',
            ],
            FailureType.MISSING_DEPENDENCY: [
                'Install the missing package using pip/npm/apt',
                'Check if the module name has changed',
                'Use a virtual environment to isolate dependencies',
            ],
            FailureType.COMMAND_ERROR: [
                'Read the command documentation (man pages or --help)',
                'Try the command with minimal arguments first',
                'Use command alternatives if available',
            ],
            FailureType.PERMISSION_ERROR: [
                'Change file permissions with chmod if appropriate',
                'Work in a directory where you have write access',
                'Copy files to a writable location',
            ],
            FailureType.TIMEOUT: [
                'Break the operation into smaller chunks',
                'Optimize the algorithm or query',
                'Run the operation in the background',
            ],
            FailureType.LOGIC_ERROR: [
                'Add debugging print statements',
                'Test with simpler inputs first',
                'Review the logic step by step',
            ],
        }

        return alternatives_map.get(
            failure_type,
            ['Analyze the root cause', 'Try a completely different approach'],
        )

    def merge_strategies(self, strategy1: Strategy, strategy2: Strategy) -> Strategy:
        """
        Merge two strategies, combining their learned lessons and constraints.

        Args:
            strategy1: First strategy
            strategy2: Second strategy

        Returns:
            Merged strategy
        """
        return Strategy(
            approach=strategy2.approach or strategy1.approach,
            tools_to_use=list(set(strategy1.tools_to_use + strategy2.tools_to_use)),
            tools_to_avoid=list(
                set(strategy1.tools_to_avoid + strategy2.tools_to_avoid)
            ),
            constraints=list(set(strategy1.constraints + strategy2.constraints)),
            learned_lessons=list(
                set(strategy1.learned_lessons + strategy2.learned_lessons)
            ),
            alternative_approaches=list(
                set(strategy1.alternative_approaches + strategy2.alternative_approaches)
            ),
            context={**strategy1.context, **strategy2.context},
        )
