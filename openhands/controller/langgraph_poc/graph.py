"""
Graph Construction for LangGraph POC

Builds the minimal LangGraph workflow:
    agent_node → tool_node → conditional_edge
               ↑__________________|
"""

from typing import TYPE_CHECKING

from langgraph.graph import END, StateGraph
from openhands.core.logger import openhands_logger as logger

from openhands.controller.langgraph_poc.nodes import (
    create_agent_node,
    create_tool_node,
    should_continue,
)
from openhands.controller.langgraph_poc.state import AgentState
from openhands.controller.langgraph_poc.tools import OpenHandsToolAdapter

if TYPE_CHECKING:
    from langchain_core.language_models import BaseChatModel
    from openhands.runtime.base import Runtime


def build_langgraph_poc(runtime: 'Runtime', llm: 'BaseChatModel'):
    """Build the LangGraph POC workflow.
    
    Creates a minimal graph with:
    - Agent node: Decides what to do next
    - Tool node: Executes tools
    - Conditional routing: Determines flow based on state
    
    Args:
        runtime: OpenHands runtime for executing actions.
        llm: Language model for agent reasoning.
        
    Returns:
        Compiled LangGraph workflow.
    """
    logger.info('[build_langgraph_poc] Building LangGraph POC workflow')
    
    # Create tool adapter and get tools
    tool_adapter = OpenHandsToolAdapter(runtime)
    tools = tool_adapter.get_tools()
    logger.info(f'[build_langgraph_poc] Created {len(tools)} tools')
    
    # Bind tools to LLM
    llm_with_tools = llm.bind_tools(tools)
    logger.info('[build_langgraph_poc] Bound tools to LLM')
    
    # Create nodes
    agent_node = create_agent_node(llm_with_tools)
    tool_node = create_tool_node(tools)
    logger.info('[build_langgraph_poc] Created agent and tool nodes')
    
    # Build graph
    workflow = StateGraph(AgentState)
    
    # Add nodes
    workflow.add_node('agent', agent_node)
    workflow.add_node('tools', tool_node)
    logger.info('[build_langgraph_poc] Added nodes to graph')
    
    # Set entry point
    workflow.set_entry_point('agent')
    logger.info('[build_langgraph_poc] Set entry point to agent')
    
    # Add edges
    # After tools execute, always go back to agent
    workflow.add_edge('tools', 'agent')
    logger.info('[build_langgraph_poc] Added edge: tools -> agent')
    
    # After agent, use conditional routing
    workflow.add_conditional_edges(
        'agent',
        should_continue,
        {
            'tools': 'tools',
            'agent': 'agent',
            'end': END
        }
    )
    logger.info('[build_langgraph_poc] Added conditional edges from agent')
    
    # Compile graph
    app = workflow.compile()
    logger.info('[build_langgraph_poc] Graph compiled successfully')
    
    return app
