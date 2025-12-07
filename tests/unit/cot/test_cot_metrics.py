"""Tests for CoT metrics tracking."""

import pytest
from openhands.cot.cot_metrics import CoTMetrics


class TestCoTMetrics:
    """Tests for CoTMetrics class."""

    def test_metrics_initialization(self):
        """Test that metrics initialize correctly."""
        metrics = CoTMetrics()
        
        assert metrics.cot_activations == 0
        assert metrics.tasks_attempted == 0
        assert metrics.total_steps == 0
        
    def test_record_cot_activation(self):
        """Test recording CoT activations."""
        metrics = CoTMetrics()
        
        metrics.record_cot_activation("complexity", "HIGH")
        
        assert metrics.cot_activations == 1
        assert metrics.cot_complexity_triggers == 1
        assert metrics.high_complexity_count == 1
        
    def test_record_multiple_activations(self):
        """Test multiple CoT activations."""
        metrics = CoTMetrics()
        
        metrics.record_cot_activation("complexity", "MEDIUM")
        metrics.record_cot_activation("failure", "LOW")
        metrics.record_cot_activation("forced", "VERY_HIGH")
        
        assert metrics.cot_activations == 3
        assert metrics.cot_complexity_triggers == 1
        assert metrics.cot_failure_triggers == 1
        assert metrics.cot_forced_triggers == 1
        
    def test_task_completion_with_cot(self):
        """Test task completion tracking with CoT."""
        metrics = CoTMetrics()
        
        metrics.record_task_start(used_cot=True)
        metrics.record_task_completion(used_cot=True, succeeded=True)
        
        assert metrics.tasks_attempted == 1
        assert metrics.cot_tasks_attempted == 1
        assert metrics.cot_tasks_succeeded == 1
        assert metrics.tasks_succeeded == 1
        
    def test_task_completion_without_cot(self):
        """Test task completion tracking without CoT."""
        metrics = CoTMetrics()
        
        metrics.record_task_start(used_cot=False)
        metrics.record_task_completion(used_cot=False, succeeded=True)
        
        assert metrics.tasks_attempted == 1
        assert metrics.non_cot_tasks_attempted == 1
        assert metrics.non_cot_tasks_succeeded == 1
        
    def test_success_rate_calculation(self):
        """Test success rate calculations."""
        metrics = CoTMetrics()
        
        # Record CoT tasks: 3 successes, 1 failure
        for _ in range(3):
            metrics.record_task_start(used_cot=True)
            metrics.record_task_completion(used_cot=True, succeeded=True)
        metrics.record_task_start(used_cot=True)
        metrics.record_task_completion(used_cot=True, succeeded=False)
        
        # Record non-CoT tasks: 1 success, 2 failures
        metrics.record_task_start(used_cot=False)
        metrics.record_task_completion(used_cot=False, succeeded=True)
        for _ in range(2):
            metrics.record_task_start(used_cot=False)
            metrics.record_task_completion(used_cot=False, succeeded=False)
        
        # CoT: 3/4 = 75%
        assert metrics.get_cot_success_rate() == 75.0
        
        # Non-CoT: 1/3 = 33.33%
        assert abs(metrics.get_non_cot_success_rate() - 33.33) < 0.01
        
        # Overall: 4/7 = 57.14%
        assert abs(metrics.get_overall_success_rate() - 57.14) < 0.01
        
    def test_improvement_calculation(self):
        """Test improvement percentage calculation."""
        metrics = CoTMetrics()
        
        # CoT: 90% success (9/10)
        for _ in range(9):
            metrics.record_task_start(used_cot=True)
            metrics.record_task_completion(used_cot=True, succeeded=True)
        metrics.record_task_start(used_cot=True)
        metrics.record_task_completion(used_cot=True, succeeded=False)
        
        # Non-CoT: 70% success (7/10)
        for _ in range(7):
            metrics.record_task_start(used_cot=False)
            metrics.record_task_completion(used_cot=False, succeeded=True)
        for _ in range(3):
            metrics.record_task_start(used_cot=False)
            metrics.record_task_completion(used_cot=False, succeeded=False)
        
        # Improvement: 90% - 70% = 20 percentage points
        assert metrics.get_improvement_percentage() == 20.0
        
    def test_meets_acceptance_criteria(self):
        """Test acceptance criteria check (>=10% improvement)."""
        metrics = CoTMetrics()
        
        # Scenario 1: 15% improvement - should pass
        for _ in range(85):
            metrics.record_task_start(used_cot=True)
            metrics.record_task_completion(used_cot=True, succeeded=True)
        for _ in range(15):
            metrics.record_task_start(used_cot=True)
            metrics.record_task_completion(used_cot=True, succeeded=False)
        
        for _ in range(70):
            metrics.record_task_start(used_cot=False)
            metrics.record_task_completion(used_cot=False, succeeded=True)
        for _ in range(30):
            metrics.record_task_start(used_cot=False)
            metrics.record_task_completion(used_cot=False, succeeded=False)
        
        assert metrics.meets_acceptance_criteria() is True
        
    def test_does_not_meet_acceptance_criteria(self):
        """Test when acceptance criteria is not met."""
        metrics = CoTMetrics()
        
        # Scenario: 5% improvement - should fail
        for _ in range(75):
            metrics.record_task_start(used_cot=True)
            metrics.record_task_completion(used_cot=True, succeeded=True)
        for _ in range(25):
            metrics.record_task_start(used_cot=True)
            metrics.record_task_completion(used_cot=True, succeeded=False)
        
        for _ in range(70):
            metrics.record_task_start(used_cot=False)
            metrics.record_task_completion(used_cot=False, succeeded=True)
        for _ in range(30):
            metrics.record_task_start(used_cot=False)
            metrics.record_task_completion(used_cot=False, succeeded=False)
        
        assert metrics.meets_acceptance_criteria() is False
        
    def test_step_recording(self):
        """Test step recording."""
        metrics = CoTMetrics()
        
        metrics.record_step(used_cot=True)
        metrics.record_step(used_cot=True)
        metrics.record_step(used_cot=False)
        metrics.record_step(used_cot=False)
        metrics.record_step(used_cot=False)
        
        assert metrics.total_steps == 5
        assert metrics.cot_steps == 2
        
    def test_get_summary(self):
        """Test summary generation."""
        metrics = CoTMetrics()
        
        metrics.record_cot_activation("complexity", "HIGH")
        metrics.record_task_start(used_cot=True)
        metrics.record_task_completion(used_cot=True, succeeded=True)
        metrics.record_step(used_cot=True)
        
        summary = metrics.get_summary()
        
        assert "cot_usage" in summary
        assert "task_completion" in summary
        assert "cot_performance" in summary
        assert "baseline_performance" in summary
        assert "improvement" in summary
        assert "complexity_distribution" in summary
        assert "steps" in summary
        
    def test_reset_metrics(self):
        """Test metrics reset."""
        metrics = CoTMetrics()
        
        metrics.record_cot_activation("complexity", "HIGH")
        metrics.record_task_start(used_cot=True)
        metrics.record_task_completion(used_cot=True, succeeded=True)
        
        assert metrics.cot_activations > 0
        assert metrics.tasks_attempted > 0
        
        metrics.reset()
        
        assert metrics.cot_activations == 0
        assert metrics.tasks_attempted == 0
        assert metrics.tasks_succeeded == 0
        
    def test_cot_usage_rate(self):
        """Test CoT usage rate calculation."""
        metrics = CoTMetrics()
        
        # 3 CoT tasks, 2 non-CoT tasks = 60% usage
        for _ in range(3):
            metrics.record_task_start(used_cot=True)
        for _ in range(2):
            metrics.record_task_start(used_cot=False)
        
        assert metrics.get_cot_usage_rate() == 60.0
        
    def test_zero_division_handling(self):
        """Test handling of zero division cases."""
        metrics = CoTMetrics()
        
        # No tasks attempted - should return 0.0 without errors
        assert metrics.get_cot_success_rate() == 0.0
        assert metrics.get_non_cot_success_rate() == 0.0
        assert metrics.get_overall_success_rate() == 0.0
        assert metrics.get_improvement_percentage() == 0.0
        assert metrics.get_cot_usage_rate() == 0.0
        

if __name__ == '__main__':
    pytest.main([__file__, '-v'])
