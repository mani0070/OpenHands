"""
Edge case tests for StateGraph controller.

Tests boundary values, invalid inputs, race conditions, and null/empty handling.
"""

import asyncio
import sys
import unittest
from typing import Any
from unittest.mock import AsyncMock, Mock

import pytest

from openhands.controller.state.langgraph_state import AgentGraphState
from openhands.controller.stategraph_controller import (
    action_node,
    create_agent_state_graph,
    budget_check_node,
    error_handling_node,
    iteration_check_node,
    observation_node,
    router_node,
)
from openhands.core.logger import openhands_logger as logger
from openhands.events.action import MessageAction, NullAction
from openhands.events.observation import ErrorObservation, NullObservation


class TestStateGraphEdgeCases(unittest.IsolatedAsyncioTestCase):
    """Edge case tests for StateGraph execution."""

    def setUp(self):
        """Set up test fixtures."""
        self.maxDiff = None

    # ==================== State Boundary Tests ====================

    async def test_empty_state_minimal_fields(self):
        """Test execution with minimal required state fields."""
        # Minimal valid state
        state: AgentGraphState = {
            'iteration': 0,
            'max_iterations': 1,
            'confirmation_mode': False,
            'agent_stuck_in_loop': False,
            'budget_control': {'total_budget_used': 0.0, 'budget_limit': 100.0},
            'error_count': 0,
            'last_error': None,
            'in_error_recovery': False,
            'next_node': 'start',
            'history': [],
            'delegate_level': 0,
            'is_delegated': False,
            'delegate_states': [],
            'latest_action': None,
            'latest_observation': None,
            'pending_action': None,
            'reflection_count': 0,
            'last_reflection_critique': None,
            'stuck_detection_count': 0,
            'fireact_exploration_count': 0,
            'security_risk_level': 0,
            'trajectory_id': None,
            'agent_ref': None,
            'runtime_ref': None,
        }
        
        graph = create_agent_state_graph()
        compiled_graph = graph
        
        # Should execute without errors
        result = await compiled_graph.ainvoke(state)
        self.assertIsNotNone(result)
        self.assertIn('iteration', result)

    async def test_none_values_in_optional_fields(self):
        """Test that None values in optional fields are handled."""
        state: AgentGraphState = {
            'iteration': 0,
            'max_iterations': 1,
            'confirmation_mode': False,
            'agent_stuck_in_loop': False,
            'budget_control': {'total_budget_used': 0.0, 'budget_limit': 100.0},
            'error_count': 0,
            'last_error': None,  # Explicitly None
            'in_error_recovery': False,
            'next_node': 'start',
            'history': [],
            'delegate_level': 0,
            'is_delegated': False,
            'delegate_states': [],
            'latest_action': None,  # Explicitly None
            'latest_observation': None,  # Explicitly None
            'pending_action': None,  # Explicitly None
            'reflection_count': 0,
            'last_reflection_critique': None,  # Explicitly None
            'stuck_detection_count': 0,
            'fireact_exploration_count': 0,
            'security_risk_level': 0,
            'trajectory_id': None,  # Explicitly None
            'agent_ref': None,  # Explicitly None
            'runtime_ref': None,  # Explicitly None
        }
        
        graph = create_agent_state_graph()
        compiled_graph = graph
        
        # Should handle None values gracefully
        result = await compiled_graph.ainvoke(state)
        self.assertIsNotNone(result)

    async def test_state_with_max_values(self):
        """Test state with maximum boundary values."""
        state: AgentGraphState = {
            'iteration': 999,
            'max_iterations': 1000,
            'confirmation_mode': False,
            'agent_stuck_in_loop': False,
            'budget_control': {
                'total_budget_used': 99999.99,
                'budget_limit': 100000.0
            },
            'error_count': 2,  # Just under max (3)
            'last_error': 'Max boundary error',
            'in_error_recovery': False,
            'next_node': 'start',
            'history': [],
            'delegate_level': 0,
            'is_delegated': False,
            'delegate_states': [],
            'latest_action': None,
            'latest_observation': None,
            'pending_action': None,
            'reflection_count': 4,  # Just under max (5)
            'last_reflection_critique': 'Max boundary critique',
            'stuck_detection_count': 99,
            'fireact_exploration_count': 99,
            'security_risk_level': 10,
            'trajectory_id': 'max_values_test',
            'agent_ref': None,
            'runtime_ref': None,
        }
        
        graph = create_agent_state_graph()
        compiled_graph = graph
        
        # Should handle max values correctly
        result = await compiled_graph.ainvoke(state)
        self.assertIsNotNone(result)
        # Should terminate due to max iterations
        self.assertEqual(result['iteration'], 1000)

    async def test_zero_values_handling(self):
        """Test handling of zero values in numeric fields."""
        state: AgentGraphState = {
            'iteration': 0,
            'max_iterations': 0,  # Zero max iterations
            'confirmation_mode': False,
            'agent_stuck_in_loop': False,
            'budget_control': {
                'total_budget_used': 0.0,
                'budget_limit': 0.0  # Zero budget
            },
            'error_count': 0,
            'last_error': None,
            'in_error_recovery': False,
            'next_node': 'start',
            'history': [],
            'delegate_level': 0,
            'is_delegated': False,
            'delegate_states': [],
            'latest_action': None,
            'latest_observation': None,
            'pending_action': None,
            'reflection_count': 0,
            'last_reflection_critique': None,
            'stuck_detection_count': 0,
            'fireact_exploration_count': 0,
            'security_risk_level': 0,
            'trajectory_id': None,
            'agent_ref': None,
            'runtime_ref': None,
        }
        
        # Budget check should handle zero budget
        # Use budget_check_node directly
        result = await budget_check_node(state, None)
        
        # Should route to finish when budget exceeded
        self.assertEqual(result['next_node'], 'finish')

    async def test_negative_values_handling(self):
        """Test handling of negative values (should not occur but test robustness)."""
        state: AgentGraphState = {
            'iteration': 0,
            'max_iterations': 1,
            'confirmation_mode': False,
            'agent_stuck_in_loop': False,
            'budget_control': {
                'total_budget_used': -10.0,  # Negative (shouldn't happen)
                'budget_limit': 100.0
            },
            'error_count': 0,
            'last_error': None,
            'in_error_recovery': False,
            'next_node': 'start',
            'history': [],
            'delegate_level': 0,
            'is_delegated': False,
            'delegate_states': [],
            'latest_action': None,
            'latest_observation': None,
            'pending_action': None,
            'reflection_count': 0,
            'last_reflection_critique': None,
            'stuck_detection_count': 0,
            'fireact_exploration_count': 0,
            'security_risk_level': 0,
            'trajectory_id': None,
            'agent_ref': None,
            'runtime_ref': None,
        }
        
        # Should handle gracefully
        # Use budget_check_node directly
        result = await budget_check_node(state, None)
        
        # Negative budget should still allow continuation
        self.assertEqual(result['next_node'], 'iteration_check')

    # ==================== Invalid Input Tests ====================

    async def test_invalid_next_node_value(self):
        """Test handling of invalid next_node value."""
        state: AgentGraphState = {
            'iteration': 0,
            'max_iterations': 1,
            'confirmation_mode': False,
            'agent_stuck_in_loop': False,
            'budget_control': {'total_budget_used': 0.0, 'budget_limit': 100.0},
            'error_count': 0,
            'last_error': None,
            'in_error_recovery': False,
            'next_node': 'invalid_node_name',  # Invalid node
            'history': [],
            'delegate_level': 0,
            'is_delegated': False,
            'delegate_states': [],
            'latest_action': None,
            'latest_observation': None,
            'pending_action': None,
            'reflection_count': 0,
            'last_reflection_critique': None,
            'stuck_detection_count': 0,
            'fireact_exploration_count': 0,
            'security_risk_level': 0,
            'trajectory_id': None,
            'agent_ref': None,
            'runtime_ref': None,
        }
        
        graph = create_agent_state_graph()
        compiled_graph = graph
        
        # LangGraph should handle invalid node routing
        # (will raise error or use default routing)
        with self.assertRaises(Exception):
            await compiled_graph.ainvoke(state)

    async def test_action_node_without_agent(self):
        """Test action node behavior without agent reference."""
        # Use action_node directly
        
        state: AgentGraphState = {
            'iteration': 1,
            'max_iterations': 10,
            'confirmation_mode': False,
            'agent_stuck_in_loop': False,
            'budget_control': {'total_budget_used': 0.0, 'budget_limit': 100.0},
            'error_count': 0,
            'last_error': None,
            'in_error_recovery': False,
            'next_node': 'action',
            'history': [],
            'delegate_level': 0,
            'is_delegated': False,
            'delegate_states': [],
            'latest_action': None,
            'latest_observation': None,
            'pending_action': None,
            'reflection_count': 0,
            'last_reflection_critique': None,
            'stuck_detection_count': 0,
            'fireact_exploration_count': 0,
            'security_risk_level': 0,
            'trajectory_id': None,
            'agent_ref': None,  # No agent
            'runtime_ref': None,
        }
        
        # Should handle missing agent gracefully
        result = await action_node(state, None)
        
        # Should generate NullAction when agent missing
        self.assertEqual(result['next_node'], 'observation')
        self.assertIsInstance(result['latest_action'], NullAction)

    async def test_observation_node_with_invalid_observation(self):
        """Test observation node with malformed observation."""
        # Use observation_node directly
        
        # Create observation with unusual content
        invalid_obs = NullObservation('')
        invalid_obs.content = None  # Set content to None
        
        state: AgentGraphState = {
            'iteration': 1,
            'max_iterations': 10,
            'confirmation_mode': False,
            'agent_stuck_in_loop': False,
            'budget_control': {'total_budget_used': 0.0, 'budget_limit': 100.0},
            'error_count': 0,
            'last_error': None,
            'in_error_recovery': False,
            'next_node': 'observation',
            'history': [],
            'delegate_level': 0,
            'is_delegated': False,
            'delegate_states': [],
            'latest_action': MessageAction(content='test'),
            'latest_observation': invalid_obs,
            'pending_action': None,
            'reflection_count': 0,
            'last_reflection_critique': None,
            'stuck_detection_count': 0,
            'fireact_exploration_count': 0,
            'security_risk_level': 0,
            'trajectory_id': None,
            'agent_ref': None,
            'runtime_ref': None,
        }
        
        # Should handle invalid observation
        result = await observation_node(state, None)
        self.assertEqual(result['next_node'], 'router')

    async def test_router_without_latest_action_observation(self):
        """Test router node without latest action/observation."""
        # Use router_node directly
        
        state: AgentGraphState = {
            'iteration': 1,
            'max_iterations': 10,
            'confirmation_mode': False,
            'agent_stuck_in_loop': False,
            'budget_control': {'total_budget_used': 0.0, 'budget_limit': 100.0},
            'error_count': 0,
            'last_error': None,
            'in_error_recovery': False,
            'next_node': 'router',
            'history': [],
            'delegate_level': 0,
            'is_delegated': False,
            'delegate_states': [],
            'latest_action': None,  # No action
            'latest_observation': None,  # No observation
            'pending_action': None,
            'reflection_count': 0,
            'last_reflection_critique': None,
            'stuck_detection_count': 0,
            'fireact_exploration_count': 0,
            'security_risk_level': 0,
            'trajectory_id': None,
            'agent_ref': None,
            'runtime_ref': None,
        }
        
        # Should handle missing action/observation
        result = await router_node(state, None)
        
        # Should route to action as default
        self.assertEqual(result['next_node'], 'action')

    # ==================== Null/Empty Handling ====================

    async def test_empty_history_list(self):
        """Test operations with empty history."""
        state: AgentGraphState = {
            'iteration': 0,
            'max_iterations': 1,
            'confirmation_mode': False,
            'agent_stuck_in_loop': False,
            'budget_control': {'total_budget_used': 0.0, 'budget_limit': 100.0},
            'error_count': 0,
            'last_error': None,
            'in_error_recovery': False,
            'next_node': 'start',
            'history': [],  # Empty history
            'delegate_level': 0,
            'is_delegated': False,
            'delegate_states': [],
            'latest_action': None,
            'latest_observation': None,
            'pending_action': None,
            'reflection_count': 0,
            'last_reflection_critique': None,
            'stuck_detection_count': 0,
            'fireact_exploration_count': 0,
            'security_risk_level': 0,
            'trajectory_id': None,
            'agent_ref': None,
            'runtime_ref': None,
        }
        
        graph = create_agent_state_graph()
        compiled_graph = graph
        
        # Should work with empty history
        result = await compiled_graph.ainvoke(state)
        self.assertIsNotNone(result)
        self.assertIsInstance(result['history'], list)

    async def test_empty_delegate_states(self):
        """Test with empty delegate states list."""
        state: AgentGraphState = {
            'iteration': 0,
            'max_iterations': 1,
            'confirmation_mode': False,
            'agent_stuck_in_loop': False,
            'budget_control': {'total_budget_used': 0.0, 'budget_limit': 100.0},
            'error_count': 0,
            'last_error': None,
            'in_error_recovery': False,
            'next_node': 'start',
            'history': [],
            'delegate_level': 0,
            'is_delegated': False,
            'delegate_states': [],  # Empty delegation
            'latest_action': None,
            'latest_observation': None,
            'pending_action': None,
            'reflection_count': 0,
            'last_reflection_critique': None,
            'stuck_detection_count': 0,
            'fireact_exploration_count': 0,
            'security_risk_level': 0,
            'trajectory_id': None,
            'agent_ref': None,
            'runtime_ref': None,
        }
        
        graph = create_agent_state_graph()
        compiled_graph = graph
        
        result = await compiled_graph.ainvoke(state)
        self.assertIsNotNone(result)
        self.assertEqual(len(result['delegate_states']), 0)

    async def test_null_error_handling(self):
        """Test error handling with None last_error."""
        # Use error_handling_node directly
        
        state: AgentGraphState = {
            'iteration': 1,
            'max_iterations': 10,
            'confirmation_mode': False,
            'agent_stuck_in_loop': False,
            'budget_control': {'total_budget_used': 0.0, 'budget_limit': 100.0},
            'error_count': 0,
            'last_error': None,  # No error
            'in_error_recovery': False,
            'next_node': 'error_handling',
            'history': [],
            'delegate_level': 0,
            'is_delegated': False,
            'delegate_states': [],
            'latest_action': None,
            'latest_observation': ErrorObservation('Test error'),
            'pending_action': None,
            'reflection_count': 0,
            'last_reflection_critique': None,
            'stuck_detection_count': 0,
            'fireact_exploration_count': 0,
            'security_risk_level': 0,
            'trajectory_id': None,
            'agent_ref': None,
            'runtime_ref': None,
        }
        
        # Should handle None last_error
        result = await error_handling_node(state, None)
        self.assertIsNotNone(result)
        self.assertEqual(result['error_count'], 1)

    async def test_empty_string_in_content_fields(self):
        """Test handling of empty strings in content fields."""
        state: AgentGraphState = {
            'iteration': 0,
            'max_iterations': 1,
            'confirmation_mode': False,
            'agent_stuck_in_loop': False,
            'budget_control': {'total_budget_used': 0.0, 'budget_limit': 100.0},
            'error_count': 0,
            'last_error': '',  # Empty string
            'in_error_recovery': False,
            'next_node': 'start',
            'history': [],
            'delegate_level': 0,
            'is_delegated': False,
            'delegate_states': [],
            'latest_action': MessageAction(content=''),  # Empty content
            'latest_observation': NullObservation(''),  # Empty content
            'pending_action': None,
            'reflection_count': 0,
            'last_reflection_critique': '',  # Empty string
            'stuck_detection_count': 0,
            'fireact_exploration_count': 0,
            'security_risk_level': 0,
            'trajectory_id': '',  # Empty string
            'agent_ref': None,
            'runtime_ref': None,
        }
        
        graph = create_agent_state_graph()
        compiled_graph = graph
        
        # Should handle empty strings
        result = await compiled_graph.ainvoke(state)
        self.assertIsNotNone(result)

    # ==================== Boundary Value Tests ====================

    async def test_max_int_budget(self):
        """Test with maximum integer budget value."""
        state: AgentGraphState = {
            'iteration': 0,
            'max_iterations': 1,
            'confirmation_mode': False,
            'agent_stuck_in_loop': False,
            'budget_control': {
                'total_budget_used': 0.0,
                'budget_limit': float(sys.maxsize)  # Max budget
            },
            'error_count': 0,
            'last_error': None,
            'in_error_recovery': False,
            'next_node': 'start',
            'history': [],
            'delegate_level': 0,
            'is_delegated': False,
            'delegate_states': [],
            'latest_action': None,
            'latest_observation': None,
            'pending_action': None,
            'reflection_count': 0,
            'last_reflection_critique': None,
            'stuck_detection_count': 0,
            'fireact_exploration_count': 0,
            'security_risk_level': 0,
            'trajectory_id': None,
            'agent_ref': None,
            'runtime_ref': None,
        }
        
        # Use budget_check_node directly
        result = await budget_check_node(state, None)
        
        # Should handle max budget
        self.assertEqual(result['next_node'], 'iteration_check')

    async def test_max_error_count_boundary(self):
        """Test at max error count boundary (3 errors)."""
        # Use error_handling_node directly
        
        state: AgentGraphState = {
            'iteration': 1,
            'max_iterations': 10,
            'confirmation_mode': False,
            'agent_stuck_in_loop': False,
            'budget_control': {'total_budget_used': 0.0, 'budget_limit': 100.0},
            'error_count': 2,  # Will become 3
            'last_error': 'Previous error',
            'in_error_recovery': False,
            'next_node': 'error_handling',
            'history': [],
            'delegate_level': 0,
            'is_delegated': False,
            'delegate_states': [],
            'latest_action': None,
            'latest_observation': ErrorObservation('Third error'),
            'pending_action': None,
            'reflection_count': 0,
            'last_reflection_critique': None,
            'stuck_detection_count': 0,
            'fireact_exploration_count': 0,
            'security_risk_level': 0,
            'trajectory_id': None,
            'agent_ref': None,
            'runtime_ref': None,
        }
        
        result = await error_handling_node(state, None)
        
        # Should trigger finish at 3 errors
        self.assertEqual(result['error_count'], 3)
        self.assertEqual(result['next_node'], 'finish')

    async def test_max_reflection_count_boundary(self):
        """Test at max reflection count boundary (5 reflections)."""
        state: AgentGraphState = {
            'iteration': 1,
            'max_iterations': 10,
            'confirmation_mode': False,
            'agent_stuck_in_loop': False,
            'budget_control': {'total_budget_used': 0.0, 'budget_limit': 100.0},
            'error_count': 0,
            'last_error': None,
            'in_error_recovery': False,
            'next_node': 'reflection',
            'history': [],
            'delegate_level': 0,
            'is_delegated': False,
            'delegate_states': [],
            'latest_action': None,
            'latest_observation': None,
            'pending_action': None,
            'reflection_count': 5,  # At max
            'last_reflection_critique': 'Previous critique',
            'stuck_detection_count': 0,
            'fireact_exploration_count': 0,
            'security_risk_level': 0,
            'trajectory_id': None,
            'agent_ref': None,
            'runtime_ref': None,
        }
        
        # Router should not route to reflection when at max
        # Use router_node directly
        router_state = state.copy()
        router_state['next_node'] = 'router'
        result = await router_node(router_state, None)
        
        # Should not route to reflection
        self.assertNotEqual(result['next_node'], 'reflection')

    async def test_max_iterations_boundary(self):
        """Test at max iterations boundary."""
        # Use iteration_check_node directly
        
        state: AgentGraphState = {
            'iteration': 100,
            'max_iterations': 100,  # At max
            'confirmation_mode': False,
            'agent_stuck_in_loop': False,
            'budget_control': {'total_budget_used': 0.0, 'budget_limit': 100.0},
            'error_count': 0,
            'last_error': None,
            'in_error_recovery': False,
            'next_node': 'iteration_check',
            'history': [],
            'delegate_level': 0,
            'is_delegated': False,
            'delegate_states': [],
            'latest_action': None,
            'latest_observation': None,
            'pending_action': None,
            'reflection_count': 0,
            'last_reflection_critique': None,
            'stuck_detection_count': 0,
            'fireact_exploration_count': 0,
            'security_risk_level': 0,
            'trajectory_id': None,
            'agent_ref': None,
            'runtime_ref': None,
        }
        
        result = await iteration_check_node(state, None)
        
        # Should route to finish
        self.assertEqual(result['next_node'], 'finish')

    # ==================== Race Condition Tests ====================

    async def test_concurrent_state_modifications(self):
        """Test that state modifications don't interfere with each other."""
        # Note: LangGraph handles state immutability, but test the pattern
        
        async def modify_state_1(state):
            state_copy = state.copy()
            state_copy['iteration'] = state['iteration'] + 1
            await asyncio.sleep(0.01)
            return state_copy
        
        async def modify_state_2(state):
            state_copy = state.copy()
            state_copy['error_count'] = state['error_count'] + 1
            await asyncio.sleep(0.01)
            return state_copy
        
        state: AgentGraphState = {
            'iteration': 0,
            'max_iterations': 10,
            'confirmation_mode': False,
            'agent_stuck_in_loop': False,
            'budget_control': {'total_budget_used': 0.0, 'budget_limit': 100.0},
            'error_count': 0,
            'last_error': None,
            'in_error_recovery': False,
            'next_node': 'start',
            'history': [],
            'delegate_level': 0,
            'is_delegated': False,
            'delegate_states': [],
            'latest_action': None,
            'latest_observation': None,
            'pending_action': None,
            'reflection_count': 0,
            'last_reflection_critique': None,
            'stuck_detection_count': 0,
            'fireact_exploration_count': 0,
            'security_risk_level': 0,
            'trajectory_id': None,
            'agent_ref': None,
            'runtime_ref': None,
        }
        
        # Execute concurrent modifications
        results = await asyncio.gather(
            modify_state_1(state),
            modify_state_2(state)
        )
        
        # Each should have modified different fields
        self.assertEqual(results[0]['iteration'], 1)
        self.assertEqual(results[0]['error_count'], 0)
        self.assertEqual(results[1]['iteration'], 0)
        self.assertEqual(results[1]['error_count'], 1)


if __name__ == '__main__':
    unittest.main()
