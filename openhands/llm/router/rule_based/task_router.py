"""Task-based router for intelligent LLM model selection based on task complexity.

This module implements a routing strategy that selects the most appropriate LLM
model based on the classified task type, optimizing for both cost and quality.
"""

from openhands.core.config import AgentConfig
from openhands.core.logger import openhands_logger as logger
from openhands.core.message import Message
from openhands.llm.llm import LLM
from openhands.llm.llm_registry import LLMRegistry
from openhands.llm.router.base import ROUTER_LLM_REGISTRY, RouterLLM
from openhands.llm.router.task_classifier import TaskClassifier, TaskType


class TaskBasedRouter(RouterLLM):
    """Routes LLM requests based on task complexity and type.

    This router uses the TaskClassifier to determine the appropriate model
    for each request, enabling cost-effective routing:
    - PLANNING tasks → Most capable model (e.g., Claude Opus)
    - CODE_GENERATION tasks → Balanced model (e.g., Claude Sonnet)
    - SIMPLE_QUERY tasks → Cost-effective model (e.g., GPT-4o-mini)

    Configuration Example:
        ```toml
        [llm]
        model = "claude-sonnet-4-20250514"
        api_key = "sk-ant-..."

        [llm.planning_model]
        model = "claude-3-opus-20240229"
        api_key = "sk-ant-..."
        for_routing = true

        [llm.code_model]
        model = "claude-sonnet-4-20250514"
        api_key = "sk-ant-..."
        for_routing = true

        [llm.simple_model]
        model = "gpt-4o-mini"
        api_key = "sk-..."
        for_routing = true

        [model_routing]
        router_name = "task_based_router"
        ```
    """

    ROUTER_NAME = 'task_based_router'

    # Model configuration names for different task types
    PLANNING_MODEL_NAME = 'planning_model'
    CODE_MODEL_NAME = 'code_model'
    SIMPLE_MODEL_NAME = 'simple_model'

    def __init__(
        self,
        agent_config: AgentConfig,
        llm_registry: LLMRegistry,
        **kwargs,
    ):
        """Initialize the task-based router.

        Args:
            agent_config: Agent configuration including model routing settings.
            llm_registry: Registry for accessing configured LLM instances.
            **kwargs: Additional arguments passed to parent RouterLLM.

        Raises:
            ValueError: If required routing models are not configured.
        """
        super().__init__(agent_config, llm_registry, **kwargs)

        # Validate that all required routing models are configured
        self._validate_model_routing_config(self.llms_for_routing)

        # Track routing statistics
        self._routing_stats = {
            TaskType.PLANNING.value: 0,
            TaskType.CODE_GENERATION.value: 0,
            TaskType.SIMPLE_QUERY.value: 0,
        }

        logger.info(
            f'TaskBasedRouter initialized with models: '
            f'planning={self._get_model_name(self.PLANNING_MODEL_NAME)}, '
            f'code={self._get_model_name(self.CODE_MODEL_NAME)}, '
            f'simple={self._get_model_name(self.SIMPLE_MODEL_NAME)}'
        )

    def _select_llm(self, messages: list[Message]) -> str:
        """Select the appropriate LLM based on task classification.

        This method classifies the task type from the messages and selects
        the corresponding model configuration.

        Args:
            messages: List of messages in the conversation context.

        Returns:
            str: The configuration name of the selected LLM model.
        """
        # Classify the task type
        task_type = TaskClassifier.classify(messages)

        # Update routing statistics
        self._routing_stats[task_type.value] += 1

        # Map task type to model configuration name
        model_map = {
            TaskType.PLANNING: self.PLANNING_MODEL_NAME,
            TaskType.CODE_GENERATION: self.CODE_MODEL_NAME,
            TaskType.SIMPLE_QUERY: self.SIMPLE_MODEL_NAME,
        }

        selected_model_key = model_map[task_type]
        selected_model_name = self._get_model_name(selected_model_key)

        logger.info(
            f'Task type: {task_type.value} → Routing to: {selected_model_key} '
            f'({selected_model_name})'
        )

        return selected_model_key

    def _validate_model_routing_config(self, llms_for_routing: dict[str, LLM]):
        """Validate that all required routing models are configured.

        Args:
            llms_for_routing: Dictionary of configured routing LLMs.

        Raises:
            ValueError: If any required routing model is missing.
        """
        required_models = [
            self.PLANNING_MODEL_NAME,
            self.CODE_MODEL_NAME,
            self.SIMPLE_MODEL_NAME,
        ]

        missing_models = [
            model for model in required_models if model not in llms_for_routing
        ]

        if missing_models:
            raise ValueError(
                f'Task-based routing requires the following model configurations: '
                f'{required_models}. Missing: {missing_models}. '
                f'Please add these to your config.toml with for_routing = true. '
                f'Example:\n'
                f'[llm.{missing_models[0]}]\n'
                f'model = "your-model-name"\n'
                f'api_key = "your-api-key"\n'
                f'for_routing = true'
            )

        logger.debug(
            f'Model routing config validated. Available models: '
            f'{list(llms_for_routing.keys())}'
        )

    def _get_model_name(self, config_key: str) -> str:
        """Get the actual model name from a configuration key.

        Args:
            config_key: The configuration key (e.g., 'planning_model').

        Returns:
            str: The actual model name (e.g., 'claude-3-opus-20240229').
        """
        if config_key in self.available_llms:
            return self.available_llms[config_key].config.model
        return 'unknown'

    def get_routing_stats(self) -> dict[str, int]:
        """Get routing statistics showing how many requests went to each task type.

        Returns:
            dict: Dictionary mapping task type to request count.
        """
        return self._routing_stats.copy()

    def reset_routing_stats(self):
        """Reset routing statistics to zero."""
        for key in self._routing_stats:
            self._routing_stats[key] = 0
        logger.debug('Routing statistics reset')


# Register the task-based router in the global registry
ROUTER_LLM_REGISTRY[TaskBasedRouter.ROUTER_NAME] = TaskBasedRouter

logger.debug(
    f'TaskBasedRouter registered as "{TaskBasedRouter.ROUTER_NAME}" in ROUTER_LLM_REGISTRY'
)
