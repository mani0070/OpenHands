"""Simplified LangGraph Controller - Option A Implementation

This controller extends AgentController and uses workflow state management
while delegating execution to standard agent instances.
"""

from __future__ import annotations

from typing import Any

import yaml

from openhands.controller.agent import Agent
from openhands.controller.agent_controller import AgentController
from openhands.core.config import AgentConfig, LLMConfig
from openhands.core.logger import openhands_logger as logger
from openhands.core.schema.agent import AgentState
from openhands.events import EventStream
from openhands.events.action import Action, MessageAction
from openhands.events.event import Event, EventSource
from openhands.events.observation import ErrorObservation, Observation
from openhands.server.services.conversation_stats import ConversationStats
from openhands.storage.files import FileStore


class LangGraphController(AgentController):
    """Simplified LangGraph-powered workflow controller.

    Manages SDLC workflow states while delegating execution to AgentController.
    """

    def __init__(
        self,
        workflow_path: str,
        agent: Agent,
        sid: str,
        event_stream: EventStream,
        conversation_stats: ConversationStats,
        file_store: FileStore | None = None,
        user_id: str | None = None,
        iteration_delta: int = 100,
        budget_per_task_delta: float | None = None,
        agent_to_llm_config: dict[str, LLMConfig] | None = None,
        agent_configs: dict[str, AgentConfig] | None = None,
        confirmation_mode: bool = False,
        headless_mode: bool = False,
        status_callback=None,
        initial_state=None,
        replay_events=None,
        security_analyzer=None,
    ):
        # IMPORTANT: Initialize workflow state BEFORE calling super().__init__()
        # because _add_system_message() is called by AgentController.__init__()
        # and it needs access to workflow_config and current_workflow_state
        self.workflow_path = workflow_path
        self.workflow_config = self._load_workflow_config()
        self.current_workflow_state = self.workflow_config.get('workflow', {}).get(
            'start', 'planning'
        )
        self.completed_states = []
        self.workflow_memory = {}

        # Set workflow mode flag on agent so it includes workflow_control tool
        if hasattr(agent, 'config'):
            agent.config.workflow_mode = True
            logger.info('[LangGraphController] Workflow mode enabled on agent')

        # Initialize parent AgentController
        # Note: This will call _add_system_message() which uses our workflow state
        super().__init__(
            sid=sid,
            agent=agent,
            event_stream=event_stream,
            conversation_stats=conversation_stats,
            file_store=file_store,
            user_id=user_id,
            iteration_delta=iteration_delta,
            budget_per_task_delta=budget_per_task_delta,
            agent_to_llm_config=agent_to_llm_config,
            agent_configs=agent_configs,
            confirmation_mode=confirmation_mode,
            headless_mode=headless_mode,
            status_callback=status_callback,
            initial_state=initial_state,
            replay_events=replay_events,
            security_analyzer=security_analyzer,
        )

        logger.info(f'LangGraph controller initialized with workflow: {workflow_path}')
        logger.info(f'Starting workflow state: {self.current_workflow_state}')

        # Note: System message will be set in _add_system_message() override below
        # which is called by AgentController.__init__() via super().__init__() above

        # Emit workflow initialization message to UI
        from openhands.events.action import MessageAction

        workflow_name = self.workflow_config.get('name', 'SDLC Workflow')
        self.event_stream.add_event(
            MessageAction(
                content=f'📋 **{workflow_name} Activated**\n\nStarting in **{self.current_workflow_state}** phase.\n\nWorkflow phases: planning → coding → testing → review → deployment',
                wait_for_response=False,
            ),
            EventSource.AGENT,
        )

    def _add_system_message(self):
        """Override to use workflow-enhanced system message with phase context.

        This is called by AgentController.__init__() to add the initial system message
        to the event stream. We override it to include workflow phase context.
        """
        from openhands.events.action.message import SystemMessageAction

        # Get start_id safely (may not be set yet during init)
        start_id = getattr(getattr(self, 'state', None), 'start_id', 0)

        # Check if system message already exists
        for event in self.event_stream.search_events(start_id=start_id):
            if isinstance(event, MessageAction) and event.source == EventSource.USER:
                return
            if isinstance(event, SystemMessageAction):
                return

        # Generate workflow-enhanced system message
        system_message_content = self._get_system_message_for_phase(
            self.current_workflow_state
        )

        # Also set on prompt_manager so conversation_memory uses the same message
        if hasattr(self.agent, 'prompt_manager'):
            self.agent.prompt_manager.system_message = system_message_content
            logger.info(
                f'[LangGraphController] Set workflow system message for phase: {self.current_workflow_state}'
            )

        # Get tools if available
        tools = getattr(self.agent, 'tools', None)

        # Create and add the system message action
        system_message_action = SystemMessageAction(
            content=system_message_content, tools=tools, agent_class=self.agent.name
        )
        system_message_action._source = EventSource.AGENT

        preview = (
            system_message_content[:100] + '...'
            if len(system_message_content) > 100
            else system_message_content
        )
        logger.info(f'[LangGraphController] Adding workflow system message: {preview}')
        self.event_stream.add_event(system_message_action, EventSource.AGENT)

    def _load_workflow_config(self) -> dict[str, Any]:
        """Load workflow configuration from YAML file."""
        try:
            with open(self.workflow_path, 'r') as f:
                config = yaml.safe_load(f)
                logger.info(f'Loaded workflow config: {config.get("name", "Unknown")}')
                return config
        except Exception as e:
            logger.error(f'Failed to load workflow config: {e}')
            return {}

    def _get_current_state_config(self) -> dict[str, Any]:
        """Get configuration for current workflow state."""
        states = self.workflow_config.get('workflow', {}).get('states', {})
        return states.get(self.current_workflow_state, {})

    def _get_current_role_prompt(self) -> str:
        """Get role-specific prompt for current workflow state."""
        state_config = self._get_current_state_config()
        agent_name = state_config.get('agent', 'unknown')

        # Find agent configuration in workflow
        for agent_cfg in self.workflow_config.get('agents', []):
            if agent_cfg.get('name') == agent_name:
                role = agent_cfg.get('role', 'software development')
                return f'\n\n**Current Workflow State:** {self.current_workflow_state}\n**Your Role:** {role}\n'

        return f'\n\n**Current Workflow State:** {self.current_workflow_state}\n'

    def _is_terminal_state(self) -> bool:
        """Check if current workflow state is a terminal state (finish).

        Returns:
            bool: True if state is terminal (should end workflow)
        """
        state_config = self._get_current_state_config()
        state_type = state_config.get('type', '')

        # Terminal states: explicit 'finish' type or 'end' state name
        return state_type == 'finish' or self.current_workflow_state == 'end'

    async def _step(self) -> None:
        """Override parent _step to check for terminal workflow states.

        If we're in a terminal state (type: finish or 'end'), immediately
        finalize the workflow without trying to run an agent step.
        """
        # Check if we've entered a terminal state
        if self._is_terminal_state():
            if self.state.agent_state != AgentState.FINISHED:
                self.completed_states.append(self.current_workflow_state)

                logger.info(
                    f'[LangGraphController] Entered terminal state: {self.current_workflow_state}'
                )

                # Emit workflow completion message
                from openhands.events.action import MessageAction

                self.event_stream.add_event(
                    MessageAction(
                        content=f'🎉 **Workflow Complete!**\n\nSDLC workflow finished successfully.\n\nCompleted phases: {" → ".join(self.completed_states)}',
                        wait_for_response=False,
                    ),
                    EventSource.AGENT,
                )

                # Set final state
                self.state.agent_state = AgentState.FINISHED
                logger.info('[LangGraphController] Workflow marked as FINISHED')
            return

        # Otherwise, proceed with normal agent step
        await super()._step()

    def _transition_to_next_state(self) -> bool:
        """Evaluate conditions and transition to next workflow state.

        Returns:
            bool: True if transitioned to a new state, False if staying or ending
        """
        state_config = self._get_current_state_config()
        transitions = state_config.get('transitions', [])

        for transition in transitions:
            condition = transition.get('condition')
            next_state = transition.get('next')

            # Evaluate condition
            if self._evaluate_transition_condition(condition):
                if next_state == 'end':
                    # Add final state to completed list before ending
                    self.completed_states.append(self.current_workflow_state)

                    logger.info(
                        f'Workflow completed at state: {self.current_workflow_state}'
                    )
                    # Emit workflow completion message
                    from openhands.events.action import MessageAction

                    self.event_stream.add_event(
                        MessageAction(
                            content=f'🎉 **Workflow Complete!**\n\nSDLC workflow finished at: **{self.current_workflow_state}**\n\nCompleted phases: {" → ".join(self.completed_states)}',
                            wait_for_response=False,
                        ),
                        EventSource.AGENT,
                    )
                    self.state.agent_state = AgentState.FINISHED
                    return False
                else:
                    logger.info(
                        f'Transitioning from {self.current_workflow_state} to {next_state}'
                    )

                    # Emit workflow transition message to UI
                    from openhands.events.action import MessageAction

                    state_emoji = {
                        'planning': '📋',
                        'coding': '💻',
                        'testing': '🧪',
                        'review': '👀',
                        'deployment': '🚀',
                    }
                    emoji = state_emoji.get(next_state, '▶️')

                    self.event_stream.add_event(
                        MessageAction(
                            content=f'{emoji} **SDLC Phase Transition**: {self.current_workflow_state} → **{next_state}**',
                            wait_for_response=False,
                        ),
                        EventSource.AGENT,
                    )

                    self.completed_states.append(self.current_workflow_state)
                    self.current_workflow_state = next_state
                    return True

        # No transition condition met - stay in current state
        return False

    def _evaluate_transition_condition(self, condition: str | None) -> bool:
        """Evaluate a workflow transition condition.

        Args:
            condition: Condition name to evaluate

        Returns:
            bool: True if condition is met
        """
        if condition is None:
            return True  # No condition means always transition

        # Check workflow memory flags to determine if phase work is complete
        # Transitions only happen when explicitly marked complete

        # First check if the condition exists directly in workflow memory
        # This supports custom workflow conditions like "planning_complete", "coding_complete"
        if condition in self.workflow_memory:
            return bool(self.workflow_memory[condition])

        # Legacy condition aliases for backward compatibility
        if condition == 'requirements_complete':
            # Planning complete when user confirms or agent marks ready
            return self.workflow_memory.get('planning_complete', False)
        elif condition == 'implementation_complete':
            # Coding complete when implementation done
            return self.workflow_memory.get('coding_complete', False)
        elif condition == 'tests_pass':
            # Testing complete when tests pass
            return self.workflow_memory.get('testing_complete', False)
        elif condition == 'approved':
            # Review complete when approved
            return self.workflow_memory.get('review_complete', False)
        elif condition == 'deployed':
            # Deployment complete when deployed
            return self.workflow_memory.get('deployment_complete', False)
        elif condition == 'tests_fail':
            # Tests failed - go back to coding
            return self.workflow_memory.get('tests_failed', False)
        elif condition == 'rejected':
            # Review rejected - go back to coding
            return self.workflow_memory.get('review_rejected', False)
        elif condition == 'needs_clarification' or condition == 'blocker':
            # These trigger human input
            return self.workflow_memory.get('needs_input', False)

        # Default: don't transition if we don't recognize the condition
        return False

    async def _handle_action(self, action: 'Action') -> None:
        """Override to validate actions against allowed tools in current phase.

        This prevents agents from bypassing tool filtering by directly invoking
        actions (like CmdRunAction or FileEditAction) that map to filtered tools.
        """
        from openhands.events.action.message import MessageAction

        # Only validate agent actions in workflow mode
        if action._source == EventSource.AGENT:
            # Get allowed tools for current phase
            allowed_tools = self._get_tools_for_phase(self.current_workflow_state)
            allowed_tool_names = {tool['function']['name'] for tool in allowed_tools}

            # Map action types to tool names
            action_to_tool_map = {
                'run': 'execute_bash',
                'run_ipython': 'execute_ipython_cell',
                'edit': 'str_replace_editor',
                'write': 'str_replace_editor',
            }

            # Check if action is restricted
            action_type = getattr(action, 'action', None)
            if action_type in action_to_tool_map:
                required_tool = action_to_tool_map[action_type]

                if required_tool not in allowed_tool_names:
                    # Block the action and return error
                    error_msg = (
                        f'❌ **Action Blocked**: `{action_type}` requires tool `{required_tool}` '
                        f'which is not available in the **{self.current_workflow_state}** phase.\n\n'
                        f'**Available tools**: {", ".join(sorted(allowed_tool_names))}\n\n'
                        f'**Hint**: Use `workflow_control(action="complete", message="...")` '
                        f'to transition to the next phase where this tool may be available.'
                    )

                    logger.warning(
                        f'[LangGraphController] Blocked {action_type} action in {self.current_workflow_state} phase'
                    )

                    # Emit error observation
                    error_obs = ErrorObservation(
                        content=error_msg,
                        error_id='WORKFLOW_TOOL_RESTRICTION',
                    )
                    error_obs._cause = action.id
                    self.event_stream.add_event(error_obs, EventSource.AGENT)

                    # Also emit as message so user sees it
                    self.event_stream.add_event(
                        MessageAction(content=error_msg, wait_for_response=False),
                        EventSource.AGENT,
                    )

                    # Don't call parent's _handle_action
                    return

        # Action is allowed or not restricted - call parent handler
        await super()._handle_action(action)

    def mark_phase_complete(self, phase: str) -> None:
        """Mark a workflow phase as complete.

        Args:
            phase: Name of the phase to mark complete
        """
        completion_key = f'{phase}_complete'
        self.workflow_memory[completion_key] = True
        logger.info(f'Marked phase complete: {phase}')

        # Try to transition after marking complete
        transitioned = self._transition_to_next_state()
        if transitioned:
            self.state.agent_state = AgentState.RUNNING
            logger.info(f'Transitioned to: {self.current_workflow_state}')

        # If deployment just completed, force transition to end
        if phase == 'deployment':
            self.completed_states.append('deployment')
            self._transition_to_state('end')
            self._on_phase_transition('end')
            logger.info('Forced transition to: end after deployment phase complete')

    def _handle_workflow_control(self, observation: 'Observation') -> bool:
        """Handle workflow control observation and trigger transitions.

        Args:
            observation: Observation from agent containing workflow_control result

        Returns:
            bool: True if phase transition occurred
        """
        from openhands.events.observation import Observation, WorkflowControlObservation

        if not isinstance(observation, Observation):
            return False

        # Check if it's a WorkflowControlObservation (preferred) or has extras
        if isinstance(observation, WorkflowControlObservation):
            action = observation.workflow_action
            message = observation.workflow_message
            next_phase = observation.next_phase
            error = observation.error_details
        elif observation.is_workflow_control():
            result = observation.get_workflow_control_result()
            action = result.get('action')
            message = result.get('message')
            next_phase = result.get('next_phase')
            error = result.get('error')
        else:
            return False

        logger.info(f'[LangGraphController] Workflow control: {action} - {message}')

        if action == 'complete':
            # Mark current phase complete
            self.mark_phase_complete(self.current_workflow_state)

            # If next_phase override provided, transition there
            if next_phase:
                self._transition_to_state(next_phase)
                self._on_phase_transition(next_phase)
                return True

            # Otherwise, try normal transition logic (already done in mark_phase_complete)
            return True

        elif action == 'fail':
            # Mark phase as failed
            self.workflow_memory[f'{self.current_workflow_state}_failed'] = True
            logger.warning(
                f'[LangGraphController] Phase {self.current_workflow_state} failed: {message}'
            )

            # Emit failure message to UI
            self.event_stream.add_event(
                MessageAction(
                    content=f'❌ **Phase Failed**: {self.current_workflow_state}\n\n**Reason**: {message}\n\n**Details**: {error or "None"}',
                    wait_for_response=False,
                ),
                EventSource.AGENT,
            )

            # Try to transition (might trigger retry logic or move to recovery)
            if self._transition_to_next_state():
                self._on_phase_transition(self.current_workflow_state)
                return True

        elif action == 'human_input':
            # Set flag for human input needed
            self.workflow_memory['needs_input'] = True

            # Emit message to UI
            self.event_stream.add_event(
                MessageAction(
                    content=f'❓ **Human Input Needed**: {message}',
                    wait_for_response=True,
                ),
                EventSource.AGENT,
            )

            logger.info(f'[LangGraphController] Human input requested: {message}')

        return False

    def _transition_to_state(self, new_state: str) -> None:
        """Directly transition to a specific state.

        Args:
            new_state: The state to transition to
        """
        logger.info(f'[LangGraphController] Direct transition to: {new_state}')

        self.completed_states.append(self.current_workflow_state)
        self.current_workflow_state = new_state

        # Emit transition message
        state_emoji = {
            'planning': '📋',
            'coding': '💻',
            'testing': '🧪',
            'review': '👀',
            'deployment': '🚀',
        }
        emoji = state_emoji.get(new_state, '▶️')

        self.event_stream.add_event(
            MessageAction(
                content=f'{emoji} **Phase Transition**: → **{new_state}**',
                wait_for_response=False,
            ),
            EventSource.AGENT,
        )

    async def _on_event(self, event: Event) -> None:
        """Override parent's event handler to inject workflow context."""
        import re

        from openhands.events.observation import Observation

        # Check if it's a workflow control observation
        if isinstance(event, Observation):
            if self._handle_workflow_control(event):
                # Phase transition occurred, workflow control handled
                return

        # DISABLED: Auto-phase-detection was causing premature transitions
        # Agents MUST explicitly call workflow_control to transition phases
        # Check if it's an agent message, detect phase transition patterns
        if (
            False
            and isinstance(event, MessageAction)
            and event.source == EventSource.AGENT
        ):
            # Detect patterns like "PHASE: PLANNING → CODING" or "## PHASE: PLANNING → CODING"
            transition_pattern = r'(?:##\s*)?PHASE:\s*(\w+)\s*→\s*(\w+)'
            match = re.search(transition_pattern, event.content, re.IGNORECASE)
            if match:
                from_phase = match.group(1).lower()
                to_phase = match.group(2).lower()
                logger.info(
                    f'[LangGraphController] Detected phase transition in agent message: {from_phase} → {to_phase}'
                )
                # Verify it's a valid transition from current state
                if from_phase == self.current_workflow_state:
                    # Mark current phase complete and transition
                    self.mark_phase_complete(self.current_workflow_state)
                    logger.info(
                        f'[LangGraphController] Auto-completed phase {from_phase} based on agent message'
                    )

            # Detect single-phase announcements like "PHASE 3: IMPLEMENT", "PHASE: CODING", "PHASE 4: VERIFY"
            # Accepts: PHASE <number>: <name> or PHASE: <name>
            single_phase_pattern = (
                r'(?:##\s*)?PHASE(?:\s*\d+)?:?\s*([A-Z_\-]+|[a-z_\-]+)'
            )
            match_single = re.search(single_phase_pattern, event.content, re.IGNORECASE)
            if match_single:
                announced_phase = match_single.group(1).strip().lower()
                # Expanded alias mapping for all common synonyms
                phase_aliases = {
                    'implement': 'coding',
                    'implementation': 'coding',
                    'code': 'coding',
                    'plan': 'planning',
                    'planning': 'planning',
                    'explore': 'planning',
                    'exploration': 'planning',
                    'design': 'planning',
                    'test': 'testing',
                    'testing': 'testing',
                    'verify': 'testing',
                    'verification': 'testing',
                    'review': 'review',
                    'deploy': 'deployment',
                    'deployment': 'deployment',
                    'release': 'deployment',
                }
                canonical_phase = phase_aliases.get(announced_phase, announced_phase)
                # Always lowercase workflow state keys for comparison
                workflow_states = (
                    getattr(self, 'workflow_config', {})
                    .get('workflow', {})
                    .get('states', {})
                )
                all_states = [k.lower() for k in workflow_states.keys()]
                logger.info(
                    f'[LangGraphController] Announced phase: {announced_phase}, canonical: {canonical_phase}, all workflow states: {all_states}, current: {self.current_workflow_state}'
                )
                # Only proceed if the announced phase is a valid workflow state and not the current one
                if (
                    canonical_phase in all_states
                    and canonical_phase != self.current_workflow_state
                ):
                    logger.info(
                        f'[LangGraphController] Detected single-phase announcement: {announced_phase} (canonical: {canonical_phase}), current: {self.current_workflow_state}'
                    )
                    # Mark current phase complete and move to the announced phase
                    self.mark_phase_complete(self.current_workflow_state)
                    logger.info(
                        f'[LangGraphController] Auto-completed phase {self.current_workflow_state} based on single-phase announcement, moving to {canonical_phase}'
                    )

        # If it's a user message, add workflow context
        if isinstance(event, MessageAction) and event.source == EventSource.USER:
            # Check for workflow control commands
            content_lower = event.content.lower().strip()

            # Command: Complete current phase
            if content_lower in ['done', 'complete', 'next phase', 'move to next']:
                self.mark_phase_complete(self.current_workflow_state)
                return

            # Inject workflow role prompt into the message
            role_prompt = self._get_current_role_prompt()
            event.content = role_prompt + event.content
            logger.info(
                f'Processing message in workflow state: {self.current_workflow_state}'
            )

        # Call parent's event handler
        await super()._on_event(event)

    def get_agent_state(self) -> AgentState:
        """Get current agent state."""
        return self.state.agent_state

    def _get_tools_for_phase(self, phase_name: str) -> list[dict]:
        """Filter agent tools based on current workflow phase.

        Args:
            phase_name: The current workflow phase/state name

        Returns:
            List of tool specifications that should be visible to the agent

        Example:
            # In 'planning' phase with planner agent
            tools = self._get_tools_for_phase('planning')
            # Returns: [search_codebase, str_replace_editor, think, finish]
        """
        # Get the agent configured for this phase
        phase_config = self.workflow_config['workflow']['states'].get(phase_name)
        if not phase_config:
            logger.warning(f'Phase {phase_name} not found in workflow config')
            return self.agent.tools if hasattr(self.agent, 'tools') else []

        agent_name = phase_config.get('agent')
        if not agent_name:
            logger.warning(f'No agent configured for phase {phase_name}')
            return self.agent.tools if hasattr(self.agent, 'tools') else []

        # Find the agent config in the workflow
        agent_config = None
        for agent in self.workflow_config.get('agents', []):
            if agent['name'] == agent_name:
                agent_config = agent
                break

        if not agent_config:
            logger.warning(f'Agent {agent_name} not found in workflow config')
            return self.agent.tools if hasattr(self.agent, 'tools') else []

        # Get allowed tools for this agent
        allowed_tool_names = agent_config.get('tools', [])

        # Filter the agent's tools to only include allowed ones
        all_tools = self.agent.tools if hasattr(self.agent, 'tools') else []
        filtered_tools = [
            tool
            for tool in all_tools
            if tool.get('function', {}).get('name') in allowed_tool_names
        ]

        logger.info(
            f'[ToolFilter] Phase: {phase_name}, Agent: {agent_name}, '
            f'Tools: {len(filtered_tools)}/{len(all_tools)} '
            f'({", ".join(t.get("function", {}).get("name", "unknown") for t in filtered_tools)})'
        )

        return filtered_tools

    def _format_tools_for_prompt(self, tools: list[dict]) -> str:
        """Format tool list for inclusion in system prompt.

        Args:
            tools: List of tool specifications

        Returns:
            Formatted string with tool names and descriptions
        """
        if not tools:
            return 'No tools available in this phase.'

        lines = []
        for tool in tools:
            func = tool.get('function', {})
            name = func.get('name', 'unknown')
            desc = func.get('description', 'No description')

            # Truncate long descriptions
            if len(desc) > 100:
                desc = desc[:97] + '...'

            lines.append(f'- **{name}**: {desc}')

        return '\n'.join(lines)

    def _get_system_message_for_phase(
        self, phase_name: str, base_prompt: str | None = None
    ) -> str:
        """Generate system message with phase-specific tools.

        Args:
            phase_name: Current workflow phase
            base_prompt: Optional base prompt (default: use agent's prompt)

        Returns:
            System message with filtered tools and phase context
        """
        # Get phase-specific tools
        phase_tools = self._get_tools_for_phase(phase_name)

        # Get base prompt from agent if not provided
        if base_prompt is None:
            # Try to get from agent's prompt manager
            if hasattr(self.agent, 'prompt_manager') and hasattr(
                self.agent.prompt_manager, 'get_system_message'
            ):
                base_prompt = self.agent.prompt_manager.get_system_message()
            else:
                base_prompt = 'You are a helpful AI assistant.'

        # Format tools for prompt
        tools_text = self._format_tools_for_prompt(phase_tools)

        # Get phase info
        phase_config = self.workflow_config['workflow']['states'].get(phase_name, {})
        agent_name = phase_config.get('agent', 'unknown')

        # Find agent role
        agent_role = 'Agent'
        for agent in self.workflow_config.get('agents', []):
            if agent['name'] == agent_name:
                agent_role = agent.get('role', agent_name)
                break

        # Add phase-specific behavioral guidance
        phase_specific_guidance = self._get_phase_specific_guidance(
            phase_name, agent_role
        )

        # Build phase-specific system message
        phase_context = f"""
# Current Workflow Phase: {phase_name.upper()}
# Your Role: {agent_role}

You are currently acting as the {agent_role} in a multi-agent workflow.
Your available tools for this phase are:

{tools_text}

**CRITICAL WORKFLOW RULES**:
1. You can ONLY use the tools listed above. Other tools are not available in this phase.
2. **YOU MUST call workflow_control when your work is complete** - DO NOT ask the user if they want to proceed.
3. The workflow will automatically transition to the next phase when you call workflow_control.

{phase_specific_guidance}

---

{base_prompt}
"""

        return phase_context

    def _get_phase_specific_guidance(self, phase_name: str, agent_role: str) -> str:
        """Generate phase-specific behavioral guidance.

        Args:
            phase_name: Current workflow phase
            agent_role: Role description of the agent

        Returns:
            Phase-specific guidance text
        """
        # Planning phase: Focus on analysis and planning ONLY
        if phase_name.lower() == 'planning':
            return """
**YOUR PLANNING PHASE RESPONSIBILITIES**:

As a planner, your SOLE responsibility is to:
1. **Read and understand** the user's request thoroughly
2. **Search the workspace** to understand existing code structure and context
3. **Analyze requirements** and identify what needs to be done
4. **Create a detailed task list** with clear, actionable steps for the coding agent
5. **Signal completion** by calling workflow_control

**WHAT YOU MUST DO**:
✓ Break down the request into specific, implementable tasks
✓ Identify files that need to be created or modified
✓ Specify exact functions/classes/modules to implement
✓ Note any dependencies or prerequisites
✓ Create a numbered task list in your response
✓ Use search_codebase to understand the existing workspace
✓ Use think to reason through complex requirements

**WHAT YOU MUST NOT DO**:
✗ Do NOT write any code - that's the coder's job
✗ Do NOT create or edit files - you cannot do this in planning phase
✗ Do NOT execute commands - you don't have those tools
✗ Do NOT implement solutions - only plan them
✗ Do NOT ask the user for approval to proceed - call workflow_control instead

**EXAMPLE GOOD PLANNING OUTPUT**:
```
I've analyzed the request to create a holiday welcome app. Here's the implementation plan:

TASK LIST:
1. Create welcome_holiday.py in /workspace
2. Implement main() function that:
   - Takes user's name as input
   - Displays personalized holiday greeting
   - Shows current date
3. Add CLI argument parsing for name parameter
4. Include error handling for invalid inputs
5. Test the application with sample inputs

FILES TO CREATE:
- /workspace/welcome_holiday.py (main application)

DEPENDENCIES:
- datetime (stdlib)
- argparse (stdlib)

The coder can now implement these tasks.
```

**WHEN YOU'RE DONE**: Call workflow_control(action='complete', message='Planning complete: X tasks identified')
"""

        # Coding phase: Focus on implementation
        elif phase_name.lower() == 'coding':
            return """
**YOUR CODING PHASE RESPONSIBILITIES**:

You will receive a detailed plan from the planner. Your job is to:
1. **Implement the plan exactly** as specified
2. **Create/modify files** as identified in the task list
3. **Write clean, working code** following best practices
4. **Test your implementation** to ensure it works
5. **Signal completion** when all tasks are done

**MANDATORY**: Call workflow_control(action='complete', message='Implementation complete: X files created/modified')
"""

        # Testing phase: Focus on validation
        elif phase_name.lower() == 'testing':
            return """
**YOUR TESTING PHASE RESPONSIBILITIES**:

1. **Run all tests** for the implemented code
2. **Verify functionality** against requirements
3. **Report test results** with pass/fail status
4. **Identify bugs** if tests fail
5. **Signal completion** or request coding phase retry if bugs found

**MANDATORY**: Call workflow_control(action='complete', message='Testing complete: X tests passed/failed')
"""

        # Review phase: Focus on quality assurance
        elif phase_name.lower() == 'review':
            return """
**YOUR REVIEW PHASE RESPONSIBILITIES**:

1. **Review code quality** - check for style, maintainability, best practices
2. **Verify test coverage** - ensure adequate testing
3. **Check documentation** - verify code is well-documented
4. **Approve or reject** - signal if code meets quality standards
5. **Signal completion** with your decision

**MANDATORY**: Call workflow_control(action='complete', message='Review complete: Approved/Rejected')
"""

        # Default guidance for other phases
        else:
            return """
**WORKFLOW CONTROL**:
When you finish your work in this phase, call:
- workflow_control(action='complete', message='Brief summary') - Signal completion
- workflow_control(action='human_input', message='Your question') - Need user clarification
- workflow_control(action='fail', message='Reason', error_details='Details') - Blocked/failed
"""

        return ''

    def _on_phase_transition(self, new_phase: str) -> None:
        """Handle phase transition logic.

        Args:
            new_phase: The phase we're transitioning to
        """
        logger.info(f'[LangGraphController] Transitioning to phase: {new_phase}')

        # Update current phase
        self.current_workflow_state = new_phase

        # Generate new system message with filtered tools
        new_system_message = self._get_system_message_for_phase(new_phase)

        # Update agent's system message
        if hasattr(self.agent, 'prompt_manager'):
            self.agent.prompt_manager.system_message = new_system_message

        # Log the transition
        phase_config = self.workflow_config['workflow']['states'].get(new_phase, {})
        agent_name = phase_config.get('agent', 'unknown')

        logger.info(
            f'[LangGraphController] Phase transition complete: '
            f'{new_phase} (agent: {agent_name})'
        )
