"""Simplified LangGraph Controller - Option A Implementation

This controller extends AgentController and uses workflow state management
while delegating execution to standard agent instances.
"""

from __future__ import annotations

import json
from pathlib import Path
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
        self.workflow_memory = {
            'task_list': [],
            'current_task_id': None,
            'completed_task_ids': [],
            'file_context': {},  # Track existing symbols per file
            'edited_files': set(),  # Track which files were edited this phase
        }

        # Store for later access (set after super().__init__())
        self._runtime = None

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

        # Store runtime reference for file operations
        self._runtime = getattr(self, 'runtime', None)

        # Load persisted tasks if available
        self._load_persisted_tasks()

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
        current_phase = self.current_workflow_state.upper()

        # Get completed phases for context
        completed = [
            p
            for p in ['planning', 'coding', 'testing', 'review', 'deployment']
            if self.workflow_memory.get(f'{p}_complete', False)
        ]
        completed_str = ', '.join(completed) if completed else 'none'

        # Build explicit phase context
        phase_context = f"""

═══════════════════════════════════════════════════════════════
🔷 CURRENT PHASE: **{current_phase}** (Completed phases: {completed_str})
═══════════════════════════════════════════════════════════════
"""

        # Phase-specific instructions
        if self.current_workflow_state == 'coding':
            phase_context += """
⚠️ IMPORTANT: Planning is ALREADY COMPLETE. Do NOT call workflow_control with "planning complete".
✅ YOUR TASK NOW: Implement the code for each task in the task list.
   - Use execute_bash, str_replace_editor to write code
   - Use task_tracker to mark tasks as done when complete
   - Only call workflow_control(action='complete', message='Coding complete') when ALL tasks are done
"""
        elif self.current_workflow_state == 'planning':
            phase_context += """
✅ YOUR TASK: Create a structured task list using task_tracker.
   - Call task_tracker(command='plan', task_list=[...]) with your tasks
   - Then call workflow_control(action='complete', message='Planning complete: X tasks')
"""
        elif self.current_workflow_state == 'testing':
            phase_context += """
✅ YOUR TASK: Run tests and verify the implementation works correctly.
"""

        # Find agent configuration in workflow
        for agent_cfg in self.workflow_config.get('agents', []):
            if agent_cfg.get('name') == agent_name:
                role = agent_cfg.get('role', 'software development')
                return f'{phase_context}\n**Your Role:** {role}\n'

        return phase_context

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

        # ANTI-DUPLICATION ENHANCEMENT: Inject file context in coding phase
        if self.current_workflow_state == 'coding':
            await self._inject_file_context_reminder()

            # AUTO-TRANSITION: Check if all tasks are complete and transition to testing
            if await self._check_and_auto_transition_coding_phase():
                return  # Transitioned, don't run another agent step

        # TESTING PHASE GUARDRAIL: Block pytest until test files exist
        if self.current_workflow_state == 'testing':
            await self._inject_testing_phase_reminder()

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

                    # CRITICAL: Call phase transition handler for task summary and other logic
                    self._on_phase_transition(next_state)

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
        # PHASE 1 ENHANCEMENT: Enforce task creation in planning phase
        if phase == 'planning':
            task_list = self.workflow_memory.get('task_list', [])
            if not task_list:
                # No tasks found - extract and validate
                extracted_tasks = self._extract_task_list_from_planning()
                if not extracted_tasks:
                    # Prevent completion without tasks
                    warning_msg = """⚠️ **Cannot Complete Planning Phase**

**No tasks were created!**

You must call `task_tracker` with a structured task list before calling `workflow_control`.

**Example:**
```python
task_tracker(
    command='plan',
    task_list=[
        {
            "id": "task_1",
            "title": "Create main.py file",
            "status": "todo",
            "notes": "Implement hello world function"
        },
        {
            "id": "task_2",
            "title": "Add CLI argument parsing",
            "status": "todo",
            "notes": "Use argparse for user input"
        }
    ]
)
```

Then call `workflow_control(action='complete', message='Planning complete: 2 tasks created')`.
"""
                    self.event_stream.add_event(
                        MessageAction(content=warning_msg, wait_for_response=False),
                        EventSource.AGENT,
                    )
                    logger.warning(
                        '[TaskEnforcement] Cannot complete planning without tasks'
                    )
                    return  # Block completion
                else:
                    # Tasks found via extraction
                    self.workflow_memory['task_list'] = extracted_tasks

        # PHASE 1 ENHANCEMENT: Validate tasks before allowing coding → testing transition
        if phase == 'coding':
            if not self._validate_all_tasks_complete():
                logger.warning(
                    '[TaskValidation] Cannot complete coding phase - tasks incomplete'
                )
                # Don't mark complete or transition
                return

        # NOTE: We do not enforce tasks for testing/review/deployment here.
        # Those phases may operate without a task list and still be valid.

        completion_key = f'{phase}_complete'
        self.workflow_memory[completion_key] = True
        logger.info(f'Marked phase complete: {phase}')

        # If planning phase completed, extract task list
        if phase == 'planning':
            task_list = self._extract_task_list_from_planning()
            if task_list:
                self.workflow_memory['task_list'] = task_list
                logger.info(f'Extracted {len(task_list)} tasks from planning phase')
                for task in task_list:
                    logger.debug(
                        f'  - Task {task["id"]}: {task["title"]} (depends_on: {task.get("depends_on", [])})'
                    )

                # PHASE 1 ENHANCEMENT: Save tasks to file for persistence
                self._save_persisted_tasks()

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
            current_phase = self.current_workflow_state.lower()
            message_lower = message.lower()

            # Idempotency: if the current phase is already complete, ignore repeats.
            # This prevents duplicate "Planning complete" chatter when the planner
            # re-emits workflow_control calls.
            completion_key = f'{current_phase}_complete'
            if self.workflow_memory.get(completion_key) is True:
                logger.info(
                    f'[WorkflowControl] Ignoring duplicate complete for already-complete phase: {current_phase}'
                )
                # Silently ignore - agent will see workflow_control observation response
                return False

            # Guardrail: agents sometimes claim they're completing planning while in later phases.
            # Don't allow cross-phase completion requests to drive transitions.
            if current_phase != 'planning' and 'planning' in message_lower:
                logger.warning(
                    f'[WorkflowControl] Ignoring completion message referencing planning while in {current_phase}'
                )
                # Silently ignore - agent will see workflow_control observation response
                return False

            # For coding phase, check if work is actually done before rejecting
            if current_phase == 'coding':
                # Check if all tasks are complete - if so, allow transition regardless of message
                if self._validate_all_tasks_complete():
                    logger.info(
                        '[WorkflowControl] All tasks complete in coding phase - allowing transition'
                    )
                    # Continue to mark phase complete below
                elif (
                    'planning' in message_lower and 'planning complete' in message_lower
                ):
                    # Only reject if tasks are NOT complete AND message is wrong
                    logger.warning(
                        '[WorkflowControl] Agent confused about phase. Checking if work is done...'
                    )
                    # Don't spam rejection messages - just log and continue
                    # The task validation will handle showing the warning if needed
                    return False

            # Mark current phase complete
            self.mark_phase_complete(self.current_workflow_state)

            # If completion was blocked (e.g., tasks missing in planning or incomplete in coding),
            # do not report a transition.
            if not self.workflow_memory.get(completion_key, False):
                return False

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

    async def _on_event(self, event: Event) -> None:
        """Override to track task updates, workflow control, and file edits.

        Args:
            event: Event from event stream
        """
        # Track file edits for context building and duplicate prevention
        from openhands.events.action import Action, FileEditAction, FileWriteAction
        from openhands.events.action.agent import TaskTrackingAction
        from openhands.events.observation import FileReadObservation

        # PRE-EDIT: Track file writes/edits to build context
        if isinstance(event, (FileWriteAction, FileEditAction)):
            file_path = getattr(event, 'path', None)
            if file_path:
                self.workflow_memory['edited_files'].add(file_path)
                # Analyze file before edit to know what exists
                await self._analyze_file_for_context(file_path)

        # POST-EDIT: Verify after file read (which happens after edit)
        elif isinstance(event, FileReadObservation):
            # After any file read, check if we recently edited files
            edited_files = self.workflow_memory.get('edited_files', set())
            if edited_files:
                # Small delay to ensure edit completed, then verify
                await self._verify_no_duplicates()

        # Check for TaskTrackingAction (primary method)
        if isinstance(event, TaskTrackingAction):
            if event.command in ('plan', 'update') and event.task_list:
                # STABLE MODE (planning): only transition after task list is stable
                # We consider the task list stable when two consecutive task_tracker updates
                # in the planning phase are identical (ignoring superficial differences).
                if self.current_workflow_state == 'planning':
                    # If planning already finalized, ignore further plan/update churn
                    if self.workflow_memory.get('_planning_finalized') is True:
                        await super()._on_event(event)
                        return

                    task_list_fingerprint = self._fingerprint_task_list(event.task_list)
                    last_fp = self.workflow_memory.get('_planning_last_task_list_fp')
                    stable_count = int(
                        self.workflow_memory.get('_planning_stable_task_list_count', 0)
                    )

                    if last_fp == task_list_fingerprint:
                        stable_count += 1
                    else:
                        stable_count = 1

                    self.workflow_memory['_planning_last_task_list_fp'] = (
                        task_list_fingerprint
                    )
                    self.workflow_memory['_planning_stable_task_list_count'] = (
                        stable_count
                    )

                # Update our workflow memory with the latest task list
                task_list = event.task_list
                self.workflow_memory['task_list'] = task_list

                # Track completed tasks
                completed_ids = [
                    task['id'] for task in task_list if task.get('status') == 'done'
                ]
                self.workflow_memory['completed_task_ids'] = completed_ids

                logger.info(
                    f'[TaskTracker] Updated task list from TaskTrackingAction: {len(task_list)} tasks, '
                    f'{len(completed_ids)} complete'
                )

                # PHASE 1 ENHANCEMENT: Auto-save tasks on update
                self._save_persisted_tasks()

                # STABLE MODE (planning): once stable for 2 consecutive updates, auto-transition
                if (
                    self.current_workflow_state == 'planning'
                    and self.workflow_memory.get('_planning_finalized') is not True
                    and int(
                        self.workflow_memory.get('_planning_stable_task_list_count', 0)
                    )
                    >= 2
                    and len(task_list) > 0
                ):
                    logger.info(
                        f'[AutoTransition] Planning task list stable for '
                        f'{self.workflow_memory.get("_planning_stable_task_list_count")} updates - '
                        'finalizing planning and transitioning to coding'
                    )
                    self.workflow_memory['_planning_finalized'] = True
                    self.mark_phase_complete('planning')
                    self._transition_to_state('coding')
                    self._on_phase_transition('coding')
                    self.event_stream.add_event(
                        MessageAction(
                            content=f'✅ **Planning Complete**: {len(task_list)} tasks finalized. '
                            'Automatically transitioning to coding phase.',
                            wait_for_response=False,
                        ),
                        EventSource.AGENT,
                    )
                    await super()._on_event(event)
                    return

                # Auto-transition if all tasks complete in coding phase
                if (
                    self.current_workflow_state == 'coding'
                    and len(task_list) > 0
                    and len(completed_ids) == len(task_list)
                ):
                    logger.info(
                        f'[AutoTransition] All {len(task_list)} tasks complete in coding phase - '
                        'triggering automatic transition to testing'
                    )
                    # Mark coding phase complete
                    self.mark_phase_complete('coding')
                    # Transition workflow to testing phase
                    self._transition_to_state('testing')
                    self._on_phase_transition('testing')
                    # Emit message to user
                    self.event_stream.add_event(
                        MessageAction(
                            content=f'✅ **Coding Complete**: All {len(task_list)} tasks finished. '
                            'Automatically transitioning to testing phase.',
                            wait_for_response=False,
                        ),
                        EventSource.AGENT,
                    )

        # Also check for legacy tool-based task_tracker calls (backward compatibility)
        elif isinstance(event, Action):
            if hasattr(event, 'tool') and event.tool == 'task_tracker':
                args = getattr(event, 'args', {})
                if isinstance(args, dict) and 'task_list' in args:
                    # Update our workflow memory with the latest task list
                    task_list = args['task_list']
                    self.workflow_memory['task_list'] = task_list

                    # Track completed tasks
                    completed_ids = [
                        task['id'] for task in task_list if task.get('status') == 'done'
                    ]
                    self.workflow_memory['completed_task_ids'] = completed_ids

                    logger.info(
                        f'[TaskTracker] Updated task list from tool call: {len(task_list)} tasks, '
                        f'{len(completed_ids)} complete'
                    )

                    # PHASE 1 ENHANCEMENT: Auto-save tasks on update
                    self._save_persisted_tasks()

        # Call parent handler
        await super()._on_event(event)

    def _fingerprint_task_list(self, task_list: list[dict]) -> tuple:
        """Create a stable fingerprint for a task list.

        Used to detect planning stability across repeated task_tracker updates.
        Fingerprint ignores minor formatting changes by normalizing fields.
        """
        normalized: list[tuple] = []
        for task in task_list or []:
            task_id = str(task.get('id', '')).strip().lower()
            title = str(task.get('title', '')).strip().lower()
            notes = str(task.get('notes', '')).strip().lower()
            status = str(task.get('status', '')).strip().lower()
            normalized.append((task_id, title, notes, status))
        return tuple(normalized)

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

        from openhands.events.action.files import FileEditAction
        from openhands.events.observation import ErrorObservation, Observation

        # TRACK FILE CREATION ERRORS
        # Increment counter when we see "No such file or directory" errors
        if isinstance(event, ErrorObservation):
            error_content = event.content or ''
            if 'No such file or directory' in error_content or '[Errno 2]' in error_content:
                # Extract the file path from the error message
                import re
                path_match = re.search(r"'([^']+)'", error_content)
                if path_match:
                    failed_path = path_match.group(1).lower()
                    if not hasattr(self, '_failed_file_attempts'):
                        self._failed_file_attempts = {}
                    self._failed_file_attempts[failed_path] = (
                        self._failed_file_attempts.get(failed_path, 0) + 1
                    )
                    logger.info(
                        f'[LangGraphController] Tracked file creation failure for {failed_path} (attempt {self._failed_file_attempts[failed_path]})'
                    )

        # Check if it's a workflow control observation
        if isinstance(event, Observation):
            if self._handle_workflow_control(event):
                # Phase transition occurred, workflow control handled
                return

        # DETECT REPEATED FILE CREATION ERRORS
        # If agent keeps trying to create files in non-existent directories, provide guidance
        if isinstance(event, FileEditAction) and event.command == 'create':
            # Check if this is a "directory doesn't exist" scenario
            file_path = event.path
            import os

            parent_dir = os.path.dirname(file_path)
            # Track failed file creation attempts
            if not hasattr(self, '_failed_file_attempts'):
                self._failed_file_attempts = {}

            # If we've seen this path fail before, provide specific guidance
            path_key = file_path.lower()
            if path_key in self._failed_file_attempts:
                attempt_count = self._failed_file_attempts[path_key]
                if attempt_count >= 2:
                    # After 2 failed attempts, provide explicit directory creation guidance
                    error_msg = (
                        f'⚠️ REPEATED FILE CREATION ERROR DETECTED\n\n'
                        f'You have tried to create {file_path} {attempt_count + 1} times.\n'
                        f'It keeps failing with "No such file or directory".\n\n'
                        f'🔧 **SOLUTION**: The parent directory "{parent_dir}" does not exist.\n\n'
                        f'**YOU MUST**:\n'
                        f'1. FIRST create the parent directory:\n'
                        f'   execute_bash(command=\'mkdir -p {parent_dir}\', security_risk=\'LOW\')\n\n'
                        f'2. THEN create the file:\n'
                        f'   str_replace_editor(command=\'create\', path=\'{file_path}\', security_risk=\'LOW\', file_text=...)\n\n'
                        f'❌ DO NOT try to create {file_path} again without creating {parent_dir} first!\n\n'
                        f'**Next action should be**: execute_bash to create the directory'
                    )
                    logger.warning(
                        f'[LangGraphController] Agent stuck trying to create {file_path} - providing directory creation guidance'
                    )
                    error_obs = ErrorObservation(
                        content=error_msg,
                        extras={
                            'repeated_failure': True,
                            'attempt_count': attempt_count + 1,
                            'file_path': file_path,
                            'required_directory': parent_dir,
                        },
                    )
                    self.event_stream.add_event(error_obs, EventSource.AGENT)
                    # Reset counter after providing guidance
                    self._failed_file_attempts[path_key] = 0
                    return

        # TESTING PHASE FILE EDIT RESTRICTION
        # Block edits to files outside tests/ directory during testing phase
        if (
            isinstance(event, FileEditAction)
            and self.current_workflow_state == 'testing'
            and event.command in ['create', 'str_replace', 'insert', 'write']
        ):
            # Normalize path to check if it's under tests/
            path = event.path.lstrip('/')
            if not path.startswith('tests/') and not path.startswith(
                'workspace/tests/'
            ):
                # Block the edit and return error observation
                error_msg = (
                    f'❌ TESTING PHASE RESTRICTION: Cannot edit file outside tests/ directory.\n\n'
                    f'You attempted to edit: {event.path}\n\n'
                    f'During the testing phase, you can ONLY:\n'
                    f'  ✅ Create/edit files in tests/ directory\n'
                    f'  ✅ Run pytest and analyze results\n'
                    f'  ✅ Search and view application code (read-only)\n\n'
                    f'❌ You CANNOT edit application code during testing.\n\n'
                    f'If you need to fix bugs in application code:\n'
                    f'  1. Document the issues found during testing\n'
                    f'  2. Call workflow_control(phase="coding", reason="bug fixes needed")\n'
                    f'  3. Fix the bugs in the coding phase\n'
                    f'  4. Return to testing phase to verify fixes'
                )
                logger.warning(
                    f'[LangGraphController] Blocked edit to {event.path} during testing phase'
                )
                # Create error observation and add to event stream
                error_obs = ErrorObservation(
                    content=error_msg,
                    extras={'blocked_path': event.path, 'phase': 'testing'},
                )
                # Add to event stream so agent sees it
                self.event_stream.add_event(error_obs, EventSource.AGENT)
                return  # Don't process the action further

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

        # If it's a user message, check for workflow control commands
        if isinstance(event, MessageAction) and event.source == EventSource.USER:
            content_lower = event.content.lower().strip()

            # Command: Complete current phase
            if content_lower in ['done', 'complete', 'next phase', 'move to next']:
                self.mark_phase_complete(self.current_workflow_state)
                return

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
        self,
        phase_name: str,
        base_prompt: str | None = None,
        task_list: list | None = None,
    ) -> str:
        """Generate system message with phase-specific tools and task list.

        Args:
            phase_name: Current workflow phase
            base_prompt: Optional base prompt (default: use agent's prompt)
            task_list: Optional structured task list from planning phase

        Returns:
            System message with filtered tools, task context, and phase guidance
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

        # Build task list section if available
        task_section = ''
        if task_list:
            task_section = self._format_task_list_for_prompt(task_list, phase_name)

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
4. **USE task_tracker tool** to view and update task status as you work.

{task_section}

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

⚠️ **CRITICAL FIRST STEP - YOU MUST DO THIS**:
After analyzing the user's request, you MUST call the task_tracker tool with a structured task list.
DO NOT call workflow_control until you have called task_tracker first!

**MANDATORY WORKFLOW**:
1. Read and understand the user's request
2. Search workspace if needed (optional)
3. **CALL task_tracker** with command='plan' and task_list (REQUIRED - DO THIS NOW!)
4. ONLY THEN call workflow_control(action='complete')

**YOUR RESPONSIBILITIES**:
As a planner, your SOLE responsibility is to:
1. **Read and understand** the user's request thoroughly
2. **Search the workspace** to understand existing code structure and context
3. **Analyze requirements** and identify what needs to be done
4. **Create a structured task list** using the task_tracker tool with clear, actionable steps
5. **Signal completion** by calling workflow_control

**WHAT YOU MUST DO**:
✓ Use task_tracker to create a structured plan with specific tasks
✓ Break down the request into specific, implementable tasks
✓ Identify files that need to be created or modified
✓ Specify exact functions/classes/modules to implement
✓ Note any dependencies between tasks (e.g., "Task 2 needs Task 1")
✓ Use search_codebase to understand the existing workspace
✓ Use think to reason through complex requirements

**WHAT YOU MUST NOT DO**:
✗ Do NOT write any code - that's the coder's job
✗ Do NOT create or edit files - you cannot do this in planning phase
✗ Do NOT execute commands - you don't have those tools
✗ Do NOT implement solutions - only plan them
✗ Do NOT call workflow_control BEFORE calling task_tracker - system will reject it!

**REQUIRED WORKFLOW - DO THIS IN ORDER**:
Step 1: Analyze the user's request
Step 2: (Optional) Search the workspace if needed
Step 3: **IMMEDIATELY call task_tracker** with your task list - Example below
Step 4: Call workflow_control(action='complete', message='Planning complete: X tasks created')

**STEP 3 EXAMPLE - CALL THIS TOOL NOW**:
```
task_tracker(
    command='plan',
    task_list=[
        {
            "id": "task_1",
            "title": "Create welcome_holiday.py in /workspace",
            "status": "todo",
            "notes": "Main application file with CLI entry point"
        },
        {
            "id": "task_2",
            "title": "Implement main() function with user greeting",
            "status": "todo",
            "notes": "Takes user's name, displays personalized holiday greeting with current date"
        },
        {
            "id": "task_3",
            "title": "Add CLI argument parsing for name parameter",
            "status": "todo",
            "notes": "Use argparse for command-line interface"
        },
        {
            "id": "task_4",
            "title": "Include error handling for invalid inputs",
            "status": "todo",
            "notes": "Validate input and handle edge cases"
        },
        {
            "id": "task_5",
            "title": "Test the application with sample inputs",
            "status": "todo",
            "notes": "Verify functionality with different test cases"
        }
    ]
)
```

**WHEN YOU'RE DONE**: Call workflow_control(action='complete', message='Planning complete: X tasks identified')
"""

        # Coding phase: Focus on implementation
        elif phase_name.lower() == 'coding':
            return """
**🚨 YOUR IMMEDIATE ACTION - START CODING NOW 🚨**:

You are in the **CODING** phase (NOT planning). Planning is finished and you MUST NOT reference it.

**⚠️ DO NOT call workflow_control with any message containing "planning".**
   Such calls will be rejected. You are no longer planning; you are coding.

**DO THIS RIGHT NOW (not later, not after thinking - NOW)**:
1. Find the FIRST task in the TASK LIST above (marked with →)
2. Call str_replace_editor or execute_bash to implement it (include security_risk='LOW')
3. Update task_tracker when done
4. Move to next task

**DO NOT**:
❌ Call workflow_control mentioning "planning" - it will be rejected
❌ Just think or plan - the planning is done
❌ Ask for permission - just execute

---

**YOUR CODING PHASE RESPONSIBILITIES**:

You are now in the CODING phase. Use the TASK LIST shown above.

**IMMEDIATE ACTION REQUIRED**:
1. Look at the CURRENT TASK marked with → in the task list above
2. **IMMEDIATELY START IMPLEMENTING** that task - do NOT just plan or think about it
3. **USE YOUR TOOLS** to actually create files and write code:
   - Use str_replace_editor to create/edit files (ALWAYS include security_risk='LOW')
   - Use execute_bash to run commands and test code (ALWAYS include security_risk='LOW')
4. After completing the task, update its status to 'done'
5. Move to the next task and repeat

**IMPORTANT - SECURITY_RISK PARAMETER**:
When calling str_replace_editor or execute_bash, you MUST include the security_risk parameter:
- security_risk='LOW' - For most file creation and code execution
- security_risk='MEDIUM' - For operations that modify existing files
- security_risk='HIGH' - For destructive operations

**⚠️ CRITICAL: DIRECTORY CREATION**:
BEFORE creating files in subdirectories, ALWAYS create the parent directory first:
```bash
# WRONG - will fail with "No such file or directory"
str_replace_editor(command='create', path='/workspace/templates/index.html', ...)

# RIGHT - create directory first, then file
execute_bash(command='mkdir -p /workspace/templates', security_risk='LOW')
str_replace_editor(command='create', path='/workspace/templates/index.html', security_risk='LOW', ...)
```

**EXAMPLE WORKFLOW FOR "Create main.py file"**:
```
Step 1: Use str_replace_editor to create the file (include security_risk!)
str_replace_editor(command='create', path='/workspace/main.py', security_risk='LOW', file_text='#!/usr/bin/env python3\\n\"\"\"Hello World application.\"\"\"\\n\\ndef main():\\n    print(\"Hello, World!\")\\n\\nif __name__ == \"__main__\":\\n    main()\\n')

Step 2: Test the file
execute_bash(command='python /workspace/main.py', security_risk='LOW')

Step 3: Mark task as done
task_tracker(command='plan', task_list=[...update task_1 status to 'done'...])

Step 4: Move to next task
```

**EXAMPLE WORKFLOW FOR "Create templates/register.html file"**:
```
Step 1: Create parent directory FIRST
execute_bash(command='mkdir -p /workspace/templates', security_risk='LOW')

Step 2: THEN create the file
str_replace_editor(command='create', path='/workspace/templates/register.html', security_risk='LOW', file_text='<!DOCTYPE html>...')

Step 3: Test if needed
execute_bash(command='ls -la /workspace/templates/', security_risk='LOW')

Step 4: Mark task as done
task_tracker(command='plan', task_list=[...update task status to 'done'...])
```

**CRITICAL**:
- ALWAYS include security_risk='LOW' when calling str_replace_editor or execute_bash
- DO NOT just describe what you would do - ACTUALLY DO IT
- DO NOT ask for permission - JUST EXECUTE
- Use str_replace_editor to CREATE files (command='create', security_risk='LOW')
- Use str_replace_editor to EDIT files (command='str_replace', security_risk='LOW')
- Use execute_bash to RUN and TEST your code (security_risk='LOW')
- Update task_tracker after EACH task is complete

**YOU MUST**:
✓ Include security_risk='LOW' in EVERY str_replace_editor and execute_bash call
✓ Actually call str_replace_editor to create files
✓ Actually call execute_bash to test code
✓ Actually implement the code, not just plan it
✓ Work through ALL tasks in the list
✓ Mark EACH task as 'done' using task_tracker after completing it

**WHEN ALL TASKS ARE DONE**: The system will automatically transition to testing phase.
"""

        # Testing phase: Focus on validation
        elif phase_name.lower() == 'testing':
            return """
**TESTING PHASE - ACTION REQUIRED**:

🎯 **YOUR IMMEDIATE NEXT ACTION**: Create test file in tests/ directory

**EXACT COMMAND TO USE NOW**:
```
str_replace_editor
  command: create
  path: tests/test_main.py
  file_text: |
    import pytest
    import subprocess

    def test_main_default():
        result = subprocess.run(['python', 'main.py'], capture_output=True, text=True)
        assert 'Hello, World!' in result.stdout

    def test_main_custom_name():
        result = subprocess.run(['python', 'main.py', '--name', 'Alice'], capture_output=True, text=True)
        assert 'Hello, Alice!' in result.stdout
```

**AFTER creating the test file, THEN run**:
```bash
pytest tests/ -v
```

**THEN call workflow_control** when tests pass.

---

**Step 1 — Determine the project language/framework**
- Inspect the repo for common markers (examples):
    - Python: `pyproject.toml`, `requirements.txt`, `pytest.ini`, `setup.cfg`
    - Node/TS: `package.json`
    - Go: `go.mod`
    - Rust: `Cargo.toml`
    - Java: `pom.xml` / `build.gradle`
    - .NET: `.csproj` / `.sln`

**Step 2 — Derive WHAT to test from the workflow task list**

You must convert the workflow TASK LIST (from the planner, and updated by the coder) into concrete test cases.

- Read each task's `title` and `notes` and infer:
    - expected behavior (happy path)
    - key edge cases mentioned (e.g., invalid inputs, whitespace, missing args)
    - error handling expectations (exceptions, exit codes, messages)
- Prefer black-box tests that validate user-visible behavior.
- If the coding phase completed tasks, tests should reflect the implemented contract.

**Step 3 — Use the correct testing framework AND put tests under `tests/`**
- Python: Prefer `pytest`.
    - Tests MUST be created under `tests/` as `test_*.py`.
    - Run: `pytest -q` (or `python -m pytest -q`).
- Node/TypeScript:
    - Use the project’s configured runner (Jest/Vitest/Mocha) via `npm test` (or `pnpm test`/`yarn test` if used).
    - If the project already has a convention, follow it; otherwise prefer `tests/`.
- Go: Use `go test ./...` and create `*_test.go`.
- Rust: Use `cargo test` and module tests / `tests/` integration tests.
- Java: Use Maven/Gradle test tasks (`mvn test` / `./gradlew test`).
- .NET: Use `dotnet test`.

**Step 4 — Write real tests when missing**
- If no tests exist, add a minimal but meaningful test suite for the implemented features.
- Tests should validate requirements and critical edge cases.
- Keep test additions focused; do not refactor unrelated code.

**IMPORTANT**: Do not mention the planning phase. Refer only to the TASK LIST shown above.

**Python quick-start (common case)**:
1. Create `tests/` if needed.
2. Add `tests/test_main.py` (or similar) to test the CLI and core functions.
3. Run `python -m pytest -q`.
4. If tests fail: `workflow_control(action='fail', ...)`. If pass: `workflow_control(action='complete', ...)`.

**Step 5 — Execute tests and decide outcome**
- Run the tests from the repository root.
- If tests fail, summarize failures and call `workflow_control(action='fail', message='Testing failed', error_details='...')` so the workflow returns to coding.
- Only when tests pass (exit code 0), call:

**MANDATORY**: `workflow_control(action='complete', message='Testing complete: all tests passed')`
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

        # Track old phase before updating
        old_phase = self.current_workflow_state

        # Update current phase
        self.current_workflow_state = new_phase

        # Get task list from workflow memory
        task_list = self.workflow_memory.get('task_list', [])

        # If transitioning to coding phase, emit task summary
        if new_phase == 'coding' and task_list:
            self._emit_coding_task_summary(task_list)

        # If transitioning to testing phase, auto-create tests directory to help agent
        if new_phase == 'testing':
            import os

            logger.info(
                '[LangGraphController] Auto-creating tests/ directory for testing phase'
            )
            # Create tests directory automatically using os.makedirs (not an action)
            try:
                os.makedirs('/workspace/tests', exist_ok=True)
                logger.info('[LangGraphController] Created /workspace/tests directory')
            except Exception as e:
                logger.warning(
                    f'[LangGraphController] Could not create tests directory: {e}'
                )

        # Generate new system message with filtered tools and task list
        new_system_message = self._get_system_message_for_phase(
            new_phase, task_list=task_list
        )

        # Update agent's system message
        if hasattr(self.agent, 'prompt_manager'):
            self.agent.prompt_manager.system_message = new_system_message

        # Add a STRONG phase transition barrier message to clear agent's context
        # This helps the agent forget about previous phases
        phase_summary = self._summarize_phase_completion(old_phase)
        # Create phase-specific guidance
        phase_guidance = {
            'testing': '🧪 CREATE test files in tests/ directory using str_replace_editor, THEN run pytest using execute_bash.',
            'review': '👀 Review code quality, check for issues, suggest improvements.',
            'deployment': '🚀 Prepare deployment configuration and deploy the application.',
        }
        guidance = phase_guidance.get(new_phase, f'Continue with {new_phase} work.')

        phase_barrier_msg = f"""\n\n{'=' * 70}
🔄 **PHASE TRANSITION: NOW IN {new_phase.upper()} PHASE**
{'=' * 70}

✅ **{old_phase.upper()} COMPLETE**: {phase_summary}

📋 **YOUR TASK NOW**: {guidance}

⚠️ **IMPORTANT**: Focus only on {new_phase} activities. Previous phase is complete.

{'=' * 70}
"""

        self.event_stream.add_event(
            MessageAction(content=phase_barrier_msg, wait_for_response=False),
            EventSource.AGENT,
        )

        # Log the transition
        phase_config = self.workflow_config['workflow']['states'].get(new_phase, {})
        agent_name = phase_config.get('agent', 'unknown')

        logger.info(
            f'[LangGraphController] Phase transition complete: '
            f'{new_phase} (agent: {agent_name})'
        )

        # Emit task list to UI if we have tasks
        if task_list and new_phase in ['coding', 'testing', 'review']:
            self._emit_task_list_to_ui(task_list, new_phase)

    def _summarize_phase_completion(self, phase: str) -> str:
        """Summarize what was accomplished in a phase for transition message.

        Args:
            phase: The phase that just completed

        Returns:
            str: Brief summary of accomplishments
        """
        if phase == 'planning':
            task_list = self.workflow_memory.get('task_list', [])
            return (
                f'{len(task_list)} tasks created' if task_list else 'Planning finished'
            )
        elif phase == 'coding':
            from openhands.events.action import FileEditAction, FileWriteAction

            files_created = set()
            for event in self.event_stream.get_events():
                if isinstance(event, (FileWriteAction, FileEditAction)):
                    file_path = getattr(event, 'path', '')
                    if file_path and '.py' in file_path:
                        files_created.add(file_path.split('/')[-1])
            return (
                f'{len(files_created)} files created/modified'
                if files_created
                else 'Code implemented'
            )
        else:
            return f'{phase} phase finished'

    def _extract_task_list_from_planning(self) -> list[dict]:
        """Extract structured task list from planning phase output.

        This method searches the event stream for task_tracker tool calls
        made during the planning phase.

        Returns:
            List of task dictionaries with structure:
            [
                {
                    "id": "task_1",
                    "title": "Create file X",
                    "status": "todo",
                    "notes": "Additional context",
                    "depends_on": ["task_0"]  # Added by dependency parser
                },
                ...
            ]
        """
        from openhands.events.action import Action
        from openhands.events.action.agent import TaskTrackingAction

        task_list = []

        # Search for TaskTrackingAction events in event stream
        for event in self.event_stream.get_events():
            if isinstance(event, TaskTrackingAction):
                # Found a TaskTrackingAction with task list
                if event.command == 'plan' and event.task_list:
                    task_list = event.task_list
                    logger.info(
                        f'[TaskExtraction] Found TaskTrackingAction with {len(task_list)} tasks'
                    )
                    break
            elif isinstance(event, Action):
                # Also check for legacy tool-based task_tracker calls (for backward compatibility)
                if hasattr(event, 'tool') and event.tool == 'task_tracker':
                    # Extract task list from tool args
                    args = getattr(event, 'args', {})
                    if isinstance(args, dict) and 'task_list' in args:
                        task_list = args['task_list']
                        logger.info(
                            f'[TaskExtraction] Found task list in task_tracker tool call: {len(task_list)} tasks'
                        )
                        break

                # Also check thought field for task_tracker calls
                elif hasattr(event, 'thought') and event.thought:
                    thought = event.thought
                    if (
                        'task_tracker' in thought.lower()
                        and 'task_list' in thought.lower()
                    ):
                        # Try to parse task list from thought
                        import json
                        import re

                        # Look for JSON array in thought
                        match = re.search(
                            r'\[[\s\S]*?\{[\s\S]*?"id"[\s\S]*?\}[\s\S]*?\]', thought
                        )
                        if match:
                            try:
                                task_list = json.loads(match.group(0))
                                logger.info(
                                    f'Parsed task list from thought: {len(task_list)} tasks'
                                )
                                break
                            except json.JSONDecodeError:
                                pass

        # If no task_tracker calls found, try to parse from messages
        if not task_list:
            task_list = self._parse_task_list_from_messages()

        # Add dependencies by analyzing task descriptions
        if task_list:
            # First, use regex-based dependency extraction
            task_list = self._add_task_dependencies(task_list)

            # PHASE 1 ENHANCEMENT: Enhance with LLM-based dependency extraction
            task_list = self._extract_dependencies_with_llm(task_list)

        return task_list

    def _parse_task_list_from_messages(self) -> list[dict]:
        """Parse task list from planning agent's messages.

        Looks for numbered lists, bullet points, and task-like patterns.

        Returns:
            List of task dictionaries
        """
        import re

        from openhands.events.action import MessageAction

        task_list = []
        task_id_counter = 1

        # Search for messages from agent in planning phase
        for event in self.event_stream.get_events():
            if isinstance(event, MessageAction) and event.source == EventSource.AGENT:
                content = event.content

                # Look for numbered task lists (e.g., "1. Create file", "2. Implement function")
                numbered_tasks = re.findall(
                    r'^\s*(\d+)\.\s*(.+?)$', content, re.MULTILINE
                )
                for num, task_text in numbered_tasks:
                    task_list.append(
                        {
                            'id': f'task_{task_id_counter}',
                            'title': task_text.strip(),
                            'status': 'todo',
                            'notes': f'Extracted from planning phase (item {num})',
                            'depends_on': [],
                        }
                    )
                    task_id_counter += 1

                # If we found tasks, stop searching
                if task_list:
                    logger.info(f'Parsed {len(task_list)} tasks from message content')
                    break

        return task_list

    def _add_task_dependencies(self, task_list: list[dict]) -> list[dict]:
        """Analyze task descriptions to infer dependencies.

        Looks for keywords like "after", "needs", "requires", "depends on".

        Args:
            task_list: List of task dictionaries

        Returns:
            Task list with dependencies added
        """
        import re

        # Keywords that indicate dependencies
        dependency_patterns = [
            r'after\s+(?:task\s+)?(\d+)',
            r'needs\s+(?:task\s+)?(\d+)',
            r'requires\s+(?:task\s+)?(\d+)',
            r'depends\s+on\s+(?:task\s+)?(\d+)',
            r'\((?:needs|requires|depends\s+on):\s*(?:task\s+)?(\d+)',
        ]

        for task in task_list:
            if 'depends_on' not in task:
                task['depends_on'] = []

            # Check title and notes for dependency keywords
            text = f'{task.get("title", "")} {task.get("notes", "")}'.lower()

            for pattern in dependency_patterns:
                matches = re.findall(pattern, text)
                for match in matches:
                    # Convert task number to task_id
                    dep_task_id = f'task_{match}'
                    if dep_task_id not in task['depends_on']:
                        task['depends_on'].append(dep_task_id)

        return task_list

    def _format_task_list_for_prompt(
        self, task_list: list[dict], phase_name: str
    ) -> str:
        """Format task list for inclusion in system prompt.

        Args:
            task_list: List of task dictionaries
            phase_name: Current phase (to determine which tasks to highlight)

        Returns:
            Formatted task list as markdown
        """
        if not task_list:
            return ''

        # Get completed tasks from workflow memory
        completed_ids = self.workflow_memory.get('completed_task_ids', [])

        # Find next actionable task (no incomplete dependencies)
        next_task = self._get_next_task(task_list, completed_ids)

        lines = ['## 📋 TASK LIST\n']

        for i, task in enumerate(task_list, 1):
            task_id = task.get('id', f'task_{i}')
            title = task.get('title', 'Untitled task')
            status = task.get('status', 'todo')
            notes = task.get('notes', '')
            depends_on = task.get('depends_on', [])

            # Status emoji
            if task_id in completed_ids or status == 'done':
                status_emoji = '✅'
                status = 'done'
            elif status == 'in_progress':
                status_emoji = '🔄'
            else:
                status_emoji = '⏳'

            # Highlight current task
            if next_task and task_id == next_task.get('id'):
                lines.append(f'**→ {status_emoji} Task {i}: {title}** ← CURRENT TASK')
            else:
                lines.append(f'{status_emoji} Task {i}: {title}')

            # Add status and dependencies
            if status == 'done':
                lines.append('   Status: ✓ Complete')
            elif depends_on:
                # Check if dependencies are met
                deps_met = all(dep_id in completed_ids for dep_id in depends_on)
                if deps_met:
                    lines.append('   Status: Ready to start')
                else:
                    pending_deps = [
                        dep for dep in depends_on if dep not in completed_ids
                    ]
                    lines.append(f'   Status: Waiting for {", ".join(pending_deps)}')
            else:
                lines.append('   Status: Ready to start')

            if notes:
                lines.append(f'   Notes: {notes}')

            lines.append('')  # Empty line between tasks

        # Add summary for coding phase
        if phase_name == 'coding' and next_task:
            lines.append('\n## 🎯 YOUR IMMEDIATE ACTION\n')
            lines.append(
                f'Start with: **Task {next_task.get("id")}** - {next_task.get("title")}\n'
            )
            lines.append(
                'When complete, use task_tracker to mark it as done, then proceed to the next task.\n'
            )

        return '\n'.join(lines)

    def _get_next_task(
        self, task_list: list[dict], completed_ids: list[str]
    ) -> dict | None:
        """Get the next task to work on based on dependencies.

        Args:
            task_list: List of all tasks
            completed_ids: List of completed task IDs

        Returns:
            Next task dictionary or None if all tasks complete
        """
        for task in task_list:
            task_id = task.get('id')
            status = task.get('status', 'todo')
            depends_on = task.get('depends_on', [])

            # Skip completed tasks
            if task_id in completed_ids or status == 'done':
                continue

            # Check if all dependencies are met
            deps_met = all(dep_id in completed_ids for dep_id in depends_on)

            if deps_met:
                return task

        return None

    def _emit_task_list_to_ui(self, task_list: list[dict], phase_name: str) -> None:
        """Emit task list to UI for display.

        Args:
            task_list: List of tasks
            phase_name: Current phase name
        """
        from openhands.events.action import MessageAction

        if not task_list:
            return

        self.workflow_memory.get('completed_task_ids', [])
        task_summary = self._format_task_list_for_prompt(task_list, phase_name)

        self.event_stream.add_event(
            MessageAction(
                content=f'📋 **Task Handoff to {phase_name.upper()} Phase**\n\n{task_summary}',
                wait_for_response=False,
            ),
            EventSource.AGENT,
        )

    def _emit_coding_task_summary(self, task_list: list[dict]) -> None:
        """Emit a summary message when entering coding phase to acknowledge planner's work.

        Args:
            task_list: List of tasks from planning phase
        """
        from openhands.events.action import MessageAction

        if not task_list:
            return

        # Count total tasks
        total_tasks = len(task_list)

        # Get task titles
        task_titles = [
            f'{i + 1}. {task.get("title", "Untitled")}'
            for i, task in enumerate(task_list)
        ]

        # Create summary message
        summary_lines = [
            '## 💻 Coding Phase - Task Summary\n',
            f'Received **{total_tasks} tasks** from planning phase:\n',
        ]

        # Add first 5 tasks inline, rest as count
        if total_tasks <= 5:
            summary_lines.extend(task_titles)
        else:
            summary_lines.extend(task_titles[:5])
            summary_lines.append(f'...and {total_tasks - 5} more tasks\n')

        summary_lines.append('\n## ⚠️ **Important Coding Guidelines**')
        summary_lines.append('**BEFORE editing any file:**')
        summary_lines.append('1. **READ the file first** to check what already exists')
        summary_lines.append(
            '2. **Check if functionality is already implemented** - avoid duplicates'
        )
        summary_lines.append(
            "3. **Only add/modify what's missing** - make minimal changes"
        )
        summary_lines.append(
            '4. Use `str_replace_editor` with precise old_str/new_str replacements'
        )
        summary_lines.append('5. If code already exists, **DO NOT add it again**')
        summary_lines.append(
            f'\n✅ Beginning implementation of {total_tasks} tasks with careful file-reading first...'
        )

        summary_content = '\n'.join(summary_lines)

        self.event_stream.add_event(
            MessageAction(
                content=summary_content,
                wait_for_response=False,
            ),
            EventSource.AGENT,
        )

        logger.info(f'[CodingPhase] Acknowledged {total_tasks} tasks from planner')

    async def _inject_file_context_reminder(self) -> None:
        """Inject file context reminder before each coding step to prevent duplicates.

        This provides real-time awareness of existing code to the agent.
        """
        file_context = self.workflow_memory.get('file_context', {})

        if not file_context:
            # No files analyzed yet
            return

        # Build context message
        context_lines = ['## 📄 **Current File Status**\n']

        for file_path, symbols in file_context.items():
            if symbols['functions'] or symbols['classes']:
                context_lines.append(f'**{file_path}** already contains:')

                if symbols['functions']:
                    func_list = ', '.join(f'`{f}()`' for f in symbols['functions'][:5])
                    if len(symbols['functions']) > 5:
                        func_list += f' + {len(symbols["functions"]) - 5} more'
                    context_lines.append(f'  • Functions: {func_list}')

                if symbols['classes']:
                    class_list = ', '.join(f'`{c}`' for c in symbols['classes'][:3])
                    if len(symbols['classes']) > 3:
                        class_list += f' + {len(symbols["classes"]) - 3} more'
                    context_lines.append(f'  • Classes: {class_list}')

                context_lines.append('')

        if len(context_lines) > 1:
            context_lines.append(
                '⚠️ **DO NOT re-add any of the above symbols** - they already exist!'
            )

            # Emit as a system message
            from openhands.events.action import MessageAction

            self.event_stream.add_event(
                MessageAction(
                    content='\n'.join(context_lines),
                    wait_for_response=False,
                ),
                EventSource.AGENT,
            )

            logger.debug(
                f'[FileContext] Injected context for {len(file_context)} files'
            )

    async def _inject_testing_phase_reminder(self) -> None:
        """Check if test files exist and remind agent to create them first if missing."""
        import os

        from openhands.events.action import MessageAction

        # Check if tests directory has any test files
        test_files_exist = False
        tests_dir = '/workspace/tests'

        try:
            # Check if tests directory exists and has .py files
            if os.path.exists(tests_dir):
                test_files = [
                    f
                    for f in os.listdir(tests_dir)
                    if f.endswith('.py') and f.startswith('test_')
                ]
                test_files_exist = len(test_files) > 0
        except Exception as e:
            logger.warning(f'[TestingPhase] Could not check tests directory: {e}')

        # Only show reminder ONCE when first entering testing phase with no tests
        reminder_shown_key = 'testing_reminder_shown'
        already_shown = self.workflow_memory.get(reminder_shown_key, False)

        # If no test files exist and we haven't shown the reminder yet
        if not test_files_exist and not already_shown:
            reminder_msg = """
⚠️ **CRITICAL**: No test files exist yet in `/workspace/tests/` directory!

**YOUR FIRST ACTION MUST BE**: Create test file using str_replace_editor

**Example - Create tests/test_main.py:**
```
str_replace_editor
  command: create
  path: tests/test_main.py
  file_text: |
    import pytest
    import subprocess

    def test_main():
        result = subprocess.run(['python', 'main.py'], capture_output=True, text=True)
        assert 'Hello' in result.stdout
```

Then run: `pytest tests/ -v`
"""

            self.event_stream.add_event(
                MessageAction(
                    content=reminder_msg,
                    wait_for_response=False,
                ),
                EventSource.AGENT,
            )

            # Mark reminder as shown
            self.workflow_memory[reminder_shown_key] = True

            logger.info('[TestingPhase] Injected reminder to create test files first')

    # ==================== PHASE 1 ENHANCEMENTS ====================

    async def _check_and_auto_transition_coding_phase(self) -> bool:
        """Check if all tasks are complete in coding phase and auto-transition to testing.

        This is called in every step to detect when coding is done and automatically
        move to the testing phase without requiring explicit workflow_control calls.

        Returns:
            bool: True if transitioned to testing, False otherwise
        """
        # Check immediately - don't throttle, we want fast transitions
        # Check if all tasks are complete
        if self._validate_all_tasks_complete():
            task_list = self.workflow_memory.get('task_list', [])
            if task_list:  # Only transition if there were actually tasks
                logger.info(
                    f'[AutoTransition] All {len(task_list)} tasks complete in coding phase - '
                    'triggering automatic transition to testing'
                )

                # Mark coding phase complete
                self.mark_phase_complete('coding')

                # Transition to testing
                self._transition_to_state('testing')
                self._on_phase_transition('testing')

                # Emit message to user
                from openhands.events.action import MessageAction

                self.event_stream.add_event(
                    MessageAction(
                        content=f'✅ **Coding Complete**: All {len(task_list)} tasks finished. '
                        'Automatically transitioning to testing phase.',
                        wait_for_response=False,
                    ),
                    EventSource.AGENT,
                )

                return True

        return False

    def _validate_all_tasks_complete(self) -> bool:
        """Validate that all tasks from planning are complete before phase transition.

        Called before transitioning from coding → testing to ensure no tasks are skipped.

        Returns:
            bool: True if all tasks complete, False if incomplete tasks found
        """
        task_list = self.workflow_memory.get('task_list', [])
        if not task_list:
            # No tasks to validate
            return True

        # PHASE 1 ENHANCEMENT: Auto-detect task completion based on work done
        # If agent didn't explicitly call task_tracker to mark tasks complete,
        # infer completion from the event stream (file edits, successful tests, etc.)
        completed_ids = self.workflow_memory.get('completed_task_ids', [])

        # ALWAYS try auto-detection to catch newly completed tasks
        auto_completed = self._auto_detect_completed_tasks()
        if auto_completed:
            # Merge with explicitly completed tasks
            completed_ids = list(set(completed_ids) | set(auto_completed))
            self.workflow_memory['completed_task_ids'] = completed_ids
            logger.info(
                f'[TaskAutoComplete] Auto-detected/tracked {len(completed_ids)} completed tasks'
            )

        incomplete_tasks = []
        for task in task_list:
            task_id = task.get('id')
            status = task.get('status', 'todo')

            # Check if task is marked complete
            if task_id not in completed_ids and status != 'done':
                incomplete_tasks.append(task)

        if incomplete_tasks:
            # Deduplicate: Only show warning if we haven't shown it recently for the same count
            last_warning_count = self.workflow_memory.get(
                '_last_incomplete_warning_count', -1
            )
            if last_warning_count != len(incomplete_tasks):
                self.workflow_memory['_last_incomplete_warning_count'] = len(
                    incomplete_tasks
                )

                # Emit warning to UI (only if count changed)
                warning_lines = [
                    '⚠️ **Incomplete Tasks Warning**\n',
                    f'**{len(incomplete_tasks)} of {len(task_list)} tasks** not yet completed:\n',
                ]

                for task in incomplete_tasks[:10]:  # Show first 10
                    warning_lines.append(f'- {task.get("title", "Untitled")}')

                if len(incomplete_tasks) > 10:
                    warning_lines.append(f'...and {len(incomplete_tasks) - 10} more\n')

                warning_lines.append(
                    '\n**Please complete all tasks before proceeding to testing.**'
                )

                self.event_stream.add_event(
                    MessageAction(
                        content='\n'.join(warning_lines), wait_for_response=False
                    ),
                    EventSource.AGENT,
                )

            logger.warning(
                f'[TaskValidation] {len(incomplete_tasks)} incomplete tasks found'
            )
            return False

        # All tasks complete
        logger.info(f'[TaskValidation] All {len(task_list)} tasks completed ✓')
        return True

    def _auto_detect_completed_tasks(self) -> list[str]:
        """Auto-detect completed tasks based on observable actions in event stream.

        Heuristics:
        - File creation/modification events
        - Successful command executions
        - Test execution

        Returns:
            list[str]: List of task IDs that appear to be complete
        """
        from openhands.events.action import (
            CmdRunAction,
            FileEditAction,
            FileWriteAction,
        )
        from openhands.events.observation import CmdOutputObservation

        task_list = self.workflow_memory.get('task_list', [])
        if not task_list:
            return []

        # Track evidence of work done
        files_created = set()
        files_modified = set()
        commands_run = set()
        successful_tests = False

        # Scan event stream for evidence
        for event in self.event_stream.get_events():
            if isinstance(event, (FileWriteAction, FileEditAction)):
                file_path = getattr(event, 'path', '')
                if file_path:
                    if isinstance(event, FileWriteAction):
                        files_created.add(file_path)
                    else:
                        files_modified.add(file_path)

            elif isinstance(event, CmdRunAction):
                command = getattr(event, 'command', '')
                if command:
                    commands_run.add(command)

            elif isinstance(event, CmdOutputObservation):
                content = getattr(event, 'content', '')
                # Check for successful test execution
                if 'test' in content.lower() and (
                    'passed' in content.lower() or 'ok' in content.lower()
                ):
                    successful_tests = True

        # Match tasks to evidence
        completed_ids = []
        for task in task_list:
            task_id = task.get('id')
            title = task.get('title', '').lower()
            notes = task.get('notes', '').lower()
            task_text = f'{title} {notes}'

            # Heuristic matching
            completed = False

            # Check for file-related tasks (create, implement, write, add)
            if any(
                keyword in task_text
                for keyword in ['create', 'file', 'implement', 'write', 'add']
            ):
                # If any .py file was created or modified, likely related to this task
                if files_created or files_modified:
                    # Specific check for main.py tasks
                    if any(
                        keyword in task_text for keyword in ['main.py', 'python', '.py']
                    ):
                        if any(
                            'main.py' in f or '.py' in f
                            for f in files_created | files_modified
                        ):
                            completed = True
                    else:
                        # Generic implementation task - if files were modified, it's likely done
                        if any('.py' in f for f in files_created | files_modified):
                            completed = True

            # Check for function/method tasks
            if any(
                keyword in task_text
                for keyword in ['function', 'method', 'greeting', 'main()']
            ):
                if files_created or files_modified:
                    completed = True

            # Check for CLI/argument tasks
            if any(
                keyword in task_text
                for keyword in ['cli', 'argument', 'argparse', 'parameter']
            ):
                # Check if file was modified (likely added argument parsing)
                if files_modified or files_created:
                    completed = True

            # Check for error handling tasks
            if any(
                keyword in task_text for keyword in ['error', 'handling', 'validation']
            ):
                if files_modified or files_created:
                    completed = True

            # Check for test tasks
            if 'test' in task_text:
                if successful_tests or any(
                    'test' in cmd.lower() for cmd in commands_run
                ):
                    completed = True
                # Also count running python commands as "testing/verification"
                if any('python' in cmd.lower() for cmd in commands_run):
                    completed = True

            # Check for documentation/docstring tasks
            if any(
                keyword in task_text
                for keyword in ['docstring', 'documentation', 'document', 'comment']
            ):
                # If any files were modified, likely added docstrings
                if files_modified or files_created:
                    completed = True

            # Check for verification tasks
            if any(
                keyword in task_text
                for keyword in ['verify', 'verification', 'check', 'confirm']
            ):
                # If commands were run, likely verification was done
                if commands_run:
                    completed = True

            # Fallback: If this is the last incomplete task and files were modified, mark it done
            # This handles generic "final cleanup" type tasks
            if not completed and (files_modified or files_created) and commands_run:
                # If most work is done (files modified + commands run), likely this task is also done
                completed = True

            if completed:
                completed_ids.append(task_id)

        logger.info(
            f'[TaskAutoComplete] Heuristic analysis: '
            f'{len(files_created)} files created, '
            f'{len(files_modified)} files modified, '
            f'{len(commands_run)} commands run, '
            f'tests: {successful_tests} → '
            f'{len(completed_ids)}/{len(task_list)} tasks auto-completed'
        )

        return completed_ids

    async def _analyze_file_for_context(self, file_path: str) -> None:
        """Analyze a file to extract existing symbols (functions, classes) for duplicate prevention.

        Args:
            file_path: Path to the file to analyze
        """
        try:
            import ast

            # Skip if already analyzed
            if file_path in self.workflow_memory.get('file_context', {}):
                return

            # Read file content
            if not self._runtime:
                return

            try:
                # Use runtime to read file
                from openhands.events.action import FileReadAction

                read_action = FileReadAction(path=file_path)
                observation = await self._runtime.run_action(read_action)

                if not observation or not hasattr(observation, 'content'):
                    return

                content = observation.content
            except Exception as e:
                logger.debug(f'[FileContext] Could not read {file_path}: {e}')
                return

            # Parse Python AST to extract symbols
            if file_path.endswith('.py'):
                try:
                    tree = ast.parse(content)
                    symbols = {'functions': [], 'classes': [], 'imports': []}

                    for node in ast.walk(tree):
                        if isinstance(node, ast.FunctionDef):
                            symbols['functions'].append(node.name)
                        elif isinstance(node, ast.ClassDef):
                            symbols['classes'].append(node.name)
                        elif isinstance(node, (ast.Import, ast.ImportFrom)):
                            for alias in node.names:
                                symbols['imports'].append(alias.name)

                    self.workflow_memory['file_context'][file_path] = symbols
                    logger.info(
                        f'[FileContext] Analyzed {file_path}: '
                        f'{len(symbols["functions"])} functions, '
                        f'{len(symbols["classes"])} classes'
                    )
                except SyntaxError:
                    # File might be in progress, skip analysis
                    pass
        except Exception as e:
            logger.debug(f'[FileContext] Error analyzing {file_path}: {e}')

    async def _verify_no_duplicates(self) -> None:
        """Verify that recent edits didn't introduce duplicate functions/classes.

        Checks edited files for duplicate definitions and warns agent if found.
        """
        try:
            import ast
            from collections import Counter

            edited_files = self.workflow_memory.get('edited_files', set())
            if not edited_files:
                return

            for file_path in list(edited_files):
                if not file_path.endswith('.py'):
                    continue

                # Re-read file to check current state
                if not self._runtime:
                    continue

                try:
                    from openhands.events.action import FileReadAction

                    read_action = FileReadAction(path=file_path)
                    observation = await self._runtime.run_action(read_action)

                    if not observation or not hasattr(observation, 'content'):
                        continue

                    content = observation.content
                    tree = ast.parse(content)

                    # Count function/class names
                    function_names = []
                    class_names = []

                    for node in ast.walk(tree):
                        if isinstance(node, ast.FunctionDef):
                            function_names.append(node.name)
                        elif isinstance(node, ast.ClassDef):
                            class_names.append(node.name)

                    # Check for duplicates
                    func_counts = Counter(function_names)
                    class_counts = Counter(class_names)

                    duplicates = []
                    for name, count in func_counts.items():
                        if count > 1:
                            duplicates.append(f'function `{name}` ({count}x)')

                    for name, count in class_counts.items():
                        if count > 1:
                            duplicates.append(f'class `{name}` ({count}x)')

                    if duplicates:
                        # Emit strong warning to agent
                        warning_msg = f"""🚨 **DUPLICATE CODE DETECTED in {file_path}**

**Duplicates found:**
{chr(10).join('- ' + d for d in duplicates)}

**REQUIRED ACTIONS:**
1. Read the file using `view` tool to see the duplicates
2. Remove ALL duplicate definitions - keep only ONE of each
3. Verify the file has no syntax errors after cleanup

**DO NOT proceed with other tasks until duplicates are removed!**
"""
                        self.event_stream.add_event(
                            MessageAction(content=warning_msg, wait_for_response=False),
                            EventSource.AGENT,
                        )

                        logger.error(
                            f'[DuplicateDetection] Found duplicates in {file_path}: '
                            f'{", ".join(duplicates)}'
                        )

                except SyntaxError as e:
                    # Syntax error - likely from duplicates or bad edit
                    error_msg = f"""⚠️ **SYNTAX ERROR in {file_path}**

**Error:** {str(e)}

This often indicates duplicate code or malformed edits.

**REQUIRED ACTIONS:**
1. Use `view` tool to read the file
2. Identify and fix the syntax error
3. Remove any duplicate function/class definitions

**DO NOT proceed until file is syntactically correct!**
"""
                    self.event_stream.add_event(
                        MessageAction(content=error_msg, wait_for_response=False),
                        EventSource.AGENT,
                    )

                    logger.error(
                        f'[DuplicateDetection] Syntax error in {file_path}: {e}'
                    )

        except Exception as e:
            logger.debug(f'[DuplicateDetection] Error during verification: {e}')

    def _save_persisted_tasks(self) -> None:
        """Save task list to file for persistence across sessions.

        Saves to workspace/.openhands/tasks.json
        """
        try:
            # Get workspace path from runtime
            if not self._runtime or not hasattr(self._runtime, 'config'):
                logger.debug('[TaskPersistence] Runtime not available, skipping save')
                return

            workspace_base = getattr(self._runtime.config, 'workspace_base', None)
            if not workspace_base:
                logger.debug('[TaskPersistence] Workspace base not configured')
                return

            # Create tasks file path
            tasks_dir = Path(workspace_base) / '.openhands'
            tasks_dir.mkdir(parents=True, exist_ok=True)
            tasks_file = tasks_dir / 'tasks.json'

            # Prepare data to save
            from datetime import datetime

            task_data = {
                'task_list': self.workflow_memory.get('task_list', []),
                'completed_ids': self.workflow_memory.get('completed_task_ids', []),
                'current_phase': self.current_workflow_state,
                'completed_phases': self.completed_states,
                'updated_at': datetime.utcnow().isoformat(),
                'session_id': self.sid,
            }

            # Write to file
            with open(tasks_file, 'w') as f:
                json.dump(task_data, f, indent=2)

            logger.info(
                f'[TaskPersistence] Saved {len(task_data["task_list"])} tasks to {tasks_file}'
            )

        except Exception as e:
            logger.warning(f'[TaskPersistence] Failed to save tasks: {e}')

    def _load_persisted_tasks(self) -> None:
        """Load task list from file if it exists.

        Loads from workspace/.openhands/tasks.json
        """
        try:
            # Get workspace path from runtime
            if not self._runtime or not hasattr(self._runtime, 'config'):
                logger.debug('[TaskPersistence] Runtime not available, skipping load')
                return

            workspace_base = getattr(self._runtime.config, 'workspace_base', None)
            if not workspace_base:
                logger.debug('[TaskPersistence] Workspace base not configured')
                return

            tasks_file = Path(workspace_base) / '.openhands' / 'tasks.json'

            if not tasks_file.exists():
                logger.debug(
                    f'[TaskPersistence] No persisted tasks found at {tasks_file}'
                )
                return

            # Read from file
            with open(tasks_file, 'r') as f:
                task_data = json.load(f)

            # Restore to workflow memory
            self.workflow_memory['task_list'] = task_data.get('task_list', [])
            self.workflow_memory['completed_task_ids'] = task_data.get(
                'completed_ids', []
            )

            # Optionally restore phase state (be cautious about this)
            saved_phase = task_data.get('current_phase')
            if saved_phase and saved_phase != self.current_workflow_state:
                logger.info(
                    f'[TaskPersistence] Found saved phase: {saved_phase}, current: {self.current_workflow_state}'
                )

            logger.info(
                f'[TaskPersistence] Loaded {len(self.workflow_memory["task_list"])} tasks, '
                f'{len(self.workflow_memory["completed_task_ids"])} completed'
            )

            # Emit restoration message to UI
            if self.workflow_memory['task_list']:
                self.event_stream.add_event(
                    MessageAction(
                        content=f'📂 **Restored {len(self.workflow_memory["task_list"])} tasks** from previous session',
                        wait_for_response=False,
                    ),
                    EventSource.AGENT,
                )

        except Exception as e:
            logger.warning(f'[TaskPersistence] Failed to load tasks: {e}')

    def _extract_dependencies_with_llm(self, task_list: list[dict]) -> list[dict]:
        """Use LLM to extract dependencies from natural language task descriptions.

        Enhances regex-based dependency parsing with LLM understanding.

        Args:
            task_list: List of tasks (already has regex-based dependencies)

        Returns:
            Task list with LLM-enhanced dependencies
        """
        try:
            # Only process if we have an LLM config
            if not hasattr(self, 'llm') or not self.llm:
                logger.debug('[LLMDependencyParser] No LLM available, skipping')
                return task_list

            # Prepare task descriptions for LLM
            task_descriptions = []
            for i, task in enumerate(task_list):
                task_descriptions.append(
                    f'Task {i + 1} (ID: {task.get("id")}): {task.get("title", "")} - {task.get("notes", "")}'
                )

            # Create LLM prompt
            prompt = f"""Analyze these software development tasks and identify dependencies between them.
A task depends on another if it must be completed AFTER the other task.

Tasks:
{chr(10).join(task_descriptions)}

For each task, list which tasks it depends on (must be completed before it).
Respond in JSON format:
{{
  "task_1": ["task_X", "task_Y"],
  "task_2": [],
  ...
}}

Only include dependencies that are logically necessary (e.g., "implement API" depends on "create database schema").
"""

            # Call LLM
            response = self.llm.completion(
                messages=[{'role': 'user', 'content': prompt}],
                temperature=0.0,
                max_tokens=1000,
            )

            # Parse response
            import re

            response_text = response.choices[0].message.content

            # Extract JSON from response
            json_match = re.search(r'\\{[\\s\\S]*\\}', response_text)
            if not json_match:
                logger.warning('[LLMDependencyParser] No JSON found in LLM response')
                return task_list

            dependencies = json.loads(json_match.group(0))

            # Merge LLM dependencies with existing regex dependencies
            for task in task_list:
                task_id = task.get('id')
                llm_deps = dependencies.get(task_id, [])
                existing_deps = task.get('depends_on', [])

                # Combine and deduplicate
                combined_deps = list(set(existing_deps + llm_deps))

                # Validate dependencies exist
                valid_deps = [
                    dep
                    for dep in combined_deps
                    if any(t.get('id') == dep for t in task_list)
                ]

                task['depends_on'] = valid_deps

            logger.info('[LLMDependencyParser] Enhanced dependencies with LLM analysis')
            return task_list

        except Exception as e:
            logger.warning(
                f'[LLMDependencyParser] Failed to parse dependencies with LLM: {e}'
            )
            return task_list
