import os
import sys
from collections import deque
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from openhands.llm.llm_registry import LLMRegistry

if TYPE_CHECKING:
    from litellm import ChatCompletionToolParam

    from openhands.events.action import Action
    from openhands.events.observation.commands import CmdOutputObservation
    from openhands.events.observation.error import ErrorObservation
    from openhands.llm.llm import ModelResponse

import openhands.agenthub.codeact_agent.function_calling as codeact_function_calling
from openhands.agenthub.codeact_agent.tools.bash import create_cmd_run_tool
from openhands.agenthub.codeact_agent.tools.browser import BrowserTool
from openhands.agenthub.codeact_agent.tools.condensation_request import (
    CondensationRequestTool,
)
from openhands.agenthub.codeact_agent.tools.finish import FinishTool
from openhands.agenthub.codeact_agent.tools.git_branch import create_git_branch_tool
from openhands.agenthub.codeact_agent.tools.ipython import IPythonTool
from openhands.agenthub.codeact_agent.tools.llm_based_edit import LLMBasedFileEditTool
from openhands.agenthub.codeact_agent.tools.pytest_coverage import (
    create_pytest_coverage_tool,
)
from openhands.agenthub.codeact_agent.tools.search_codebase import (
    create_search_codebase_tool,
)
from openhands.agenthub.codeact_agent.tools.str_replace_editor import (
    create_str_replace_editor_tool,
)
from openhands.agenthub.codeact_agent.tools.task_tracker import (
    create_task_tracker_tool,
)
from openhands.agenthub.codeact_agent.tools.think import ThinkTool
from openhands.controller.agent import Agent
from openhands.controller.state.state import State
from openhands.core.config import AgentConfig
from openhands.core.logger import openhands_logger as logger
from openhands.core.message import Message, TextContent
from openhands.cot.cot_metrics import CoTMetrics
from openhands.cot.cot_reasoning import CoTReasoningModule
from openhands.events.action import AgentFinishAction, MessageAction
from openhands.events.event import Event
from openhands.llm.llm_utils import check_tools
from openhands.memory.condenser import Condenser
from openhands.memory.condenser.condenser import Condensation, View
from openhands.memory.conversation_memory import ConversationMemory
from openhands.runtime.plugins import (
    AgentSkillsRequirement,
    JupyterRequirement,
    PluginRequirement,
)
from openhands.utils.prompt import PromptManager


class SWEPromptManager(PromptManager):
    """Extended PromptManager that provides state-aware system messages and CoT support."""

    def __init__(
        self,
        prompt_dir: str,
        system_prompt_filename: str,
        state_tracker: 'AgentStateTracker',
    ):
        super().__init__(prompt_dir, system_prompt_filename)
        self.state_tracker = state_tracker

        # Load CoT templates for chain-of-thought reasoning
        self.cot_reasoning_template = None
        self.cot_structure_template = None
        self.cot_validation_template = None

        try:
            self.cot_reasoning_template = self._load_template('cot_reasoning.j2')
        except FileNotFoundError:
            # CoT reasoning template is optional
            pass

        try:
            self.cot_structure_template = self._load_template('cot_structure.j2')
        except FileNotFoundError:
            # CoT structure template is optional
            pass

        try:
            self.cot_validation_template = self._load_template('cot_validation.j2')
        except FileNotFoundError:
            # CoT validation template is optional
            pass

    def get_system_message(self, **context) -> str:
        """Override to inject state variables into system prompt rendering."""
        import logging

        logger = logging.getLogger(__name__)

        # Check if custom system message is set (workflow controller override)
        if hasattr(self, '_custom_system_message') and self._custom_system_message:
            logger.info(
                '[SWEPromptManager] Using custom system message from workflow controller'
            )
            return self._custom_system_message

        # Merge state variables into context
        state_context = {**context, **self.state_tracker.to_dict()}
        logger.debug('[SWEPromptManager] Using template-based system message')
        return super().get_system_message(**state_context)

    def get_cot_reasoning_message(self, **context) -> str:
        """Render Chain-of-Thought reasoning prompt with state awareness.

        Args:
            **context: Context variables including:
                - task_type: Type of task
                - recent_failures: Recent failures to learn from
                - complexity_indicators: Detected complexity signals
                - state_context: Current agent state (automatically added)

        Returns:
            Rendered CoT reasoning prompt or empty string.
        """
        if self.cot_reasoning_template is None:
            return ''

        # Add state context
        context_with_state = {**context, 'state_context': self.state_tracker.to_dict()}

        return self.cot_reasoning_template.render(**context_with_state).strip()

    def get_cot_structure_message(self, **context) -> str:
        """Render CoT step structure prompt with state awareness.

        Args:
            **context: Context variables including:
                - step_number: Current step number
                - last_action_failed: Boolean
                - failure_reason: Reason for failure
                - complexity_high: Boolean
                - task_description: Task description
                - error_type: Type of error if failed
                - state_context: Current agent state (automatically added)

        Returns:
            Rendered CoT structure prompt or empty string.
        """
        if self.cot_structure_template is None:
            return ''

        # Add state context
        context_with_state = {**context, 'state_context': self.state_tracker.to_dict()}

        return self.cot_structure_template.render(**context_with_state).strip()

    def get_cot_validation_message(self, **context) -> str:
        """Render CoT validation prompt with state awareness.

        Args:
            **context: Context variables including:
                - required_considerations: List of requirements
                - primary_approach: Main approach planned
                - validation_failed_before: Boolean
                - validation_checkpoints: Specific checks to perform
                - state_context: Current agent state (automatically added)

        Returns:
            Rendered CoT validation prompt or empty string.
        """
        if self.cot_validation_template is None:
            return ''

        # Add state context
        context_with_state = {**context, 'state_context': self.state_tracker.to_dict()}

        return self.cot_validation_template.render(**context_with_state).strip()

    def has_cot_templates(self) -> bool:
        """Check if CoT templates are available.

        Returns:
            True if at least one CoT template is loaded.
        """
        return any(
            [
                self.cot_reasoning_template is not None,
                self.cot_structure_template is not None,
                self.cot_validation_template is not None,
            ]
        )


@dataclass
class AgentStateTracker:
    """Tracks the agent's working context for state-aware prompting.

    This enables the agent to maintain awareness of its environment,
    similar to SWE-agent's state tracking mechanism.
    """

    working_dir: str = ''
    open_file: str = 'n/a'
    last_command: str = ''
    last_exit_code: int = 0
    modified_files: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, str | int]:
        """Convert state to dictionary for template rendering."""
        return {
            'working_dir': self.working_dir,
            'open_file': self.open_file,
            'last_command': self.last_command,
            'last_exit_code': self.last_exit_code,
            'modified_files': ', '.join(self.modified_files)
            if self.modified_files
            else 'none',
        }

    def update_from_observation(self, observation) -> None:
        """Update state from command observation metadata."""
        from openhands.core.logger import openhands_logger as logger
        from openhands.events.observation.commands import CmdOutputObservation

        if isinstance(observation, CmdOutputObservation):
            # Update working directory
            if observation.metadata.working_dir:
                old_dir = self.working_dir
                self.working_dir = observation.metadata.working_dir
                if old_dir != self.working_dir:
                    logger.debug(
                        f'State: Working directory changed from {old_dir} to {self.working_dir}'
                    )

            # Update last command and exit code
            if observation.command:
                self.last_command = observation.command
                logger.debug(f'State: Last command updated to: {self.last_command}')
            self.last_exit_code = observation.metadata.exit_code
            if observation.metadata.exit_code != 0:
                logger.debug(
                    f'State: Command failed with exit code {self.last_exit_code}'
                )

            # Track file operations (simple heuristic)
            if any(
                cmd in observation.command.lower()
                for cmd in ['edit', 'write', 'touch', 'create']
            ):
                # Extract potential file paths from command
                # This is a simple approach - can be enhanced later
                parts = observation.command.split()
                for part in parts:
                    if '/' in part or '.' in part:
                        if part not in self.modified_files:
                            self.modified_files.append(part)
                            logger.debug(f'State: Tracked file modification: {part}')

            # Keep modified files list reasonable size (last 10 files)
            if len(self.modified_files) > 10:
                removed = self.modified_files.pop(0)
                logger.debug(f'State: Removed oldest tracked file: {removed}')


class SWEAgent(Agent):
    VERSION = '1.0'
    """
    The SWE Agent is inspired by the SWE-agent architecture (https://arxiv.org/abs/2405.15793).

    It extends the CodeAct paradigm with:
    1. **Specialized Error Templates**: Context-aware error handling with actionable guidance
    2. **Explicit State Tracking**: Maintains awareness of working directory, open files, and recent actions
    3. **Structured Demonstrations**: Clear examples showing problem-solving patterns

    ### Key Features

    - **Error Recovery**: Tailored error messages for syntax errors, timeouts, blocked actions, and format issues
    - **State Awareness**: Tracks working directory, open files, and recent modifications
    - **Modular Prompts**: System, instance, next-step, and error-specific prompt templates

    This agent is designed for side-by-side comparison with CodeActAgent to evaluate the effectiveness
    of SWE-agent's prompt engineering techniques in the OpenHands framework.
    """

    sandbox_plugins: list[PluginRequirement] = [
        AgentSkillsRequirement(),
        JupyterRequirement(),
    ]

    def __init__(self, config: AgentConfig, llm_registry: LLMRegistry) -> None:
        """Initializes a new instance of the SWEAgent class.

        Parameters:
        - config (AgentConfig): The configuration for this agent
        - llm_registry (LLMRegistry): Registry for LLM instances
        """
        super().__init__(config, llm_registry)
        self.pending_actions: deque['Action'] = deque()

        # Initialize state tracker FIRST - needed by prompt_manager
        self.state_tracker = AgentStateTracker()

        self.reset()
        self.tools = self._get_tools()

        # Create a ConversationMemory instance
        self.conversation_memory = ConversationMemory(self.config, self.prompt_manager)

        self.condenser = Condenser.from_config(self.config.condenser, llm_registry)
        logger.debug(f'Using condenser: {type(self.condenser)}')

        # Override with router if needed
        self.llm = self.llm_registry.get_router(self.config)

        # Initialize CoT reasoning module
        self.cot_module = CoTReasoningModule()
        self.recent_failures: list[str] = []
        self.cot_metrics = CoTMetrics()
        logger.debug('CoT reasoning module and metrics initialized')

    @property
    def prompt_manager(self) -> PromptManager:
        if self._prompt_manager is None:
            self._prompt_manager = SWEPromptManager(
                prompt_dir=os.path.join(os.path.dirname(__file__), 'prompts'),
                system_prompt_filename=self.config.resolved_system_prompt_filename,
                state_tracker=self.state_tracker,
            )

        return self._prompt_manager

    def _get_tools(self) -> list['ChatCompletionToolParam']:
        """Get the list of tools available to the agent.

        For now, uses the same tools as CodeActAgent. Future enhancements may
        customize tool descriptions based on SWE-agent patterns.
        """
        SHORT_TOOL_DESCRIPTION_LLM_SUBSTRS = ['gpt-4', 'o3', 'o1', 'o4']

        use_short_tool_desc = False
        if self.llm is not None:
            use_short_tool_desc = any(
                model_substr in self.llm.config.model
                for model_substr in SHORT_TOOL_DESCRIPTION_LLM_SUBSTRS
            )

        tools = []
        if self.config.enable_cmd:
            tools.append(create_cmd_run_tool(use_short_description=use_short_tool_desc))
        if self.config.enable_pytest_coverage:
            tools.append(
                create_pytest_coverage_tool(use_short_description=use_short_tool_desc)
            )
        if self.config.enable_search_codebase:
            tools.append(
                create_search_codebase_tool(use_short_description=use_short_tool_desc)
            )
        if self.config.enable_git_branch:
            tools.append(
                create_git_branch_tool(use_short_description=use_short_tool_desc)
            )
        if self.config.enable_think:
            tools.append(ThinkTool)
        if self.config.enable_finish:
            tools.append(FinishTool)
        if self.config.enable_condensation_request:
            tools.append(CondensationRequestTool)
        if self.config.enable_browsing:
            if sys.platform == 'win32':
                logger.warning('Windows runtime does not support browsing yet')
            else:
                tools.append(BrowserTool)
        if self.config.enable_jupyter:
            tools.append(IPythonTool)
        if self.config.enable_plan_mode:
            tools.append(create_task_tracker_tool(use_short_tool_desc))
        if self.config.enable_llm_editor:
            tools.append(LLMBasedFileEditTool)
        elif self.config.enable_editor:
            tools.append(
                create_str_replace_editor_tool(
                    use_short_description=use_short_tool_desc,
                    runtime_type=self.config.runtime,
                )
            )

        # Add workflow control tool when in workflow mode
        if hasattr(self.config, 'workflow_mode') and self.config.workflow_mode:
            from openhands.agenthub.codeact_agent.tools.workflow_control import (
                WORKFLOW_CONTROL_SPEC,
            )

            tools.append(WORKFLOW_CONTROL_SPEC)
            logger.info('[SWEAgent] WorkflowControl tool registered')

        return tools

    def reset(self) -> None:
        """Resets the SWE Agent's internal state."""
        super().reset()
        self.pending_actions.clear()
        if hasattr(self, 'state_tracker'):
            self.state_tracker = AgentStateTracker()
        if hasattr(self, 'recent_failures'):
            self.recent_failures.clear()
        if hasattr(self, 'cot_metrics'):
            # Log summary before reset
            if self.cot_metrics.tasks_attempted > 0:
                self.cot_metrics.log_summary()
            self.cot_metrics.reset()

    def step(self, state: State) -> 'Action':
        """Performs one step using the SWE Agent.

        This method follows the same basic flow as CodeActAgent but will eventually
        incorporate SWE-agent specific enhancements like error template selection
        and state tracking.

        Parameters:
        - state (State): Current state with history and context

        Returns:
        - Action: The next action to execute
        """
        # Continue with pending actions if any
        if self.pending_actions:
            return self.pending_actions.popleft()

        # Check for exit command
        latest_user_message = state.get_last_user_message()
        if latest_user_message and latest_user_message.content.strip() == '/exit':
            return AgentFinishAction()

        # Condense history
        condensed_history: list[Event] = []
        match self.condenser.condensed_history(state):
            case View(events=events):
                condensed_history = events
            case Condensation(action=condensation_action):
                return condensation_action

        logger.debug(
            f'Processing {len(condensed_history)} events from a total of {len(state.history)} events'
        )

        initial_user_message = self._get_initial_user_message(state.history)

        # Track action results for CoT failure-based triggering
        self._track_action_result(condensed_history)

        messages = self._get_messages(condensed_history, initial_user_message)

        # Inject CoT guidance if appropriate
        cot_guidance = self.get_contextual_guidance(state, initial_user_message)
        used_cot = bool(cot_guidance)

        if cot_guidance:
            # Add as a system message to provide guidance without disrupting conversation flow
            messages.append(
                Message(role='user', content=[TextContent(text=cot_guidance)])
            )
            logger.info(f'Injected CoT guidance ({len(cot_guidance)} chars)')

        # Record step in metrics
        self.cot_metrics.record_step(used_cot)

        params: dict = {
            'messages': messages,
        }
        params['tools'] = check_tools(self.tools, self.llm.config)
        params['extra_body'] = {
            'metadata': state.to_llm_metadata(
                model_name=self.llm.config.model, agent_name=self.name
            )
        }

        response = self.llm.completion(**params)
        logger.debug(f'Response from LLM: {response}')

        actions = self.response_to_actions(response)
        logger.debug(f'Actions after response_to_actions: {actions}')

        for action in actions:
            self.pending_actions.append(action)
        return self.pending_actions.popleft()

    def _get_initial_user_message(self, history: list[Event]) -> MessageAction:
        """Find the first user-authored MessageAction in the history.

        Be permissive about the source value to avoid hard failures when the
        source is missing or serialized differently. Fallback to the first
        MessageAction if no explicit user-source action is present.
        """
        from openhands.events.event import EventSource

        initial_user_message: MessageAction | None = None

        for event in history:
            if not isinstance(event, MessageAction):
                continue

            src = event.source
            if src in (EventSource.USER, EventSource.USER.value, 'user', None):
                initial_user_message = event
                break

        if initial_user_message is None:
            # Fallback: take the first MessageAction regardless of source
            for event in history:
                if isinstance(event, MessageAction):
                    initial_user_message = event
                    break

        if initial_user_message is None:
            logger.error(
                f'CRITICAL: Could not find the initial user MessageAction in the full {len(history)} events history.'
            )
            raise ValueError(
                'Initial user message not found in history. Please report this issue.'
            )
        return initial_user_message

    def get_instance_context(self, initial_message: MessageAction) -> dict:
        """Extract context for instance prompt from initial user message.

        Args:
            initial_message: The initial user message containing task details

        Returns:
            Dictionary with instance context including task_description and optional fields
        """
        context = {
            'task_description': initial_message.content,
        }

        # Add repository info if available
        # This would typically come from state metadata
        # For now, we'll check if it's available in the message
        if hasattr(initial_message, 'metadata') and initial_message.metadata:
            if 'repository_info' in initial_message.metadata:
                context['repository_info'] = initial_message.metadata['repository_info']
            if 'workspace_dir' in initial_message.metadata:
                context['workspace_dir'] = initial_message.metadata['workspace_dir']
            if 'hints' in initial_message.metadata:
                context['hints'] = initial_message.metadata['hints']
            if 'constraints' in initial_message.metadata:
                context['constraints'] = initial_message.metadata['constraints']

        return context

    def should_inject_demonstration(self, state: State) -> bool:
        """Determine if demonstration template should be injected.

        Demonstration templates are useful for:
        - First few steps of a new task
        - After multiple consecutive errors
        - When agent appears stuck

        Args:
            state: Current agent state

        Returns:
            True if demonstration should be included
        """
        # Inject on first few turns
        if state.iteration_flag.current_value <= 3:
            return True

        # Check for consecutive errors (simple heuristic)
        # Count recent error observations
        recent_errors = 0
        for event in reversed(state.history[-5:]):  # Check last 5 events
            from openhands.events.observation.commands import CmdOutputObservation
            from openhands.events.observation.error import ErrorObservation

            if isinstance(event, ErrorObservation):
                recent_errors += 1
            elif isinstance(event, CmdOutputObservation):
                if event.metadata.exit_code != 0:
                    recent_errors += 1

        # Inject if 2+ errors in last 5 events
        if recent_errors >= 2:
            logger.debug(
                f'Injecting demonstration due to {recent_errors} recent errors'
            )
            return True

        return False

    def get_contextual_guidance(
        self, state: State, initial_user_message: MessageAction
    ) -> str:
        """Get context-aware guidance based on current agent state.

        Selects appropriate templates based on:
        - Current iteration
        - Recent errors
        - Agent progress
        - Task complexity (for CoT)

        Args:
            state: Current agent state
            initial_user_message: The initial task description

        Returns:
            Contextual guidance string (may be empty)
        """
        guidance_parts = []

        # Add demonstration on early steps or after errors
        if (
            self.prompt_manager.has_demonstration_template()
            and self.should_inject_demonstration(state)
        ):
            demonstration = self.prompt_manager.get_demonstration_message()
            if demonstration:
                guidance_parts.append(demonstration)
                logger.debug('Added demonstration template to guidance')

        # Add next-step guidance with current state
        if self.prompt_manager.has_next_step_template():
            # Get latest observation
            latest_observation = ''
            for event in reversed(state.history):
                from openhands.events.observation import Observation

                if isinstance(event, Observation):
                    latest_observation = str(event)
                    break

            next_step = self.prompt_manager.get_next_step_message(
                observation=latest_observation, **self.state_tracker.to_dict()
            )
            if next_step:
                guidance_parts.append(next_step)
                logger.debug('Added next-step template to guidance')

        # Add CoT reasoning guidance if appropriate
        cot_guidance = self._get_cot_guidance(state, initial_user_message)
        if cot_guidance:
            guidance_parts.append(cot_guidance)

        return '\n\n'.join(guidance_parts)

    def _get_cot_guidance(
        self, state: State, initial_user_message: MessageAction
    ) -> str:
        """Generate Chain-of-Thought reasoning guidance if conditions are met.

        Args:
            state: Current agent state
            initial_user_message: The initial task description

        Returns:
            CoT guidance string (may be empty)
        """
        # Check if CoT templates are available
        if not self.prompt_manager.has_cot_templates():
            return ''

        # Extract task description
        task_description = initial_user_message.content

        # Check if CoT should be used based on complexity and failures
        failure_count = len(self.recent_failures)
        should_use_cot, indicators = self.cot_module.should_use_cot(
            task_description=task_description, recent_failures=failure_count
        )

        if not should_use_cot:
            return ''

        # Log CoT activation with indicators
        reason = f'Complexity indicators: {indicators.to_list()}'
        logger.info(f'Activating CoT reasoning: {reason}')

        # Assess task complexity
        complexity, indicators = self.cot_module.assess_complexity(task_description)

        # Record CoT activation in metrics
        trigger_reason = 'failure' if failure_count >= 2 else 'complexity'
        self.cot_metrics.record_cot_activation(trigger_reason, complexity.name)

        # Prepare context for CoT templates
        from openhands.cot.cot_reasoning import TaskComplexity

        cot_context = {
            'task_type': self._infer_task_type(task_description),
            'recent_failures': self.recent_failures[-3:]
            if self.recent_failures
            else [],
            'complexity_indicators': indicators.to_list(),
            'step_number': state.iteration_flag.current_value,
            'last_action_failed': len(self.recent_failures) > 0
            and state.iteration_flag.current_value > 1,
            'complexity_high': complexity
            in [TaskComplexity.HIGH, TaskComplexity.VERY_HIGH],
            'task_description': task_description,
        }

        # Add failure context if recent failure exists
        if self.recent_failures:
            cot_context['failure_reason'] = self.recent_failures[-1]

        guidance_parts = []

        # Add main CoT reasoning prompt
        cot_reasoning = self.prompt_manager.get_cot_reasoning_message(**cot_context)
        if cot_reasoning:
            guidance_parts.append(cot_reasoning)
            logger.debug('Added CoT reasoning prompt')

        # Add step-specific structure guidance
        cot_structure = self.prompt_manager.get_cot_structure_message(**cot_context)
        if cot_structure:
            guidance_parts.append(cot_structure)
            logger.debug('Added CoT structure guidance')

        # Add validation checklist if available
        if complexity in [
            TaskComplexity.MEDIUM,
            TaskComplexity.HIGH,
            TaskComplexity.VERY_HIGH,
        ]:  # For MEDIUM+ complexity
            cot_validation = self.prompt_manager.get_cot_validation_message(
                **cot_context
            )
            if cot_validation:
                guidance_parts.append(cot_validation)
                logger.debug('Added CoT validation checklist')

        return '\n\n'.join(guidance_parts)

    def _infer_task_type(self, task_description: str) -> str:
        """Infer the type of task from the description.

        Args:
            task_description: The task description

        Returns:
            Task type string (e.g., 'debugging', 'implementation', 'analysis')
        """
        task_lower = task_description.lower()

        if any(
            keyword in task_lower
            for keyword in ['bug', 'fix', 'error', 'issue', 'problem']
        ):
            return 'debugging'
        elif any(
            keyword in task_lower
            for keyword in ['implement', 'create', 'add', 'build', 'develop']
        ):
            return 'implementation'
        elif any(
            keyword in task_lower
            for keyword in ['analyze', 'review', 'investigate', 'examine', 'understand']
        ):
            return 'analysis'
        elif any(
            keyword in task_lower
            for keyword in ['refactor', 'improve', 'optimize', 'enhance']
        ):
            return 'refactoring'
        elif any(
            keyword in task_lower for keyword in ['test', 'verify', 'validate', 'check']
        ):
            return 'testing'
        else:
            return 'general'

    def _get_messages(
        self, events: list[Event], initial_user_message: MessageAction
    ) -> list[Message]:
        """Constructs the message history for the LLM conversation.

        Uses ConversationMemory to process events into properly formatted messages.
        State variables are available through the PromptManager for template rendering.
        """
        if not self.prompt_manager:
            raise Exception('Prompt Manager not instantiated.')

        # Process recent observations to update state and detect errors
        self._process_recent_observations(events)

        # Log state for debugging
        logger.debug(f'State tracker values: {self.state_tracker.to_dict()}')

        messages = self.conversation_memory.process_events(
            condensed_history=events,
            initial_user_action=initial_user_message,
            max_message_chars=self.llm.config.max_message_chars,
            vision_is_active=self.llm.vision_is_active(),
        )

        if self.llm.is_caching_prompt_active():
            self.conversation_memory.apply_prompt_caching(messages)

        return messages

    def _track_action_result(self, events: list[Event]) -> None:
        """Track action results to maintain failure history for CoT.

        Args:
            events: List of events to analyze for failures
        """
        from openhands.events.observation.commands import CmdOutputObservation
        from openhands.events.observation.error import ErrorObservation

        # Look for recent failures in the last few events
        for event in reversed(events[-3:]):  # Check last 3 events
            if isinstance(event, ErrorObservation):
                failure_msg = f'Error: {event.content[:100]}'
                if failure_msg not in self.recent_failures:
                    self.recent_failures.append(failure_msg)
                    logger.debug(f'Tracked failure: {failure_msg}')
            elif isinstance(event, CmdOutputObservation):
                if event.metadata.exit_code != 0:
                    failure_msg = f'Command failed (exit {event.metadata.exit_code}): {event.command}'
                    if failure_msg not in self.recent_failures:
                        self.recent_failures.append(failure_msg)
                        logger.debug(f'Tracked command failure: {failure_msg}')

        # Keep only last 5 failures
        if len(self.recent_failures) > 5:
            self.recent_failures = self.recent_failures[-5:]

    def _process_recent_observations(self, events: list[Event]) -> None:
        """Process recent observations to update state and enhance error messages.

        This method:
        1. Updates the state tracker with information from observations
        2. Detects errors and enhances them with specialized error templates
        """
        from openhands.events.observation.commands import CmdOutputObservation
        from openhands.events.observation.error import ErrorObservation

        # Process observations in reverse to get most recent state
        for event in reversed(events):
            if isinstance(event, CmdOutputObservation):
                # Update state tracker
                self.state_tracker.update_from_observation(event)

                # Check for errors based on exit code and content
                if event.metadata.exit_code != 0:
                    error_type = self._detect_error_type(event)
                    if error_type:
                        # Enhance the observation content with error template
                        enhanced_message = self._enhance_error_message(
                            error_type, event
                        )
                        # Update the observation content
                        event.content = enhanced_message

                # Only need the most recent observation for state
                break
            elif isinstance(event, ErrorObservation):
                # Handle ErrorObservation types
                error_type = self._detect_error_type_from_error(event)
                if error_type:
                    enhanced_message = self._enhance_error_message(error_type, event)
                    event.content = enhanced_message

    def _detect_error_type(self, observation: 'CmdOutputObservation') -> str | None:
        """Detect the type of error from command output observation.

        Returns:
            Error type identifier or None if no specific error detected
        """
        content_lower = observation.content.lower()
        observation.command.lower()

        # Check for bash syntax errors
        if any(
            keyword in content_lower
            for keyword in [
                'syntax error',
                'unexpected token',
                'parse error',
                'command not found',
                'bad substitution',
            ]
        ):
            return 'syntax_error'

        # Check for timeout (based on observation type or content)
        if 'timeout' in content_lower or 'timed out' in content_lower:
            return 'timeout_error'

        # Check for blocked actions (permission denied, access issues)
        if any(
            keyword in content_lower
            for keyword in [
                'permission denied',
                'access denied',
                'operation not permitted',
                'cannot access',
                'forbidden',
            ]
        ):
            return 'blocked_action'

        # Check for format errors (JSON, YAML, XML parsing)
        if any(
            keyword in content_lower
            for keyword in [
                'json',
                'yaml',
                'xml',
                'parse error',
                'invalid format',
                'malformed',
                'decode error',
            ]
        ):
            return 'format_error'

        return None

    def _detect_error_type_from_error(
        self, observation: 'ErrorObservation'
    ) -> str | None:
        """Detect error type from ErrorObservation."""
        content_lower = observation.content.lower()

        if 'timeout' in content_lower:
            return 'timeout_error'
        elif 'permission' in content_lower or 'access' in content_lower:
            return 'blocked_action'
        elif any(fmt in content_lower for fmt in ['json', 'yaml', 'xml', 'format']):
            return 'format_error'
        elif 'syntax' in content_lower:
            return 'syntax_error'

        return None

    def _enhance_error_message(self, error_type: str, observation) -> str:
        """Enhance error message using specialized error templates.

        Args:
            error_type: Type of error detected
            observation: The observation containing the error

        Returns:
            Enhanced error message with guidance
        """
        from openhands.events.observation.commands import CmdOutputObservation

        context = {
            'error_message': observation.content,
        }

        # Add context based on observation type
        if isinstance(observation, CmdOutputObservation):
            context.update(
                {
                    'error_output': observation.content,
                    'command': observation.command,
                    'exit_code': observation.metadata.exit_code,
                }
            )

            # Add specific context for error types
            if error_type == 'timeout_error':
                context['timeout'] = 30  # Default timeout, can be made configurable
            elif error_type == 'blocked_action':
                # Detect reason based on error content
                if 'permission' in observation.content.lower():
                    context['reason'] = 'filesystem'
                elif 'network' in observation.content.lower():
                    context['reason'] = 'network'
                else:
                    context['reason'] = 'process'
                context['workspace_dir'] = (
                    self.state_tracker.working_dir or '/workspace'
                )
            elif error_type == 'format_error':
                # Detect format type
                content_lower = observation.content.lower()
                if 'json' in content_lower:
                    context['error_type'] = 'json'
                elif 'yaml' in content_lower:
                    context['error_type'] = 'yaml'
                elif 'xml' in content_lower:
                    context['error_type'] = 'xml'
                else:
                    context['error_type'] = 'general'
                context['error_details'] = observation.content

        # Use prompt manager to render error template
        enhanced_message = self.prompt_manager.get_error_message(error_type, **context)

        # Prepend original error for context
        return f'{observation.content}\n\n---\n\n{enhanced_message}'

    def response_to_actions(self, response: 'ModelResponse') -> list['Action']:
        """Converts LLM response to actions.

        Currently uses the same function calling logic as CodeActAgent.
        Future enhancements may add SWE-agent specific response parsing.
        """
        return codeact_function_calling.response_to_actions(
            response,
            mcp_tool_names=list(self.mcp_tools.keys()),
        )
