"""
Simplified security module integration tests for StateGraph (AAIW-43 Phase 4).

Focus on testing the StateGraph integration points, not internal module behavior.
"""

import unittest
from unittest.mock import Mock, AsyncMock
from typing import Dict, Any

from openhands.controller.state.langgraph_state import AgentGraphState
from openhands.controller.stategraph_controller import (
    security_check_node,
)
from openhands.core.schema import AgentState
from openhands.events.action import CmdRunAction


class TestSecurityIntegration(unittest.IsolatedAsyncioTestCase):
    """Test SecurityAnalyzer integration with StateGraph."""
    
    async def test_security_without_module_returns_router(self):
        """Test security node without module routes to router."""
        mock_action = Mock(spec=CmdRunAction)
        mock_action.command = "some command"
        
        state: AgentGraphState = {
            'iteration': 4,
            'agent_state': AgentState.RUNNING,
            'pending_action': mock_action,
            'needs_security_check': True,
        }
        
        # Execute without context
        update = await security_check_node(state, None)
        
        # Should route to router as fallback
        self.assertEqual(update['next_node'], 'router')
        self.assertFalse(update['security_risk_detected'])
        
    async def test_security_with_module_no_pending_action(self):
        """Test security node when no pending action."""
        # Setup mocks
        mock_security = Mock()
        
        context = {
            'security_analyzer': mock_security,
        }
        
        state: AgentGraphState = {
            'iteration': 5,
            'agent_state': AgentState.RUNNING,
            'needs_security_check': True,
        }
        
        # Execute security check
        update = await security_check_node(state, context)
        
        # Should route to router
        self.assertEqual(update['next_node'], 'router')
        self.assertFalse(update['security_risk_detected'])
        
    async def test_security_with_pending_action(self):
        """Test security node with pending action."""
        # Setup mocks
        mock_action = Mock(spec=CmdRunAction)
        mock_action.command = "ls -la"
        
        mock_security = Mock()
        
        context = {
            'security_analyzer': mock_security,
        }
        
        state: AgentGraphState = {
            'iteration': 6,
            'agent_state': AgentState.RUNNING,
            'pending_action': mock_action,
            'needs_security_check': True,
        }
        
        # Execute security check
        update = await security_check_node(state, context)
        
        # Should complete check and route to router
        self.assertEqual(update['next_node'], 'router')
        self.assertFalse(update['security_risk_detected'])
        self.assertEqual(update['security_risk_level'], 'NONE')


if __name__ == '__main__':
    unittest.main()
