"""
State Management for LangGraph POC

Defines the minimal state schema needed for agent reasoning and tool execution.
"""

from typing import Annotated, TypedDict
from langchain_core.messages import BaseMessage
from langgraph.graph.message import add_messages


class AgentState(TypedDict):
    """State schema for the LangGraph POC agent.
    
    Attributes:
        messages: Conversation history including agent thoughts and tool results.
                  Uses add_messages reducer to append new messages.
        task: The original task/instruction given to the agent.
        completed: Whether the task has been successfully completed.
        error: Any error message if task execution failed.
    """
    messages: Annotated[list[BaseMessage], add_messages]
    task: str
    completed: bool
    error: str | None
