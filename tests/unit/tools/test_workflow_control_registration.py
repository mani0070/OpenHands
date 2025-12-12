"""Tests for WorkflowControl tool registration in agent."""

from unittest.mock import MagicMock

from openhands.agenthub.codeact_agent.codeact_agent import CodeActAgent
from openhands.agenthub.swe_agent.swe_agent import SWEAgent
from openhands.core.config import AgentConfig
from openhands.llm.llm_registry import LLMRegistry


class TestWorkflowControlRegistration:
    """Test that workflow_control tool is registered correctly."""

    def test_tool_registered_when_workflow_mode_true(self):
        """Test tool is included when workflow_mode=True."""
        config = AgentConfig()
        config.workflow_mode = True

        # Mock LLM Registry
        llm_registry = MagicMock(spec=LLMRegistry)
        llm_mock = MagicMock()
        llm_mock.config = MagicMock()
        llm_mock.config.model = 'gpt-4'
        llm_registry.get_llm.return_value = llm_mock

        agent = CodeActAgent(config=config, llm_registry=llm_registry)

        tools = agent._get_tools()

        # Check if workflow_control is in tools
        tool_names = []
        for tool in tools:
            if isinstance(tool, dict) and 'name' in tool:
                tool_names.append(tool['name'])
            elif isinstance(tool, dict) and 'function' in tool:
                tool_names.append(tool['function'].get('name'))

        assert 'workflow_control' in tool_names, (
            f'workflow_control not found in {tool_names}'
        )

    def test_tool_not_registered_without_workflow_mode(self):
        """Test tool is NOT included when workflow_mode is absent."""
        config = AgentConfig()
        # No workflow_mode set (defaults to False)

        # Mock LLM Registry
        llm_registry = MagicMock(spec=LLMRegistry)
        llm_mock = MagicMock()
        llm_mock.config = MagicMock()
        llm_mock.config.model = 'gpt-4'
        llm_registry.get_llm.return_value = llm_mock

        agent = CodeActAgent(config=config, llm_registry=llm_registry)

        tools = agent._get_tools()

        tool_names = []
        for tool in tools:
            if isinstance(tool, dict) and 'name' in tool:
                tool_names.append(tool['name'])
            elif isinstance(tool, dict) and 'function' in tool:
                tool_names.append(tool['function'].get('name'))

        assert 'workflow_control' not in tool_names

    def test_tool_not_registered_when_workflow_mode_false(self):
        """Test tool is NOT included when workflow_mode=False."""
        config = AgentConfig()
        config.workflow_mode = False

        # Mock LLM Registry
        llm_registry = MagicMock(spec=LLMRegistry)
        llm_mock = MagicMock()
        llm_mock.config = MagicMock()
        llm_mock.config.model = 'gpt-4'
        llm_registry.get_llm.return_value = llm_mock

        agent = CodeActAgent(config=config, llm_registry=llm_registry)

        tools = agent._get_tools()

        tool_names = []
        for tool in tools:
            if isinstance(tool, dict) and 'name' in tool:
                tool_names.append(tool['name'])
            elif isinstance(tool, dict) and 'function' in tool:
                tool_names.append(tool['function'].get('name'))

        assert 'workflow_control' not in tool_names


class TestSWEAgentWorkflowControlRegistration:
    """Test that workflow_control tool is registered in SWEAgent."""

    def test_swe_agent_tool_registered_when_workflow_mode_true(self):
        """Test tool is included in SWEAgent when workflow_mode=True."""
        config = AgentConfig()
        config.workflow_mode = True

        # Mock LLM Registry
        llm_registry = MagicMock(spec=LLMRegistry)
        llm_mock = MagicMock()
        llm_mock.config = MagicMock()
        llm_mock.config.model = 'gpt-4'
        llm_registry.get_llm.return_value = llm_mock

        agent = SWEAgent(config=config, llm_registry=llm_registry)

        tools = agent._get_tools()

        # Check if workflow_control is in tools
        tool_names = []
        for tool in tools:
            if isinstance(tool, dict) and 'name' in tool:
                tool_names.append(tool['name'])
            elif isinstance(tool, dict) and 'function' in tool:
                tool_names.append(tool['function'].get('name'))

        assert 'workflow_control' in tool_names, (
            f'workflow_control not found in {tool_names}'
        )

    def test_swe_agent_tool_not_registered_without_workflow_mode(self):
        """Test tool is NOT included in SWEAgent when workflow_mode is absent."""
        config = AgentConfig()
        # No workflow_mode set (defaults to False)

        # Mock LLM Registry
        llm_registry = MagicMock(spec=LLMRegistry)
        llm_mock = MagicMock()
        llm_mock.config = MagicMock()
        llm_mock.config.model = 'gpt-4'
        llm_registry.get_llm.return_value = llm_mock

        agent = SWEAgent(config=config, llm_registry=llm_registry)

        tools = agent._get_tools()

        tool_names = []
        for tool in tools:
            if isinstance(tool, dict) and 'name' in tool:
                tool_names.append(tool['name'])
            elif isinstance(tool, dict) and 'function' in tool:
                tool_names.append(tool['function'].get('name'))

        assert 'workflow_control' not in tool_names

    def test_swe_agent_tool_not_registered_when_workflow_mode_false(self):
        """Test tool is NOT included in SWEAgent when workflow_mode=False."""
        config = AgentConfig()
        config.workflow_mode = False

        # Mock LLM Registry
        llm_registry = MagicMock(spec=LLMRegistry)
        llm_mock = MagicMock()
        llm_mock.config = MagicMock()
        llm_mock.config.model = 'gpt-4'
        llm_registry.get_llm.return_value = llm_mock

        agent = SWEAgent(config=config, llm_registry=llm_registry)

        tools = agent._get_tools()

        tool_names = []
        for tool in tools:
            if isinstance(tool, dict) and 'name' in tool:
                tool_names.append(tool['name'])
            elif isinstance(tool, dict) and 'function' in tool:
                tool_names.append(tool['function'].get('name'))

        assert 'workflow_control' not in tool_names
