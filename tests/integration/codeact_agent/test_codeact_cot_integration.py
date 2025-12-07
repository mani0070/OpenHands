"""Integration tests for CodeActAgent CoT functionality."""

import pytest
from unittest.mock import Mock, MagicMock

from openhands.agenthub.codeact_agent.codeact_agent import CodeActAgent
from openhands.controller.state.state import State
from openhands.core.config import AgentConfig
from openhands.llm.llm_registry import LLMRegistry
from openhands.events.action import MessageAction
from openhands.events.event import EventSource
from openhands.cot.cot_reasoning import TaskComplexity


class TestCodeActCoTIntegration:
    """Test CoT integration with CodeActAgent."""

    @pytest.fixture
    def mock_llm_registry(self):
        """Create a mock LLM registry."""
        registry = Mock(spec=LLMRegistry)
        mock_llm = Mock()
        mock_llm.config = Mock()
        mock_llm.config.model = "gpt-4"  # String, not Mock
        mock_llm.config.max_message_chars = 10000
        mock_llm.vision_is_active = Mock(return_value=False)
        mock_llm.is_caching_prompt_active = Mock(return_value=False)
        registry.get_router = Mock(return_value=mock_llm)
        # Also set the llm for the agent's __init__
        registry.get_llm = Mock(return_value=mock_llm)
        return registry

    @pytest.fixture
    def agent_config(self):
        """Create an agent configuration."""
        config = AgentConfig()
        config.enable_cmd = True
        config.enable_think = True
        config.enable_finish = True
        return config

    @pytest.fixture
    def codeact_agent(self, agent_config, mock_llm_registry):
        """Create a CodeActAgent with CoT support."""
        agent = CodeActAgent(agent_config, mock_llm_registry)
        return agent

    def test_cot_module_initialization(self, codeact_agent):
        """Test that CoT modules are properly initialized."""
        assert hasattr(codeact_agent, 'cot_module')
        assert hasattr(codeact_agent, 'cot_metrics')
        assert hasattr(codeact_agent, 'consecutive_failures')
        assert codeact_agent.consecutive_failures == 0

    def test_cot_guidance_not_triggered_on_simple_task(self, codeact_agent):
        """Test that CoT is not triggered for simple tasks."""
        state = State()
        # Add a simple user message
        state.history.append(
            MessageAction(content="Print hello world", source=EventSource.USER)
        )
        
        guidance = codeact_agent._get_cot_guidance(state)
        
        # Simple tasks should not trigger CoT
        assert guidance == ''

    def test_cot_guidance_triggered_on_complex_task(self, codeact_agent):
        """Test that CoT is triggered for complex tasks."""
        state = State()
        # Add a complex user message
        state.history.append(
            MessageAction(
                content="Analyze the codebase to find all files importing deprecated modules, "
                "refactor them to use the new API while maintaining backward compatibility, "
                "and update all related tests with proper error handling.",
                source=EventSource.USER
            )
        )
        
        guidance = codeact_agent._get_cot_guidance(state)
        
        # Complex tasks should trigger CoT
        assert guidance != ''
        assert 'COT_GUIDANCE' in guidance
        assert 'complexity=' in guidance

    def test_cot_guidance_includes_complexity_indicators(self, codeact_agent):
        """Test that CoT guidance includes relevant complexity indicators."""
        state = State()
        state.history.append(
            MessageAction(
                content="Search through multiple files to find the bug causing intermittent "
                "failures in the test suite, considering different execution paths and "
                "external dependencies.",
                source=EventSource.USER
            )
        )
        
        guidance = codeact_agent._get_cot_guidance(state)
        
        if guidance:  # If CoT is triggered
            # Should mention file search
            assert 'file' in guidance.lower() or 'search' in guidance.lower()

    def test_cot_triggered_after_failures(self, codeact_agent):
        """Test that CoT is triggered after consecutive failures."""
        state = State()
        # Even a simple task should trigger CoT after failures
        state.history.append(
            MessageAction(content="Edit the config file", source=EventSource.USER)
        )
        
        # Simulate failures
        codeact_agent.consecutive_failures = 3
        
        guidance = codeact_agent._get_cot_guidance(state)
        
        # Should trigger due to failures
        assert guidance != ''
        assert 'previous attempt' in guidance.lower() or 'failed' in guidance.lower()

    def test_cot_metrics_recording(self, codeact_agent):
        """Test that CoT metrics are properly recorded."""
        state = State()
        state.history.append(
            MessageAction(
                content="Implement a complex feature with multiple steps",
                source=EventSource.USER
            )
        )
        
        # Initial metrics should be zero
        assert codeact_agent.cot_metrics.total_steps == 0
        
        # Generate guidance (which may trigger CoT)
        guidance = codeact_agent._get_cot_guidance(state)
        
        # Record a step
        used_cot = bool(guidance)
        codeact_agent.cot_metrics.record_step(used_cot)
        
        # Metrics should be updated
        assert codeact_agent.cot_metrics.total_steps == 1
        if used_cot:
            assert codeact_agent.cot_metrics.cot_steps == 1

    def test_cot_reset_clears_metrics(self, codeact_agent):
        """Test that reset() properly clears CoT metrics."""
        # Record some activity
        codeact_agent.cot_metrics.record_step(True)
        codeact_agent.consecutive_failures = 2
        
        assert codeact_agent.cot_metrics.total_steps > 0
        assert codeact_agent.consecutive_failures > 0
        
        # Reset
        codeact_agent.reset()
        
        # Metrics should be cleared
        assert codeact_agent.cot_metrics.total_steps == 0
        assert codeact_agent.consecutive_failures == 0

    def test_cot_guidance_handles_no_user_message(self, codeact_agent):
        """Test that CoT guidance handles empty state gracefully."""
        state = State()
        # No user message in history
        
        guidance = codeact_agent._get_cot_guidance(state)
        
        # Should return empty string without error
        assert guidance == ''

    def test_cot_guidance_format(self, codeact_agent):
        """Test that CoT guidance has proper format."""
        state = State()
        state.history.append(
            MessageAction(
                content="Complex multi-step task requiring analysis and refactoring",
                source=EventSource.USER
            )
        )
        
        guidance = codeact_agent._get_cot_guidance(state)
        
        if guidance:  # If CoT is triggered
            # Check format
            assert '<COT_GUIDANCE' in guidance
            assert '</COT_GUIDANCE>' in guidance
            assert 'complexity=' in guidance
            assert 'trigger=' in guidance


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
