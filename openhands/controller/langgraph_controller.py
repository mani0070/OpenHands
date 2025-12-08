"""Simplified LangGraph Controller - Option A Implementation

This controller extends AgentController and uses workflow state management
while delegating execution to standard agent instances.
"""

from __future__ import annotations

import yaml
from typing import Any, Dict, Optional

from openhands.controller.agent_controller import AgentController
from openhands.controller.agent import Agent
from openhands.core.config import AgentConfig, LLMConfig
from openhands.events import EventStream
from openhands.server.services.conversation_stats import ConversationStats
from openhands.storage.files import FileStore
from openhands.core.schema.agent import AgentState
from openhands.events.event import Event, EventSource
from openhands.events.action import MessageAction
from openhands.core.logger import openhands_logger as logger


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
        # Initialize parent AgentController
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

        # Load workflow configuration
        self.workflow_path = workflow_path
        self.workflow_config = self._load_workflow_config()
        
        # Workflow state tracking
        self.current_workflow_state = self.workflow_config.get('workflow', {}).get('start', 'planning')
        self.completed_states = []
        self.workflow_memory = {}
        
        logger.info(f"LangGraph controller initialized with workflow: {workflow_path}")
        logger.info(f"Starting workflow state: {self.current_workflow_state}")
        
        # Emit workflow initialization message to UI
        from openhands.events.action import MessageAction
        workflow_name = self.workflow_config.get('name', 'SDLC Workflow')
        self.event_stream.add_event(
            MessageAction(
                content=f"📋 **{workflow_name} Activated**\n\nStarting in **{self.current_workflow_state}** phase.\n\nWorkflow phases: planning → coding → testing → review → deployment",
                wait_for_response=False
            ),
            EventSource.AGENT
        )

    def _load_workflow_config(self) -> Dict[str, Any]:
        """Load workflow configuration from YAML file."""
        try:
            with open(self.workflow_path, 'r') as f:
                config = yaml.safe_load(f)
                logger.info(f"Loaded workflow config: {config.get('name', 'Unknown')}")
                return config
        except Exception as e:
            logger.error(f"Failed to load workflow config: {e}")
            return {}

    def _get_current_state_config(self) -> Dict[str, Any]:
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
                return f"\n\n**Current Workflow State:** {self.current_workflow_state}\n**Your Role:** {role}\n"
        
        return f"\n\n**Current Workflow State:** {self.current_workflow_state}\n"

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
                    logger.info(f"Workflow completed at state: {self.current_workflow_state}")
                    # Emit workflow completion message
                    from openhands.events.action import MessageAction
                    self.event_stream.add_event(
                        MessageAction(
                            content=f"🎉 **Workflow Complete!**\n\nSDLC workflow finished at: **{self.current_workflow_state}**\n\nCompleted phases: {' → '.join(self.completed_states)}",
                            wait_for_response=False
                        ),
                        EventSource.AGENT
                    )
                    self.state.agent_state = AgentState.FINISHED
                    return False
                else:
                    logger.info(f"Transitioning from {self.current_workflow_state} to {next_state}")
                    
                    # Emit workflow transition message to UI
                    from openhands.events.action import MessageAction
                    state_emoji = {
                        'planning': '📋',
                        'coding': '💻', 
                        'testing': '🧪',
                        'review': '👀',
                        'deployment': '🚀'
                    }
                    emoji = state_emoji.get(next_state, '▶️')
                    
                    self.event_stream.add_event(
                        MessageAction(
                            content=f"{emoji} **SDLC Phase Transition**: {self.current_workflow_state} → **{next_state}**",
                            wait_for_response=False
                        ),
                        EventSource.AGENT
                    )
                    
                    self.completed_states.append(self.current_workflow_state)
                    self.current_workflow_state = next_state
                    return True
        
        # No transition condition met - stay in current state
        return False

    def _evaluate_transition_condition(self, condition: Optional[str]) -> bool:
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

    def mark_phase_complete(self, phase: str) -> None:
        """Mark a workflow phase as complete.
        
        Args:
            phase: Name of the phase to mark complete
        """
        completion_key = f"{phase}_complete"
        self.workflow_memory[completion_key] = True
        logger.info(f"Marked phase complete: {phase}")
        
        # Try to transition after marking complete
        if self._transition_to_next_state():
            self.state.agent_state = AgentState.RUNNING
            logger.info(f"Transitioned to: {self.current_workflow_state}")

    async def _on_event(self, event: Event) -> None:
        """Override parent's event handler to inject workflow context."""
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
            logger.info(f"Processing message in workflow state: {self.current_workflow_state}")
        
        # Call parent's event handler
        await super()._on_event(event)

    def get_agent_state(self) -> AgentState:
        """Get current agent state."""
        return self.state.agent_state
