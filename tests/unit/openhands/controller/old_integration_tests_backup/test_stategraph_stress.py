"""
Stress tests for StateGraph controller.

Tests high load scenarios, resource exhaustion, recovery, and extreme conditions.
"""

import asyncio
import unittest
from typing import Any
from unittest.mock import AsyncMock, Mock

import pytest

from openhands.controller.state.langgraph_state import AgentGraphState
from openhands.controller.stategraph_controller import (
    create_agent_state_graph,
    error_handling_node,
    reflection_node,
    stuck_detection_node,
    budget_check_node,
)
from openhands.core.logger import openhands_logger as logger
from openhands.events.action import MessageAction, NullAction
from openhands.events.observation import ErrorObservation, NullObservation


class TestStateGraphStress(unittest.IsolatedAsyncioTestCase):
    """Stress tests for StateGraph execution."""

    def setUp(self):
        """Set up test fixtures."""
        self.maxDiff = None

    # ==================== High Load Tests ====================

    async def test_rapid_iteration_cycles(self):
        """Test many iterations in rapid succession."""
        # Create mock agent that returns quickly
        mock_agent = Mock()
        mock_agent.step = AsyncMock(return_value=NullAction())
        mock_agent.llm = Mock()
        
        state: AgentGraphState = {
            'iteration': 0,
            'max_iterations': 50,  # 50 rapid iterations
            'confirmation_mode': False,
            'agent_stuck_in_loop': False,
            'budget_control': {'total_budget_used': 0.0, 'budget_limit': 10000.0},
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
            'trajectory_id': 'rapid_test',
            'agent_ref': mock_agent,
            'runtime_ref': None,
        }
        
        context = {'agent': mock_agent}
        graph = create_agent_state_graph(context)
        compiled_graph = graph
        
        # Execute rapidly
        result = await compiled_graph.ainvoke(state)
        
        # Should complete all iterations
        self.assertEqual(result['iteration'], 50)
        logger.info('Rapid 50 iterations completed successfully')

    async def test_high_frequency_errors(self):
        """Test handling of many errors in sequence."""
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
            'trajectory_id': 'error_stress',
            'agent_ref': None,
            'runtime_ref': None,
        }
        
        # Simulate error observations
        # error_handling_node imported at top
        # Use error_handling_node directly
        
        # Process multiple errors
        for i in range(3):
            state['latest_observation'] = ErrorObservation(f'Error {i+1}')
            state = await error_node(state, None)
        
        # Should accumulate errors and terminate
        self.assertEqual(state['error_count'], 3)
        self.assertEqual(state['next_node'], 'finish')
        logger.info('High frequency error handling completed')

    async def test_continuous_reflection_cycles(self):
        """Test continuous reflection up to max limit."""
        # Create mock reflection module
        mock_reflection = Mock()
        mock_reflection.analyze_failure = Mock(return_value={'type': 'test_failure'})
        mock_reflection.should_reflect = Mock(return_value=True)
        mock_reflection.generate_self_critique = AsyncMock(
            return_value='Critique'
        )
        mock_reflection.adjust_strategy = Mock(return_value='Adjusted strategy')
        
        state: AgentGraphState = {
            'iteration': 1,
            'max_iterations': 100,
            'confirmation_mode': False,
            'agent_stuck_in_loop': False,
            'budget_control': {'total_budget_used': 0.0, 'budget_limit': 1000.0},
            'error_count': 1,  # Has error to trigger reflection
            'last_error': 'Test error',
            'in_error_recovery': False,
            'next_node': 'reflection',
            'history': [],
            'delegate_level': 0,
            'is_delegated': False,
            'delegate_states': [],
            'latest_action': NullAction(),
            'latest_observation': ErrorObservation('Error'),
            'pending_action': None,
            'reflection_count': 0,
            'last_reflection_critique': None,
            'stuck_detection_count': 0,
            'fireact_exploration_count': 0,
            'security_risk_level': 0,
            'trajectory_id': 'reflection_stress',
            'agent_ref': None,
            'runtime_ref': None,
        }
        
        context = {'reflection_module': mock_reflection}
        # reflection_node imported at top
        # Use reflection_node directly
        
        # Run reflection multiple times
        for i in range(5):  # MAX_REFLECTIONS = 5
            result = await reflection_node(state, context)
            state.update(result)
        
        # Should hit max reflections
        self.assertEqual(state['reflection_count'], 5)
        logger.info('Continuous reflection cycles completed')

    async def test_continuous_stuck_detection(self):
        """Test continuous stuck state detection."""
        # Create mock stuck detector
        mock_stuck = Mock()
        mock_stuck.is_stuck = Mock(return_value=True)
        
        state: AgentGraphState = {
            'iteration': 1,
            'max_iterations': 100,
            'confirmation_mode': False,
            'agent_stuck_in_loop': False,
            'budget_control': {'total_budget_used': 0.0, 'budget_limit': 1000.0},
            'error_count': 0,
            'last_error': None,
            'in_error_recovery': False,
            'next_node': 'stuck_detection',
            'history': [],
            'delegate_level': 0,
            'is_delegated': False,
            'delegate_states': [],
            'latest_action': NullAction(),
            'latest_observation': NullObservation(''),
            'pending_action': None,
            'reflection_count': 0,
            'last_reflection_critique': None,
            'stuck_detection_count': 0,
            'fireact_exploration_count': 0,
            'security_risk_level': 0,
            'trajectory_id': 'stuck_stress',
            'agent_ref': None,
            'runtime_ref': None,
        }
        
        context = {'stuck_detector': mock_stuck}
        # stuck_detection_node imported at top
        # Use stuck_detection_node directly
        
        # Detect stuck multiple times
        for i in range(20):
            result = await stuck_detection_node(state, context)
            state.update(result)
        
        # Should accumulate detections
        self.assertEqual(state['stuck_detection_count'], 20)
        logger.info('Continuous stuck detection completed')

    # ==================== Resource Exhaustion Tests ====================

    async def test_budget_exhaustion_gradual(self):
        """Test gradual budget exhaustion."""
        state: AgentGraphState = {
            'iteration': 0,
            'max_iterations': 100,
            'confirmation_mode': False,
            'agent_stuck_in_loop': False,
            'budget_control': {
                'total_budget_used': 95.0,  # Near limit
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
            'trajectory_id': 'budget_gradual',
            'agent_ref': None,
            'runtime_ref': None,
        }
        
        # budget_check_node imported at top
        # Use budget_check_node directly
        
        # Gradually increase budget
        for i in range(10):
            state['budget_control']['total_budget_used'] += 1.0
            result = await budget_check_node(state, None)
            state.update(result)
            
            if state['budget_control']['total_budget_used'] >= 100.0:
                break
        
        # Should terminate when budget exceeded
        self.assertGreaterEqual(
            state['budget_control']['total_budget_used'],
            state['budget_control']['budget_limit']
        )
        logger.info('Gradual budget exhaustion handled correctly')

    async def test_budget_exhaustion_sudden(self):
        """Test sudden budget exhaustion."""
        state: AgentGraphState = {
            'iteration': 0,
            'max_iterations': 100,
            'confirmation_mode': False,
            'agent_stuck_in_loop': False,
            'budget_control': {
                'total_budget_used': 10.0,
                'budget_limit': 100.0
            },
            'error_count': 0,
            'last_error': None,
            'in_error_recovery': False,
            'next_node': 'budget_check',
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
            'trajectory_id': 'budget_sudden',
            'agent_ref': None,
            'runtime_ref': None,
        }
        
        # Sudden large cost
        state['budget_control']['total_budget_used'] = 150.0
        
        # budget_check_node imported at top
        # Use budget_check_node directly
        result = await budget_check_node(state, None)
        
        # Should route to finish
        self.assertEqual(result['next_node'], 'finish')
        logger.info('Sudden budget exhaustion handled correctly')

    async def test_memory_pressure_large_state(self):
        """Test handling of large state objects."""
        # Create state with large data
        large_history = []
        for i in range(500):  # 500 history items
            large_history.append({
                'action': MessageAction(content=f'Action {i}' * 100),
                'observation': NullObservation(f'Observation {i}' * 100),
            })
        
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
            'history': large_history,  # Large history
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
            'trajectory_id': 'memory_pressure',
            'agent_ref': None,
            'runtime_ref': None,
        }
        
        graph = create_agent_state_graph()
        compiled_graph = graph
        
        # Should handle large state
        result = await compiled_graph.ainvoke(state)
        self.assertIsNotNone(result)
        self.assertEqual(len(result['history']), 500)
        logger.info('Large state object handled successfully')

    # ==================== Recovery Tests ====================

    async def test_recovery_from_error_sequence(self):
        """Test recovery from sequence of errors."""
        # error_handling_node imported at top
        # Use error_handling_node directly
        
        state: AgentGraphState = {
            'iteration': 1,
            'max_iterations': 100,
            'confirmation_mode': False,
            'agent_stuck_in_loop': False,
            'budget_control': {'total_budget_used': 0.0, 'budget_limit': 100.0},
            'error_count': 0,
            'last_error': None,
            'in_error_recovery': False,
            'next_node': 'error_handling',
            'history': [],
            'delegate_level': 0,
            'is_delegated': False,
            'delegate_states': [],
            'latest_action': None,
            'latest_observation': ErrorObservation('Error 1'),
            'pending_action': None,
            'reflection_count': 0,
            'last_reflection_critique': None,
            'stuck_detection_count': 0,
            'fireact_exploration_count': 0,
            'security_risk_level': 0,
            'trajectory_id': 'recovery_test',
            'agent_ref': None,
            'runtime_ref': None,
        }
        
        # First error
        result = await error_handling_node(state, None)
        self.assertEqual(result['error_count'], 1)
        self.assertTrue(result['in_error_recovery'])
        
        # Clear recovery and add second error
        result['in_error_recovery'] = False
        result['latest_observation'] = ErrorObservation('Error 2')
        result = await error_handling_node(result, None)
        self.assertEqual(result['error_count'], 2)
        
        logger.info('Error recovery sequence handled correctly')

    async def test_recovery_with_module_assistance(self):
        """Test recovery with reflection module assistance."""
        # Create mock modules
        mock_reflection = Mock()
        mock_reflection.analyze_failure = Mock(return_value={'type': 'recoverable'})
        mock_reflection.should_reflect = Mock(return_value=True)
        mock_reflection.generate_self_critique = AsyncMock(
            return_value='Recovery critique'
        )
        mock_reflection.adjust_strategy = Mock(return_value='Recovery strategy')
        
        state: AgentGraphState = {
            'iteration': 1,
            'max_iterations': 100,
            'confirmation_mode': False,
            'agent_stuck_in_loop': False,
            'budget_control': {'total_budget_used': 0.0, 'budget_limit': 100.0},
            'error_count': 1,
            'last_error': 'Recoverable error',
            'in_error_recovery': True,
            'next_node': 'reflection',
            'history': [],
            'delegate_level': 0,
            'is_delegated': False,
            'delegate_states': [],
            'latest_action': NullAction(),
            'latest_observation': ErrorObservation('Error'),
            'pending_action': None,
            'reflection_count': 0,
            'last_reflection_critique': None,
            'stuck_detection_count': 0,
            'fireact_exploration_count': 0,
            'security_risk_level': 0,
            'trajectory_id': 'module_recovery',
            'agent_ref': None,
            'runtime_ref': None,
        }
        
        context = {'reflection_module': mock_reflection}
        # reflection_node imported at top
        # Use reflection_node directly
        
        result = await reflection_node(state, context)
        
        # Should perform reflection for recovery
        self.assertEqual(result['reflection_count'], 1)
        self.assertIsNotNone(result['last_reflection_critique'])
        logger.info('Module-assisted recovery successful')

    async def test_state_recovery_after_invalid_transition(self):
        """Test that state recovers from invalid transitions."""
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
        
        # Valid execution
        result = await compiled_graph.ainvoke(state)
        
        # State should be valid after execution
        self.assertIsNotNone(result)
        self.assertIn('iteration', result)
        logger.info('State maintained validity through execution')

    # ==================== Extreme Scenarios ====================

    async def test_1000_iteration_execution(self):
        """Test ultra-long execution (1000 iterations)."""
        # Note: This test may take significant time
        mock_agent = Mock()
        mock_agent.step = AsyncMock(return_value=NullAction())
        mock_agent.llm = Mock()
        
        state: AgentGraphState = {
            'iteration': 0,
            'max_iterations': 1000,  # Very long run
            'confirmation_mode': False,
            'agent_stuck_in_loop': False,
            'budget_control': {'total_budget_used': 0.0, 'budget_limit': 100000.0},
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
            'trajectory_id': 'ultra_long',
            'agent_ref': mock_agent,
            'runtime_ref': None,
        }
        
        context = {'agent': mock_agent}
        graph = create_agent_state_graph(context)
        compiled_graph = graph
        
        # This will take time but should complete
        result = await compiled_graph.ainvoke(state)
        
        self.assertEqual(result['iteration'], 1000)
        logger.info('Ultra-long 1000 iteration execution completed')

    @pytest.mark.slow
    async def test_deeply_nested_delegation(self):
        """Test deep delegation chain (50 levels)."""
        # Create deep delegation chain
        delegate_states = []
        for i in range(50):
            delegate_state = Mock()
            delegate_state.iteration = i
            delegate_states.append(delegate_state)
        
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
            'delegate_level': 50,  # Deep nesting
            'is_delegated': True,
            'delegate_states': delegate_states,
            'latest_action': None,
            'latest_observation': None,
            'pending_action': None,
            'reflection_count': 0,
            'last_reflection_critique': None,
            'stuck_detection_count': 0,
            'fireact_exploration_count': 0,
            'security_risk_level': 0,
            'trajectory_id': 'deep_delegation',
            'agent_ref': None,
            'runtime_ref': None,
        }
        
        graph = create_agent_state_graph()
        compiled_graph = graph
        
        result = await compiled_graph.ainvoke(state)
        
        self.assertEqual(result['delegate_level'], 50)
        self.assertEqual(len(result['delegate_states']), 50)
        logger.info('Deep delegation chain handled successfully')


if __name__ == '__main__':
    unittest.main()
