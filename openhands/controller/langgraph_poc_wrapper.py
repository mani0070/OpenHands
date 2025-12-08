"""
AgentController wrapper for LangGraph POC

This wrapper allows the LangGraph POC to be used through the OpenHands UI
by making it compatible with the AgentController interface.
"""

from openhands.controller.agent_controller import AgentController
from openhands.controller.agent import Agent
from openhands.core.config import AgentConfig, LLMConfig
from openhands.events import EventStream
from openhands.events.action import MessageAction
from openhands.events.event import EventSource
from openhands.server.services.conversation_stats import ConversationStats
from openhands.storage.files import FileStore
from openhands.core.logger import openhands_logger as logger
from openhands.core.schema import AgentState


class LangGraphPOCWrapper(AgentController):
    """Wrapper that makes LangGraph POC compatible with AgentController interface.
    
    This wrapper delegates to the parent AgentController for most functionality,
    but can intercept and route specific tasks to the LangGraph POC controller
    when appropriate.
    
    Usage:
        # In agent_session.py, use this instead of AgentController
        controller = LangGraphPOCWrapper(
            agent=agent,
            sid=sid,
            event_stream=event_stream,
            # ... other params ...
        )
    """
    
    def __init__(
        self,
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
        """Initialize the LangGraph POC wrapper.
        
        Args:
            All args are passed to parent AgentController.
        """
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
        
        # LangGraph POC controller (lazy initialized)
        self.langgraph_poc = None
        self.use_langgraph_for_current_task = False
        
        logger.info("LangGraph POC Wrapper initialized")
        
        # Send notification to UI
        self.event_stream.add_event(
            MessageAction(
                content="🧪 **LangGraph POC Mode Active**\n\nThis session is using the experimental LangGraph controller for task execution.",
                wait_for_response=False
            ),
            EventSource.AGENT
        )
    
    def _init_langgraph_poc(self):
        """Lazy initialization of LangGraph POC controller."""
        if self.langgraph_poc is None and self.runtime:
            from openhands.controller.langgraph_poc import LangGraphPOCController
            
            self.langgraph_poc = LangGraphPOCController(
                runtime=self.runtime,
                llm=self.agent.llm
            )
            logger.info("LangGraph POC controller initialized")
            
            # Notify UI
            self.event_stream.add_event(
                MessageAction(
                    content="✅ LangGraph POC controller ready",
                    wait_for_response=False
                ),
                EventSource.AGENT
            )
    
    def _should_use_langgraph(self, task: str) -> bool:
        """Determine if a task should be routed to LangGraph POC.
        
        For now, route tasks that mention:
        - File creation/editing
        - Simple bash commands
        - Single-step tasks
        
        Args:
            task: The task description.
            
        Returns:
            True if task should use LangGraph POC.
        """
        task_lower = task.lower()
        
        # Tasks suitable for LangGraph POC
        langgraph_keywords = [
            'create a file',
            'create file',
            'write a file',
            'make a file',
            'edit file',
            'hello.py',
            'hello world',
        ]
        
        return any(keyword in task_lower for keyword in langgraph_keywords)
    
    async def _step(self) -> None:
        """Override step to optionally route to LangGraph POC.
        
        This method checks if the current task should be handled by
        LangGraph POC or the standard AgentController.
        """
        # Check if we have a user message to process
        if self.state.agent_state == AgentState.RUNNING:
            # Get the latest message
            history = self.state.history
            if history:
                latest_event = history[-1]
                
                # If it's a user message, check if we should use LangGraph
                if isinstance(latest_event, MessageAction) and latest_event.source == EventSource.USER:
                    task = latest_event.content
                    
                    if self._should_use_langgraph(task):
                        logger.info(f"Routing task to LangGraph POC: {task}")
                        self.use_langgraph_for_current_task = True
                        
                        # Initialize LangGraph POC if needed
                        self._init_langgraph_poc()
                        
                        # Execute via LangGraph POC
                        if self.langgraph_poc:
                            try:
                                # Notify UI
                                self.event_stream.add_event(
                                    MessageAction(
                                        content=f"🤖 Executing via LangGraph POC...\n\nTask: {task}",
                                        wait_for_response=False
                                    ),
                                    EventSource.AGENT
                                )
                                
                                # Run task through LangGraph
                                result = self.langgraph_poc.run_task(task, max_iterations=15)
                                
                                # Report results
                                if result.get('completed'):
                                    self.event_stream.add_event(
                                        MessageAction(
                                            content="✅ Task completed successfully via LangGraph POC!",
                                            wait_for_response=False
                                        ),
                                        EventSource.AGENT
                                    )
                                    
                                    # Set state to awaiting input
                                    self.state.agent_state = AgentState.AWAITING_USER_INPUT
                                else:
                                    error_msg = result.get('error', 'Unknown error')
                                    self.event_stream.add_event(
                                        MessageAction(
                                            content=f"⚠️ Task did not complete. Error: {error_msg}",
                                            wait_for_response=False
                                        ),
                                        EventSource.AGENT
                                    )
                                    
                                self.use_langgraph_for_current_task = False
                                return
                                
                            except Exception as e:
                                logger.error(f"LangGraph POC execution failed: {e}", exc_info=True)
                                self.event_stream.add_event(
                                    MessageAction(
                                        content=f"❌ LangGraph POC error: {str(e)}. Falling back to standard controller.",
                                        wait_for_response=False
                                    ),
                                    EventSource.AGENT
                                )
                                self.use_langgraph_for_current_task = False
        
        # Default: use parent AgentController
        await super()._step()
