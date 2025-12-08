import pytest
from unittest.mock import MagicMock, patch
import yaml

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
                {
                    'name': 'test_agent',
                    'type': 'SWEAgent',
                    'role': 'Testing agent'
                }
            ],
            'workflow': {
                'start': 'test',
                'states': {
                    'test': {
                        'agent': 'test_agent',
                        'transitions': []
                    }
                }
            }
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

        with pytest.raises(ValueError, match="Unknown agent type: UnknownAgent"):
            controller._get_agent_class('UnknownAgent')

    @patch('openhands.controller.langgraph_controller.LangGraphController._get_agent_class')
    def test_initialize_agents(self, mock_get_agent_class, sample_workflow_config, mock_config, mock_llm_registry):
        """Test agent initialization."""
        # Mock the agent class
        mock_agent_class = MagicMock()
        mock_agent_instance = MagicMock()
        mock_agent_class.return_value = mock_agent_instance
        mock_get_agent_class.return_value = mock_agent_class

        controller = LangGraphController(sample_workflow_config, mock_config, mock_llm_registry)

        # Check that agents were initialized
        assert 'test_agent' in controller.agents
        assert controller.agents['test_agent'] == mock_agent_instance

        # Verify the agent was created with correct parameters
        mock_agent_class.assert_called_once_with(mock_config, mock_llm_registry)

    def test_workflow_config_loading(self, sample_workflow_config, mock_config, mock_llm_registry):
        """Test that workflow configuration is loaded correctly."""
        controller = LangGraphController(sample_workflow_config, mock_config, mock_llm_registry)

        assert controller.workflow_config == sample_workflow_config
        assert controller.workflow_config['name'] == 'Test Workflow'
        assert len(controller.workflow_config['agents']) == 1
        assert controller.workflow_config['agents'][0]['type'] == 'SWEAgent'