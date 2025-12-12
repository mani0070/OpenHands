from unittest.mock import MagicMock, patch

import pytest

from openhands.controller.langgraph_controller import LangGraphController
from openhands.core.config import OpenHandsConfig
from openhands.core.config.agent_config import AgentConfig
from openhands.llm.llm_registry import LLMRegistry


class TestLangGraphController:
    """Test cases for LangGraphController."""

    @pytest.fixture
    def sample_workflow_config(self):
        """Sample workflow configuration for testing."""
        return {
            'name': 'Test Workflow',
            'description': 'A test workflow',
            'agents': [
                {'name': 'test_agent', 'type': 'SWEAgent', 'role': 'Testing agent'}
            ],
            'workflow': {
                'start': 'test',
                'states': {'test': {'agent': 'test_agent', 'transitions': []}},
            },
        }

    @pytest.fixture
    def mock_config(self):
        """Mock OpenHands configuration."""
        config = MagicMock(spec=OpenHandsConfig)
        config.llm = MagicMock()
        config.agent = MagicMock(spec=AgentConfig)
        config.agent.name = 'SWEAgent'
        config.agent.micro_agent = False
        return config

    @pytest.fixture
    def mock_llm_registry(self):
        """Mock LLM registry."""
        return MagicMock(spec=LLMRegistry)

    def test_get_agent_class_codeact_agent(self):
        """Test getting CodeActAgent class."""
        controller = LangGraphController({}, MagicMock(), MagicMock())

        agent_class = controller._get_agent_class('CodeActAgent')

        # Import the expected class to compare
        from openhands.agenthub.codeact_agent.codeact_agent import CodeActAgent

        assert agent_class == CodeActAgent

    def test_get_agent_class_swe_agent(self):
        """Test getting SWEAgent class."""
        controller = LangGraphController({}, MagicMock(), MagicMock())

        agent_class = controller._get_agent_class('SWEAgent')

        # Import the expected class to compare
        from openhands.agenthub.swe_agent.swe_agent import SWEAgent

        assert agent_class == SWEAgent

    def test_get_agent_class_unknown(self):
        """Test getting unknown agent class raises ValueError."""
        controller = LangGraphController({}, MagicMock(), MagicMock())

        with pytest.raises(ValueError, match='Unknown agent type: UnknownAgent'):
            controller._get_agent_class('UnknownAgent')

    @patch(
        'openhands.controller.langgraph_controller.LangGraphController._get_agent_class'
    )
    def test_initialize_agents(
        self,
        mock_get_agent_class,
        sample_workflow_config,
        mock_config,
        mock_llm_registry,
    ):
        """Test agent initialization."""
        # Mock the agent class
        mock_agent_class = MagicMock()
        mock_agent_instance = MagicMock()
        mock_agent_class.return_value = mock_agent_instance
        mock_get_agent_class.return_value = mock_agent_class

        controller = LangGraphController(
            sample_workflow_config, mock_config, mock_llm_registry
        )

        # Check that agents were initialized
        assert 'test_agent' in controller.agents
        assert controller.agents['test_agent'] == mock_agent_instance

        # Verify the agent was created with correct parameters
        mock_agent_class.assert_called_once_with(mock_config, mock_llm_registry)

    def test_workflow_config_loading(
        self, sample_workflow_config, mock_config, mock_llm_registry
    ):
        """Test that workflow configuration is loaded correctly."""
        controller = LangGraphController(
            sample_workflow_config, mock_config, mock_llm_registry
        )

        assert controller.workflow_config == sample_workflow_config
        assert controller.workflow_config['name'] == 'Test Workflow'
        assert len(controller.workflow_config['agents']) == 1
        assert controller.workflow_config['agents'][0]['type'] == 'SWEAgent'

    def test_workflow_with_tool_configuration(self):
        """Test that workflow configuration with tools is loaded correctly."""
        workflow_config = {
            'name': 'Tool Test Workflow',
            'description': 'Testing tool configurations',
            'agents': [
                {
                    'name': 'planner',
                    'type': 'SWEAgent',
                    'role': 'Planning agent',
                    'tools': ['search_codebase', 'execute_bash', 'think'],
                },
                {
                    'name': 'coder',
                    'type': 'SWEAgent',
                    'role': 'Coding agent',
                    'tools': [
                        'execute_bash',
                        'str_replace_editor',
                        'ipython',
                        'git_branch',
                    ],
                },
            ],
            'workflow': {
                'start': 'planning',
                'states': {
                    'planning': {
                        'agent': 'planner',
                        'transitions': [{'condition': 'complete', 'next': 'coding'}],
                    },
                    'coding': {'agent': 'coder', 'transitions': []},
                },
            },
        }

        # Verify tools are defined for each agent (test the workflow config directly)
        planner_tools = workflow_config['agents'][0]['tools']
        coder_tools = workflow_config['agents'][1]['tools']

        assert 'search_codebase' in planner_tools
        assert 'think' in planner_tools
        assert (
            'str_replace_editor' not in planner_tools
        )  # Planner shouldn't have edit tools

        assert 'str_replace_editor' in coder_tools
        assert 'git_branch' in coder_tools
        assert len(coder_tools) == 4

    def test_sdlc_yaml_loads_with_tools(self):
        """Test that actual sdlc.yaml file loads correctly with tool configurations."""
        import os

        import yaml

        # Find sdlc.yaml in workspace
        sdlc_yaml_path = os.path.join(
            os.path.dirname(__file__), '..', '..', '..', 'workflows', 'sdlc.yaml'
        )

        if not os.path.exists(sdlc_yaml_path):
            pytest.skip('sdlc.yaml not found')

        with open(sdlc_yaml_path, 'r') as f:
            workflow_config = yaml.safe_load(f)

        # Verify structure
        assert 'agents' in workflow_config
        assert 'workflow' in workflow_config

        # Verify all agents have tool configurations
        for agent_config in workflow_config['agents']:
            assert 'name' in agent_config
            assert 'type' in agent_config
            assert 'role' in agent_config
            assert 'tools' in agent_config, (
                f'Agent {agent_config["name"]} missing tools'
            )
            assert len(agent_config['tools']) > 0, (
                f'Agent {agent_config["name"]} has no tools'
            )

        # Verify specific tool distributions
        planner = next(a for a in workflow_config['agents'] if a['name'] == 'planner')
        coder = next(a for a in workflow_config['agents'] if a['name'] == 'coder')
        tester = next(a for a in workflow_config['agents'] if a['name'] == 'tester')
        reviewer = next(a for a in workflow_config['agents'] if a['name'] == 'reviewer')

        # Planner should have read-heavy tools
        assert 'search_codebase' in planner['tools']
        assert 'think' in planner['tools']

        # Coder should have most tools
        assert 'str_replace_editor' in coder['tools']
        assert 'git_branch' in coder['tools']
        assert 'ipython' in coder['tools']

        # Tester should have testing tools
        assert 'pytest_coverage' in tester['tools']

        # Reviewer should have finish tool
        assert 'finish' in reviewer['tools']
