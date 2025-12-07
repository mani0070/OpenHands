"""Enhanced stuck detector for FireAct exploration."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from openhands.controller.state.state import State
from openhands.controller.stuck import StuckDetector
from openhands.core.logger import openhands_logger as logger
from openhands.events import Event
from openhands.events.observation import Observation
from openhands.fireact.enhanced_failure_detector import (
    EnhancedFailureAnalysis,
    EnhancedFailureDetector,
    EnhancedFailureType,
)

if TYPE_CHECKING:
    from openhands.fireact.exploration_memory import ExplorationMemory


class EnhancedStuckDetector(StuckDetector):
    """Enhanced stuck detector that integrates with FireAct exploration."""

    @dataclass
    class ExplorationStuckAnalysis:
        """Extended stuck analysis for exploration-specific loops."""

        base_analysis: StuckDetector.StuckAnalysis | None
        is_exploration_stuck: bool
        repeated_failure_type: EnhancedFailureType | None = None
        failure_repeat_count: int = 0
        exhausted_dimensions: list[str] | None = None
        stuck_reason: str = ''

    def __init__(
        self,
        state: State,
        failure_detector: EnhancedFailureDetector | None = None,
        exploration_memory: 'ExplorationMemory | None' = None,
    ):
        """
        Initialize enhanced stuck detector.

        Args:
            state: Agent state
            failure_detector: Enhanced failure detector for analysis
            exploration_memory: Exploration memory for tracking attempts
        """
        super().__init__(state)
        self.failure_detector = failure_detector or EnhancedFailureDetector()
        self.exploration_memory = exploration_memory
        self.exploration_stuck_analysis: (
            EnhancedStuckDetector.ExplorationStuckAnalysis | None
        ) = None

    def is_stuck(self, headless_mode: bool = True) -> bool:
        """
        Check if agent is stuck, including exploration-specific loops.

        Args:
            headless_mode: Whether in headless mode

        Returns:
            True if stuck, False otherwise
        """
        # First check base stuck detection
        base_stuck = super().is_stuck(headless_mode)

        # Then check exploration-specific stuck patterns
        exploration_stuck = self._is_exploration_stuck()

        # Update exploration stuck analysis
        self.exploration_stuck_analysis = EnhancedStuckDetector.ExplorationStuckAnalysis(
            base_analysis=self.stuck_analysis,
            is_exploration_stuck=exploration_stuck,
        )

        return base_stuck or exploration_stuck

    def _is_exploration_stuck(self) -> bool:
        """
        Detect exploration-specific stuck patterns.

        Returns:
            True if stuck in exploration, False otherwise
        """
        # Need exploration memory to detect exploration loops
        if not self.exploration_memory or not self.exploration_memory.current_path:
            return False

        current_path = self.exploration_memory.current_path

        # Check for repeated failures of same type
        if self._is_stuck_repeated_failure_type():
            return True

        # Check for exploration exhaustion
        if self._is_stuck_exploration_exhausted():
            return True

        # Check for no progress after many attempts
        if self._is_stuck_no_progress():
            return True

        return False

    def _is_stuck_repeated_failure_type(self) -> bool:
        """
        Detect if agent keeps hitting the same failure type.

        Returns:
            True if stuck repeating same failure
        """
        if not self.exploration_memory or not self.exploration_memory.current_path:
            return False

        current_path = self.exploration_memory.current_path
        attempts = current_path.attempts

        # Need at least 4 attempts to detect pattern
        if len(attempts) < 4:
            return False

        # Get last failed attempts with failure types
        recent_failures = [
            a for a in attempts if a.outcome == 'failure' and a.new_failure_type
        ]

        if len(recent_failures) < 4:
            return False

        # Check last 4 failures
        last_4_failures = recent_failures[-4:]
        failure_types = [a.new_failure_type for a in last_4_failures]
        
        if len(set(failure_types)) == 1:
            # All same failure type - stuck
            logger.warning(
                f'Exploration stuck: repeated failure type {failure_types[0].value} (4+ times)'
            )

            if self.exploration_stuck_analysis:
                self.exploration_stuck_analysis.repeated_failure_type = failure_types[0]
                self.exploration_stuck_analysis.failure_repeat_count = len(
                    last_4_failures
                )
                self.exploration_stuck_analysis.stuck_reason = (
                    f'Repeated {failure_types[0].value} failure'
                )
            return True

        return False

    def _is_stuck_exploration_exhausted(self) -> bool:
        """
        Detect if exploration has exhausted all reasonable options.

        Returns:
            True if exploration exhausted
        """
        if not self.exploration_memory or not self.exploration_memory.current_path:
            return False

        current_path = self.exploration_memory.current_path

        # Need significant attempts to call it exhausted
        if current_path.total_attempts < 8:
            return False

        # Check if success rate is very low
        successful = sum(1 for a in current_path.attempts if a.outcome == 'success')
        success_rate = successful / current_path.total_attempts

        # If success rate < 10% after 8+ attempts, likely exhausted
        if success_rate < 0.1:
            # Check dimension diversity
            dimensions_tried = set(a.exploration_dimension for a in current_path.attempts)

            # If tried multiple dimensions with no success, exhausted
            if len(dimensions_tried) >= 3:
                logger.warning(
                    f'Exploration exhausted: {current_path.total_attempts} attempts, '
                    f'{len(dimensions_tried)} dimensions, {success_rate:.1%} success'
                )

                if self.exploration_stuck_analysis:
                    self.exploration_stuck_analysis.exhausted_dimensions = [
                        d.value for d in dimensions_tried
                    ]
                    self.exploration_stuck_analysis.stuck_reason = (
                        f'Exhausted {len(dimensions_tried)} dimensions with low success'
                    )
                return True

        return False

    def _is_stuck_no_progress(self) -> bool:
        """
        Detect if agent makes no progress despite many attempts.

        Returns:
            True if no progress
        """
        if not self.exploration_memory or not self.exploration_memory.current_path:
            return False

        current_path = self.exploration_memory.current_path

        # Need substantial attempts
        if current_path.total_attempts < 10:
            return False

        # Check last 5 attempts - any success?
        last_5 = current_path.attempts[-5:]
        any_success = any(a.outcome == 'success' for a in last_5)

        if not any_success:
            # No success in last 5 attempts after 10+ total attempts
            logger.warning(
                f'No progress: 0 successes in last 5 attempts '
                f'({current_path.total_attempts} total)'
            )

            if self.exploration_stuck_analysis:
                self.exploration_stuck_analysis.stuck_reason = (
                    'No success in recent attempts'
                )
            return True

        return False

    def get_stuck_reason(self) -> str:
        """
        Get human-readable stuck reason.

        Returns:
            Stuck reason description
        """
        if not self.exploration_stuck_analysis:
            return 'Unknown stuck reason'

        if self.exploration_stuck_analysis.is_exploration_stuck:
            return (
                f'Exploration stuck: {self.exploration_stuck_analysis.stuck_reason}'
            )

        if self.exploration_stuck_analysis.base_analysis:
            return f'Base stuck: {self.exploration_stuck_analysis.base_analysis.loop_type}'

        return 'Not stuck'

    def should_trigger_reflection(self) -> bool:
        """
        Determine if stuck condition should trigger reflection fallback.

        Returns:
            True if should trigger reflection
        """
        if not self.exploration_stuck_analysis:
            return False

        # If exploration is stuck, trigger reflection
        if self.exploration_stuck_analysis.is_exploration_stuck:
            return True

        # Exploration exhaustion → trigger reflection
        if self.exploration_stuck_analysis.exhausted_dimensions:
            return True

        # Repeated same failure 4+ times → trigger reflection
        if self.exploration_stuck_analysis.failure_repeat_count >= 4:
            return True

        # No progress after 10+ attempts → trigger reflection
        if (
            self.exploration_memory
            and self.exploration_memory.current_path
            and self.exploration_memory.current_path.total_attempts >= 10
        ):
            last_5 = self.exploration_memory.current_path.attempts[-5:]
            if not any(a.outcome == 'success' for a in last_5):
                return True

        return False

    def analyze_failure_pattern(self) -> dict[str, any]:
        """
        Analyze failure patterns in recent history.

        Returns:
            Dictionary with failure pattern analysis
        """
        if not self.exploration_memory or not self.exploration_memory.current_path:
            return {'has_pattern': False}

        attempts = self.exploration_memory.current_path.attempts

        if len(attempts) < 3:
            return {'has_pattern': False}

        # Analyze failure types
        failure_types = [
            a.new_failure_type for a in attempts if a.outcome == 'failure' and a.new_failure_type
        ]

        if not failure_types:
            return {'has_pattern': False}

        # Count frequency
        type_counts = {}
        for ft in failure_types:
            type_counts[ft] = type_counts.get(ft, 0) + 1

        most_common_type = max(type_counts, key=type_counts.get)
        most_common_count = type_counts[most_common_type]

        # Analyze dimensions tried
        dimensions_tried = set(a.exploration_dimension for a in attempts)

        return {
            'has_pattern': most_common_count >= 3,
            'most_common_failure': most_common_type.value,
            'failure_count': most_common_count,
            'total_attempts': len(attempts),
            'dimensions_tried': [d.value for d in dimensions_tried],
            'success_count': sum(1 for a in attempts if a.outcome == 'success'),
        }
