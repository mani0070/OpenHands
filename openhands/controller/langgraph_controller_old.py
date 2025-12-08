"""Simplified LangGraph Controller - Option A Implementation

This controller extends AgentController and uses workflow state management
while delegating execution to standard agent instances.
"""

from __future__ import annotations

import yaml
from typing import Any, Dict, Optional

from openhands.controller.agent_controller import AgentController
from openhands.controller.agent import Agent
from openhands.core.config import AgentConfig, LLMConfig, OpenHandsConfig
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
                    self.state.agent_state = AgentState.FINISHED
                    return False
                else:
                    logger.info(f"Transitioning from {self.current_workflow_state} to {next_state}")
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
        
        # Simple condition evaluation based on completed states
        # In a full implementation, this would analyze task completion, test results, etc.
        
        if condition == 'requirements_complete':
            return 'planning' in self.completed_states
        elif condition == 'implementation_complete':
            return 'coding' in self.completed_states
        elif condition == 'tests_pass':
            # Check if testing was successful
            return 'testing' in self.completed_states
        elif condition == 'approved':
            return 'review' in self.completed_states
        elif condition == 'deployed':
            return 'deployment' in self.completed_states
        elif condition == 'needs_clarification' or condition == 'blocker':
            # These trigger human input - for now, return False
            return False
        
        # Default: condition met if we have any progress
        return len(self.completed_states) > 0

    async def _on_event(self, event: Event) -> None:
        """Override parent's event handler to inject workflow context."""
        # If it's a user message, add workflow context
        if isinstance(event, MessageAction) and event.source == EventSource.USER:
            # Inject workflow role prompt into the message
            role_prompt = self._get_current_role_prompt()
            event.content = role_prompt + event.content
            logger.info(f"Processing message in workflow state: {self.current_workflow_state}")
        
        # Call parent's event handler
        await super()._on_event(event)
        
        # After parent processes the event, check for state transition
        if self.state.agent_state in [AgentState.AWAITING_USER_INPUT, AgentState.FINISHED]:
            # Try to transition to next state
            if self._transition_to_next_state():
                # If we transitioned, set state back to RUNNING for next phase
                self.state.agent_state = AgentState.RUNNING
                logger.info(f"Now in workflow state: {self.current_workflow_state}")

    def get_agent_state(self) -> AgentState:
        """Get current agent state."""
        return self.state.agent_state
