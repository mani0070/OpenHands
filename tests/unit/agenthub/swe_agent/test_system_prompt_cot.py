"""Tests for SWEAgent system prompt with CoT guidance."""

import pytest

from openhands.agenthub.swe_agent.swe_agent import AgentStateTracker, SWEPromptManager


class TestSystemPromptCoTIntegration:
    """Test that system prompt includes CoT guidance."""

    def test_system_prompt_renders_with_cot_sections(self):
        """Test that system prompt includes CoT sections."""
        state_tracker = AgentStateTracker()
        state_tracker.working_dir = '/workspace'

        prompt_manager = SWEPromptManager(
            prompt_dir='openhands/agenthub/swe_agent/prompts',
            system_prompt_filename='system_prompt.j2',
            state_tracker=state_tracker,
        )

        system_message = prompt_manager.get_system_message()

        # Verify CoT sections are present
        assert '<CHAIN_OF_THOUGHT_REASONING>' in system_message
        assert 'think tool' in system_message.lower()
        assert '<THINK_TOOL_GUIDANCE>' in system_message

    def test_system_prompt_includes_think_tool_examples(self):
        """Test that system prompt includes think tool examples."""
        state_tracker = AgentStateTracker()

        prompt_manager = SWEPromptManager(
            prompt_dir='openhands/agenthub/swe_agent/prompts',
            system_prompt_filename='system_prompt.j2',
            state_tracker=state_tracker,
        )

        system_message = prompt_manager.get_system_message()

        # Verify examples are present
        assert 'think("' in system_message
        assert (
            'Multi-Step Tasks' in system_message
            or 'Multi-step tasks' in system_message.lower()
        )
        assert (
            'Debugging Failures' in system_message
            or 'debugging' in system_message.lower()
        )
        assert (
            'Unclear Requirements' in system_message
            or 'unclear' in system_message.lower()
        )

    def test_system_prompt_includes_when_to_use_cot(self):
        """Test that system prompt explains when to use CoT."""
        state_tracker = AgentStateTracker()

        prompt_manager = SWEPromptManager(
            prompt_dir='openhands/agenthub/swe_agent/prompts',
            system_prompt_filename='system_prompt.j2',
            state_tracker=state_tracker,
        )

        system_message = prompt_manager.get_system_message()

        # Verify guidance on when to use CoT
        assert (
            'When to Use' in system_message or 'when to use' in system_message.lower()
        )
        assert 'complex' in system_message.lower()
        assert 'failures' in system_message.lower() or 'stuck' in system_message.lower()

    def test_system_prompt_state_variables_render(self):
        """Test that state variables render in system prompt."""
        state_tracker = AgentStateTracker()
        state_tracker.working_dir = '/workspace/project'
        state_tracker.last_command = 'pytest tests/'
        state_tracker.last_exit_code = 0
        state_tracker.modified_files = ['main.py', 'test.py']

        prompt_manager = SWEPromptManager(
            prompt_dir='openhands/agenthub/swe_agent/prompts',
            system_prompt_filename='system_prompt.j2',
            state_tracker=state_tracker,
        )

        system_message = prompt_manager.get_system_message()

        # Verify state variables are rendered
        assert '/workspace/project' in system_message
        assert 'pytest tests/' in system_message

    def test_system_prompt_includes_cot_best_practices(self):
        """Test that system prompt includes CoT best practices."""
        state_tracker = AgentStateTracker()

        prompt_manager = SWEPromptManager(
            prompt_dir='openhands/agenthub/swe_agent/prompts',
            system_prompt_filename='system_prompt.j2',
            state_tracker=state_tracker,
        )

        system_message = prompt_manager.get_system_message()

        # Verify best practices are mentioned
        assert (
            'Best Practices' in system_message
            or 'best practices' in system_message.lower()
        )
        assert 'specific' in system_message.lower()
        assert (
            'alternatives' in system_message.lower()
            or 'consider' in system_message.lower()
        )


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
