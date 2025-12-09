"""
Simplified reflection module integration tests for StateGraph (AAIW-43 Phase 4).

Focus on testing the StateGraph integration points, not internal module behavior.
"""

import unittest
from unittest.mock import Mock, AsyncMock, MagicMock
from typing import Dict, Any

from openhands.controller.state.langgraph_state import AgentGraphState
from openhands.controller.stategraph_controller import (
    reflection_node,
)
from openhands.core.schema import AgentState
from openhands.events.observation import ReflectionObservation


class TestReflectionIntegration(unittest.IsolatedAsyncioTestCase):
    """Test ReflectionModule integration with StateGraph."""
    
    async def test_reflection_without_module_returns_action(self):
        """Test reflection node without module routes to action."""
        state: AgentGraphState = {
            'iteration': 5,
            'agent_state': AgentState.RUNNING,
            'reflection_count': 0,
        }
        
        # Execute without context
        update = await reflection_node(state, None)
        
        # Should route to action as fallback
        self.assertEqual(update['next_node'], 'action')
        self.assertFalse(update['reflection_needed'])
        self.assertEqual(update['reflection_count'], 1)
        
    async def test_reflection_with_module_no_reflection_needed(self):
        """Test reflection node when module says no reflection needed."""
        # Setup mocks
        mock_reflection = Mock()
        mock_reflection.analyze_failure = Mock(return_value=None)  # No failure
        
        context = {
            'reflection_module': mock_reflection,
            'state': Mock(),
        }
        
        state: AgentGraphState = {
            'iteration': 5,
            'agent_state': AgentState.RUNNING,
            'reflection_count': 0,
            'events': [],
        }
        
        # Execute reflection
        update = await reflection_node(state, context)
        
        # Should route to router when no reflection needed
        self.assertEqual(update['next_node'], 'router')
        self.assertFalse(update['reflection_needed'])
        
    async def test_reflection_with_failure_analysis(self):
        """Test reflection node with failure analysis and reflection."""
        # Setup complete mock chain
        mock_failure = Mock()
        mock_failure.severity = 'HIGH'
        
        mock_critique = Mock()
        mock_critique.root_cause = "Test failure"
        mock_critique.__str__ = Mock(return_value="Test critique")
        
        mock_strategy = Mock()
        
        mock_reflection = Mock()
        mock_reflection.analyze_failure = Mock(return_value=mock_failure)
        mock_reflection.should_reflect = Mock(return_value=True)  # NOT async
        mock_reflection.generate_self_critique = AsyncMock(return_value=mock_critique)
        mock_reflection.adjust_strategy = Mock(return_value=mock_strategy)  # NOT async
        mock_reflection.increment_reflection_count = Mock()
        mock_reflection.get_reflection_count = Mock(return_value=1)
        
        context = {
            'reflection_module': mock_reflection,
            'state': Mock(),
        }
        
        state: AgentGraphState = {
            'iteration': 5,
            'agent_state': AgentState.RUNNING,
            'reflection_count': 0,
            'events': [],
        }
        
        # Execute reflection
        update = await reflection_node(state, context)
        
        # Should complete reflection and route to router
        self.assertEqual(update['next_node'], 'router')
        self.assertFalse(update['reflection_needed'])
        self.assertEqual(update['reflection_count'], 1)
        mock_reflection.generate_self_critique.assert_called_once()
        mock_reflection.adjust_strategy.assert_called_once()


if __name__ == '__main__':
    unittest.main()
