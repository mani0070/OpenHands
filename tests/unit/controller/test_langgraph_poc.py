"""
Unit tests for LangGraph POC components
"""

import pytest
from unittest.mock import MagicMock, Mock, patch

from openhands.controller.langgraph_poc.state import AgentState
from openhands.controller.langgraph_poc.tools import OpenHandsToolAdapter
from openhands.events.action import CmdRunAction, FileWriteAction
from openhands.events.observation import CmdOutputObservation, FileReadObservation


class TestOpenHandsToolAdapter:
    """Test the tool adapter."""
    
    def test_adapter_initialization(self):
        """Test adapter can be initialized with runtime."""
        mock_runtime = MagicMock()
        adapter = OpenHandsToolAdapter(mock_runtime)
        assert adapter.runtime == mock_runtime
    
    def test_get_tools_returns_list(self):
        """Test get_tools returns a list of tools."""
        mock_runtime = MagicMock()
        adapter = OpenHandsToolAdapter(mock_runtime)
        tools = adapter.get_tools()
        
        assert isinstance(tools, list)
        assert len(tools) == 3  # bash, file_write, browse
    
    def test_bash_tool_execution(self):
        """Test bash tool executes command correctly."""
        mock_runtime = MagicMock()
        mock_obs = CmdOutputObservation(
            content='hello world',
            command='echo "hello world"',
            exit_code=0
        )
        mock_runtime.run_action.return_value = mock_obs
        
        adapter = OpenHandsToolAdapter(mock_runtime)
        tools = adapter.get_tools()
        bash_tool = tools[0]
        
        # Execute the tool
        result = bash_tool.invoke({'command': 'echo "hello world"'})
        
        assert 'Exit Code: 0' in result
        assert 'hello world' in result
        mock_runtime.run_action.assert_called_once()
    
    def test_file_write_tool_execution(self):
        """Test file write tool creates files correctly."""
        mock_runtime = MagicMock()
        mock_obs = FileReadObservation(
            content='test content',
            path='test.txt'
        )
        mock_runtime.run_action.return_value = mock_obs
        
        adapter = OpenHandsToolAdapter(mock_runtime)
        tools = adapter.get_tools()
        file_write_tool = tools[1]
        
        # Execute the tool
        result = file_write_tool.invoke({
            'path': 'test.txt',
            'content': 'test content'
        })
        
        assert 'test.txt' in result
        mock_runtime.run_action.assert_called_once()
        
        # Verify the action was FileWriteAction
        call_args = mock_runtime.run_action.call_args
        action = call_args[0][0]
        assert isinstance(action, FileWriteAction)
        assert action.path == 'test.txt'
        assert action.content == 'test content'


class TestAgentState:
    """Test the agent state schema."""
    
    def test_state_structure(self):
        """Test state has required fields."""
        state: AgentState = {
            'messages': [],
            'task': 'test task',
            'completed': False,
            'error': None
        }
        
        assert 'messages' in state
        assert 'task' in state
        assert 'completed' in state
        assert 'error' in state
    
    def test_state_can_be_updated(self):
        """Test state can be modified."""
        state: AgentState = {
            'messages': [],
            'task': 'test task',
            'completed': False,
            'error': None
        }
        
        state['completed'] = True
        state['error'] = 'test error'
        
        assert state['completed'] is True
        assert state['error'] == 'test error'


@pytest.mark.asyncio
async def test_controller_initialization():
    """Test controller can be initialized."""
    from openhands.controller.langgraph_poc import LangGraphPOCController
    
    mock_runtime = MagicMock()
    mock_llm = MagicMock()
    
    # Mock the bind_tools method
    mock_llm.bind_tools = MagicMock(return_value=mock_llm)
    
    controller = LangGraphPOCController(runtime=mock_runtime, llm=mock_llm)
    
    assert controller.runtime == mock_runtime
    assert controller.llm == mock_llm
    assert controller.graph is not None
