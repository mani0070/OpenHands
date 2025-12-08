"""
LangGraph POC Module

A minimal proof-of-concept implementation demonstrating LangGraph integration
with OpenHands' existing tool system (BashTool, EditFileTool, BrowserTool).

This module provides:
- Simple agent state management
- Tool adapters for existing OpenHands actions
- Minimal graph construction (agent → tools → conditional routing)
- Direct integration with runtime execution

Usage:
    from openhands.controller.langgraph_poc import LangGraphPOCController
    
    controller = LangGraphPOCController(runtime=runtime, llm=llm)
    result = controller.run_task("Create a file named hello.py")
"""

from openhands.controller.langgraph_poc.controller import LangGraphPOCController
from openhands.controller.langgraph_poc.state import AgentState

__all__ = ['LangGraphPOCController', 'AgentState']
