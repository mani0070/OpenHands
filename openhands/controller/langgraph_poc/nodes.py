"""
Graph Nodes for LangGraph POC

Implements the agent and tool execution nodes for the LangGraph workflow.
"""

from typing import TYPE_CHECKING

from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from langgraph.prebuilt import ToolNode

from openhands.controller.langgraph_poc.state import AgentState
from openhands.core.logger import openhands_logger as logger

if TYPE_CHECKING:
    from langchain_core.language_models import BaseChatModel


def create_agent_node(llm_with_tools: 'BaseChatModel'):
    """Create the agent node that decides what actions to take.

    Args:
        llm_with_tools: LLM instance bound with available tools.

    Returns:
        Agent node function.
    """

    def agent_node(state: AgentState) -> dict:
        """Agent reasoning node - decides what to do next.

        Analyzes the current state and decides whether to:
        - Call a tool to make progress on the task
        - Mark the task as complete
        - Report an error

        Args:
            state: Current agent state.

        Returns:
            Updated state with new messages.
        """
        logger.info('[agent_node] Agent reasoning started')
        logger.debug(f'[agent_node] Current task: {state["task"]}')
        logger.debug(f'[agent_node] Message count: {len(state["messages"])}')

        try:
            # Build context for the agent
            messages = state['messages']

            # If this is the first call, add the task as a human message
            if not messages or not any(isinstance(m, HumanMessage) for m in messages):
                messages = [
                    HumanMessage(
                        content=f'Task: {state["task"]}\n\nPlease complete this task using the available tools.'
                    )
                ]

            # Call LLM to get next action
            logger.info('[agent_node] Calling LLM for next action')
            response = llm_with_tools.invoke(messages)
            logger.info(f'[agent_node] LLM response received: {type(response)}')

            # Check if agent wants to use tools
            if hasattr(response, 'tool_calls') and response.tool_calls:
                logger.info(
                    f'[agent_node] Agent requested {len(response.tool_calls)} tool call(s)'
                )
                for tool_call in response.tool_calls:
                    logger.info(
                        f'[agent_node] Tool: {tool_call.get("name", "unknown")}'
                    )
            else:
                logger.info('[agent_node] Agent did not request tool calls')

            return {'messages': [response]}

        except Exception as e:
            error_msg = f'Agent node error: {str(e)}'
            logger.error(f'[agent_node] {error_msg}', exc_info=True)
            return {
                'messages': [AIMessage(content=f'Error in agent reasoning: {str(e)}')],
                'error': error_msg,
            }

    return agent_node


def create_tool_node(tools: list):
    """Create the tool execution node.

    Args:
        tools: List of LangGraph tools.

    Returns:
        Tool node instance.
    """
    logger.info(f'[create_tool_node] Creating tool node with {len(tools)} tools')
    return ToolNode(tools)


def should_continue(state: AgentState) -> str:
    """Determine the next step in the workflow.

    Routing logic:
    - If there's an error, end the workflow
    - If task is marked complete, end the workflow
    - If the last message has tool calls, execute tools
    - Otherwise, continue to agent for next decision

    Args:
        state: Current agent state.

    Returns:
        Next node name: "tools", "agent", or "end".
    """
    messages = state['messages']
    last_message = messages[-1] if messages else None

    logger.info('[should_continue] Evaluating routing decision')
    logger.debug(f'[should_continue] Last message type: {type(last_message)}')

    # Check for errors
    if state.get('error'):
        logger.info('[should_continue] Error detected, ending workflow')
        return 'end'

    # Check if task is complete
    if state.get('completed'):
        logger.info('[should_continue] Task marked complete, ending workflow')
        return 'end'

    # Check if agent wants to call tools
    if isinstance(last_message, AIMessage):
        if hasattr(last_message, 'tool_calls') and last_message.tool_calls:
            logger.info('[should_continue] Tool calls requested, routing to tools')
            return 'tools'

        # Check message content for completion indicators
        if last_message.content:
            content_lower = last_message.content.lower()
            if any(
                phrase in content_lower
                for phrase in [
                    'task complete',
                    'task is complete',
                    'successfully completed',
                ]
            ):
                logger.info(
                    '[should_continue] Task completion detected in message, ending workflow'
                )
                return 'end'

    # Check if we have tool results - continue to agent for next decision
    if isinstance(last_message, ToolMessage):
        logger.info('[should_continue] Tool results available, routing to agent')
        return 'agent'

    # Default: continue to agent
    logger.info('[should_continue] Default routing to agent')
    return 'agent'
