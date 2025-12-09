"""
Simplified FireAct module integration tests for StateGraph (AAIW-43 Phase 4).

Focus on testing the StateGraph integration points, not internal module behavior.
"""

import unittest
from unittest.mock import Mock, AsyncMock
from typing import Dict, Any

from openhands.controller.state.langgraph_state import AgentGraphState
from openhands.controller.stategraph_controller import (
    fireact_exploration_node,
)
from openhands.core.schema import AgentState


class TestFireActIntegration(unittest.IsolatedAsyncioTestCase):
    """Test FireActModule integration with StateGraph."""
    
    async def test_fireact_without_module_returns_action(self):
        """Test FireAct node without module routes to action."""
        state: AgentGraphState = {
            'iteration': 7,
            'agent_state': AgentState.RUNNING,
            'should_explore': True,
            'exploration_count': 0,
        }
        
        # Execute without context
        update = await fireact_exploration_node(state, None)
        
        # Should route to action as fallback
        self.assertEqual(update['next_node'], 'action')
        self.assertFalse(update['fireact_exploration_needed'])
        
    async def test_fireact_with_module_no_exploration_needed(self):
        """Test FireAct node when module says no exploration needed."""
        # Setup mocks
        mock_fireact = Mock()
        mock_fireact.handle_failure = AsyncMock(return_value=None)  # No exploration
        
        context = {
            'fireact_module': mock_fireact,
            'state': Mock(),
        }
        
        state: AgentGraphState = {
            'iteration': 8,
            'agent_state': AgentState.RUNNING,
            'should_explore': True,
            'exploration_count': 0,
            'events': [],
        }
        
        # Execute exploration
        update = await fireact_exploration_node(state, context)
        
        # Should route to router when no exploration needed
        self.assertEqual(update['next_node'], 'router')
        self.assertFalse(update['fireact_exploration_needed'])
        
    async def test_fireact_with_exploration_candidate(self):
        """Test FireAct node with exploration candidate."""
        # Setup mocks
        mock_candidate = {
            'type': 'alternative_approach',
            'priority': 5,
            'action_suggestion': 'try different method',
        }
        
        mock_result = {
            'should_explore': True,
            'exploration_candidate': mock_candidate,
        }
        
        mock_fireact = Mock()
        mock_fireact.handle_failure = AsyncMock(return_value=mock_result)
        
        context = {
            'fireact_module': mock_fireact,
            'state': Mock(),
        }
        
        state: AgentGraphState = {
            'iteration': 10,
            'agent_state': AgentState.RUNNING,
            'should_explore': True,
            'exploration_count': 1,
            'events': [],
        }
        
        # Execute exploration
        update = await fireact_exploration_node(state, context)
        
        # Should generate exploration and route to router
        self.assertEqual(update['next_node'], 'router')
        self.assertFalse(update['fireact_exploration_needed'])
        self.assertIn('current_fireact_candidate', update)
        self.assertEqual(update['current_fireact_action'], 'try different method')
        mock_fireact.handle_failure.assert_called_once()


if __name__ == '__main__':
    unittest.main()
