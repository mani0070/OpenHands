"""Unit tests for task-based router."""

from unittest.mock import Mock

import pytest

from openhands.core.config import AgentConfig, LLMConfig, ModelRoutingConfig
from openhands.core.message import Message
from openhands.llm.llm_registry import LLMRegistry
from openhands.llm.router.rule_based.task_router import TaskBasedRouter
from openhands.llm.router.task_classifier import TaskType


class TestTaskBasedRouter:
    """Test suite for TaskBasedRouter."""

    @pytest.fixture
    def mock_llm_registry(self):
        """Create a mock LLM registry."""
        registry = Mock(spec=LLMRegistry)
        return registry

    @pytest.fixture
    def mock_llm(self):
        """Create a mock LLM instance."""
        llm = Mock()
        llm.config = Mock()
        llm.config.model = 'test-model'
        llm.config.log_completions_folder = '/tmp/test_logs'
        llm.config.base_url = None
        return llm

    @pytest.fixture
    def agent_config_with_routing(self):
        """Create an agent config with task-based routing enabled."""
        # Create LLM configs for routing
        planning_llm = LLMConfig(
            model='claude-3-opus-20240229',
            for_routing=True,
        )
        code_llm = LLMConfig(
            model='claude-sonnet-4-20250514',
            for_routing=True,
        )
        simple_llm = LLMConfig(
            model='gpt-4o-mini',
            for_routing=True,
        )

        # Create model routing config
        routing_config = ModelRoutingConfig(
            router_name='task_based_router',
            llms_for_routing={
                'planning_model': planning_llm,
                'code_model': code_llm,
                'simple_model': simple_llm,
            },
        )

        # Create agent config
        config = AgentConfig(
            model_routing=routing_config,
        )

        return config

    @pytest.fixture
    def task_router(self, mock_llm_registry, agent_config_with_routing, mock_llm):
        """Create a TaskBasedRouter instance."""

        # Setup mock registry to return mock LLMs
        def get_llm_side_effect(service_id, config=None):
            llm = Mock()
            if config:
                llm.config = config
                llm.config.log_completions_folder = '/tmp/test_logs'
                llm.config.base_url = None
            else:
                llm.config = Mock()
                llm.config.model = 'test-model'
                llm.config.log_completions_folder = '/tmp/test_logs'
                llm.config.base_url = None
            return llm

        mock_llm_registry.get_llm.side_effect = get_llm_side_effect
        mock_llm_registry.get_llm_from_agent_config.return_value = mock_llm

        router = TaskBasedRouter(
            agent_config=agent_config_with_routing,
            llm_registry=mock_llm_registry,
        )

        return router

    def test_router_initialization(self, task_router):
        """Test that router initializes correctly."""
        assert task_router.ROUTER_NAME == 'task_based_router'
        assert TaskBasedRouter.PLANNING_MODEL_NAME in task_router.available_llms
        assert TaskBasedRouter.CODE_MODEL_NAME in task_router.available_llms
        assert TaskBasedRouter.SIMPLE_MODEL_NAME in task_router.available_llms

    def test_missing_model_config_raises_error(
        self, mock_llm_registry, agent_config_with_routing, mock_llm
    ):
        """Test that missing routing models raise ValueError."""
        # Create config with missing simple_model
        incomplete_routing_config = ModelRoutingConfig(
            router_name='task_based_router',
            llms_for_routing={
                'planning_model': LLMConfig(model='opus', for_routing=True),
                'code_model': LLMConfig(model='sonnet', for_routing=True),
                # Missing simple_model
            },
        )

        incomplete_config = AgentConfig(
            model_routing=incomplete_routing_config,
        )

        mock_llm_registry.get_llm_from_agent_config.return_value = mock_llm

        def get_llm_side_effect(service_id, config=None):
            llm = Mock()
            if config:
                llm.config = config
                llm.config.log_completions_folder = '/tmp/test_logs'
                llm.config.base_url = None
            else:
                llm.config = Mock(
                    model='test', log_completions_folder='/tmp/test_logs', base_url=None
                )
            return llm

        mock_llm_registry.get_llm.side_effect = get_llm_side_effect

        with pytest.raises(ValueError, match='Missing.*simple_model'):
            TaskBasedRouter(
                agent_config=incomplete_config,
                llm_registry=mock_llm_registry,
            )

    def test_select_llm_for_planning(self, task_router):
        """Test that planning messages route to planning model."""
        messages = [
            Message(role='user', content='Plan the architecture for this system')
        ]

        selected = task_router._select_llm(messages)
        assert selected == TaskBasedRouter.PLANNING_MODEL_NAME

    def test_select_llm_for_code_generation(self, task_router):
        """Test that code messages route to code model."""
        messages = [Message(role='user', content='Implement a sorting function')]

        selected = task_router._select_llm(messages)
        assert selected == TaskBasedRouter.CODE_MODEL_NAME

    def test_select_llm_for_simple_query(self, task_router):
        """Test that simple queries route to simple model."""
        messages = [Message(role='user', content='What is the date?')]

        selected = task_router._select_llm(messages)
        assert selected == TaskBasedRouter.SIMPLE_MODEL_NAME

    def test_routing_stats_tracking(self, task_router):
        """Test that routing statistics are tracked correctly."""
        # Initial stats should be zero
        stats = task_router.get_routing_stats()
        assert stats[TaskType.PLANNING.value] == 0
        assert stats[TaskType.CODE_GENERATION.value] == 0
        assert stats[TaskType.SIMPLE_QUERY.value] == 0

        # Route some messages
        task_router._select_llm([Message(role='user', content='Plan this')])
        task_router._select_llm([Message(role='user', content='Implement that')])
        task_router._select_llm([Message(role='user', content='What is this?')])
        task_router._select_llm([Message(role='user', content='What is that?')])

        # Check updated stats
        stats = task_router.get_routing_stats()
        assert stats[TaskType.PLANNING.value] == 1
        assert stats[TaskType.CODE_GENERATION.value] == 1
        assert stats[TaskType.SIMPLE_QUERY.value] == 2

    def test_reset_routing_stats(self, task_router):
        """Test that routing statistics can be reset."""
        # Route some messages
        task_router._select_llm([Message(role='user', content='Plan this')])
        task_router._select_llm([Message(role='user', content='Implement that')])

        # Stats should be non-zero
        stats = task_router.get_routing_stats()
        assert sum(stats.values()) > 0

        # Reset stats
        task_router.reset_routing_stats()

        # Stats should be zero
        stats = task_router.get_routing_stats()
        assert stats[TaskType.PLANNING.value] == 0
        assert stats[TaskType.CODE_GENERATION.value] == 0
        assert stats[TaskType.SIMPLE_QUERY.value] == 0

    def test_get_model_name(self, task_router):
        """Test getting actual model names from config keys."""
        planning_name = task_router._get_model_name(TaskBasedRouter.PLANNING_MODEL_NAME)
        code_name = task_router._get_model_name(TaskBasedRouter.CODE_MODEL_NAME)
        simple_name = task_router._get_model_name(TaskBasedRouter.SIMPLE_MODEL_NAME)

        # Should return model names from configs
        assert isinstance(planning_name, str)
        assert isinstance(code_name, str)
        assert isinstance(simple_name, str)

    def test_router_registered_in_registry(self):
        """Test that TaskBasedRouter is registered in ROUTER_LLM_REGISTRY."""
        from openhands.llm.router.base import ROUTER_LLM_REGISTRY

        assert 'task_based_router' in ROUTER_LLM_REGISTRY
        assert ROUTER_LLM_REGISTRY['task_based_router'] == TaskBasedRouter

    def test_multiple_messages_context(self, task_router):
        """Test routing with multiple messages in context."""
        messages = [
            Message(role='user', content='Hello'),
            Message(role='assistant', content='Hi there!'),
            Message(role='user', content='Implement a function to calculate fibonacci'),
        ]

        # Should classify based on last message
        selected = task_router._select_llm(messages)
        assert selected == TaskBasedRouter.CODE_MODEL_NAME

    def test_empty_messages_defaults_to_simple(self, task_router):
        """Test that empty messages default to simple query model."""
        selected = task_router._select_llm([])
        assert selected == TaskBasedRouter.SIMPLE_MODEL_NAME

    def test_code_block_in_message(self, task_router):
        """Test routing for messages with code blocks."""
        messages = [
            Message(
                role='user',
                content='Fix this code:\n```python\ndef broken():\n    pass\n```',
            )
        ]

        selected = task_router._select_llm(messages)
        assert selected == TaskBasedRouter.CODE_MODEL_NAME

    def test_architectural_planning_query(self, task_router):
        """Test routing for architectural planning queries."""
        messages = [
            Message(
                role='user',
                content=(
                    'What architecture should I use for a distributed system '
                    'with microservices and event-driven design?'
                ),
            )
        ]

        selected = task_router._select_llm(messages)
        assert selected == TaskBasedRouter.PLANNING_MODEL_NAME

    def test_sequential_routing_decisions(self, task_router):
        """Test multiple sequential routing decisions."""
        test_cases = [
            (
                [Message(role='user', content='Plan the database schema')],
                'planning_model',
            ),
            ([Message(role='user', content='Write a SQL query')], 'code_model'),
            ([Message(role='user', content='What time is it?')], 'simple_model'),
            ([Message(role='user', content='Design a REST API')], 'planning_model'),
            ([Message(role='user', content='Debug this function')], 'code_model'),
        ]

        for messages, expected_model in test_cases:
            selected = task_router._select_llm(messages)
            assert selected == expected_model, f'Failed for: {messages[0].content}'


class TestTaskBasedRouterIntegration:
    """Integration tests for TaskBasedRouter with real classification."""

    @pytest.fixture
    def setup_router_with_mocks(self):
        """Setup router with properly mocked dependencies."""
        # Create LLM configs
        llm_configs = {
            'planning_model': LLMConfig(
                model='claude-3-opus-20240229',
                for_routing=True,
            ),
            'code_model': LLMConfig(
                model='claude-sonnet-4-20250514',
                for_routing=True,
            ),
            'simple_model': LLMConfig(
                model='gpt-4o-mini',
                for_routing=True,
            ),
        }

        # Create routing config
        routing_config = ModelRoutingConfig(
            router_name='task_based_router',
            llms_for_routing=llm_configs,
        )

        # Create agent config
        agent_config = AgentConfig(model_routing=routing_config)

        # Create mock registry
        registry = Mock(spec=LLMRegistry)

        def get_llm_side_effect(service_id, config=None):
            llm = Mock()
            if config:
                llm.config = config
                llm.config.log_completions_folder = '/tmp/test_logs'
                llm.config.base_url = None
            else:
                llm.config = Mock(
                    model='test', log_completions_folder='/tmp/test_logs', base_url=None
                )
            return llm

        registry.get_llm.side_effect = get_llm_side_effect
        registry.get_llm_from_agent_config.return_value = Mock(
            config=Mock(
                model='primary', log_completions_folder='/tmp/test_logs', base_url=None
            )
        )

        # Create router
        router = TaskBasedRouter(
            agent_config=agent_config,
            llm_registry=registry,
        )

        return router

    def test_realistic_workflow(self, setup_router_with_mocks):
        """Test a realistic workflow with different task types."""
        router = setup_router_with_mocks

        # Scenario 1: User asks for architectural planning
        messages = [
            Message(
                role='user',
                content='Help me design a scalable microservices architecture',
            )
        ]
        assert router._select_llm(messages) == 'planning_model'

        # Scenario 2: User requests code implementation
        messages = [
            Message(role='user', content='Implement the user authentication service')
        ]
        assert router._select_llm(messages) == 'code_model'

        # Scenario 3: User asks a simple question
        messages = [Message(role='user', content='What port should I use?')]
        assert router._select_llm(messages) == 'simple_model'

        # Verify stats
        stats = router.get_routing_stats()
        assert stats['planning'] == 1
        assert stats['code_generation'] == 1
        assert stats['simple_query'] == 1
