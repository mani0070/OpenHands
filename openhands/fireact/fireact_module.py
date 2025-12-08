"""Main FireAct module for failure-driven exploration."""

from typing import Any

from openhands.core.logger import openhands_logger as logger
from openhands.cot.cot_reasoning import CoTReasoningModule, TaskComplexity
from openhands.events.action import Action
from openhands.events.observation import Observation
from openhands.fireact.enhanced_failure_detector import (
    EnhancedFailureAnalysis,
    EnhancedFailureDetector,
)
from openhands.fireact.exploration_memory import ExplorationMemory
from openhands.fireact.exploration_strategy import (
    ExplorationCandidate,
    ExplorationStrategy,
)
from openhands.llm.llm import LLM
from openhands.reflection.reflection_module import ReflectionModule


class FireActModule:
    """
    Main orchestrator for FireAct failure-driven exploration.
    Integrates with existing ReflectionModule.
    """

    def __init__(
        self,
        llm: LLM,
        reflection_module: ReflectionModule | None = None,
        max_exploration_attempts: int = 5,
        min_exploration_attempts: int = 2,
    ):
        """
        Initialize FireAct module.

        Args:
            llm: Language model for generating alternatives
            reflection_module: Optional ReflectionModule for fallback
            max_exploration_attempts: Maximum exploration attempts per failure
            min_exploration_attempts: Minimum attempts before giving up
        """
        self.llm = llm
        self.reflection_module = reflection_module
        self.max_exploration_attempts = max_exploration_attempts
        self.min_exploration_attempts = min_exploration_attempts

        self.failure_detector = EnhancedFailureDetector()
        self.exploration_strategy = ExplorationStrategy(llm)
        self.exploration_memory = ExplorationMemory()
        self.stuck_detector = None  # Set by controller

        # Initialize CoT module for enhanced reasoning during exploration
        self.cot_module = CoTReasoningModule()
        logger.debug('Initialized CoT reasoning module for FireAct')

    def _get_cot_failure_analysis(
        self, failure: EnhancedFailureAnalysis, exploration_path: Any
    ) -> dict[str, Any]:
        """
        Use CoT reasoning to deeply analyze failure and generate recovery strategy.

        Args:
            failure: The failure analysis
            exploration_path: Current exploration path

        Returns:
            Dictionary with CoT analysis including complexity and reasoning steps
        """
        try:
            # Build failure description for CoT analysis
            failure_description = f'{failure.description}'
            if failure.error_message:
                failure_description += f' Error: {failure.error_message}'

            # Assess complexity of failure recovery
            complexity, indicators = self.cot_module.assess_complexity(
                task_description=f'Recover from {failure.enhanced_type.value} failure: {failure_description}',
                recent_failures=exploration_path.total_attempts
                if exploration_path
                else 0,
                state=None,
            )

            # Determine if CoT should be used
            recent_failures = []
            if exploration_path:
                for attempt in exploration_path.attempts[-3:]:
                    if hasattr(attempt, 'outcome_details'):
                        recent_failures.append(attempt.outcome_details)

            should_use_cot, trigger_reason = self.cot_module.should_use_cot(
                task=failure_description,
                recent_failures=recent_failures,
                force_cot=(
                    complexity
                    in [
                        TaskComplexity.MEDIUM,
                        TaskComplexity.HIGH,
                        TaskComplexity.VERY_HIGH,
                    ]
                ),  # Force for MEDIUM+ complexity
            )

            if not should_use_cot:
                return {'use_cot': False}

            logger.info(
                f'FireAct using CoT for failure analysis: complexity={complexity.name}, trigger={trigger_reason}'
            )

            # Generate structured reasoning about the failure
            reasoning_guide = {
                'use_cot': True,
                'complexity': complexity.name,
                'trigger_reason': trigger_reason,
                'indicators': indicators.to_list(),
                'reasoning_steps': [],
            }

            # Add reasoning steps based on complexity indicators
            if indicators.multi_step:
                reasoning_guide['reasoning_steps'].append(
                    'Break recovery into sequential exploration attempts'
                )
            if indicators.requires_file_search:
                reasoning_guide['reasoning_steps'].append(
                    'Explore alternative files or modules that might work'
                )
            if indicators.unclear_requirements:
                reasoning_guide['reasoning_steps'].append(
                    'Clarify what the correct behavior should be'
                )
            if indicators.conditional_logic:
                reasoning_guide['reasoning_steps'].append(
                    'Explore different conditional branches'
                )
            if indicators.external_dependencies:
                reasoning_guide['reasoning_steps'].append(
                    'Verify or work around external dependencies'
                )
            if indicators.error_handling_needed:
                reasoning_guide['reasoning_steps'].append(
                    'Add defensive error handling'
                )

            if exploration_path and exploration_path.total_attempts > 0:
                reasoning_guide['reasoning_steps'].append(
                    f'Learn from {exploration_path.total_attempts} previous attempt(s)'
                )

            return reasoning_guide

        except Exception as e:
            logger.warning(f'Error in CoT failure analysis: {e}')
            return {'use_cot': False}

    async def handle_failure(
        self,
        observation: Observation,
        action: Action | None,
        state: Any,
        task_description: str,
    ) -> dict[str, Any]:
        """
        Main entry point for handling failures.

        Workflow:
        1. Detect and categorize failure (enhanced)
        2. Check exploration memory
        3. Generate exploration candidates
        4. Optionally trigger reflection
        5. Select next action
        6. Record attempt

        Args:
            observation: The observation indicating failure
            action: The action that failed
            state: Current agent state
            task_description: Description of task being attempted

        Returns:
            Dictionary with exploration results:
            {
                'should_explore': bool,
                'exploration_candidates': list[ExplorationCandidate],
                'selected_candidate': ExplorationCandidate | None,
                'reflection_triggered': bool,
                'stuck': bool,
                'recovery_rate': float,
            }
        """
        # 1. Enhanced failure detection
        failure = self.failure_detector.detect_enhanced_failure(observation)
        if not failure:
            logger.info('No failure detected, skipping FireAct exploration')
            return {'should_explore': False}

        logger.info(
            f'FireAct handling failure: {failure.enhanced_type.value} (severity: {failure.severity})'
        )

        # 2. Start or continue exploration
        if not self.exploration_memory.current_path:
            self.exploration_memory.start_exploration(failure, task_description)
        elif self.exploration_memory.current_path.status in ['resolved', 'stuck']:
            # Start new path if previous one finished
            self.exploration_memory.start_exploration(failure, task_description)

        current_path = self.exploration_memory.current_path
        if not current_path:
            return {'should_explore': False}

        # 3. Check if we've exceeded max attempts
        if current_path.total_attempts >= self.max_exploration_attempts:
            logger.warning(
                f'Max exploration attempts ({self.max_exploration_attempts}) reached'
            )
            return await self._handle_exploration_exhausted(failure, state)

        # 4. Check if stuck (if detector available)
        if self.stuck_detector and hasattr(
            self.stuck_detector, 'is_stuck_exploration_loop'
        ):
            if self.stuck_detector.is_stuck_exploration_loop():
                logger.warning('Stuck in exploration loop detected')
                return self._handle_stuck_state()

        # 5. Use CoT to analyze the failure deeply
        cot_analysis = self._get_cot_failure_analysis(failure, current_path)

        # 5. Generate candidates
        try:
            candidates = self.exploration_strategy.generate_exploration_candidates(
                failure, self.exploration_memory, state
            )
        except Exception as e:
            logger.error(f'Error generating exploration candidates: {e}', exc_info=True)
            candidates = []

        if not candidates:
            logger.warning('No exploration candidates generated')
            return await self._handle_exploration_exhausted(failure, state)

        # 6. Filter untried candidates
        untried = self.exploration_memory.get_untried_candidates(candidates)

        if not untried:
            logger.info('All candidates exhausted, triggering reflection fallback')
            return await self._trigger_reflection_fallback(failure, state)

        # 7. Select best candidate
        selected = untried[0] if untried else None

        logger.info(
            f'Selected exploration candidate: {selected.description if selected else "None"}'
        )

        return {
            'should_explore': True,
            'exploration_candidates': candidates,
            'untried_candidates': untried,
            'selected_candidate': selected,
            'reflection_triggered': False,
            'stuck': False,
            'recovery_rate': self.exploration_memory.calculate_recovery_rate(),
            'exploration_summary': self.exploration_memory.get_exploration_summary(),
            'cot_analysis': cot_analysis,  # Include CoT reasoning analysis
        }

    async def _trigger_reflection_fallback(
        self, failure: EnhancedFailureAnalysis, state: Any
    ) -> dict[str, Any]:
        """
        Trigger Reflexion when exploration exhausted.

        Args:
            failure: The failure analysis
            state: Current agent state

        Returns:
            Result dictionary with reflection_triggered=True
        """
        logger.info('Triggering Reflexion fallback after exploration exhaustion')

        if self.reflection_module:
            try:
                # Convert enhanced failure to base failure for reflection
                from openhands.reflection.failure_detector import FailureAnalysis

                base_failure = FailureAnalysis(
                    failure_type=failure.base_failure_type,
                    description=failure.description,
                    severity=failure.severity,
                    recoverable=failure.recoverable,
                    suggested_actions=failure.suggested_actions,
                    error_message=failure.error_message,
                    observation_content=failure.observation_content,
                )

                # Trigger reflection
                should_reflect = self.reflection_module.should_reflect(base_failure)

                if should_reflect:
                    logger.info('Reflection triggered for exhausted exploration')
                else:
                    logger.info('Reflection not triggered (conditions not met)')

            except Exception as e:
                logger.error(f'Error triggering reflection: {e}', exc_info=True)

        return {
            'should_explore': False,
            'exploration_candidates': [],
            'selected_candidate': None,
            'reflection_triggered': True,
            'stuck': False,
            'recovery_rate': self.exploration_memory.calculate_recovery_rate(),
        }

    async def _handle_exploration_exhausted(
        self, failure: EnhancedFailureAnalysis, state: Any
    ) -> dict[str, Any]:
        """
        Handle case when exploration is exhausted.

        Args:
            failure: The failure analysis
            state: Current agent state

        Returns:
            Result dictionary
        """
        self.exploration_memory.mark_stuck('max_attempts_reached')

        # Try reflection as last resort
        return await self._trigger_reflection_fallback(failure, state)

    def _handle_stuck_state(self) -> dict[str, Any]:
        """
        Handle stuck exploration state.

        Returns:
            Result dictionary with stuck=True
        """
        logger.warning('Handling stuck exploration state')

        if self.exploration_memory.current_path:
            self.exploration_memory.mark_stuck('stuck_in_loop')

        return {
            'should_explore': False,
            'exploration_candidates': [],
            'selected_candidate': None,
            'reflection_triggered': False,
            'stuck': True,
            'recovery_rate': self.exploration_memory.calculate_recovery_rate(),
            'stuck_reason': 'exploration_loop_detected',
        }

    def record_outcome(
        self,
        candidate: ExplorationCandidate,
        action: str,
        outcome: str,
        observation: Observation,
    ) -> None:
        """
        Record outcome of exploration attempt.

        Args:
            candidate: The candidate that was tried
            action: The actual action taken
            outcome: The outcome (success, failure, partial_success)
            observation: The observation from the action
        """
        # Detect if new failure occurred
        new_failure = None
        if outcome == 'failure':
            new_failure = self.failure_detector.detect_enhanced_failure(observation)

        failure_context = {}
        if self.exploration_memory.current_path:
            failure_context = self.exploration_memory.current_path.initial_failure.get(
                'failure_context', {}
            )

        # Record the attempt
        attempt = self.exploration_memory.record_attempt(
            candidate=candidate,
            action=action,
            outcome=outcome,
            outcome_details=str(observation.content)
            if hasattr(observation, 'content')
            else '',
            failure_context=failure_context,
            new_failure=new_failure,
        )

        # Mark resolved if successful
        if outcome == 'success':
            self.exploration_memory.mark_resolved(attempt.attempt_id)

        logger.info(
            f'Recorded exploration outcome: {outcome} for candidate {candidate.candidate_id}'
        )

    def get_recovery_rate(self) -> float:
        """
        Get current recovery rate.

        Returns:
            Recovery rate as percentage (0.0 to 1.0)
        """
        return self.exploration_memory.calculate_recovery_rate()

    def get_exploration_summary(self) -> dict[str, Any]:
        """
        Get summary of current exploration.

        Returns:
            Dictionary with exploration summary
        """
        summary = self.exploration_memory.get_exploration_summary()
        summary['recovery_rate'] = self.get_recovery_rate()
        return summary

    def reset(self) -> None:
        """Reset FireAct module state."""
        self.exploration_memory = ExplorationMemory()
        logger.info('FireAct module reset')
