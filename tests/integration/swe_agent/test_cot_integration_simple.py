"""Integration tests for Chain-of-Thought (CoT) reasoning in SWEAgent.

Tests verify that:
1. CoT triggers correctly based on task complexity
2. State tracking integrates with CoT
3. Failure-based CoT activation works
"""

import pytest
from openhands.agenthub.swe_agent.swe_agent import AgentStateTracker
from openhands.events.observation.commands import CmdOutputObservation, CmdOutputMetadata
from openhands.cot.cot_reasoning import CoTReasoningModule, TaskComplexity


class TestCoTIntegration:
    """Tests for CoT integration components."""

    def test_cot_module_creation(self):
        """Test that CoT module can be created."""
        cot_module = CoTReasoningModule()
        assert cot_module is not None

    def test_cot_triggers_on_complex_task(self):
        """Test that CoT is triggered for complex tasks."""
        cot_module = CoTReasoningModule()
        
        # Create a complex task
        complex_task = (
            "Analyze the codebase to find all files that import the deprecated module, "
            "then refactor them to use the new API while ensuring backward compatibility "
            "and maintaining test coverage. Consider edge cases and error handling."
        )
        
        # Assess complexity
        complexity, indicators = cot_module.assess_complexity(complex_task)
        
        # Should be HIGH or VERY_HIGH due to multiple indicators
        assert complexity.value >= TaskComplexity.HIGH.value
        
        # Check that multiple indicators are detected
        indicator_list = indicators.to_list()
        assert len(indicator_list) >= 3
        # Check for indicator descriptions (these are the human-readable strings)
        indicator_strs = [str(ind) for ind in indicator_list]
        has_expected = any("Multi-step" in str(ind) or "search" in str(ind).lower() for ind in indicator_strs)
        assert has_expected

    def test_cot_not_triggered_on_simple_task(self):
        """Test that CoT is not triggered for simple tasks."""
        cot_module = CoTReasoningModule()
        simple_task = "Print hello world"
        
        should_use, indicators = cot_module.should_use_cot(simple_task, recent_failures=0)
        
        # Should not trigger CoT for very simple tasks
        assert not should_use

    def test_cot_triggered_after_failures(self):
        """Test that CoT is triggered after repeated failures."""
        cot_module = CoTReasoningModule()
        
        # Even a simple task should trigger CoT after failures
        task = "Edit the config file"
        
        # Simulate 3 failures
        should_use, indicators = cot_module.should_use_cot(task, recent_failures=3)
        
        # Should trigger due to failures
        assert should_use

    def test_state_tracker_updates(self):
        """Test that state tracker updates from observations."""
        state_tracker = AgentStateTracker()
        
        cmd_obs = CmdOutputObservation(
            command="cd /workspace && ls",
            content="file1.py file2.py",
            metadata=CmdOutputMetadata(
                exit_code=0, 
                working_dir="/workspace"
            )
        )
        
        state_tracker.update_from_observation(cmd_obs)
        
        assert state_tracker.working_dir == "/workspace"
        assert state_tracker.last_command == "cd /workspace && ls"
        assert state_tracker.last_exit_code == 0

    def test_cot_context_includes_state(self):
        """Test that CoT context includes state tracker information."""
        state_tracker = AgentStateTracker()
        
        # Set up state
        state_tracker.working_dir = "/workspace/project"
        state_tracker.last_command = "pytest tests/"
        state_tracker.last_exit_code = 1
        state_tracker.modified_files = ["test_api.py"]
        
        # Get state dict
        state_dict = state_tracker.to_dict()
        
        # Verify state is captured
        assert state_dict['working_dir'] == "/workspace/project"
        assert state_dict['last_command'] == "pytest tests/"
        assert state_dict['last_exit_code'] == 1
        assert "test_api.py" in state_dict['modified_files']


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
