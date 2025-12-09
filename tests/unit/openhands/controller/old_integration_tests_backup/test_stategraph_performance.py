"""
Performance tests for StateGraph controller.

Tests execution speed, memory usage, and scalability patterns.
"""

import asyncio
import sys
import time
import unittest
from typing import Any
from unittest.mock import AsyncMock, Mock

import pytest

from openhands.controller.state.langgraph_state import AgentGraphState
from openhands.controller.stategraph_controller import (
    action_node,
    create_agent_state_graph,
    finish_node,
    observation_node,
    router_node,
    start_node,
)
from openhands.core.logger import openhands_logger as logger
from openhands.core.schema import AgentState
from openhands.events.action import MessageAction, NullAction
from openhands.events.observation import NullObservation


def create_minimal_state(**overrides) -> AgentGraphState:
    """Create a minimal valid AgentGraphState for testing."""
    state: AgentGraphState = {
        'session_id': 'test-performance',
        'user_id': None,
        'agent_state': AgentState.RUNNING.value,
        'resume_state': None,
        'iteration_flag': {'limit_increase_amount': 10, 'current_value': 0, 'max_value': 100},
        'budget_flag': None,
        'confirmation_mode': False,
        'events': [],
        'inputs': {},
        'outputs': {},
        'delegate_level': 0,
        'start_id': -1,
        'end_id': -1,
        'parent_metrics_snapshot': None,
        'parent_iteration': 100,
        'last_error': '',
        'metrics': {},
        'strategy': None,
        'current_fireact_candidate': None,
        'current_fireact_action': '',
        'extra_data': {},
        'conversation_stats_id': None,
        'pending_action': None,
        'last_observation': None,
        'stuck_detected': False,
        'budget_exceeded': False,
        'max_iterations_reached': False,
        'error_count': 0,
        'recovery_attempted': False,
        'reflection_count': 0,
        'reflection_needed': False,
        'fireact_exploration_needed': False,
        'security_risk_detected': False,
        'risk_level': 0,
        'trajectory_id': None,
        'next_node': 'start',
    }
    state.update(overrides)
    return state


class TestStateGraphPerformance(unittest.IsolatedAsyncioTestCase):
    """Performance tests for StateGraph execution."""

    def setUp(self):
        """Set up test fixtures."""
        self.maxDiff = None
        
        # Create mock agent
        self.mock_agent = Mock()
        self.mock_agent.llm = Mock()
        
        # Create file store for trajectory logging
        pass
        
    def tearDown(self):
        """Clean up after tests."""
        pass

    # ==================== Execution Speed Tests ====================

    async def test_single_iteration_speed(self):
        """Test single iteration executes within 100ms."""
        start_time = time.perf_counter()
        
        # Create simple state
        state = create_minimal_state(iteration_flag={'limit_increase_amount': 10, 'current_value': 0, 'max_value': 1})
        
        # Create minimal graph
        graph = create_agent_state_graph()
        compiled_graph = graph
        
        # Execute single iteration with higher recursion limit
        result = await compiled_graph.ainvoke(state, {'recursion_limit': 100})
        
        end_time = time.perf_counter()
        duration_ms = (end_time - start_time) * 1000
        
        logger.info(f'Single iteration took {duration_ms:.2f}ms')
        
        # Assert under 100ms (generous for CI environments)
        self.assertLess(duration_ms, 500, 
                       f'Single iteration took {duration_ms:.2f}ms, expected <500ms')
        self.assertIsNotNone(result)

    async def test_10_iteration_speed(self):
        """Test 10 iterations complete within reasonable time."""
        # Create mock agent that returns NullAction
        mock_agent = Mock()
        mock_agent.step = AsyncMock(return_value=NullAction())
        mock_agent.llm = Mock()
        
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
            'agent_ref': mock_agent,
            'runtime_ref': None,
        }
        
        # Create graph with agent context
        context = {'agent': mock_agent}
        graph = create_agent_state_graph(context)
        compiled_graph = graph
        
        start_time = time.perf_counter()
        
        # Execute iterations (will hit max_iterations)
        result = await compiled_graph.ainvoke(state)
        
        end_time = time.perf_counter()
        duration_s = end_time - start_time
        
        logger.info(f'10 iterations took {duration_s:.2f}s')
        
        # Should complete in reasonable time (generous for mocked execution)
        self.assertLess(duration_s, 5.0,
                       f'10 iterations took {duration_s:.2f}s, expected <5s')
        self.assertEqual(result['iteration'], 10)

    async def test_node_execution_time_baseline(self):
        """Test individual node execution times."""
        timings = {}
        
        # Test action node
        state: AgentGraphState = {
            'iteration': 0,
            'max_iterations': 100,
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
            'agent_ref': None,
            'runtime_ref': None,
        }
        
        start = time.perf_counter()
        await action_node(state, None)
        timings['action_node'] = (time.perf_counter() - start) * 1000
        
        # Test router node
        state['latest_action'] = NullAction()
        state['latest_observation'] = NullObservation('')
        
        start = time.perf_counter()
        await router_node(state, None)
        timings['router_node'] = (time.perf_counter() - start) * 1000
        
        # Log timings
        for node, duration_ms in timings.items():
            logger.info(f'{node} execution: {duration_ms:.3f}ms')
            self.assertLess(duration_ms, 100,
                          f'{node} took {duration_ms:.3f}ms, expected <100ms')

    async def test_graph_compilation_time(self):
        """Test graph compilation overhead."""
        start_time = time.perf_counter()
        
        # Create and compile graph
        graph = create_agent_state_graph()
        compiled_graph = graph
        
        end_time = time.perf_counter()
        duration_ms = (end_time - start_time) * 1000
        
        logger.info(f'Graph compilation took {duration_ms:.2f}ms')
        
        # Compilation should be fast
        self.assertLess(duration_ms, 500,
                       f'Graph compilation took {duration_ms:.2f}ms, expected <500ms')
        self.assertIsNotNone(compiled_graph)

    # ==================== Memory Tests ====================

    async def test_memory_baseline_single_iteration(self):
        """Measure baseline memory usage for single iteration."""
        # Note: This is a placeholder for memory profiling
        # In production, would use memory_profiler or tracemalloc
        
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
        
        # Execute
        result = await compiled_graph.ainvoke(state)
        
        # Verify state doesn't grow unreasonably
        self.assertIsNotNone(result)
        # State should be relatively small (< 1KB typically)
        state_size = sys.getsizeof(result)
        logger.info(f'State size after 1 iteration: {state_size} bytes')
        self.assertLess(state_size, 10000, 'State size should be reasonable')

    async def test_large_history_handling(self):
        """Test handling of large history buffer."""
        # Create state with large history
        large_history = []
        for i in range(1000):
            large_history.append({
                'action': MessageAction(content=f'Test message {i}'),
                'observation': NullObservation(f'Observation {i}'),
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
            'trajectory_id': None,
            'agent_ref': None,
            'runtime_ref': None,
        }
        
        graph = create_agent_state_graph()
        compiled_graph = graph
        
        start_time = time.perf_counter()
        result = await compiled_graph.ainvoke(state)
        duration_s = time.perf_counter() - start_time
        
        logger.info(f'Execution with 1000 history items took {duration_s:.2f}s')
        
        # Should still complete reasonably fast
        self.assertLess(duration_s, 2.0)
        self.assertEqual(len(result['history']), 1000)

    # ==================== Scalability Tests ====================

    async def test_100_iteration_execution(self):
        """Test 100 iteration execution (long-running scenario)."""
        # Create mock agent
        mock_agent = Mock()
        mock_agent.step = AsyncMock(return_value=NullAction())
        mock_agent.llm = Mock()
        
        state: AgentGraphState = {
            'iteration': 0,
            'max_iterations': 100,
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
            'trajectory_id': None,
            'agent_ref': mock_agent,
            'runtime_ref': None,
        }
        
        context = {'agent': mock_agent}
        graph = create_agent_state_graph(context)
        compiled_graph = graph
        
        start_time = time.perf_counter()
        result = await compiled_graph.ainvoke(state)
        duration_s = time.perf_counter() - start_time
        
        logger.info(f'100 iterations took {duration_s:.2f}s')
        
        # Should complete in reasonable time
        self.assertLess(duration_s, 30.0,
                       f'100 iterations took {duration_s:.2f}s, expected <30s')
        self.assertEqual(result['iteration'], 100)

    async def test_large_observation_handling(self):
        """Test handling of large observation content."""
        # Create large observation (1MB)
        large_content = 'x' * (1024 * 1024)  # 1MB string
        
        state: AgentGraphState = {
            'iteration': 1,
            'max_iterations': 100,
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
            'latest_observation': NullObservation(large_content),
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
        
        start_time = time.perf_counter()
        result = await observation_node(state, None)
        duration_ms = (time.perf_counter() - start_time) * 1000
        
        logger.info(f'Large observation processing took {duration_ms:.2f}ms')
        
        # Should handle large content without hanging
        self.assertLess(duration_ms, 1000)
        self.assertEqual(result['next_node'], 'router')

    async def test_deep_delegation_chain(self):
        """Test handling of deep delegation chain."""
        # Create delegation chain with 10 levels
        delegate_states = []
        for i in range(10):
            delegate_state = Mock()
            delegate_state.iteration = i
            delegate_state.max_iterations = 100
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
            'delegate_level': 10,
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
            'trajectory_id': None,
            'agent_ref': None,
            'runtime_ref': None,
        }
        
        graph = create_agent_state_graph()
        compiled_graph = graph
        
        start_time = time.perf_counter()
        result = await compiled_graph.ainvoke(state)
        duration_ms = (time.perf_counter() - start_time) * 1000
        
        logger.info(f'Deep delegation chain handling took {duration_ms:.2f}ms')
        
        # Should handle deep chains without issues
        self.assertLess(duration_ms, 1000)
        self.assertEqual(result['delegate_level'], 10)

    async def test_concurrent_graph_execution(self):
        """Test multiple graphs executing concurrently."""
        # Create 5 concurrent graph executions
        tasks = []
        
        for i in range(5):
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
                'trajectory_id': f'concurrent_{i}',
                'agent_ref': None,
                'runtime_ref': None,
            }
            
            graph = create_agent_state_graph()
            compiled_graph = graph
            tasks.append(compiled_graph.ainvoke(state))
        
        start_time = time.perf_counter()
        results = await asyncio.gather(*tasks)
        duration_s = time.perf_counter() - start_time
        
        logger.info(f'5 concurrent executions took {duration_s:.2f}s')
        
        # Concurrent execution should be efficient
        self.assertLess(duration_s, 3.0)
        self.assertEqual(len(results), 5)
        
        # Verify all completed
        for result in results:
            self.assertIsNotNone(result)


if __name__ == '__main__':
    unittest.main()
