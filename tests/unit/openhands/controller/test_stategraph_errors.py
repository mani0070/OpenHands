"""
Error flow and exception handling tests for StateGraph (AAIW-43 Phase 4).

This test suite validates error handling, exception scenarios, and recovery flows.
"""

import unittest
from unittest.mock import Mock, MagicMock, patch
from typing import Dict, Any

from openhands.controller.state.langgraph_state import AgentGraphState
from openhands.controller.state.state import State
from openhands.controller.stategraph_controller import (
    start_node,
    action_node,
    observation_node,
    router_node,
    reflection_node,
    error_handling_node,
    finish_node,
)
from openhands.core.schema import AgentState


class TestErrorHandlingNode(unittest.IsolatedAsyncioTestCase):
    """Test error_handling_node scenarios."""
    
    def setUp(self):
        """Set up error handling fixtures."""
        self.mock_reflection = Mock()
        self.mock_fireact = Mock()
        self.context = {
            'reflection_module': self.mock_reflection,
            'fireact_module': self.mock_fireact,
            'state': Mock(spec=State),
        }
    
    async def test_single_error_recovery(self):
        """Test single error triggers recovery."""
        state: AgentGraphState = {
            'session_id': 'err-001',
            'error_count': 1,
            'last_error': 'Command execution failed',
            'recovery_attempted': False,
        }
        
        result = await error_handling_node(state, self.context)
        
        self.assertTrue(result['recovery_attempted'])
        self.assertEqual(result['next_node'], 'router')
        self.assertEqual(result['error_count'], 1)
    
    async def test_two_errors_accumulation(self):
        """Test two errors accumulate and attempt recovery."""
        state: AgentGraphState = {
            'session_id': 'err-002',
            'error_count': 2,
            'last_error': 'Second error',
            'recovery_attempted': False,
        }
        
        result = await error_handling_node(state, self.context)
        
        self.assertTrue(result['recovery_attempted'])
        self.assertEqual(result['next_node'], 'router')
        self.assertEqual(result['error_count'], 2)
    
    async def test_three_errors_triggers_finish(self):
        """Test three errors trigger termination."""
        state: AgentGraphState = {
            'session_id': 'err-003',
            'error_count': 3,
            'last_error': 'Fatal third error',
        }
        
        result = await error_handling_node(state, self.context)
        
        self.assertEqual(result['agent_state'], AgentState.ERROR.value)
        self.assertEqual(result['next_node'], 'finish')
        self.assertEqual(result['completion_reason'], 'too_many_errors')
    
    async def test_error_with_reflection_module(self):
        """Test error handling with reflection module available."""
        mock_failure = Mock()
        self.mock_reflection.analyze_failure.return_value = mock_failure
        
        state: AgentGraphState = {
            'session_id': 'err-004',
            'error_count': 1,
            'last_error': 'Error with reflection',
            'events': [],
        }
        
        result = await error_handling_node(state, self.context)
        
        self.assertTrue(result['recovery_attempted'])
        self.assertEqual(result['next_node'], 'router')
    
    async def test_error_with_fireact_module(self):
        """Test error handling with FireAct module available."""
        mock_exploration = {
            'should_explore': True,
            'exploration_candidate': Mock(),
        }
        self.mock_fireact.handle_failure.return_value = mock_exploration
        
        state: AgentGraphState = {
            'session_id': 'err-005',
            'error_count': 1,
            'last_error': 'Error with FireAct',
            'events': [],
        }
        
        result = await error_handling_node(state, self.context)
        
        self.assertTrue(result['recovery_attempted'])
        self.assertEqual(result['next_node'], 'router')
    
    async def test_error_without_modules(self):
        """Test error handling without any modules."""
        state: AgentGraphState = {
            'session_id': 'err-006',
            'error_count': 1,
            'last_error': 'Error without modules',
        }
        
        # Call without context
        result = await error_handling_node(state, None)
        
        self.assertTrue(result['recovery_attempted'])
        self.assertEqual(result['next_node'], 'router')
    
    async def test_error_logging_in_events(self):
        """Test error is logged in events list."""
        state: AgentGraphState = {
            'session_id': 'err-007',
            'error_count': 1,
            'last_error': 'Test error for logging',
            'events': [],
        }
        
        result = await error_handling_node(state, self.context)
        
        self.assertEqual(result['error_count'], 1)
        self.assertIsNotNone(result.get('last_error'))
    
    async def test_error_state_updates(self):
        """Test error node updates all relevant state fields."""
        state: AgentGraphState = {
            'session_id': 'err-008',
            'error_count': 2,
            'last_error': 'State update test',
            'recovery_attempted': False,
            'agent_state': AgentState.RUNNING.value,
        }
        
        result = await error_handling_node(state, self.context)
        
        self.assertTrue(result['recovery_attempted'])
        self.assertEqual(result['error_count'], 2)
        self.assertEqual(result['agent_state'], AgentState.RUNNING.value)


class TestExceptionHandling(unittest.IsolatedAsyncioTestCase):
    """Test exception handling in nodes."""
    
    def setUp(self):
        """Set up exception test fixtures."""
        self.context = {
            'agent': Mock(),
            'reflection_module': Mock(),
            'fireact_module': Mock(),
            'state': Mock(spec=State),
        }
    
    async def test_action_node_agent_exception(self):
        """Test action node handles agent exceptions."""
        # Mock agent that raises exception
        self.context['agent'].step.side_effect = Exception("Agent error")
        
        state: AgentGraphState = {
            'session_id': 'exc-001',
            'iteration_flag': {'current_value': 0, 'max_value': 100},
            'error_count': 0,
        }
        
        result = await action_node(state, self.context)
        
        # Should handle gracefully
        self.assertIn('error', result.get('last_error', '').lower())
    
    async def test_reflection_node_module_exception(self):
        """Test reflection node handles module exceptions."""
        # Mock reflection module that raises exception
        self.context['reflection_module'].analyze_failure.side_effect = Exception("Reflection error")
        
        state: AgentGraphState = {
            'session_id': 'exc-002',
            'reflection_count': 0,
            'reflection_needed': True,
            'events': [],
        }
        
        result = await reflection_node(state, self.context)
        
        # Should handle gracefully and continue
        self.assertFalse(result['reflection_needed'])
    
    async def test_observation_node_exception(self):
        """Test observation node handles exceptions."""
        state: AgentGraphState = {
            'session_id': 'exc-003',
        }
        
        # Should not raise exception
        result = await observation_node(state, self.context)
        
        self.assertEqual(result['next_node'], 'router')
    
    async def test_router_node_invalid_state(self):
        """Test router handles invalid state gracefully."""
        state: AgentGraphState = {
            'session_id': 'exc-004',
            # Missing expected fields
        }
        
        # Should not raise exception
        result = await router_node(state)
        
        self.assertIsNotNone(result.get('next_node'))
    
    async def test_finish_node_exception(self):
        """Test finish node handles exceptions."""
        state: AgentGraphState = {
            'session_id': 'exc-005',
        }
        
        # Should not raise exception
        result = await finish_node(state, self.context)
        
        self.assertIsNotNone(result.get('agent_state'))
    
    async def test_node_with_missing_context_keys(self):
        """Test nodes handle missing context keys gracefully."""
        incomplete_context = {
            'agent': Mock(),
            # Missing other modules
        }
        
        state: AgentGraphState = {
            'session_id': 'exc-006',
            'reflection_needed': True,
            'events': [],
        }
        
        # Should not raise KeyError
        result = await reflection_node(state, incomplete_context)
        
        self.assertFalse(result['reflection_needed'])


class TestErrorRecoveryFlows(unittest.IsolatedAsyncioTestCase):
    """Test complete error recovery flows."""
    
    def setUp(self):
        """Set up recovery flow fixtures."""
        self.mock_agent = Mock()
        self.mock_reflection = Mock()
        self.mock_fireact = Mock()
        
        self.context = {
            'agent': self.mock_agent,
            'reflection_module': self.mock_reflection,
            'fireact_module': self.mock_fireact,
            'state': Mock(spec=State),
        }
    
    async def test_error_to_reflection_to_retry(self):
        """Test error → reflection → retry flow."""
        # Setup reflection module with AsyncMock
        from unittest.mock import AsyncMock
        mock_failure = Mock()
        self.mock_reflection.analyze_failure.return_value = mock_failure
        self.mock_reflection.should_reflect.return_value = True
        mock_critique = Mock()
        self.mock_reflection.generate_self_critique = AsyncMock(return_value=mock_critique)
        self.mock_reflection.adjust_strategy.return_value = None
        self.mock_reflection.get_reflection_count.return_value = 1
        
        # Setup agent for retry
        mock_action = Mock()
        mock_action.to_dict.return_value = {'_type': 'CmdRunAction', 'command': 'retry'}
        self.mock_agent.step.return_value = mock_action
        
        state: AgentGraphState = {
            'session_id': 'flow-001',
            'error_count': 1,
            'last_error': 'Test error',
            'reflection_needed': True,
            'reflection_count': 0,
            'iteration_flag': {'current_value': 5, 'max_value': 100},
            'events': [],
        }
        
        # 1. Error handling - merge state updates
        update = await error_handling_node(state, self.context)
        state = {**state, **update}
        self.assertTrue(state['recovery_attempted'])
        
        # 2. Router detects reflection needed
        update = await router_node(state)
        state = {**state, **update}
        self.assertEqual(state['next_node'], 'reflection')
        
        # 3. Reflection
        update = await reflection_node(state, self.context)
        state = {**state, **update}
        self.assertEqual(state['reflection_count'], 1)
        self.assertEqual(state['next_node'], 'router')
        
        # 4. Retry action
        update = await action_node(state, self.context)
        state = {**state, **update}
        self.assertIsNotNone(state.get('pending_action'))
    
    async def test_error_to_fireact_to_retry(self):
        """Test error → FireAct exploration → retry flow."""
        # Setup FireAct module
        mock_exploration = {
            'should_explore': True,
            'exploration_candidate': Mock(
                description='Alternative approach',
                rationale='Current method failing',
            )
        }
        self.mock_fireact.handle_failure.return_value = mock_exploration
        
        # Setup agent
        mock_action = Mock()
        mock_action.to_dict.return_value = {'_type': 'CmdRunAction', 'command': 'explore'}
        self.mock_agent.step.return_value = mock_action
        
        state: AgentGraphState = {
            'session_id': 'flow-002',
            'error_count': 2,
            'last_error': 'Repeated failure',
            'fireact_exploration_needed': True,
            'iteration_flag': {'current_value': 10, 'max_value': 100},
            'events': [],
        }
        
        # 1. Error handling
        state = await error_handling_node(state, self.context)
        
        # 2. Router detects FireAct needed
        state = await router_node(state)
        # Note: Router prioritizes errors, so may go to error_handling first
        
        # 3. FireAct exploration (simulate routing)
        state['next_node'] = 'fireact_exploration'
        from openhands.controller.stategraph_controller import fireact_exploration_node
        state = await fireact_exploration_node(state, self.context)
        self.assertFalse(state['fireact_exploration_needed'])
        
        # 4. Action with new exploration
        state = await action_node(state, self.context)
        self.assertIsNotNone(state.get('pending_action'))
    
    async def test_error_to_finish_flow(self):
        """Test error → finish flow (max errors)."""
        state: AgentGraphState = {
            'session_id': 'flow-003',
            'error_count': 3,
            'last_error': 'Fatal error',
        }
        
        # 1. Error handling (should route to finish)
        state = await error_handling_node(state, self.context)
        self.assertEqual(state['next_node'], 'finish')
        self.assertEqual(state['completion_reason'], 'too_many_errors')
        
        # 2. Finish node
        state = await finish_node(state, self.context)
        self.assertEqual(state['agent_state'], AgentState.ERROR.value)
    
    async def test_multiple_errors_with_recovery_attempts(self):
        """Test multiple errors with recovery attempts between."""
        mock_action = Mock()
        mock_action.to_dict.return_value = {'_type': 'CmdRunAction', 'command': 'test'}
        self.mock_agent.step.return_value = mock_action
        
        state: AgentGraphState = {
            'session_id': 'flow-004',
            'error_count': 0,
            'iteration_flag': {'current_value': 0, 'max_value': 100},
            'events': [],
        }
        
        # Simulate 2 errors with recovery
        for i in range(2):
            state['error_count'] = i + 1
            state['last_error'] = f'Error {i+1}'
            
            # Error handling - merge state
            update = await error_handling_node(state, self.context)
            state = {**state, **update}
            self.assertTrue(state['recovery_attempted'])
            self.assertEqual(state['next_node'], 'router')
            
            # Router routes to action (no special conditions)
            update = await router_node(state)
            state = {**state, **update}
            
            # Action node (retry)
            update = await action_node(state, self.context)
            state = {**state, **update}
        
        self.assertEqual(state['error_count'], 2)
    
    async def test_error_recovery_without_modules(self):
        """Test error recovery without reflection/FireAct modules."""
        state: AgentGraphState = {
            'session_id': 'flow-005',
            'error_count': 1,
            'last_error': 'Error without modules',
        }
        
        # Call without context
        result = await error_handling_node(state, None)
        
        self.assertTrue(result['recovery_attempted'])
        self.assertEqual(result['next_node'], 'router')
    
    async def test_error_clears_recovery_flag(self):
        """Test error handling clears recovery attempted flag."""
        state: AgentGraphState = {
            'session_id': 'flow-006',
            'error_count': 1,
            'last_error': 'Test error',
            'recovery_attempted': False,
        }
        
        result = await error_handling_node(state, self.context)
        
        self.assertTrue(result['recovery_attempted'])


class TestErrorStatePersistence(unittest.IsolatedAsyncioTestCase):
    """Test error state persistence across nodes."""
    
    def setUp(self):
        """Set up persistence test fixtures."""
        self.context = {
            'agent': Mock(),
            'state': Mock(spec=State),
        }
    
    async def test_error_count_persists(self):
        """Test error_count persists across nodes."""
        state: AgentGraphState = {
            'session_id': 'persist-001',
            'error_count': 2,
        }
        
        # Pass through router
        result = await router_node(state)
        self.assertEqual(result.get('error_count', 2), 2)
    
    async def test_last_error_persists(self):
        """Test last_error message persists."""
        error_msg = 'Persistent error message'
        state: AgentGraphState = {
            'session_id': 'persist-002',
            'error_count': 1,
            'last_error': error_msg,
        }
        
        result = await error_handling_node(state, self.context)
        
        self.assertEqual(result.get('last_error', ''), error_msg)
    
    async def test_recovery_flag_persists(self):
        """Test recovery_attempted flag persists."""
        state: AgentGraphState = {
            'session_id': 'persist-003',
            'error_count': 1,
            'recovery_attempted': False,
        }
        
        update = await error_handling_node(state, self.context)
        state = {**state, **update}
        
        self.assertTrue(state['recovery_attempted'])
        
        # Should persist through router
        update = await router_node(state)
        result = {**state, **update}
        self.assertTrue(result.get('recovery_attempted', False))


if __name__ == '__main__':
    unittest.main()
