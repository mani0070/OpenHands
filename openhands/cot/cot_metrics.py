"""Metrics tracking for Chain-of-Thought (CoT) reasoning.

This module tracks CoT usage and performance to validate the >=10% improvement
acceptance criterion for AAIW-19.
"""

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any
from openhands.core.logger import openhands_logger as logger


@dataclass
class CoTMetrics:
    """Tracks Chain-of-Thought reasoning metrics."""

    # CoT usage statistics
    cot_activations: int = 0
    cot_complexity_triggers: int = 0
    cot_failure_triggers: int = 0
    cot_forced_triggers: int = 0
    
    # Task completion tracking
    tasks_attempted: int = 0
    tasks_succeeded: int = 0
    tasks_failed: int = 0
    
    # CoT-specific task tracking
    cot_tasks_attempted: int = 0
    cot_tasks_succeeded: int = 0
    cot_tasks_failed: int = 0
    
    # Non-CoT task tracking (baseline)
    non_cot_tasks_attempted: int = 0
    non_cot_tasks_succeeded: int = 0
    non_cot_tasks_failed: int = 0
    
    # Complexity breakdown
    low_complexity_count: int = 0
    medium_complexity_count: int = 0
    high_complexity_count: int = 0
    very_high_complexity_count: int = 0
    
    # Timing metrics (optional)
    total_steps: int = 0
    cot_steps: int = 0
    
    # Session tracking
    session_start: datetime = field(default_factory=datetime.now)
    
    def record_cot_activation(
        self, 
        trigger_reason: str, 
        complexity_level: str
    ) -> None:
        """Record a CoT activation.
        
        Args:
            trigger_reason: Why CoT was activated (complexity, failure, forced)
            complexity_level: Task complexity (LOW, MEDIUM, HIGH, VERY_HIGH)
        """
        self.cot_activations += 1
        
        if trigger_reason == "complexity":
            self.cot_complexity_triggers += 1
        elif trigger_reason == "failure":
            self.cot_failure_triggers += 1
        elif trigger_reason == "forced":
            self.cot_forced_triggers += 1
        
        # Track complexity distribution
        if complexity_level == "LOW":
            self.low_complexity_count += 1
        elif complexity_level == "MEDIUM":
            self.medium_complexity_count += 1
        elif complexity_level == "HIGH":
            self.high_complexity_count += 1
        elif complexity_level == "VERY_HIGH":
            self.very_high_complexity_count += 1
        
        logger.info(f"CoT activated: {trigger_reason} (complexity: {complexity_level})")
    
    def record_task_start(self, used_cot: bool) -> None:
        """Record the start of a task.
        
        Args:
            used_cot: Whether CoT was used for this task
        """
        self.tasks_attempted += 1
        
        if used_cot:
            self.cot_tasks_attempted += 1
        else:
            self.non_cot_tasks_attempted += 1
    
    def record_task_completion(self, used_cot: bool, succeeded: bool) -> None:
        """Record task completion.
        
        Args:
            used_cot: Whether CoT was used for this task
            succeeded: Whether the task succeeded
        """
        if succeeded:
            self.tasks_succeeded += 1
            if used_cot:
                self.cot_tasks_succeeded += 1
            else:
                self.non_cot_tasks_succeeded += 1
        else:
            self.tasks_failed += 1
            if used_cot:
                self.cot_tasks_failed += 1
            else:
                self.non_cot_tasks_failed += 1
        
        logger.debug(
            f"Task completed: {'success' if succeeded else 'failed'} "
            f"(CoT: {used_cot})"
        )
    
    def record_step(self, used_cot: bool) -> None:
        """Record an agent step.
        
        Args:
            used_cot: Whether this step used CoT guidance
        """
        self.total_steps += 1
        if used_cot:
            self.cot_steps += 1
    
    def get_cot_usage_rate(self) -> float:
        """Calculate CoT usage rate.
        
        Returns:
            Percentage of tasks that used CoT (0-100)
        """
        if self.tasks_attempted == 0:
            return 0.0
        return (self.cot_tasks_attempted / self.tasks_attempted) * 100
    
    def get_cot_success_rate(self) -> float:
        """Calculate success rate for CoT-enabled tasks.
        
        Returns:
            Percentage of CoT tasks that succeeded (0-100)
        """
        if self.cot_tasks_attempted == 0:
            return 0.0
        return (self.cot_tasks_succeeded / self.cot_tasks_attempted) * 100
    
    def get_non_cot_success_rate(self) -> float:
        """Calculate success rate for non-CoT tasks (baseline).
        
        Returns:
            Percentage of non-CoT tasks that succeeded (0-100)
        """
        if self.non_cot_tasks_attempted == 0:
            return 0.0
        return (self.non_cot_tasks_succeeded / self.non_cot_tasks_attempted) * 100
    
    def get_overall_success_rate(self) -> float:
        """Calculate overall success rate.
        
        Returns:
            Percentage of all tasks that succeeded (0-100)
        """
        if self.tasks_attempted == 0:
            return 0.0
        return (self.tasks_succeeded / self.tasks_attempted) * 100
    
    def get_improvement_percentage(self) -> float:
        """Calculate improvement percentage from CoT usage.
        
        Returns:
            Percentage point improvement (can be negative)
        """
        return self.get_cot_success_rate() - self.get_non_cot_success_rate()
    
    def meets_acceptance_criteria(self) -> bool:
        """Check if >=10% improvement acceptance criterion is met.
        
        Returns:
            True if CoT improves success rate by >=10 percentage points
        """
        improvement = self.get_improvement_percentage()
        return improvement >= 10.0
    
    def get_summary(self) -> dict[str, Any]:
        """Get comprehensive metrics summary.
        
        Returns:
            Dictionary with all metrics
        """
        return {
            "cot_usage": {
                "activations": self.cot_activations,
                "complexity_triggers": self.cot_complexity_triggers,
                "failure_triggers": self.cot_failure_triggers,
                "forced_triggers": self.cot_forced_triggers,
                "usage_rate": f"{self.get_cot_usage_rate():.2f}%",
            },
            "task_completion": {
                "total_attempted": self.tasks_attempted,
                "total_succeeded": self.tasks_succeeded,
                "total_failed": self.tasks_failed,
                "overall_success_rate": f"{self.get_overall_success_rate():.2f}%",
            },
            "cot_performance": {
                "attempted": self.cot_tasks_attempted,
                "succeeded": self.cot_tasks_succeeded,
                "failed": self.cot_tasks_failed,
                "success_rate": f"{self.get_cot_success_rate():.2f}%",
            },
            "baseline_performance": {
                "attempted": self.non_cot_tasks_attempted,
                "succeeded": self.non_cot_tasks_succeeded,
                "failed": self.non_cot_tasks_failed,
                "success_rate": f"{self.get_non_cot_success_rate():.2f}%",
            },
            "improvement": {
                "percentage_points": f"{self.get_improvement_percentage():.2f}",
                "meets_10_percent_target": self.meets_acceptance_criteria(),
            },
            "complexity_distribution": {
                "low": self.low_complexity_count,
                "medium": self.medium_complexity_count,
                "high": self.high_complexity_count,
                "very_high": self.very_high_complexity_count,
            },
            "steps": {
                "total": self.total_steps,
                "with_cot": self.cot_steps,
                "cot_rate": f"{(self.cot_steps / self.total_steps * 100):.2f}%" if self.total_steps > 0 else "0.00%",
            },
            "session_duration": str(datetime.now() - self.session_start),
        }
    
    def log_summary(self) -> None:
        """Log metrics summary."""
        summary = self.get_summary()
        
        logger.info("=" * 60)
        logger.info("CoT METRICS SUMMARY")
        logger.info("=" * 60)
        
        logger.info(f"CoT Activations: {summary['cot_usage']['activations']}")
        logger.info(f"  - Complexity triggers: {summary['cot_usage']['complexity_triggers']}")
        logger.info(f"  - Failure triggers: {summary['cot_usage']['failure_triggers']}")
        logger.info(f"  - Usage rate: {summary['cot_usage']['usage_rate']}")
        
        logger.info(f"\nTask Completion:")
        logger.info(f"  - Total: {summary['task_completion']['total_attempted']} attempted, "
                   f"{summary['task_completion']['total_succeeded']} succeeded")
        logger.info(f"  - Overall success rate: {summary['task_completion']['overall_success_rate']}")
        
        logger.info(f"\nCoT Performance:")
        logger.info(f"  - Tasks: {summary['cot_performance']['attempted']} attempted, "
                   f"{summary['cot_performance']['succeeded']} succeeded")
        logger.info(f"  - Success rate: {summary['cot_performance']['success_rate']}")
        
        logger.info(f"\nBaseline (Non-CoT) Performance:")
        logger.info(f"  - Tasks: {summary['baseline_performance']['attempted']} attempted, "
                   f"{summary['baseline_performance']['succeeded']} succeeded")
        logger.info(f"  - Success rate: {summary['baseline_performance']['success_rate']}")
        
        logger.info(f"\nImprovement Analysis:")
        logger.info(f"  - Improvement: {summary['improvement']['percentage_points']} percentage points")
        logger.info(f"  - Meets >=10% target: {summary['improvement']['meets_10_percent_target']}")
        
        logger.info(f"\nComplexity Distribution:")
        logger.info(f"  - Low: {summary['complexity_distribution']['low']}")
        logger.info(f"  - Medium: {summary['complexity_distribution']['medium']}")
        logger.info(f"  - High: {summary['complexity_distribution']['high']}")
        logger.info(f"  - Very High: {summary['complexity_distribution']['very_high']}")
        
        logger.info(f"\nSession Info:")
        logger.info(f"  - Duration: {summary['session_duration']}")
        logger.info(f"  - Steps: {summary['steps']['total']} total, {summary['steps']['with_cot']} with CoT")
        
        logger.info("=" * 60)
    
    def reset(self) -> None:
        """Reset all metrics."""
        self.cot_activations = 0
        self.cot_complexity_triggers = 0
        self.cot_failure_triggers = 0
        self.cot_forced_triggers = 0
        
        self.tasks_attempted = 0
        self.tasks_succeeded = 0
        self.tasks_failed = 0
        
        self.cot_tasks_attempted = 0
        self.cot_tasks_succeeded = 0
        self.cot_tasks_failed = 0
        
        self.non_cot_tasks_attempted = 0
        self.non_cot_tasks_succeeded = 0
        self.non_cot_tasks_failed = 0
        
        self.low_complexity_count = 0
        self.medium_complexity_count = 0
        self.high_complexity_count = 0
        self.very_high_complexity_count = 0
        
        self.total_steps = 0
        self.cot_steps = 0
        
        self.session_start = datetime.now()
        
        logger.debug("CoT metrics reset")
