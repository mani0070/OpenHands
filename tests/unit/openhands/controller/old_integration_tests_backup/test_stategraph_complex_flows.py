"""
Complex integration flow tests for StateGraph controller.

Tests multi-module coordination, realistic scenarios, state machine patterns,
and production-like workflows.
"""

import asyncio
import unittest
from typing import Any
from unittest.mock import AsyncMock, Mock

import pytest

from openhands.controller.state.langgraph_state import AgentGraphState
from openhands.controller.stategraph_controller import (
    create_agent_state_graph,
    reflection_node,
    fireact_exploration_node,
    stuck_detection_node,
    security_check_node,
    router_node,
)
from openhands.core.logger import openhands_logger as logger
from openhands.events.action import (
    AgentFinishAction,
    BrowseInteractiveAction,
    CmdRunAction,
    FileReadAction,
    FileWriteAction,
    MessageAction,
    NullAction,
)
from openhands.events.observation import (
    CmdOutputObservation,
    ErrorObservation,
    FileReadObservation,
    NullObservation,
)


class TestStateGraphComplexFlows(unittest.IsolatedAsyncioTestCase):
    """Complex integration flow tests for StateGraph."""

    def setUp(self):
        """Set up test fixtures."""
        self.maxDiff = None

    # ==================== Multi-Module Coordination ====================

    async def test_reflection_then_fireact_sequence(self):
        """Test reflection followed by FireAct exploration."""
        # Create mock modules
        mock_reflection = Mock()
        mock_reflection.analyze_failure = Mock(
            return_value={'type': 'logic_error', 'severity': 'high'}
        )
        mock_reflection.should_reflect = Mock(return_value=True)
        mock_reflection.generate_self_critique = AsyncMock(
            return_value='Need to explore alternatives'
        )
        mock_reflection.adjust_strategy = Mock(
            return_value='Try different approach'
        )
        
        mock_fireact = Mock()
        mock_fireact.handle_failure = AsyncMock(
            return_value={
                'exploration_needed': True,
                'candidates': ['Approach A', 'Approach B'],
            }
        )
        
        state: AgentGraphState = {
            'iteration': 1,
            'max_iterations': 100,
            'confirmation_mode': False,
            'agent_stuck_in_loop': False,
            'budget_control': {'total_budget_used': 0.0, 'budget_limit': 100.0},
            'error_count': 1,
            'last_error': 'Logic error',
            'in_error_recovery': False,
            'next_node': 'reflection',
            'history': [],
            'delegate_level': 0,
            'is_delegated': False,
            'delegate_states': [],
            'latest_action': CmdRunAction(command='test'),
            'latest_observation': ErrorObservation('Command failed'),
            'pending_action': None,
            'reflection_count': 0,
            'last_reflection_critique': None,
            'stuck_detection_count': 0,
            'fireact_exploration_count': 0,
            'security_risk_level': 0,
            'trajectory_id': 'multi_module_1',
            'agent_ref': None,
            'runtime_ref': None,
        }
        
        context = {
            'reflection_module': mock_reflection,
            'fireact_module': mock_fireact,
        }
        
        # Step 1: Reflection
        # reflection_node imported at top
        # Use reflection_node directly
        result = await reflection_node(state, context)
        
        self.assertEqual(result['reflection_count'], 1)
        self.assertIsNotNone(result['last_reflection_critique'])
        
        # Step 2: FireAct exploration
        result['next_node'] = 'fireact_exploration'
        from openhands.controller.stategraph_controller import (
            create_fireact_exploration_node,
        )
        # Use fireact_exploration_node directly
        result = await fireact_exploration_node(result, context)
        
        self.assertEqual(result['fireact_exploration_count'], 1)
        logger.info('Reflection → FireAct sequence completed')

    async def test_stuck_detection_triggers_reflection(self):
        """Test stuck detection triggering reflection for recovery."""
        mock_stuck = Mock()
        mock_stuck.is_stuck = Mock(return_value=True)
        
        mock_reflection = Mock()
        mock_reflection.analyze_failure = Mock(
            return_value={'type': 'stuck_loop', 'severity': 'medium'}
        )
        mock_reflection.should_reflect = Mock(return_value=True)
        mock_reflection.generate_self_critique = AsyncMock(
            return_value='Stuck in loop, need new strategy'
        )
        mock_reflection.adjust_strategy = Mock(
            return_value='Break loop with different action'
        )
        
        state: AgentGraphState = {
            'iteration': 10,
            'max_iterations': 100,
            'confirmation_mode': False,
            'agent_stuck_in_loop': False,
            'budget_control': {'total_budget_used': 10.0, 'budget_limit': 100.0},
            'error_count': 0,
            'last_error': None,
            'in_error_recovery': False,
            'next_node': 'stuck_detection',
            'history': [{'action': NullAction(), 'observation': NullObservation('')}] * 10,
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
            'trajectory_id': 'stuck_flow',
            'agent_ref': None,
            'runtime_ref': None,
        }
        
        context = {
            'stuck_detector': mock_stuck,
            'reflection_module': mock_reflection,
        }
        
        # Detect stuck
        # stuck_detection_node imported at top
        # Use stuck_detection_node directly
        result = await stuck_detection_node(state, context)
        
        self.assertTrue(result['agent_stuck_in_loop'])
        self.assertEqual(result['stuck_detection_count'], 1)
        
        # Router should prioritize reflection for stuck state
        result['next_node'] = 'router'
        # router_node imported at top
        # Use router_node directly
        route_result = await router_node(result, context)
        
        # Should route to reflection
        self.assertEqual(route_result['next_node'], 'reflection')
        logger.info('Stuck → Reflection flow completed')

    async def test_error_security_reflection_chain(self):
        """Test error triggering security check then reflection."""
        mock_security = Mock()
        mock_security.analyze_security = Mock(return_value=5)  # Medium risk
        
        mock_reflection = Mock()
        mock_reflection.analyze_failure = Mock(
            return_value={'type': 'security_concern', 'severity': 'high'}
        )
        mock_reflection.should_reflect = Mock(return_value=True)
        mock_reflection.generate_self_critique = AsyncMock(
            return_value='Security risk detected, adjust approach'
        )
        mock_reflection.adjust_strategy = Mock(
            return_value='Use safer alternative'
        )
        
        state: AgentGraphState = {
            'iteration': 1,
            'max_iterations': 100,
            'confirmation_mode': False,
            'agent_stuck_in_loop': False,
            'budget_control': {'total_budget_used': 0.0, 'budget_limit': 100.0},
            'error_count': 1,
            'last_error': 'Unsafe operation',
            'in_error_recovery': False,
            'next_node': 'security_check',
            'history': [],
            'delegate_level': 0,
            'is_delegated': False,
            'delegate_states': [],
            'latest_action': CmdRunAction(command='rm -rf /'),
            'latest_observation': ErrorObservation('Blocked'),
            'pending_action': CmdRunAction(command='rm -rf /'),
            'reflection_count': 0,
            'last_reflection_critique': None,
            'stuck_detection_count': 0,
            'fireact_exploration_count': 0,
            'security_risk_level': 0,
            'trajectory_id': 'security_flow',
            'agent_ref': None,
            'runtime_ref': None,
        }
        
        context = {
            'security_analyzer': mock_security,
            'reflection_module': mock_reflection,
        }
        
        # Security check
        # security_check_node imported at top
        # Use security_check_node directly
        result = await security_check_node(state, context)
        
        self.assertEqual(result['security_risk_level'], 5)
        
        # Reflection after security concern
        result['next_node'] = 'reflection'
        # reflection_node imported at top
        # Use reflection_node directly
        result = await reflection_node(result, context)
        
        self.assertEqual(result['reflection_count'], 1)
        logger.info('Error → Security → Reflection chain completed')

    async def test_all_modules_triggered_in_one_run(self):
        """Test scenario where all modules are triggered."""
        # Create all modules
        mock_agent = Mock()
        mock_agent.step = AsyncMock(return_value=CmdRunAction(command='test'))
        mock_agent.llm = Mock()
        
        mock_reflection = Mock()
        mock_reflection.analyze_failure = Mock(return_value={'type': 'error'})
        mock_reflection.should_reflect = Mock(return_value=False)
        
        mock_stuck = Mock()
        mock_stuck.is_stuck = Mock(return_value=False)
        
        mock_fireact = Mock()
        mock_fireact.handle_failure = AsyncMock(return_value={'exploration_needed': False})
        
        mock_security = Mock()
        mock_security.analyze_security = Mock(return_value=0)
        
        mock_trajectory = Mock()
        mock_trajectory.start_trajectory = AsyncMock()
        mock_trajectory.log_step = AsyncMock()
        mock_trajectory.end_trajectory = AsyncMock()
        
        state: AgentGraphState = {
            'iteration': 0,
            'max_iterations': 3,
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
            'trajectory_id': 'all_modules',
            'agent_ref': mock_agent,
            'runtime_ref': None,
        }
        
        context = {
            'agent': mock_agent,
            'reflection_module': mock_reflection,
            'stuck_detector': mock_stuck,
            'fireact_module': mock_fireact,
            'security_analyzer': mock_security,
            'trajectory_logger': mock_trajectory,
        }
        
        graph = create_agent_state_graph(context)
        compiled_graph = graph
        
        # Execute with all modules
        result = await compiled_graph.ainvoke(state)
        
        # Should complete successfully
        self.assertEqual(result['iteration'], 3)
        logger.info('All modules integration completed')

    # ==================== Realistic Scenarios ====================

    async def test_code_review_workflow(self):
        """Test realistic code review workflow."""
        # Simulate: Read code → Analyze → Provide feedback
        mock_agent = Mock()
        mock_agent.llm = Mock()
        
        # Mock agent actions for workflow
        actions = [
            FileReadAction(path='code.py'),
            MessageAction(content='Analyzing code...'),
            MessageAction(content='Code review feedback'),
            AgentFinishAction(),
        ]
        mock_agent.step = AsyncMock(side_effect=actions)
        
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
            'trajectory_id': 'code_review',
            'agent_ref': mock_agent,
            'runtime_ref': None,
        }
        
        context = {'agent': mock_agent}
        graph = create_agent_state_graph(context)
        compiled_graph = graph
        
        result = await compiled_graph.ainvoke(state)
        
        # Should complete workflow
        self.assertIsInstance(result['latest_action'], AgentFinishAction)
        logger.info('Code review workflow completed')

    async def test_bug_fixing_workflow(self):
        """Test realistic bug fixing workflow."""
        # Simulate: Identify bug → Debug → Fix → Test
        mock_agent = Mock()
        mock_agent.llm = Mock()
        
        actions = [
            CmdRunAction(command='pytest test_bug.py'),  # Fails
            FileReadAction(path='bug.py'),
            FileWriteAction(path='bug.py', content='fixed_code'),
            CmdRunAction(command='pytest test_bug.py'),  # Passes
            AgentFinishAction(),
        ]
        mock_agent.step = AsyncMock(side_effect=actions)
        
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
            'trajectory_id': 'bug_fix',
            'agent_ref': mock_agent,
            'runtime_ref': None,
        }
        
        context = {'agent': mock_agent}
        graph = create_agent_state_graph(context)
        compiled_graph = graph
        
        result = await compiled_graph.ainvoke(state)
        
        self.assertIsInstance(result['latest_action'], AgentFinishAction)
        logger.info('Bug fixing workflow completed')

    async def test_research_and_document_flow(self):
        """Test research and documentation workflow."""
        # Simulate: Browse → Research → Summarize → Document
        mock_agent = Mock()
        mock_agent.llm = Mock()
        
        actions = [
            BrowseInteractiveAction(url='https://docs.example.com'),
            MessageAction(content='Researching topic...'),
            MessageAction(content='Summarizing findings...'),
            FileWriteAction(path='research.md', content='Documentation'),
            AgentFinishAction(),
        ]
        mock_agent.step = AsyncMock(side_effect=actions)
        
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
            'trajectory_id': 'research',
            'agent_ref': mock_agent,
            'runtime_ref': None,
        }
        
        context = {'agent': mock_agent}
        graph = create_agent_state_graph(context)
        compiled_graph = graph
        
        result = await compiled_graph.ainvoke(state)
        
        self.assertIsInstance(result['latest_action'], AgentFinishAction)
        logger.info('Research and documentation workflow completed')

    # ==================== State Machine Patterns ====================

    async def test_conditional_branching_based_on_state(self):
        """Test conditional routing based on state conditions."""
        # Test different routing based on error_count
        # router_node imported at top
        # Use router_node directly
        
        # Case 1: No errors → action
        state_no_error: AgentGraphState = {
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
            'latest_action': NullAction(),
            'latest_observation': NullObservation(''),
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
        
        result1 = await router_node(state_no_error, None)
        self.assertEqual(result1['next_node'], 'action')
        
        # Case 2: Has errors → error_handling first
        state_with_error: AgentGraphState = {
            **state_no_error,
            'error_count': 1,
            'last_error': 'Test error',
            'latest_observation': ErrorObservation('Error'),
        }
        
        result2 = await router_node(state_with_error, None)
        self.assertEqual(result2['next_node'], 'error_handling')
        
        logger.info('Conditional branching validated')

    async def test_loop_detection_and_breaking(self):
        """Test loop detection and prevention."""
        mock_stuck = Mock()
        # First calls return False, then True (loop detected)
        mock_stuck.is_stuck = Mock(side_effect=[False, False, True])
        
        state: AgentGraphState = {
            'iteration': 1,
            'max_iterations': 100,
            'confirmation_mode': False,
            'agent_stuck_in_loop': False,
            'budget_control': {'total_budget_used': 0.0, 'budget_limit': 100.0},
            'error_count': 0,
            'last_error': None,
            'in_error_recovery': False,
            'next_node': 'stuck_detection',
            'history': [{'action': NullAction(), 'observation': NullObservation('')}] * 5,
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
            'trajectory_id': 'loop_detection',
            'agent_ref': None,
            'runtime_ref': None,
        }
        
        context = {'stuck_detector': mock_stuck}
        # stuck_detection_node imported at top
        # Use stuck_detection_node directly
        
        # Run detection multiple times
        for i in range(3):
            result = await stuck_detection_node(state, context)
            state.update(result)
        
        # Should detect loop on third run
        self.assertTrue(state['agent_stuck_in_loop'])
        logger.info('Loop detection working correctly')

    # ==================== Production-Like Flows ====================

    async def test_complete_agent_lifecycle(self):
        """Test complete agent lifecycle from start to finish."""
        mock_agent = Mock()
        mock_agent.llm = Mock()
        
        # Simulate full lifecycle
        actions = [
            MessageAction(content='Task 1'),
            MessageAction(content='Task 2'),
            MessageAction(content='Task 3'),
            AgentFinishAction(),
        ]
        mock_agent.step = AsyncMock(side_effect=actions)
        
        mock_trajectory = Mock()
        mock_trajectory.start_trajectory = AsyncMock()
        mock_trajectory.log_step = AsyncMock()
        mock_trajectory.end_trajectory = AsyncMock()
        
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
            'trajectory_id': 'lifecycle',
            'agent_ref': mock_agent,
            'runtime_ref': None,
        }
        
        context = {
            'agent': mock_agent,
            'trajectory_logger': mock_trajectory,
        }
        
        graph = create_agent_state_graph(context)
        compiled_graph = graph
        
        result = await compiled_graph.ainvoke(state)
        
        # Verify lifecycle completed
        mock_trajectory.start_trajectory.assert_called_once()
        self.assertGreater(mock_trajectory.log_step.call_count, 0)
        mock_trajectory.end_trajectory.assert_called_once()
        self.assertIsInstance(result['latest_action'], AgentFinishAction)
        
        logger.info('Complete agent lifecycle validated')

    async def test_multi_step_task_with_dependencies(self):
        """Test multi-step task where steps depend on previous results."""
        mock_agent = Mock()
        mock_agent.llm = Mock()
        
        # Sequential dependent actions
        actions = [
            FileReadAction(path='input.txt'),
            # After reading, process
            MessageAction(content='Processing data...'),
            # After processing, save
            FileWriteAction(path='output.txt', content='processed'),
            # Verify
            FileReadAction(path='output.txt'),
            AgentFinishAction(),
        ]
        mock_agent.step = AsyncMock(side_effect=actions)
        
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
            'trajectory_id': 'multi_step',
            'agent_ref': mock_agent,
            'runtime_ref': None,
        }
        
        context = {'agent': mock_agent}
        graph = create_agent_state_graph(context)
        compiled_graph = graph
        
        result = await compiled_graph.ainvoke(state)
        
        # Should complete all dependent steps
        self.assertIsInstance(result['latest_action'], AgentFinishAction)
        self.assertGreater(result['iteration'], 0)
        logger.info('Multi-step dependent task completed')


if __name__ == '__main__':
    unittest.main()
