"""
LangGraph POC Controller

Main controller class that orchestrates the LangGraph POC workflow.
"""

from typing import TYPE_CHECKING

from openhands.core.logger import openhands_logger as logger
from openhands.controller.langgraph_poc.graph import build_langgraph_poc
from openhands.controller.langgraph_poc.state import AgentState

if TYPE_CHECKING:
    from langchain_core.language_models import BaseChatModel
    from openhands.runtime.base import Runtime


class LangGraphPOCController:
    """Controller for the LangGraph POC implementation.
    
    Provides a simple interface to run tasks using the LangGraph workflow
    with OpenHands tools.
    """

    def __init__(self, runtime: 'Runtime', llm: 'BaseChatModel'):
        """Initialize the LangGraph POC controller.
        
        Args:
            runtime: OpenHands runtime for executing actions.
            llm: Language model for agent reasoning.
        """
        logger.info('[LangGraphPOCController] Initializing controller')
        self.runtime = runtime
        self.llm = llm
        self.graph = build_langgraph_poc(runtime, llm)
        logger.info('[LangGraphPOCController] Controller initialized successfully')

    def run_task(self, task: str, max_iterations: int = 10) -> dict:
        """Run a task using the LangGraph workflow.
        
        Args:
            task: The task description/instruction.
            max_iterations: Maximum number of agent iterations (default: 10).
            
        Returns:
            Final state dictionary containing:
                - messages: Full conversation history
                - task: Original task
                - completed: Whether task was completed
                - error: Any error message
        """
        logger.info(f'[LangGraphPOCController] Running task: {task}')
        logger.info(f'[LangGraphPOCController] Max iterations: {max_iterations}')
        
        # Initialize state
        initial_state: AgentState = {
            'messages': [],
            'task': task,
            'completed': False,
            'error': None
        }
        
        try:
            # Run the graph with recursion limit
            logger.info('[LangGraphPOCController] Starting graph execution')
            final_state = self.graph.invoke(
                initial_state,
                config={'recursion_limit': max_iterations}
            )
            logger.info('[LangGraphPOCController] Graph execution completed')
            
            # Log summary
            logger.info(f'[LangGraphPOCController] Task: {task}')
            logger.info(f'[LangGraphPOCController] Completed: {final_state.get("completed", False)}')
            logger.info(f'[LangGraphPOCController] Messages: {len(final_state.get("messages", []))}')
            if final_state.get('error'):
                logger.error(f'[LangGraphPOCController] Error: {final_state["error"]}')
            
            return final_state
            
        except Exception as e:
            error_msg = f"Failed to run task: {str(e)}"
            logger.error(f'[LangGraphPOCController] {error_msg}', exc_info=True)
            return {
                'messages': initial_state['messages'],
                'task': task,
                'completed': False,
                'error': error_msg
            }

    def run_task_stream(self, task: str, max_iterations: int = 10):
        """Run a task with streaming output.
        
        Args:
            task: The task description/instruction.
            max_iterations: Maximum number of agent iterations.
            
        Yields:
            State updates as the workflow progresses.
        """
        logger.info(f'[LangGraphPOCController] Running task with streaming: {task}')
        
        # Initialize state
        initial_state: AgentState = {
            'messages': [],
            'task': task,
            'completed': False,
            'error': None
        }
        
        try:
            # Stream the graph execution
            for state_update in self.graph.stream(
                initial_state,
                config={'recursion_limit': max_iterations}
            ):
                logger.debug(f'[LangGraphPOCController] Stream update: {list(state_update.keys())}')
                yield state_update
                
        except Exception as e:
            error_msg = f"Failed to stream task: {str(e)}"
            logger.error(f'[LangGraphPOCController] {error_msg}', exc_info=True)
            yield {
                'error': {
                    'messages': initial_state['messages'],
                    'task': task,
                    'completed': False,
                    'error': error_msg
                }
            }
