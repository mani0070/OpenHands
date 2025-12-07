"""Exploration memory for tracking FireAct attempts and outcomes."""

import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field

from openhands.core.logger import openhands_logger as logger
from openhands.fireact.enhanced_failure_detector import (
    EnhancedFailureAnalysis,
    EnhancedFailureType,
)
from openhands.fireact.exploration_strategy import (
    ExplorationCandidate,
    ExplorationDimension,
)


class ExplorationAttempt(BaseModel):
    """Record of a single exploration attempt."""

    attempt_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    timestamp: datetime = Field(default_factory=datetime.now)
    failure_id: str  # ID of the failure that triggered this
    failure_type: EnhancedFailureType
    failure_context: dict[str, Any] = Field(default_factory=dict)

    exploration_dimension: ExplorationDimension
    candidate_description: str
    candidate_id: str = Field(default='')
    action_taken: str

    outcome: str = Field(
        default='unknown', description="success, failure, or partial_success"
    )
    outcome_details: str = Field(default='')
    new_failure_type: EnhancedFailureType | None = None  # If failed again

    learned_lesson: str | None = None


class ExplorationPath(BaseModel):
    """A sequence of exploration attempts for a task."""

    path_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    task_description: str
    initial_failure: dict[str, Any] = Field(
        default_factory=dict
    )  # Serialized EnhancedFailureAnalysis
    attempts: list[ExplorationAttempt] = Field(default_factory=list)

    status: str = Field(
        default='exploring', description="exploring, resolved, or stuck"
    )
    resolution_attempt_id: str | None = None  # Which attempt resolved it
    total_attempts: int = 0
    started_at: datetime = Field(default_factory=datetime.now)
    completed_at: datetime | None = None


class ExplorationMemory:
    """Tracks exploration history to avoid repeating failed attempts."""

    def __init__(self):
        """Initialize exploration memory."""
        self.current_path: ExplorationPath | None = None
        self.path_history: list[ExplorationPath] = []
        self.failure_outcome_map: dict[str, list[str]] = (
            {}
        )  # failure_sig -> outcomes
        self.dimension_success_rate: dict[ExplorationDimension, list[bool]] = {}

    def start_exploration(
        self, failure: EnhancedFailureAnalysis, task: str
    ) -> None:
        """
        Start a new exploration path.

        Args:
            failure: The initial failure that triggered exploration
            task: Description of the task being attempted
        """
        # Store previous path if exists
        if self.current_path:
            self.path_history.append(self.current_path)

        # Create new path
        self.current_path = ExplorationPath(
            task_description=task,
            initial_failure={
                'enhanced_type': failure.enhanced_type.value,
                'description': failure.description,
                'failure_signature': failure.failure_signature,
                'failure_context': failure.failure_context,
            },
        )

        logger.info(
            f'Started new exploration path: {self.current_path.path_id} for {failure.enhanced_type.value}'
        )

    def record_attempt(
        self,
        candidate: ExplorationCandidate,
        action: str,
        outcome: str,
        outcome_details: str,
        failure_context: dict[str, Any],
        new_failure: EnhancedFailureAnalysis | None = None,
    ) -> ExplorationAttempt:
        """
        Record an exploration attempt.

        Args:
            candidate: The exploration candidate that was tried
            action: The actual action taken
            outcome: The outcome (success, failure, partial_success)
            outcome_details: Detailed description of outcome
            failure_context: Context of the failure being explored
            new_failure: New failure if attempt failed

        Returns:
            The recorded exploration attempt
        """
        if not self.current_path:
            logger.warning('No current exploration path, starting new one')
            return ExplorationAttempt(
                failure_id='unknown',
                failure_type=EnhancedFailureType.UNKNOWN,
                exploration_dimension=candidate.dimension,
                candidate_description=candidate.description,
                action_taken=action,
            )

        # Extract failure type from initial failure
        failure_type_str = self.current_path.initial_failure.get('enhanced_type', '')
        try:
            failure_type = EnhancedFailureType(failure_type_str)
        except (ValueError, KeyError):
            failure_type = EnhancedFailureType.UNKNOWN

        attempt = ExplorationAttempt(
            failure_id=self.current_path.path_id,
            failure_type=failure_type,
            failure_context=failure_context,
            exploration_dimension=candidate.dimension,
            candidate_description=candidate.description,
            candidate_id=candidate.candidate_id,
            action_taken=action,
            outcome=outcome,
            outcome_details=outcome_details,
            new_failure_type=new_failure.enhanced_type if new_failure else None,
        )

        # Add to current path
        self.current_path.attempts.append(attempt)
        self.current_path.total_attempts += 1

        # Update statistics
        failure_sig = self.current_path.initial_failure.get('failure_signature', '')
        if failure_sig:
            if failure_sig not in self.failure_outcome_map:
                self.failure_outcome_map[failure_sig] = []
            self.failure_outcome_map[failure_sig].append(outcome)

        # Track dimension success rate
        if candidate.dimension not in self.dimension_success_rate:
            self.dimension_success_rate[candidate.dimension] = []
        self.dimension_success_rate[candidate.dimension].append(outcome == 'success')

        logger.info(
            f'Recorded attempt {attempt.attempt_id}: {candidate.description} -> {outcome}'
        )

        return attempt

    def has_tried(
        self, candidate: ExplorationCandidate, failure_context: dict[str, Any]
    ) -> bool:
        """
        Check if we've already tried this candidate for similar failure.

        Args:
            candidate: The candidate to check
            failure_context: Context of current failure

        Returns:
            True if already tried, False otherwise
        """
        if not self.current_path:
            return False

        for attempt in self.current_path.attempts:
            # Same candidate ID and similar context
            if attempt.candidate_id == candidate.candidate_id:
                # Check context similarity
                if self._is_similar_context(attempt.failure_context, failure_context):
                    return True

        return False

    def get_untried_candidates(
        self, candidates: list[ExplorationCandidate]
    ) -> list[ExplorationCandidate]:
        """
        Filter candidates to only those not yet tried.

        Args:
            candidates: List of candidates to filter

        Returns:
            List of untried candidates
        """
        if not self.current_path:
            return candidates

        untried = []
        for candidate in candidates:
            if not self.has_tried(
                candidate, self.current_path.initial_failure.get('failure_context', {})
            ):
                untried.append(candidate)

        logger.info(f'Filtered to {len(untried)} untried candidates from {len(candidates)} total')
        return untried

    def get_successful_patterns(
        self, failure_type: EnhancedFailureType
    ) -> list[ExplorationAttempt]:
        """
        Get attempts that successfully resolved this failure type.

        Args:
            failure_type: The failure type to find successful patterns for

        Returns:
            List of successful exploration attempts
        """
        successful = []

        # Check current path
        if self.current_path:
            for attempt in self.current_path.attempts:
                if (
                    attempt.failure_type == failure_type
                    and attempt.outcome == 'success'
                ):
                    successful.append(attempt)

        # Check history
        for path in self.path_history:
            for attempt in path.attempts:
                if (
                    attempt.failure_type == failure_type
                    and attempt.outcome == 'success'
                ):
                    successful.append(attempt)

        logger.info(
            f'Found {len(successful)} successful patterns for {failure_type.value}'
        )
        return successful

    def mark_resolved(self, attempt_id: str) -> None:
        """
        Mark current path as resolved.

        Args:
            attempt_id: ID of the attempt that resolved the issue
        """
        if not self.current_path:
            return

        self.current_path.status = 'resolved'
        self.current_path.resolution_attempt_id = attempt_id
        self.current_path.completed_at = datetime.now()

        logger.info(f'Exploration path {self.current_path.path_id} marked as resolved')

    def mark_stuck(self, reason: str) -> None:
        """
        Mark current path as stuck.

        Args:
            reason: Why the exploration is stuck
        """
        if not self.current_path:
            return

        self.current_path.status = 'stuck'
        self.current_path.completed_at = datetime.now()

        logger.warning(
            f'Exploration path {self.current_path.path_id} marked as stuck: {reason}'
        )

    def get_exploration_summary(self) -> dict[str, Any]:
        """
        Get summary of exploration for current path.

        Returns:
            Dictionary with exploration summary
        """
        if not self.current_path:
            return {'status': 'no_active_exploration'}

        successful_attempts = sum(
            1 for a in self.current_path.attempts if a.outcome == 'success'
        )
        failed_attempts = sum(
            1 for a in self.current_path.attempts if a.outcome == 'failure'
        )

        dimensions_tried = list(
            set(a.exploration_dimension for a in self.current_path.attempts)
        )

        return {
            'path_id': self.current_path.path_id,
            'status': self.current_path.status,
            'total_attempts': self.current_path.total_attempts,
            'successful_attempts': successful_attempts,
            'failed_attempts': failed_attempts,
            'dimensions_tried': [d.value for d in dimensions_tried],
            'started_at': self.current_path.started_at.isoformat(),
        }

    def calculate_recovery_rate(self) -> float:
        """
        Calculate success rate across all exploration paths.

        Returns:
            Recovery rate as percentage (0.0 to 1.0)
        """
        all_paths = self.path_history + (
            [self.current_path] if self.current_path else []
        )

        if not all_paths:
            return 0.0

        resolved_count = sum(1 for p in all_paths if p.status == 'resolved')

        recovery_rate = resolved_count / len(all_paths)

        logger.info(
            f'Recovery rate: {recovery_rate:.1%} ({resolved_count}/{len(all_paths)} paths)'
        )

        return recovery_rate

    def get_dimension_success_rate(
        self, dimension: ExplorationDimension
    ) -> float:
        """
        Get success rate for a specific exploration dimension.

        Args:
            dimension: The exploration dimension

        Returns:
            Success rate (0.0 to 1.0)
        """
        if dimension not in self.dimension_success_rate:
            return 0.5  # Default

        results = self.dimension_success_rate[dimension]
        if not results:
            return 0.5

        success_rate = sum(results) / len(results)
        return success_rate

    def _is_similar_context(
        self, context1: dict[str, Any], context2: dict[str, Any]
    ) -> bool:
        """Check if two failure contexts are similar."""
        if not context1 or not context2:
            return False

        # Check if key fields match
        key_fields = ['command_name', 'file_name', 'module_name']

        for field in key_fields:
            if field in context1 and field in context2:
                if context1[field] == context2[field]:
                    return True

        return False
