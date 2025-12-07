"""Core reflection module for agent self-critique and learning."""

import os
from typing import Any

import jinja2

from openhands.core.logger import openhands_logger as logger
from openhands.events.action import Action
from openhands.events.observation import Observation
from openhands.llm.llm import LLM
from openhands.reflection.failure_detector import (
    FailureAnalysis,
    FailureDetector,
    FailureType,
)
from openhands.reflection.strategy_adjuster import Strategy, StrategyAdjuster


class SelfCritique:
    """Result of self-critique analysis."""

    def __init__(
        self,
        critique_text: str,
        root_cause: str,
        mistakes: list[str],
        alternative_approaches: list[str],
        specific_adjustments: list[str],
    ):
        """Initialize self-critique."""
        self.critique_text = critique_text
        self.root_cause = root_cause
        self.mistakes = mistakes
        self.alternative_approaches = alternative_approaches
        self.specific_adjustments = specific_adjustments

    def __str__(self) -> str:
        """String representation of critique."""
        return self.critique_text


class ReflectionModule:
    """
    Core module for agent self-reflection and critique.
    Implements Reflexion-style learning from failures.
    """

    def __init__(self, llm: LLM, max_reflections: int = 3):
        """
        Initialize the reflection module.

        Args:
            llm: Language model for generating reflections
            max_reflections: Maximum number of reflection iterations (default: 3)
        """
        self.llm = llm
        self.max_reflections = max_reflections
        self.reflection_count = 0
        self.failure_detector = FailureDetector()
        self.strategy_adjuster = StrategyAdjuster()
        self.reflection_history: list[dict[str, Any]] = []

        # Load prompt templates
        self.prompt_dir = os.path.join(
            os.path.dirname(__file__), 'prompts'
        )

    def analyze_failure(
        self,
        state: Any,
        action: Action | None,
        observation: Observation | Exception,
    ) -> FailureAnalysis | None:
        """
        Analyze why the agent failed.

        Args:
            state: Current agent state
            action: The action that was taken (if any)
            observation: The observation or exception that indicates failure

        Returns:
            FailureAnalysis if failure detected, None otherwise
        """
        # Convert exception to observation-like object if needed
        if isinstance(observation, Exception):
            from openhands.events.observation import ErrorObservation

            observation = ErrorObservation(content=str(observation))

        # Detect failure
        failure_analysis = self.failure_detector.detect_failure(observation)

        if failure_analysis:
            # Add to history
            self.failure_detector.add_to_history(failure_analysis)

            # Check for repeated failures
            if self.failure_detector.detect_repeated_failures():
                logger.warning('Repeated failures detected of same type')
                failure_analysis.severity = min(failure_analysis.severity + 0.2, 1.0)

            logger.info(
                f'Failure detected: {failure_analysis.failure_type.value} '
                f'(severity: {failure_analysis.severity:.2f}, '
                f'recoverable: {failure_analysis.recoverable})'
            )

        return failure_analysis

    async def generate_self_critique(
        self,
        failure_analysis: FailureAnalysis,
        task_description: str = '',
        action_taken: str = '',
        previous_attempts: list[str] | None = None,
    ) -> SelfCritique:
        """
        Generate self-critique based on failure analysis.

        Args:
            failure_analysis: Analysis of the failure
            task_description: Description of the task being attempted
            action_taken: Description of the action that failed
            previous_attempts: List of previous attempt descriptions

        Returns:
            SelfCritique object containing the critique
        """
        logger.info(
            f'Generating self-critique (reflection #{self.reflection_count + 1})'
        )

        # Load prompt template
        template = self._load_template('self_critique.jinja')

        # Prepare context for prompt
        prompt_context = {
            'task_description': task_description or 'Complete the assigned task',
            'action_taken': action_taken or 'Unknown action',
            'observation': failure_analysis.observation_content,
            'failure_type': failure_analysis.failure_type.value,
            'failure_description': failure_analysis.description,
            'error_message': failure_analysis.error_message,
            'suggested_actions': failure_analysis.suggested_actions,
            'reflection_number': self.reflection_count + 1,
            'previous_attempts': previous_attempts or [],
        }

        # Generate prompt
        prompt = template.render(**prompt_context)

        # Call LLM for critique
        try:
            response = self.llm.completion(
                messages=[
                    {
                        'role': 'system',
                        'content': 'You are an AI agent performing self-reflection on your failures to improve your problem-solving approach.',
                    },
                    {'role': 'user', 'content': prompt},
                ]
            )

            critique_text = response.choices[0].message.content.strip()

            # Parse critique (simplified - in production, use more robust parsing)
            self_critique = self._parse_critique(critique_text, failure_analysis)

            logger.info(f'Self-critique generated: {len(critique_text)} characters')

            return self_critique

        except Exception as e:
            logger.error(f'Error generating self-critique: {e}')
            # Return a basic critique if LLM fails
            return SelfCritique(
                critique_text=f'Failed to generate detailed critique. Error: {failure_analysis.description}',
                root_cause=failure_analysis.failure_type.value,
                mistakes=[failure_analysis.description],
                alternative_approaches=failure_analysis.suggested_actions,
                specific_adjustments=['Try alternative approach based on error type'],
            )

    def adjust_strategy(
        self,
        self_critique: SelfCritique,
        current_strategy: Strategy | None,
        failure_analysis: FailureAnalysis,
    ) -> Strategy:
        """
        Adjust agent strategy based on self-critique.

        Args:
            self_critique: The self-critique generated
            current_strategy: Current strategy (if any)
            failure_analysis: The failure analysis

        Returns:
            Updated strategy
        """
        if current_strategy is None:
            current_strategy = Strategy()

        # Use strategy adjuster to create new strategy
        new_strategy = self.strategy_adjuster.adjust_from_critique(
            self_critique.critique_text,
            current_strategy,
            failure_analysis.failure_type,
        )

        # Add specific adjustments from critique
        for adjustment in self_critique.specific_adjustments:
            if adjustment not in new_strategy.constraints:
                new_strategy.constraints.append(adjustment)

        logger.info(
            f'Strategy adjusted: {len(new_strategy.learned_lessons)} lessons learned, '
            f'{len(new_strategy.constraints)} constraints'
        )

        return new_strategy

    def should_reflect(
        self, failure_analysis: FailureAnalysis | None = None
    ) -> bool:
        """
        Determine if reflection should be triggered.

        Args:
            failure_analysis: Optional failure analysis to check

        Returns:
            True if reflection should be performed
        """
        # Don't reflect if max reflections reached
        if self.reflection_count >= self.max_reflections:
            logger.info(
                f'Max reflections ({self.max_reflections}) reached, skipping reflection'
            )
            return False

        # Don't reflect if no failure
        if failure_analysis is None:
            return False

        # Don't reflect on non-recoverable failures
        if not failure_analysis.recoverable:
            logger.info('Failure not recoverable, skipping reflection')
            return False

        # Don't reflect on low-severity failures (unless repeated)
        if (
            failure_analysis.severity < 0.3
            and not self.failure_detector.detect_repeated_failures()
        ):
            logger.info('Failure severity too low, skipping reflection')
            return False

        return True

    def get_reflection_count(self) -> int:
        """Get current reflection iteration count."""
        return self.reflection_count

    def increment_reflection_count(self) -> None:
        """Increment the reflection counter."""
        self.reflection_count += 1
        logger.info(f'Reflection count: {self.reflection_count}/{self.max_reflections}')

    def reset_reflection_count(self) -> None:
        """Reset the reflection counter (e.g., on successful completion)."""
        logger.info(f'Resetting reflection count from {self.reflection_count} to 0')
        self.reflection_count = 0
        self.reflection_history.clear()

    def add_to_history(self, reflection_data: dict[str, Any]) -> None:
        """Add reflection data to history."""
        self.reflection_history.append(reflection_data)

    def get_reflection_summary(self) -> str:
        """Get a summary of all reflections performed."""
        if not self.reflection_history:
            return 'No reflections performed yet.'

        summary_parts = [
            f'Total reflections: {len(self.reflection_history)}',
            '\nReflection history:',
        ]

        for i, reflection in enumerate(self.reflection_history, 1):
            summary_parts.append(f"\n{i}. {reflection.get('failure_type', 'Unknown')}")
            if 'critique_summary' in reflection:
                summary_parts.append(f"   Critique: {reflection['critique_summary']}")

        return '\n'.join(summary_parts)

    def _load_template(self, template_name: str) -> jinja2.Template:
        """Load a Jinja2 template from the prompts directory."""
        template_path = os.path.join(self.prompt_dir, template_name)

        # Check if template file exists
        if not os.path.exists(template_path):
            logger.warning(
                f'Template {template_name} not found at {template_path}, using fallback'
            )
            return self._get_fallback_template(template_name)

        try:
            with open(template_path, 'r') as f:
                template_content = f.read()
            return jinja2.Template(template_content)
        except Exception as e:
            logger.error(f'Error loading template {template_name}: {e}')
            return self._get_fallback_template(template_name)

    def _get_fallback_template(self, template_name: str) -> jinja2.Template:
        """Get a fallback template if file loading fails."""
        if template_name == 'self_critique.jinja':
            fallback = """You are analyzing a failure in your task execution.

Task: {{ task_description }}
Action Taken: {{ action_taken }}
Result: {{ observation }}

Failure Type: {{ failure_type }}
Error: {{ error_message }}

This is reflection #{{ reflection_number }} of {{ max_reflections }}.

Analyze what went wrong and provide:
1. Root cause of the failure
2. Mistakes in your approach
3. Alternative approaches to try
4. Specific adjustments for next attempt

Be honest, specific, and actionable in your critique."""
        else:
            fallback = 'Analyze the failure and provide specific recommendations.'

        return jinja2.Template(fallback)

    def _parse_critique(
        self, critique_text: str, failure_analysis: FailureAnalysis
    ) -> SelfCritique:
        """
        Parse critique text into structured SelfCritique object.

        Args:
            critique_text: Raw critique text from LLM
            failure_analysis: The failure analysis

        Returns:
            Structured SelfCritique object
        """
        # Simple parsing - in production, this would be more sophisticated
        lines = critique_text.split('\n')

        root_cause = failure_analysis.description
        mistakes = []
        alternative_approaches = []
        specific_adjustments = []

        current_section = None

        for line in lines:
            line_lower = line.lower().strip()

            if 'root cause' in line_lower or 'what went wrong' in line_lower:
                current_section = 'root_cause'
            elif 'mistake' in line_lower or 'error in' in line_lower:
                current_section = 'mistakes'
            elif 'alternative' in line_lower or 'different approach' in line_lower:
                current_section = 'alternatives'
            elif 'adjustment' in line_lower or 'change' in line_lower:
                current_section = 'adjustments'
            elif line.strip().startswith('-') or line.strip().startswith('•'):
                # Bullet point
                content = line.strip().lstrip('-•').strip()
                if current_section == 'mistakes':
                    mistakes.append(content)
                elif current_section == 'alternatives':
                    alternative_approaches.append(content)
                elif current_section == 'adjustments':
                    specific_adjustments.append(content)

        # Fallback to failure analysis suggestions if nothing parsed
        if not alternative_approaches:
            alternative_approaches = failure_analysis.suggested_actions

        if not specific_adjustments:
            specific_adjustments = [
                'Carefully review the error message',
                'Test with simpler inputs',
            ]

        return SelfCritique(
            critique_text=critique_text,
            root_cause=root_cause,
            mistakes=mistakes or [failure_analysis.description],
            alternative_approaches=alternative_approaches,
            specific_adjustments=specific_adjustments,
        )
