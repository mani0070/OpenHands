"""
Unit tests for StateGraph nodes (AAIW-43 Phase 2).
"""

import unittest
from unittest.mock import MagicMock, patch

from openhands.controller.state.control_flags import IterationControlFlag, BudgetControlFlag
from openhands.controller.state.langgraph_state import AgentGraphState
from openhands.controller.stategraph_controller import (
    start_node,
    action_node,
    observation_node,
    router_node,
    reflection_node,
    stuck_detection_node,
    error_handling_node,
    budget_check_node,
    iteration_check_node,
    fireact_exploration_node,
    security_check_node,
    trajectory_logging_node,
    delegate_node,
    confirmation_node,
    finish_node,
    route_next_node,
    create_agent_state_graph,
)
from openhands.core.schema import AgentState


class TestStartNode(unittest.IsolatedAsyncioTestCase):
    """Test start_node initialization."""
    
    async def test_start_node_initializes_state(self):
        """Test that start node sets up initial state correctly."""
        state: AgentGraphState = {
            'session_id': 'test-123',
            'user_id': None,
            'agent_state': AgentState.LOADING.value,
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
            'security_risk_level': 'UNKNOWN',
            'trajectory_id': None,
            'trajectory_step': 0,
            'next_node': None,
            'completion_reason': None,
        }
        
        result = await start_node(state)
        
        self.assertEqual(result['agent_state'], AgentState.RUNNING.value)
        self.assertEqual(result['next_node'], 'router')
        self.assertEqual(result['error_count'], 0)
        self.assertFalse(result['stuck_detected'])
        self.assertFalse(result['reflection_needed'])


class TestActionNode(unittest.IsolatedAsyncioTestCase):
    """Test action_node execution."""
    
    async def test_action_node_increments_iteration(self):
        """Test that action node increments iteration counter."""
        from unittest.mock import Mock
        from openhands.controller.state.state import State
        
        # Create mock agent and action
        mock_agent = Mock()
        mock_action = Mock()
        mock_action.to_dict.return_value = {'_type': 'CmdRunAction', 'command': 'test'}
        mock_agent.step.return_value = mock_action
        
        # Create mock state
        mock_state = Mock(spec=State)
        
        state: AgentGraphState = {
            'session_id': 'test-123',
            'iteration_flag': {'limit_increase_amount': 10, 'current_value': 5, 'max_value': 100},
            'pending_action': None,
            'events': [],
        }
        
        context = {
            'agent': mock_agent,
            'state': mock_state,
        }
        
        result = await action_node(state, context)
        
        self.assertEqual(result['iteration_flag']['current_value'], 6)
        self.assertIsNotNone(result['pending_action'])
        self.assertEqual(result['next_node'], 'observation')
        mock_agent.step.assert_called_once()


class TestObservationNode(unittest.IsolatedAsyncioTestCase):
    """Test observation_node processing."""
    
    async def test_observation_node_routes_to_router(self):
        """Test that observation node routes to router."""
        state: AgentGraphState = {'session_id': 'test-123'}
        
        result = await observation_node(state)
        
        self.assertIsNone(result['last_observation'])
        self.assertEqual(result['next_node'], 'router')


class TestRouterNode(unittest.IsolatedAsyncioTestCase):
    """Test router_node routing logic."""
    
    async def test_router_error_handling_priority(self):
        """Test that errors have highest priority."""
        state: AgentGraphState = {
            'session_id': 'test-123',
            'error_count': 1,
            'recovery_attempted': False,
        }
        
        result = await router_node(state)
        
        self.assertEqual(result['next_node'], 'error_handling')
    
    async def test_router_budget_exceeded(self):
        """Test budget exceeded routing."""
        state: AgentGraphState = {
            'session_id': 'test-123',
            'error_count': 0,
            'budget_flag': {'current_value': 100.0, 'max_value': 50.0},
        }
        
        result = await router_node(state)
        
        self.assertTrue(result['budget_exceeded'])
        self.assertEqual(result['next_node'], 'finish')
        self.assertEqual(result['completion_reason'], 'budget_exceeded')
    
    async def test_router_max_iterations(self):
        """Test max iterations routing."""
        state: AgentGraphState = {
            'session_id': 'test-123',
            'error_count': 0,
            'iteration_flag': {'current_value': 100, 'max_value': 100},
        }
        
        result = await router_node(state)
        
        self.assertTrue(result['max_iterations_reached'])
        self.assertEqual(result['next_node'], 'finish')
    
    async def test_router_stuck_detection(self):
        """Test stuck detection routing."""
        state: AgentGraphState = {
            'session_id': 'test-123',
            'error_count': 0,
            'stuck_detected': True,
            'iteration_flag': {'current_value': 50, 'max_value': 100},
        }
        
        result = await router_node(state)
        
        self.assertEqual(result['next_node'], 'stuck_detection')
    
    async def test_router_reflection_needed(self):
        """Test reflection routing."""
        state: AgentGraphState = {
            'session_id': 'test-123',
            'error_count': 0,
            'stuck_detected': False,
            'reflection_needed': True,
            'iteration_flag': {'current_value': 50, 'max_value': 100},
        }
        
        result = await router_node(state)
        
        self.assertEqual(result['next_node'], 'reflection')
    
    async def test_router_default_action(self):
        """Test default routing to action node."""
        state: AgentGraphState = {
            'session_id': 'test-123',
            'error_count': 0,
            'stuck_detected': False,
            'reflection_needed': False,
            'iteration_flag': {'current_value': 50, 'max_value': 100},
        }
        
        result = await router_node(state)
        
        self.assertEqual(result['next_node'], 'action')


class TestReflectionNode(unittest.IsolatedAsyncioTestCase):
    """Test reflection_node logic."""
    
    async def test_reflection_increments_count(self):
        """Test reflection count increment."""
        state: AgentGraphState = {
            'session_id': 'test-123',
            'reflection_count': 2,
            'reflection_needed': True,
        }
        
        result = await reflection_node(state)
        
        self.assertEqual(result['reflection_count'], 3)
        self.assertFalse(result['reflection_needed'])
        # Without context, routes to action as fallback
        self.assertEqual(result['next_node'], 'action')


class TestStuckDetectionNode(unittest.IsolatedAsyncioTestCase):
    """Test stuck_detection_node logic."""
    
    async def test_stuck_detection_triggers_reflection(self):
        """Test that stuck detection triggers reflection."""
        state: AgentGraphState = {
            'session_id': 'test-123',
            'stuck_detected': True,
        }
        
        result = await stuck_detection_node(state)
        
        self.assertFalse(result['stuck_detected'])
        self.assertTrue(result['reflection_needed'])
        self.assertEqual(result['next_node'], 'reflection')


class TestErrorHandlingNode(unittest.IsolatedAsyncioTestCase):
    """Test error_handling_node logic."""
    
    async def test_error_handling_fails_after_three_errors(self):
        """Test error handling fails after 3 errors."""
        state: AgentGraphState = {
            'session_id': 'test-123',
            'error_count': 3,
            'last_error': 'Critical error',
        }
        
        result = await error_handling_node(state)
        
        self.assertEqual(result['agent_state'], AgentState.ERROR.value)
        self.assertEqual(result['next_node'], 'finish')
        self.assertEqual(result['completion_reason'], 'too_many_errors')
    
    async def test_error_handling_attempts_recovery(self):
        """Test error handling attempts recovery."""
        state: AgentGraphState = {
            'session_id': 'test-123',
            'error_count': 1,
            'last_error': 'Recoverable error',
        }
        
        result = await error_handling_node(state)
        
        self.assertTrue(result['recovery_attempted'])
        self.assertEqual(result['next_node'], 'router')


class TestBudgetCheckNode(unittest.IsolatedAsyncioTestCase):
    """Test budget_check_node logic."""
    
    async def test_budget_check_no_budget(self):
        """Test budget check with no budget set."""
        state: AgentGraphState = {
            'session_id': 'test-123',
            'budget_flag': None,
        }
        
        result = await budget_check_node(state)
        
        self.assertEqual(result['next_node'], 'router')
    
    async def test_budget_check_exceeded(self):
        """Test budget check when exceeded."""
        state: AgentGraphState = {
            'session_id': 'test-123',
            'budget_flag': {'current_value': 60.0, 'max_value': 50.0},
        }
        
        result = await budget_check_node(state)
        
        self.assertTrue(result['budget_exceeded'])
        self.assertEqual(result['next_node'], 'finish')
    
    async def test_budget_check_within_limit(self):
        """Test budget check within limit."""
        state: AgentGraphState = {
            'session_id': 'test-123',
            'budget_flag': {'current_value': 30.0, 'max_value': 50.0},
        }
        
        result = await budget_check_node(state)
        
        self.assertEqual(result['next_node'], 'router')


class TestIterationCheckNode(unittest.IsolatedAsyncioTestCase):
    """Test iteration_check_node logic."""
    
    async def test_iteration_check_max_reached(self):
        """Test iteration check when max reached."""
        state: AgentGraphState = {
            'session_id': 'test-123',
            'iteration_flag': {'current_value': 100, 'max_value': 100},
        }
        
        result = await iteration_check_node(state)
        
        self.assertTrue(result['max_iterations_reached'])
        self.assertEqual(result['next_node'], 'finish')
    
    async def test_iteration_check_within_limit(self):
        """Test iteration check within limit."""
        state: AgentGraphState = {
            'session_id': 'test-123',
            'iteration_flag': {'current_value': 50, 'max_value': 100},
        }
        
        result = await iteration_check_node(state)
        
        self.assertEqual(result['next_node'], 'router')


class TestFireActNode(unittest.IsolatedAsyncioTestCase):
    """Test fireact_exploration_node logic."""
    
    async def test_fireact_clears_flag(self):
        """Test FireAct clears exploration flag."""
        state: AgentGraphState = {
            'session_id': 'test-123',
            'fireact_exploration_needed': True,
        }
        
        result = await fireact_exploration_node(state)
        
        self.assertFalse(result['fireact_exploration_needed'])
        # Without context, routes to action as fallback
        self.assertEqual(result['next_node'], 'action')


class TestSecurityCheckNode(unittest.IsolatedAsyncioTestCase):
    """Test security_check_node logic."""
    
    async def test_security_check_clears_flag(self):
        """Test security check clears risk flag."""
        state: AgentGraphState = {
            'session_id': 'test-123',
            'security_risk_detected': True,
            'security_risk_level': 'HIGH',
        }
        
        result = await security_check_node(state)
        
        self.assertFalse(result['security_risk_detected'])
        self.assertEqual(result['next_node'], 'router')


class TestTrajectoryLoggingNode(unittest.IsolatedAsyncioTestCase):
    """Test trajectory_logging_node logic."""
    
    async def test_trajectory_increments_step(self):
        """Test trajectory logging increments step."""
        state: AgentGraphState = {
            'session_id': 'test-123',
            'trajectory_step': 5,
        }
        
        result = await trajectory_logging_node(state)
        
        self.assertEqual(result['trajectory_step'], 6)
        self.assertEqual(result['next_node'], 'router')


class TestDelegateNode(unittest.IsolatedAsyncioTestCase):
    """Test delegate_node logic."""
    
    async def test_delegate_increments_level(self):
        """Test delegate node increments delegate level."""
        state: AgentGraphState = {
            'session_id': 'test-123',
            'delegate_level': 0,
        }
        
        result = await delegate_node(state)
        
        self.assertEqual(result['delegate_level'], 1)
        self.assertEqual(result['next_node'], 'router')


class TestConfirmationNode(unittest.IsolatedAsyncioTestCase):
    """Test confirmation_node logic."""
    
    async def test_confirmation_awaits_user(self):
        """Test confirmation node awaits user input."""
        state: AgentGraphState = {
            'session_id': 'test-123',
            'agent_state': AgentState.RUNNING.value,
        }
        
        result = await confirmation_node(state)
        
        self.assertEqual(result['agent_state'], AgentState.AWAITING_USER_CONFIRMATION.value)
        self.assertEqual(result['next_node'], 'router')


class TestFinishNode(unittest.IsolatedAsyncioTestCase):
    """Test finish_node logic."""
    
    async def test_finish_budget_exceeded(self):
        """Test finish with budget exceeded."""
        state: AgentGraphState = {
            'session_id': 'test-123',
            'budget_exceeded': True,
            'completion_reason': 'budget_exceeded',
        }
        
        result = await finish_node(state)
        
        self.assertEqual(result['agent_state'], AgentState.STOPPED.value)
        self.assertIsNone(result['next_node'])
    
    async def test_finish_max_iterations(self):
        """Test finish with max iterations."""
        state: AgentGraphState = {
            'session_id': 'test-123',
            'max_iterations_reached': True,
            'completion_reason': 'max_iterations',
        }
        
        result = await finish_node(state)
        
        self.assertEqual(result['agent_state'], AgentState.STOPPED.value)
    
    async def test_finish_too_many_errors(self):
        """Test finish with too many errors."""
        state: AgentGraphState = {
            'session_id': 'test-123',
            'error_count': 3,
            'completion_reason': 'too_many_errors',
        }
        
        result = await finish_node(state)
        
        self.assertEqual(result['agent_state'], AgentState.ERROR.value)
    
    async def test_finish_success(self):
        """Test finish with successful completion."""
        state: AgentGraphState = {
            'session_id': 'test-123',
            'completion_reason': 'completed',
        }
        
        result = await finish_node(state)
        
        self.assertEqual(result['agent_state'], AgentState.FINISHED.value)


class TestRouteNextNode(unittest.TestCase):
    """Test route_next_node routing function."""
    
    def test_route_to_end(self):
        """Test routing to END."""
        from langgraph.graph import END
        
        state: AgentGraphState = {'next_node': None}
        result = route_next_node(state)
        self.assertEqual(result, END)
        
        state = {'next_node': 'finish'}
        result = route_next_node(state)
        self.assertEqual(result, END)
    
    def test_route_to_node(self):
        """Test routing to specific node."""
        state: AgentGraphState = {'next_node': 'action'}
        result = route_next_node(state)
        self.assertEqual(result, 'action')


class TestGraphConstruction(unittest.TestCase):
    """Test StateGraph construction."""
    
    def test_graph_creation(self):
        """Test that graph is created successfully."""
        graph = create_agent_state_graph()
        
        self.assertIsNotNone(graph)
        # Graph should be compiled and ready to use


if __name__ == '__main__':
    unittest.main()
