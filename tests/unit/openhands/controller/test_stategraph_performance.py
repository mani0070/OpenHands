"""
Performance tests for StateGraph controller - REDESIGNED AS UNIT TESTS

This file demonstrates the redesigned testing approach:
- Tests individual nodes, not full graph execution
- Focuses on performance characteristics of each node
- No graph.ainvoke() calls - direct node invocation
- Minimal mocking, isolated tests
- Fast execution, no infinite loops

Original file had integration tests that caused infinite loops.
This redesign converts them to proper unit tests.
"""

import asyncio
import time
import unittest
from typing import Any
from unittest.mock import AsyncMock, Mock, MagicMock

import pytest

from openhands.controller.state.langgraph_state import AgentGraphState
from openhands.controller.stategraph_controller import (
    action_node,
    observation_node,
    router_node,
    start_node,
    finish_node,
    reflection_node,
    stuck_detection_node,
    error_handling_node,
    budget_check_node,
    iteration_check_node,
    fireact_exploration_node,
    security_check_node,
    trajectory_logging_node,
)
from openhands.core.logger import openhands_logger as logger
from openhands.core.schema import AgentState
from openhands.events.action import MessageAction, NullAction, AgentFinishAction
from openhands.events.observation import NullObservation, ErrorObservation


def create_minimal_state(**overrides) -> AgentGraphState:
    """Create a minimal valid AgentGraphState for testing."""
    state: AgentGraphState = {
        'session_id': 'perf-test',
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


def create_large_state(**overrides) -> AgentGraphState:
    """Create a state with large data structures for stress testing."""
    state = create_minimal_state(**overrides)
    
    # Add large event history
    state['events'] = [
        {'type': 'action', 'data': f'Action {i}', 'timestamp': i}
        for i in range(1000)
    ]
    
    # Add large metrics
    state['metrics'] = {
        f'metric_{i}': {'value': i, 'timestamp': i, 'meta': 'x' * 100}
        for i in range(100)
    }
    
    return state


class TestNodePerformance(unittest.IsolatedAsyncioTestCase):
    """Performance tests for individual nodes."""

    # ==================== Start Node Performance ====================

    async def test_start_node_execution_speed(self):
        """Test start node executes in under 5ms."""
        state = create_minimal_state()
        context = {'trajectory_logger': None}
        
        start_time = time.perf_counter()
        result = await start_node(state, context)
        elapsed = time.perf_counter() - start_time
        
        self.assertLess(elapsed, 0.005, f"Start node took {elapsed*1000:.2f}ms, expected <5ms")
        self.assertEqual(result['agent_state'], AgentState.RUNNING.value)
        self.assertEqual(result['next_node'], 'router')
        logger.info(f"Start node executed in {elapsed*1000:.3f}ms")

    async def test_start_node_with_trajectory_logging(self):
        """Test start node performance with trajectory logging enabled."""
        mock_logger = Mock()
        mock_logger.start_trajectory = Mock()
        
        mock_agent = Mock()
        mock_agent.name = 'TestAgent'
        
        state = create_minimal_state()
        context = {
            'trajectory_logger': mock_logger,
            'agent': mock_agent,
        }
        
        start_time = time.perf_counter()
        result = await start_node(state, context)
        elapsed = time.perf_counter() - start_time
        
        self.assertLess(elapsed, 0.010, f"Start node with logging took {elapsed*1000:.2f}ms")
        mock_logger.start_trajectory.assert_called_once()
        logger.info(f"Start node with logging executed in {elapsed*1000:.3f}ms")

    # ==================== Router Node Performance ====================

    async def test_router_node_execution_speed(self):
        """Test router node executes in under 2ms."""
        state = create_minimal_state(
            error_count=0,
            stuck_detected=False,
            reflection_needed=False,
        )
        
        start_time = time.perf_counter()
        result = await router_node(state)
        elapsed = time.perf_counter() - start_time
        
        self.assertLess(elapsed, 0.002, f"Router node took {elapsed*1000:.2f}ms, expected <2ms")
        self.assertIn('next_node', result)
        logger.info(f"Router node executed in {elapsed*1000:.3f}ms")

    async def test_router_node_with_large_state(self):
        """Test router node performance with large state dictionary."""
        state = create_large_state(
            error_count=0,
            stuck_detected=False,
        )
        
        start_time = time.perf_counter()
        result = await router_node(state)
        elapsed = time.perf_counter() - start_time
        
        # Should still be fast even with large state
        self.assertLess(elapsed, 0.005, f"Router with large state took {elapsed*1000:.2f}ms")
        logger.info(f"Router node with large state executed in {elapsed*1000:.3f}ms")

    async def test_router_node_complex_routing(self):
        """Test router node performance with complex routing logic."""
        # Test all routing branches for performance
        test_cases = [
            {'error_count': 1, 'expected_route': 'error_handling'},
            {'stuck_detected': True, 'expected_route': 'stuck_detection'},
            {'reflection_needed': True, 'expected_route': 'reflection'},
            # Note: budget_exceeded and max_iterations are handled by iteration_flag/budget_flag checks
            {'iteration_flag': {'current_value': 100, 'max_value': 100}, 'expected_route': 'finish'},
        ]
        
        total_time = 0.0
        for test_case in test_cases:
            expected = test_case.pop('expected_route')
            state = create_minimal_state(**test_case)
            
            start_time = time.perf_counter()
            result = await router_node(state)
            elapsed = time.perf_counter() - start_time
            total_time += elapsed
            
            self.assertEqual(result['next_node'], expected)
        
        avg_time = total_time / len(test_cases)
        self.assertLess(avg_time, 0.002, f"Average routing time {avg_time*1000:.2f}ms")
        logger.info(f"Average routing time across {len(test_cases)} cases: {avg_time*1000:.3f}ms")

    # ==================== Action Node Performance ====================

    async def test_action_node_execution_speed(self):
        """Test action node executes quickly with mocked agent."""
        mock_agent = Mock()
        mock_action = Mock(spec=MessageAction)
        mock_action._source = None
        mock_action.to_dict = Mock(return_value={'_type': 'MessageAction', 'message': 'Test'})
        mock_agent.step = Mock(return_value=mock_action)
        
        mock_state = Mock()
        
        state = create_minimal_state()
        context = {
            'agent': mock_agent,
            'state': mock_state,
            'trajectory_logger': None,
        }
        
        start_time = time.perf_counter()
        result = await action_node(state, context)
        elapsed = time.perf_counter() - start_time
        
        self.assertLess(elapsed, 0.010, f"Action node took {elapsed*1000:.2f}ms")
        self.assertIsNotNone(result.get('pending_action'))
        logger.info(f"Action node executed in {elapsed*1000:.3f}ms")

    async def test_action_node_error_handling_speed(self):
        """Test action node error handling performance."""
        state = create_minimal_state()
        context = {'agent': None}  # Missing agent
        
        start_time = time.perf_counter()
        result = await action_node(state, context)
        elapsed = time.perf_counter() - start_time
        
        self.assertLess(elapsed, 0.002, f"Action node error handling took {elapsed*1000:.2f}ms")
        self.assertIn('last_error', result)
        self.assertEqual(result['next_node'], 'finish')
        logger.info(f"Action node error handling executed in {elapsed*1000:.3f}ms")

    # ==================== Observation Node Performance ====================

    async def test_observation_node_execution_speed(self):
        """Test observation node executes in under 2ms."""
        state = create_minimal_state()
        context = {'runtime': None}
        
        start_time = time.perf_counter()
        result = await observation_node(state, context)
        elapsed = time.perf_counter() - start_time
        
        self.assertLess(elapsed, 0.002, f"Observation node took {elapsed*1000:.2f}ms")
        self.assertEqual(result['next_node'], 'router')
        logger.info(f"Observation node executed in {elapsed*1000:.3f}ms")

    # ==================== Check Nodes Performance ====================

    async def test_iteration_check_node_speed(self):
        """Test iteration check node executes quickly."""
        state = create_minimal_state(
            iteration_flag={'current_value': 50, 'max_value': 100}
        )
        
        start_time = time.perf_counter()
        result = await iteration_check_node(state)
        elapsed = time.perf_counter() - start_time
        
        self.assertLess(elapsed, 0.001, f"Iteration check took {elapsed*1000:.2f}ms")
        self.assertFalse(result.get('max_iterations_reached', False))
        logger.info(f"Iteration check executed in {elapsed*1000:.3f}ms")

    async def test_budget_check_node_speed(self):
        """Test budget check node executes quickly."""
        state = create_minimal_state(
            budget_flag={'total_cost': 5.0, 'limit': 10.0}
        )
        
        start_time = time.perf_counter()
        result = await budget_check_node(state)
        elapsed = time.perf_counter() - start_time
        
        self.assertLess(elapsed, 0.001, f"Budget check took {elapsed*1000:.2f}ms")
        self.assertFalse(result.get('budget_exceeded', False))
        logger.info(f"Budget check executed in {elapsed*1000:.3f}ms")

    # ==================== Module Nodes Performance ====================

    async def test_reflection_node_speed(self):
        """Test reflection node executes quickly with mocked module."""
        mock_critique = Mock()
        mock_critique.root_cause = 'Test root cause'
        mock_critique.__str__ = Mock(return_value='Test critique')
        
        mock_reflection = Mock()
        mock_reflection.analyze_failure = Mock(return_value={'type': 'test'})
        mock_reflection.should_reflect = Mock(return_value=True)
        mock_reflection.generate_self_critique = AsyncMock(return_value=mock_critique)
        mock_reflection.adjust_strategy = Mock(return_value='Test strategy')
        mock_reflection.increment_reflection_count = Mock()
        mock_reflection.get_reflection_count = Mock(return_value=1)
        
        state = create_minimal_state(
            error_count=1,
            reflection_count=0,
        )
        context = {'reflection_module': mock_reflection}
        
        start_time = time.perf_counter()
        result = await reflection_node(state, context)
        elapsed = time.perf_counter() - start_time
        
        self.assertLess(elapsed, 0.020, f"Reflection node took {elapsed*1000:.2f}ms")
        self.assertEqual(result['reflection_count'], 1)
        logger.info(f"Reflection node executed in {elapsed*1000:.3f}ms")

    async def test_stuck_detection_node_speed(self):
        """Test stuck detection node executes quickly."""
        mock_detector = Mock()
        mock_detector.is_stuck = Mock(return_value=False)
        
        state = create_minimal_state()
        context = {'stuck_detector': mock_detector}
        
        start_time = time.perf_counter()
        result = await stuck_detection_node(state, context)
        elapsed = time.perf_counter() - start_time
        
        self.assertLess(elapsed, 0.005, f"Stuck detection took {elapsed*1000:.2f}ms")
        self.assertFalse(result.get('stuck_detected', False))
        logger.info(f"Stuck detection executed in {elapsed*1000:.3f}ms")

    async def test_error_handling_node_speed(self):
        """Test error handling node executes quickly."""
        state = create_minimal_state(
            error_count=1,
            last_error='Test error',
        )
        
        start_time = time.perf_counter()
        result = await error_handling_node(state, None)
        elapsed = time.perf_counter() - start_time
        
        self.assertLess(elapsed, 0.005, f"Error handling took {elapsed*1000:.2f}ms")
        logger.info(f"Error handling executed in {elapsed*1000:.3f}ms")

    # ==================== Finish Node Performance ====================

    async def test_finish_node_execution_speed(self):
        """Test finish node executes quickly."""
        state = create_minimal_state(
            agent_state=AgentState.RUNNING.value,
        )
        context = {'trajectory_logger': None}
        
        start_time = time.perf_counter()
        result = await finish_node(state, context)
        elapsed = time.perf_counter() - start_time
        
        self.assertLess(elapsed, 0.005, f"Finish node took {elapsed*1000:.2f}ms")
        self.assertIn(result['agent_state'], [
            AgentState.FINISHED.value,
            AgentState.ERROR.value,
            AgentState.STOPPED.value,
        ])
        logger.info(f"Finish node executed in {elapsed*1000:.3f}ms")

    # ==================== Concurrent Execution Tests ====================

    async def test_concurrent_router_calls(self):
        """Test router node can handle concurrent calls."""
        states = [create_minimal_state() for _ in range(10)]
        
        start_time = time.perf_counter()
        results = await asyncio.gather(*[router_node(s) for s in states])
        elapsed = time.perf_counter() - start_time
        
        self.assertEqual(len(results), 10)
        self.assertLess(elapsed, 0.050, f"10 concurrent router calls took {elapsed*1000:.2f}ms")
        logger.info(f"10 concurrent router calls executed in {elapsed*1000:.3f}ms")

    async def test_concurrent_start_node_calls(self):
        """Test start node can handle concurrent initialization."""
        states = [create_minimal_state(session_id=f'session-{i}') for i in range(5)]
        contexts = [{'trajectory_logger': None} for _ in range(5)]
        
        start_time = time.perf_counter()
        results = await asyncio.gather(*[
            start_node(s, c) for s, c in zip(states, contexts)
        ])
        elapsed = time.perf_counter() - start_time
        
        self.assertEqual(len(results), 5)
        self.assertLess(elapsed, 0.030, f"5 concurrent start calls took {elapsed*1000:.2f}ms")
        logger.info(f"5 concurrent start calls executed in {elapsed*1000:.3f}ms")

    # ==================== Memory and State Size Tests ====================

    async def test_large_state_handling(self):
        """Test node performance with very large state."""
        state = create_large_state()
        
        # Test router with large state
        start_time = time.perf_counter()
        result = await router_node(state)
        elapsed = time.perf_counter() - start_time
        
        self.assertLess(elapsed, 0.010, f"Router with 1000 events took {elapsed*1000:.2f}ms")
        logger.info(f"Large state (1000 events, 100 metrics) handled in {elapsed*1000:.3f}ms")

    async def test_state_growth_impact(self):
        """Test performance impact of state growth."""
        sizes = [10, 100, 500, 1000]
        times = []
        
        for size in sizes:
            state = create_minimal_state()
            state['events'] = [{'data': i} for i in range(size)]
            
            start_time = time.perf_counter()
            await router_node(state)
            elapsed = time.perf_counter() - start_time
            times.append(elapsed)
        
        # Performance should be relatively constant (O(1) routing)
        # Later times shouldn't be significantly slower
        self.assertLess(times[-1], times[0] * 2, "Performance degraded with state growth")
        logger.info(f"State growth impact: {sizes} → {[f'{t*1000:.3f}ms' for t in times]}")


class TestNodeSequencePerformance(unittest.IsolatedAsyncioTestCase):
    """Performance tests for common node sequences."""

    async def test_start_router_sequence(self):
        """Test start → router sequence performance."""
        state = create_minimal_state()
        context = {'trajectory_logger': None}
        
        start_time = time.perf_counter()
        
        # Start node
        result = await start_node(state, context)
        
        # Router node
        result = await router_node(result)
        
        elapsed = time.perf_counter() - start_time
        
        self.assertLess(elapsed, 0.010, f"Start → Router took {elapsed*1000:.2f}ms")
        logger.info(f"Start → Router sequence executed in {elapsed*1000:.3f}ms")

    async def test_error_handling_recovery_sequence(self):
        """Test error → recovery sequence performance."""
        state = create_minimal_state(
            error_count=1,
            last_error='Test error',
        )
        
        start_time = time.perf_counter()
        
        # Error handling
        result = await error_handling_node(state, None)
        
        # Router (should route to recovery)
        result = await router_node(result)
        
        elapsed = time.perf_counter() - start_time
        
        self.assertLess(elapsed, 0.010, f"Error → Recovery took {elapsed*1000:.2f}ms")
        logger.info(f"Error → Recovery sequence executed in {elapsed*1000:.3f}ms")

    async def test_check_nodes_sequence(self):
        """Test iteration → budget check sequence."""
        state = create_minimal_state(
            iteration_flag={'current_value': 10, 'max_value': 100},
            budget_flag={'total_cost': 2.0, 'limit': 10.0},
        )
        
        start_time = time.perf_counter()
        
        # Iteration check
        result = await iteration_check_node(state)
        
        # Budget check
        result = await budget_check_node(result)
        
        elapsed = time.perf_counter() - start_time
        
        self.assertLess(elapsed, 0.005, f"Check sequence took {elapsed*1000:.2f}ms")
        logger.info(f"Iteration → Budget check sequence executed in {elapsed*1000:.3f}ms")


if __name__ == '__main__':
    unittest.main()
