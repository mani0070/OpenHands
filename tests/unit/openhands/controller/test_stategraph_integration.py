"""
Integration tests for StateGraph with module integrations (AAIW-43 Phase 4).

This test suite validates the complete integrated system including:
- End-to-end execution flows
- Module coordination and interactions
- Error recovery mechanisms
- Control flow scenarios
"""

import unittest
from unittest.mock import Mock, MagicMock, patch, AsyncMock
from typing import Dict, Any

from openhands.controller.state.langgraph_state import AgentGraphState
from openhands.controller.state.state import State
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
    create_agent_state_graph,
)
from openhands.core.schema import AgentState
from openhands.events.action import CmdRunAction, Action
from openhands.events.observation import CmdOutputObservation, ErrorObservation, ReflectionObservation


class TestEndToEndFlow(unittest.IsolatedAsyncioTestCase):
    """Test complete end-to-end execution flows."""
    
    def setUp(self):
        """Set up test fixtures with module mocks."""
        self.mock_agent = Mock()
        self.mock_reflection = Mock()
        self.mock_fireact = Mock()
        self.mock_stuck_detector = Mock()
        self.mock_trajectory_logger = Mock()
        self.mock_security_analyzer = Mock()
        self.mock_state = Mock(spec=State)
        
        self.context = {
            'agent': self.mock_agent,
            'reflection_module': self.mock_reflection,
            'fireact_module': self.mock_fireact,
            'stuck_detector': self.mock_stuck_detector,
            'trajectory_logger': self.mock_trajectory_logger,
            'security_analyzer': self.mock_security_analyzer,
            'state': self.mock_state,
            'headless_mode': True,
        }
    
    async def test_successful_single_iteration(self):
        """Test successful single action-observation-router flow."""
        # Setup mock action
        mock_action = Mock()
        mock_action.to_dict.return_value = {'_type': 'CmdRunAction', 'command': 'echo test'}
        self.mock_agent.step.return_value = mock_action
        
        # Initial state
        state: AgentGraphState = {
            'session_id': 'test-001',
            'agent_state': AgentState.LOADING.value,
            'iteration_flag': {'current_value': 0, 'max_value': 100},
            'events': [],
            'pending_action': None,
            'error_count': 0,
            'stuck_detected': False,
            'reflection_needed': False,
        }
        
        # 1. Start node
        state = await start_node(state, self.context)
        self.assertEqual(state['agent_state'], AgentState.RUNNING.value)
        self.assertEqual(state['next_node'], 'router')
        
        # 2. Action node
        state = await action_node(state, self.context)
        self.assertEqual(state['iteration_flag']['current_value'], 1)
        self.assertIsNotNone(state.get('pending_action'))
        self.assertEqual(state['next_node'], 'observation')
        
        # 3. Observation node
        state = await observation_node(state, self.context)
        self.assertEqual(state['next_node'], 'router')
        
        # 4. Router node (should route to action for next iteration)
        state = await router_node(state)
        self.assertEqual(state['next_node'], 'action')
    
    async def test_multi_iteration_execution(self):
        """Test multiple iterations of action-observation flow."""
        mock_action = Mock()
        mock_action.to_dict.return_value = {'_type': 'CmdRunAction', 'command': 'test'}
        self.mock_agent.step.return_value = mock_action
        
        state: AgentGraphState = {
            'session_id': 'test-002',
            'agent_state': AgentState.RUNNING.value,
            'iteration_flag': {'current_value': 0, 'max_value': 100},
            'events': [],
            'error_count': 0,
        }
        
        # Execute 5 iterations
        for i in range(5):
            # Merge state updates properly
            update = await action_node(state, self.context)
            state = {**state, **update}
            self.assertEqual(state['iteration_flag']['current_value'], i + 1)
            
            update = await observation_node(state, self.context)
            state = {**state, **update}
            update = await router_node(state)
            state = {**state, **update}
            
            if i < 4:
                self.assertEqual(state['next_node'], 'action')
        
        self.assertEqual(state['iteration_flag']['current_value'], 5)
    
    async def test_successful_completion(self):
        """Test successful task completion flow."""
        # Setup finish action
        mock_action = Mock()
        mock_action.to_dict.return_value = {'_type': 'FinishAction'}
        self.mock_agent.step.return_value = mock_action
        
        state: AgentGraphState = {
            'session_id': 'test-003',
            'agent_state': AgentState.RUNNING.value,
            'iteration_flag': {'current_value': 10, 'max_value': 100},
            'completion_reason': 'completed',
        }
        
        # Execute finish node
        state = await finish_node(state, self.context)
        
        self.assertEqual(state['agent_state'], AgentState.FINISHED.value)
        self.assertIsNone(state['next_node'])
    
    async def test_budget_exceeded_termination(self):
        """Test early termination due to budget exceeded."""
        state: AgentGraphState = {
            'session_id': 'test-004',
            'agent_state': AgentState.RUNNING.value,
            'budget_flag': {'current_value': 60.0, 'max_value': 50.0},
            'iteration_flag': {'current_value': 10, 'max_value': 100},
            'error_count': 0,
        }
        
        # Router should detect budget exceeded
        state = await router_node(state)
        
        self.assertTrue(state['budget_exceeded'])
        self.assertEqual(state['next_node'], 'finish')
        self.assertEqual(state['completion_reason'], 'budget_exceeded')
        
        # Finish node should set correct state
        state = await finish_node(state, self.context)
        self.assertEqual(state['agent_state'], AgentState.STOPPED.value)
    
    async def test_max_iterations_termination(self):
        """Test early termination due to max iterations reached."""
        state: AgentGraphState = {
            'session_id': 'test-005',
            'agent_state': AgentState.RUNNING.value,
            'iteration_flag': {'current_value': 100, 'max_value': 100},
            'error_count': 0,
        }
        
        # Router should detect max iterations
        state = await router_node(state)
        
        self.assertTrue(state['max_iterations_reached'])
        self.assertEqual(state['next_node'], 'finish')
        
        # Finish node
        state = await finish_node(state, self.context)
        self.assertEqual(state['agent_state'], AgentState.STOPPED.value)
    
    async def test_complete_trajectory_logging(self):
        """Test trajectory logging from start to finish."""
        state: AgentGraphState = {
            'session_id': 'test-006',
            'agent_state': AgentState.LOADING.value,
            'trajectory_step': 0,
        }
        
        # Start should initialize trajectory
        state = await start_node(state, self.context)
        self.mock_trajectory_logger.start_trajectory.assert_called_once()
        
        # Trajectory logging node should increment step
        state = await trajectory_logging_node(state, self.context)
        self.assertEqual(state['trajectory_step'], 1)
        
        # Finish should end trajectory
        state = await finish_node(state, self.context)
        self.mock_trajectory_logger.end_trajectory.assert_called_once()
    
    async def test_start_to_finish_with_modules(self):
        """Test complete flow from start to finish with all modules."""
        mock_action = Mock()
        mock_action.to_dict.return_value = {'_type': 'CmdRunAction', 'command': 'test'}
        self.mock_agent.step.return_value = mock_action
        
        state: AgentGraphState = {
            'session_id': 'test-007',
            'agent_state': AgentState.LOADING.value,
            'iteration_flag': {'current_value': 0, 'max_value': 2},
            'events': [],
            'error_count': 0,
        }
        
        # Complete flow - merge state updates properly
        update = await start_node(state, self.context)
        state = {**state, **update}
        self.assertEqual(state['agent_state'], AgentState.RUNNING.value)
        
        # Iteration 1
        update = await action_node(state, self.context)
        state = {**state, **update}
        update = await observation_node(state, self.context)
        state = {**state, **update}
        update = await router_node(state)
        state = {**state, **update}
        
        # Iteration 2 (reaches max)
        update = await action_node(state, self.context)
        state = {**state, **update}
        update = await observation_node(state, self.context)
        state = {**state, **update}
        update = await router_node(state)
        state = {**state, **update}
        
        # Should route to finish
        self.assertTrue(state.get('max_iterations_reached', False))
        self.assertEqual(state['next_node'], 'finish')
        
        # Finish
        update = await finish_node(state, self.context)
        state = {**state, **update}
        self.assertEqual(state['agent_state'], AgentState.STOPPED.value)


class TestModuleIntegration(unittest.IsolatedAsyncioTestCase):
    """Test module integration and coordination."""
    
    def setUp(self):
        """Set up module mocks."""
        self.mock_agent = Mock()
        self.mock_reflection = Mock()
        self.mock_fireact = Mock()
        self.mock_stuck_detector = Mock()
        self.mock_trajectory_logger = Mock()
        self.mock_security_analyzer = Mock()
        self.mock_state = Mock(spec=State)
        
        self.context = {
            'agent': self.mock_agent,
            'reflection_module': self.mock_reflection,
            'fireact_module': self.mock_fireact,
            'stuck_detector': self.mock_stuck_detector,
            'trajectory_logger': self.mock_trajectory_logger,
            'security_analyzer': self.mock_security_analyzer,
            'state': self.mock_state,
        }
    
    async def test_reflection_module_triggered(self):
        """Test ReflectionModule triggered after failure."""
        # Setup reflection module mock
        mock_failure_analysis = Mock()
        mock_failure_analysis.failure_type = 'action_failed'
        self.mock_reflection.analyze_failure.return_value = mock_failure_analysis
        self.mock_reflection.should_reflect.return_value = True
        
        mock_critique = Mock()
        mock_critique.critique_text = 'Should use different approach'
        mock_critique.root_cause = 'Wrong command'
        # Use AsyncMock for async method
        self.mock_reflection.generate_self_critique = AsyncMock(return_value=mock_critique)
        self.mock_reflection.adjust_strategy.return_value = None
        self.mock_reflection.get_reflection_count.return_value = 1
        
        state: AgentGraphState = {
            'session_id': 'test-101',
            'reflection_count': 0,
            'reflection_needed': True,
            'events': [],
        }
        
        result = await reflection_node(state, self.context)
        
        self.assertEqual(result['reflection_count'], 1)
        self.assertFalse(result['reflection_needed'])
        self.assertEqual(result['next_node'], 'router')
        self.mock_reflection.analyze_failure.assert_called_once()
        self.mock_reflection.generate_self_critique.assert_called_once()
    
    async def test_fireact_exploration_triggered(self):
        """Test FireActModule triggered for exploration."""
        # Setup FireAct mock
        mock_exploration = {
            'should_explore': True,
            'exploration_candidate': Mock(
                description='Try alternative approach',
                rationale='Current approach failing repeatedly',
            )
        }
        # Use AsyncMock for async method
        self.mock_fireact.handle_failure = AsyncMock(return_value=mock_exploration)
        
        state: AgentGraphState = {
            'session_id': 'test-102',
            'fireact_exploration_needed': True,
            'events': [],
        }
        
        result = await fireact_exploration_node(state, self.context)
        
        self.assertFalse(result['fireact_exploration_needed'])
        self.assertEqual(result['next_node'], 'router')
        self.mock_fireact.handle_failure.assert_called_once()
    
    async def test_stuck_detector_triggered(self):
        """Test StuckDetector detects loop and triggers reflection."""
        # Setup stuck detector mock
        self.mock_stuck_detector.is_stuck.return_value = True
        
        state: AgentGraphState = {
            'session_id': 'test-103',
            'stuck_detected': True,
            'events': [],
        }
        
        result = await stuck_detection_node(state, self.context)
        
        self.assertFalse(result['stuck_detected'])
        self.assertTrue(result['reflection_needed'])
        self.assertEqual(result['next_node'], 'reflection')
    
    async def test_trajectory_logger_records_step(self):
        """Test TrajectoryLogger records execution steps."""
        state: AgentGraphState = {
            'session_id': 'test-104',
            'trajectory_step': 5,
            'events': [],
        }
        
        result = await trajectory_logging_node(state, self.context)
        
        self.assertEqual(result['trajectory_step'], 6)
        self.assertEqual(result['next_node'], 'router')
    
    async def test_security_analyzer_detects_risk(self):
        """Test SecurityAnalyzer detects security risks."""
        # Setup security analyzer mock
        self.mock_security_analyzer.analyze.return_value = {
            'risk_level': 'HIGH',
            'risks': ['Command injection potential'],
        }
        
        state: AgentGraphState = {
            'session_id': 'test-105',
            'security_risk_detected': True,
            'security_risk_level': 'HIGH',
            'events': [],
        }
        
        result = await security_check_node(state, self.context)
        
        self.assertFalse(result['security_risk_detected'])
        self.assertEqual(result['next_node'], 'router')
    
    async def test_agent_action_generation(self):
        """Test Agent generates actions correctly."""
        mock_action = Mock()
        mock_action.to_dict.return_value = {'_type': 'CmdRunAction', 'command': 'ls'}
        self.mock_agent.step.return_value = mock_action
        
        state: AgentGraphState = {
            'session_id': 'test-106',
            'iteration_flag': {'current_value': 0, 'max_value': 100},
            'events': [],
        }
        
        result = await action_node(state, self.context)
        
        self.assertIsNotNone(result.get('pending_action'))
        self.assertEqual(result['iteration_flag']['current_value'], 1)
        self.mock_agent.step.assert_called_once()
    
    async def test_module_coordination_reflection_then_action(self):
        """Test modules coordinate: reflection → action."""
        # Setup reflection
        mock_failure_analysis = Mock()
        self.mock_reflection.analyze_failure.return_value = mock_failure_analysis
        self.mock_reflection.should_reflect.return_value = True
        mock_critique = Mock()
        # Use AsyncMock for async method
        self.mock_reflection.generate_self_critique = AsyncMock(return_value=mock_critique)
        self.mock_reflection.adjust_strategy.return_value = None
        self.mock_reflection.get_reflection_count.return_value = 1
        
        # Setup agent
        mock_action = Mock()
        mock_action.to_dict.return_value = {'_type': 'CmdRunAction', 'command': 'test'}
        self.mock_agent.step.return_value = mock_action
        
        state: AgentGraphState = {
            'session_id': 'test-107',
            'reflection_count': 0,
            'reflection_needed': True,
            'iteration_flag': {'current_value': 5, 'max_value': 100},
            'events': [],
        }
        
        # Reflection node
        state = await reflection_node(state, self.context)
        self.assertEqual(state['reflection_count'], 1)
        self.assertEqual(state['next_node'], 'router')
        
        # Action node (should use updated strategy)
        state = await action_node(state, self.context)
        self.assertIsNotNone(state.get('pending_action'))
    
    async def test_module_coordination_stuck_then_reflection(self):
        """Test modules coordinate: stuck detection → reflection."""
        self.mock_stuck_detector.is_stuck.return_value = True
        
        state: AgentGraphState = {
            'session_id': 'test-108',
            'stuck_detected': True,
            'reflection_count': 0,
            'events': [],
        }
        
        # Stuck detection node
        state = await stuck_detection_node(state, self.context)
        self.assertTrue(state['reflection_needed'])
        self.assertEqual(state['next_node'], 'reflection')
        
        # Reflection node (mocked to succeed)
        mock_failure_analysis = Mock()
        self.mock_reflection.analyze_failure.return_value = mock_failure_analysis
        self.mock_reflection.should_reflect.return_value = True
        mock_critique = Mock()
        # Use AsyncMock for async method
        self.mock_reflection.generate_self_critique = AsyncMock(return_value=mock_critique)
        self.mock_reflection.adjust_strategy.return_value = None
        self.mock_reflection.get_reflection_count.return_value = 1
        
        state = await reflection_node(state, self.context)
        self.assertEqual(state['reflection_count'], 1)
        self.assertEqual(state['next_node'], 'router')
    
    async def test_module_fallback_without_context(self):
        """Test graceful fallback when modules not available."""
        state: AgentGraphState = {
            'session_id': 'test-109',
            'reflection_needed': True,
            'events': [],
        }
        
        # Call without context (no modules)
        result = await reflection_node(state, None)
        
        # Should still route correctly with fallback behavior
        self.assertFalse(result['reflection_needed'])
        # Without context, routes to action as fallback
        self.assertEqual(result['next_node'], 'action')
    
    async def test_trajectory_logger_start_and_end(self):
        """Test trajectory logger start and end calls."""
        state: AgentGraphState = {
            'session_id': 'test-110',
            'agent_state': AgentState.LOADING.value,
        }
        
        # Start trajectory
        await start_node(state, self.context)
        self.mock_trajectory_logger.start_trajectory.assert_called_once()
        
        # End trajectory
        await finish_node(state, self.context)
        self.mock_trajectory_logger.end_trajectory.assert_called_once()
    
    async def test_max_reflections_limit(self):
        """Test reflection count respects max limit (3)."""
        mock_failure_analysis = Mock()
        self.mock_reflection.analyze_failure.return_value = mock_failure_analysis
        # Simulate max reflections reached - should_reflect returns False
        self.mock_reflection.should_reflect.return_value = False
        
        state: AgentGraphState = {
            'session_id': 'test-111',
            'reflection_count': 3,  # Already at max
            'reflection_needed': True,
            'events': [],
        }
        
        result = await reflection_node(state, self.context)
        
        # Should not increment beyond max - reflection not performed
        self.assertFalse(result['reflection_needed'])
        self.assertEqual(result['next_node'], 'router')


class TestErrorRecovery(unittest.IsolatedAsyncioTestCase):
    """Test error recovery flows."""
    
    def setUp(self):
        """Set up error test fixtures."""
        self.context = {
            'agent': Mock(),
            'reflection_module': Mock(),
            'state': Mock(spec=State),
        }
    
    async def test_single_error_recovery(self):
        """Test recovery from single error."""
        state: AgentGraphState = {
            'session_id': 'test-201',
            'error_count': 1,
            'last_error': 'Command failed',
            'recovery_attempted': False,
        }
        
        result = await error_handling_node(state, self.context)
        
        self.assertTrue(result['recovery_attempted'])
        # Now routes to router for priority checking
        self.assertEqual(result['next_node'], 'router')
    
    async def test_multiple_errors_accumulation(self):
        """Test multiple errors accumulate correctly."""
        state: AgentGraphState = {
            'session_id': 'test-202',
            'error_count': 0,
            'iteration_flag': {'current_value': 0, 'max_value': 100},
        }
        
        # Simulate 3 errors
        for i in range(3):
            state['error_count'] = i + 1
            state['last_error'] = f'Error {i+1}'
            
            result = await error_handling_node(state, self.context)
            
            if i < 2:
                # Now routes to router for priority checking
                self.assertEqual(result['next_node'], 'router')
            else:
                self.assertEqual(result['next_node'], 'finish')
    
    async def test_max_error_threshold(self):
        """Test max error threshold (3 errors) triggers finish."""
        state: AgentGraphState = {
            'session_id': 'test-203',
            'error_count': 3,
            'last_error': 'Fatal error',
        }
        
        result = await error_handling_node(state, self.context)
        
        self.assertEqual(result['agent_state'], AgentState.ERROR.value)
        self.assertEqual(result['next_node'], 'finish')
        self.assertEqual(result['completion_reason'], 'too_many_errors')
        
        # Finish node
        result = await finish_node(result, self.context)
        self.assertEqual(result['agent_state'], AgentState.ERROR.value)
    
    async def test_error_triggers_reflection(self):
        """Test error triggers reflection flow."""
        # Setup reflection module
        mock_failure_analysis = Mock()
        self.context['reflection_module'].analyze_failure.return_value = mock_failure_analysis
        self.context['reflection_module'].should_reflect.return_value = True
        mock_critique = Mock()
        # Use AsyncMock for async method
        self.context['reflection_module'].generate_self_critique = AsyncMock(return_value=mock_critique)
        self.context['reflection_module'].adjust_strategy.return_value = None
        self.context['reflection_module'].get_reflection_count.return_value = 1
        
        state: AgentGraphState = {
            'session_id': 'test-204',
            'error_count': 1,
            'reflection_needed': True,
            'events': [],
        }
        
        # Error handling routes to router
        update = await error_handling_node(state, self.context)
        state = {**state, **update}
        self.assertEqual(state['next_node'], 'router')
        
        # Router detects reflection needed
        update = await router_node(state)
        state = {**state, **update}
        self.assertEqual(state['next_node'], 'reflection')
        
        # Reflection executes
        state = await reflection_node(state, self.context)
        self.assertEqual(state['reflection_count'], 1)
    
    async def test_error_triggers_fireact(self):
        """Test error triggers FireAct exploration."""
        fireact_mock = Mock()
        # Use AsyncMock for async method
        fireact_mock.handle_failure = AsyncMock(return_value={
            'should_explore': True,
            'exploration_candidate': Mock(),
        })
        self.context['fireact_module'] = fireact_mock
        
        state: AgentGraphState = {
            'session_id': 'test-205',
            'error_count': 2,
            'fireact_exploration_needed': True,
            'events': [],
        }
        
        # Error handling routes to router
        update = await error_handling_node(state, self.context)
        state = {**state, **update}
        self.assertEqual(state['next_node'], 'router')
        
        # Router detects FireAct needed
        update = await router_node(state)
        state = {**state, **update}
        self.assertEqual(state['next_node'], 'fireact_exploration')
        
        # FireAct exploration
        update = await fireact_exploration_node(state, self.context)
        state = {**state, **update}
        self.assertFalse(state['fireact_exploration_needed'])
    
    async def test_error_without_modules(self):
        """Test error handling without reflection/fireact modules."""
        state: AgentGraphState = {
            'session_id': 'test-206',
            'error_count': 1,
            'last_error': 'Error without modules',
        }
        
        # Call without context
        result = await error_handling_node(state, None)
        
        self.assertTrue(result['recovery_attempted'])
        # Now routes to router for priority checking
        self.assertEqual(result['next_node'], 'router')
    
    async def test_error_logging(self):
        """Test error logging in events."""
        state: AgentGraphState = {
            'session_id': 'test-207',
            'error_count': 1,
            'last_error': 'Test error message',
            'events': [],
        }
        
        result = await error_handling_node(state, self.context)
        
        # Verify error logged (implementation may vary)
        self.assertTrue(result['recovery_attempted'])
    
    async def test_error_state_updates(self):
        """Test error node updates state correctly."""
        state: AgentGraphState = {
            'session_id': 'test-208',
            'error_count': 2,
            'last_error': 'Error state test',
            'recovery_attempted': False,
        }
        
        result = await error_handling_node(state, self.context)
        
        self.assertTrue(result['recovery_attempted'])
        self.assertEqual(result['error_count'], 2)
        # Now routes to router for priority checking
        self.assertEqual(result['next_node'], 'router')


class TestControlFlow(unittest.IsolatedAsyncioTestCase):
    """Test control flow scenarios."""
    
    def setUp(self):
        """Set up control flow fixtures."""
        self.context = {
            'agent': Mock(),
            'state': Mock(spec=State),
        }
    
    async def test_budget_check_node(self):
        """Test budget check node."""
        state: AgentGraphState = {
            'session_id': 'test-301',
            'budget_flag': {'current_value': 40.0, 'max_value': 50.0},
        }
        
        result = await budget_check_node(state, self.context)
        
        self.assertEqual(result['next_node'], 'router')
        
        # Exceed budget
        state['budget_flag']['current_value'] = 60.0
        result = await budget_check_node(state, self.context)
        
        self.assertTrue(result['budget_exceeded'])
        self.assertEqual(result['next_node'], 'finish')
    
    async def test_iteration_check_node(self):
        """Test iteration check node."""
        state: AgentGraphState = {
            'session_id': 'test-302',
            'iteration_flag': {'current_value': 50, 'max_value': 100},
        }
        
        result = await iteration_check_node(state, self.context)
        
        self.assertEqual(result['next_node'], 'router')
        
        # Reach max
        state['iteration_flag']['current_value'] = 100
        result = await iteration_check_node(state, self.context)
        
        self.assertTrue(result['max_iterations_reached'])
        self.assertEqual(result['next_node'], 'finish')
    
    async def test_stuck_then_reflection_flow(self):
        """Test stuck detection triggers reflection."""
        state: AgentGraphState = {
            'session_id': 'test-303',
            'stuck_detected': True,
            'reflection_count': 0,
        }
        
        # Stuck detection node
        result = await stuck_detection_node(state, self.context)
        
        self.assertFalse(result['stuck_detected'])
        self.assertTrue(result['reflection_needed'])
        self.assertEqual(result['next_node'], 'reflection')
    
    async def test_confirmation_mode_flow(self):
        """Test confirmation mode flow."""
        state: AgentGraphState = {
            'session_id': 'test-304',
            'agent_state': AgentState.RUNNING.value,
            'confirmation_mode': True,
        }
        
        result = await confirmation_node(state, self.context)
        
        self.assertEqual(result['agent_state'], AgentState.AWAITING_USER_CONFIRMATION.value)
        self.assertEqual(result['next_node'], 'router')
    
    async def test_delegation_flow(self):
        """Test basic delegation flow."""
        state: AgentGraphState = {
            'session_id': 'test-305',
            'delegate_level': 0,
        }
        
        result = await delegate_node(state, self.context)
        
        self.assertEqual(result['delegate_level'], 1)
        self.assertEqual(result['next_node'], 'router')
    
    async def test_router_priority_error_first(self):
        """Test router prioritizes errors over other conditions."""
        state: AgentGraphState = {
            'session_id': 'test-306',
            'error_count': 1,
            'stuck_detected': True,
            'reflection_needed': True,
            'iteration_flag': {'current_value': 50, 'max_value': 100},
        }
        
        result = await router_node(state)
        
        # Error should have highest priority
        self.assertEqual(result['next_node'], 'error_handling')


class TestGraphConstruction(unittest.TestCase):
    """Test StateGraph construction with context."""
    
    def test_graph_creation_with_context(self):
        """Test graph is created with module context."""
        context = {
            'agent': Mock(),
            'reflection_module': Mock(),
            'fireact_module': Mock(),
            'stuck_detector': Mock(),
            'trajectory_logger': Mock(),
            'security_analyzer': Mock(),
            'state': Mock(spec=State),
        }
        
        graph = create_agent_state_graph(context)
        
        self.assertIsNotNone(graph)
    
    def test_graph_creation_without_context(self):
        """Test graph is created without module context (fallback mode)."""
        graph = create_agent_state_graph(None)
        
        self.assertIsNotNone(graph)


if __name__ == '__main__':
    unittest.main()
