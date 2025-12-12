import os
from dataclasses import dataclass, field
from itertools import islice
from pathlib import Path
from typing import Any

import yaml
from jinja2 import Environment, FileSystemLoader, Template

from openhands.controller.state.state import State
from openhands.core.message import Message, TextContent
from openhands.events.observation.agent import MicroagentKnowledge


@dataclass
class RuntimeInfo:
    date: str
    available_hosts: dict[str, int] = field(default_factory=dict)
    additional_agent_instructions: str = ''
    custom_secrets_descriptions: dict[str, str] = field(default_factory=dict)
    working_dir: str = ''


@dataclass
class RepositoryInfo:
    """Information about a GitHub repository that has been cloned."""

    repo_name: str | None = None
    repo_directory: str | None = None
    branch_name: str | None = None


@dataclass
class ConversationInstructions:
    """Optional instructions the agent must follow throughout the conversation while addressing the user's initial task

    Examples include

        1. Resolver instructions: you're responding to GitHub issue #1234, make sure to open a PR when you are done
        2. Slack instructions: make sure to check whether any of the context attached is relevant to the task <context_messages>
    """

    content: str = ''


class PromptManager:
    """Manages prompt templates and includes information from the user's workspace micro-agents and global micro-agents.

    This class is dedicated to loading and rendering prompts (system prompt, user prompt).

    Attributes:
        prompt_dir: Directory containing prompt templates.
        version: Version string of the prompt configuration (if loaded from config).
        config: Full configuration dictionary (if loaded from config).
    """

    def __init__(
        self,
        prompt_dir: str,
        system_prompt_filename: str = 'system_prompt.j2',
        version: str | None = None,
        config: dict[str, Any] | None = None,
    ):
        if prompt_dir is None:
            raise ValueError('Prompt directory is not set')

        self.prompt_dir: str = prompt_dir
        self.version: str | None = version
        self.config: dict[str, Any] = config or {}
        self.env = Environment(loader=FileSystemLoader(prompt_dir))
        self.system_template: Template = self._load_template(system_prompt_filename)
        self.user_template: Template = self._load_template('user_prompt.j2')
        self.additional_info_template: Template = self._load_template(
            'additional_info.j2'
        )
        self.microagent_info_template: Template = self._load_template(
            'microagent_info.j2'
        )

        # Load error templates for specialized error handling
        self.error_templates: dict[str, Template] = self._load_error_templates()
        try:
            self.default_error_template: Template = self._load_template(
                'error_default.j2'
            )
        except FileNotFoundError:
            # Create a simple default template if not found
            self.default_error_template = self.env.from_string(
                'An error occurred:\n\n{{ error_message }}\n\nPlease review and try again.'
            )

        # Load instance and demonstration templates for SWE-agent style prompting
        self.instance_template: Template | None = None
        self.demonstration_template: Template | None = None
        self.next_step_template: Template | None = None

        try:
            self.instance_template = self._load_template('instance_prompt.j2')
        except FileNotFoundError:
            # Instance template is optional
            pass

        try:
            self.demonstration_template = self._load_template('demonstration.j2')
        except FileNotFoundError:
            # Demonstration template is optional
            pass

        try:
            self.next_step_template = self._load_template('next_step.j2')
        except FileNotFoundError:
            # Next step template is optional
            pass

    @classmethod
    def from_config(cls, config_path: str) -> 'PromptManager':
        """Load PromptManager from a version configuration file.

        Args:
            config_path: Path to the YAML configuration file.

        Returns:
            Initialized PromptManager with the specified configuration.

        Raises:
            FileNotFoundError: If the config file is not found.
            ValueError: If the config is invalid.
        """
        config_file = Path(config_path)
        if not config_file.exists():
            raise FileNotFoundError(f'Configuration file {config_path} not found')

        with open(config_file, 'r') as f:
            config = yaml.safe_load(f)

        # Extract configuration
        version = config.get('version', 'unknown')
        templates_config = config.get('templates', {})

        # Determine prompt directory (same dir as config file)
        prompt_dir = str(config_file.parent)

        # Get system prompt filename
        system_prompt_filename = templates_config.get(
            'system_template_file', 'system_prompt.j2'
        )

        return cls(
            prompt_dir=prompt_dir,
            system_prompt_filename=system_prompt_filename,
            version=version,
            config=config,
        )

    def get_version_info(self) -> dict[str, Any]:
        """Get information about the current prompt version.

        Returns:
            Dictionary containing version, description, and feature flags.
        """
        return {
            'version': self.version or 'unknown',
            'description': self.config.get('description', ''),
            'features': self.config.get('features', {}),
            'metadata': self.config.get('metadata', {}),
        }

    def _load_template(self, template_name: str) -> Template:
        """Load a template from the prompt directory.

        Args:
            template_name: Full filename of the template to load, including the .j2 extension.

        Returns:
            The loaded Jinja2 template.

        Raises:
            FileNotFoundError: If the template file is not found.
        """
        try:
            return self.env.get_template(template_name)
        except Exception:
            template_path = os.path.join(self.prompt_dir, template_name)
            raise FileNotFoundError(f'Prompt file {template_path} not found')

    def _load_error_templates(self) -> dict[str, Template]:
        """Load error-specific templates for specialized error handling.

        Returns:
            Dictionary mapping error types to their corresponding templates.
        """
        error_template_files = {
            'syntax_error': 'error_syntax.j2',
            'timeout_error': 'error_timeout.j2',
            'blocked_action': 'error_blocked.j2',
            'format_error': 'error_format.j2',
        }

        error_templates = {}
        for error_type, template_file in error_template_files.items():
            try:
                error_templates[error_type] = self._load_template(template_file)
            except FileNotFoundError:
                # If error template doesn't exist, it's okay - we'll use default
                pass

        return error_templates

    def get_error_message(self, error_type: str, **context) -> str:
        """Render an error message using the appropriate error template.

        Args:
            error_type: Type of error (e.g., 'syntax_error', 'timeout_error', 'blocked_action', 'format_error')
            **context: Context variables to render in the template (e.g., error_output, command, timeout, reason)

        Returns:
            Rendered error message string with specialized guidance.
        """
        template = self.error_templates.get(error_type, self.default_error_template)
        return template.render(**context).strip()

    def get_instance_message(self, **context) -> str:
        """Render the instance prompt with task-specific context.

        Args:
            **context: Context variables including:
                - task_description: The main task/problem statement
                - repository_info: Optional repository context (name, commits)
                - workspace_dir: Optional workspace directory path
                - uploaded_files: Optional list of uploaded files
                - hints: Optional task-specific hints
                - constraints: Optional task constraints

        Returns:
            Rendered instance prompt string, or empty string if template not available.
        """
        if self.instance_template is None:
            return ''
        return self.instance_template.render(**context).strip()

    def get_demonstration_message(self, **context) -> str:
        """Render the demonstration template with examples and patterns.

        Args:
            **context: Optional context variables for demonstration customization

        Returns:
            Rendered demonstration prompt string, or empty string if template not available.
        """
        if self.demonstration_template is None:
            return ''
        return self.demonstration_template.render(**context).strip()

    def get_next_step_message(self, **context) -> str:
        """Render the next-step prompt with current state and observation.

        Args:
            **context: Context variables including:
                - working_dir: Current working directory
                - open_file: Currently open file
                - last_command: Last executed command
                - last_exit_code: Exit code of last command
                - modified_files: List of recently modified files
                - observation: The latest observation/feedback

        Returns:
            Rendered next-step prompt string, or empty string if template not available.
        """
        if self.next_step_template is None:
            return ''
        return self.next_step_template.render(**context).strip()

    def has_instance_template(self) -> bool:
        """Check if instance template is available.

        Returns:
            True if instance template was loaded successfully.
        """
        return self.instance_template is not None

    def has_demonstration_template(self) -> bool:
        """Check if demonstration template is available.

        Returns:
            True if demonstration template was loaded successfully.
        """
        return self.demonstration_template is not None

    def has_next_step_template(self) -> bool:
        """Check if next-step template is available.

        Returns:
            True if next-step template was loaded successfully.
        """
        return self.next_step_template is not None

    def get_system_message(self, **context) -> str:
        import logging

        from openhands.agenthub.codeact_agent.tools.prompt import refine_prompt

        logger = logging.getLogger(__name__)

        # Check if a custom system message has been set (e.g., by workflow controller)
        # This allows external components to override the template-based message
        if hasattr(self, '_custom_system_message') and self._custom_system_message:
            logger.info(
                '[PromptManager] Using custom system message (workflow override)'
            )
            return self._custom_system_message

        logger.debug('[PromptManager] Using template-based system message')
        system_message = self.system_template.render(**context).strip()
        return refine_prompt(system_message)

    @property
    def system_message(self) -> str | None:
        """Get the custom system message if set."""
        return getattr(self, '_custom_system_message', None)

    @system_message.setter
    def system_message(self, value: str) -> None:
        """Set a custom system message that overrides the template."""
        self._custom_system_message = value

    def get_example_user_message(self) -> str:
        """This is an initial user message that can be provided to the agent
        before *actual* user instructions are provided.

        It can be used to provide a demonstration of how the agent
        should behave in order to solve the user's task. And it may
        optionally contain some additional context about the user's task.
        These additional context will convert the current generic agent
        into a more specialized agent that is tailored to the user's task.
        """
        return self.user_template.render().strip()

    def build_workspace_context(
        self,
        repository_info: RepositoryInfo | None,
        runtime_info: RuntimeInfo | None,
        conversation_instructions: ConversationInstructions | None,
        repo_instructions: str = '',
    ) -> str:
        """Renders the additional info template with the stored repository/runtime info."""
        return self.additional_info_template.render(
            repository_info=repository_info,
            repository_instructions=repo_instructions,
            runtime_info=runtime_info,
            conversation_instructions=conversation_instructions,
        ).strip()

    def build_microagent_info(
        self,
        triggered_agents: list[MicroagentKnowledge],
    ) -> str:
        """Renders the microagent info template with the triggered agents.

        Args:
            triggered_agents: A list of MicroagentKnowledge objects containing information
                              about triggered microagents.
        """
        return self.microagent_info_template.render(
            triggered_agents=triggered_agents
        ).strip()

    def add_turns_left_reminder(self, messages: list[Message], state: State) -> None:
        latest_user_message = next(
            islice(
                (
                    m
                    for m in reversed(messages)
                    if m.role == 'user'
                    and any(isinstance(c, TextContent) for c in m.content)
                ),
                1,
            ),
            None,
        )
        if latest_user_message:
            reminder_text = f'\n\nENVIRONMENT REMINDER: You have {state.iteration_flag.max_value - state.iteration_flag.current_value} turns left to complete the task. When finished reply with <finish></finish>.'
            latest_user_message.content.append(TextContent(text=reminder_text))
