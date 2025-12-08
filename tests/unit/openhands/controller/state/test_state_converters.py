"""
Unit tests for state conversion utilities.
"""

import unittest

from openhands.controller.state.control_flags import (
    BudgetControlFlag,
    IterationControlFlag,
)
from openhands.controller.state.state import State
from openhands.controller.state.state_converters import (
    graph_state_to_state,
    state_to_graph_state,
)
from openhands.core.schema import AgentState
from openhands.events.action import MessageAction
from openhands.events.observation import NullObservation


class TestStateConverters(unittest.TestCase):
    """Test state conversion between State and AgentGraphState."""
    
    def test_empty_state_conversion(self):
        """Test converting minimal State to graph state and back."""
        # Create minimal state
        iteration_flag = IterationControlFlag(
            limit_increase_amount=10,
            current_value=0,
            max_value=100,
        )
        
        original_state = State(
            session_id='test-session-123',
            iteration_flag=iteration_flag,
        )
        
        # Convert to graph state
        graph_state = state_to_graph_state(original_state)
        
        # Verify graph state structure
        self.assertEqual(graph_state['session_id'], 'test-session-123')
        self.assertIsNone(graph_state['user_id'])
        self.assertEqual(graph_state['agent_state'], AgentState.LOADING.value)
        self.assertIsInstance(graph_state['iteration_flag'], dict)
        self.assertEqual(graph_state['iteration_flag']['current_value'], 0)
        self.assertEqual(graph_state['iteration_flag']['max_value'], 100)
        self.assertEqual(graph_state['events'], [])
        
        # Convert back to State
        restored_state = graph_state_to_state(graph_state)
        
        # Verify state restoration
        self.assertEqual(restored_state.session_id, original_state.session_id)
        self.assertEqual(restored_state.agent_state, original_state.agent_state)
        self.assertEqual(
            restored_state.iteration_flag.current_value,
            original_state.iteration_flag.current_value,
        )
        self.assertEqual(
            restored_state.iteration_flag.max_value,
            original_state.iteration_flag.max_value,
        )
    
    def test_full_state_conversion(self):
        """Test converting State with all fields populated."""
        # Create comprehensive state
        iteration_flag = IterationControlFlag(
            limit_increase_amount=10,
            current_value=5,
            max_value=100,
        )
        
        budget_flag = BudgetControlFlag(
            limit_increase_amount=5.0,
            current_value=10.5,
            max_value=50.0,
        )
        
        # Create events
        events = [
            MessageAction(content='Hello, I need help'),
            NullObservation(content='Starting task'),
        ]
        
        original_state = State(
            session_id='test-session-456',
            user_id='user-789',
            iteration_flag=iteration_flag,
            budget_flag=budget_flag,
            confirmation_mode=True,
            history=events,
            inputs={'task': 'Fix bug in auth.py'},
            outputs={'status': 'in_progress'},
            agent_state=AgentState.RUNNING,
            delegate_level=1,
            start_id=0,
            end_id=10,
            last_error='Previous error message',
            extra_data={'custom_field': 'custom_value'},
        )
        
        # Convert to graph state
        graph_state = state_to_graph_state(original_state)
        
        # Verify all fields
        self.assertEqual(graph_state['session_id'], 'test-session-456')
        self.assertEqual(graph_state['user_id'], 'user-789')
        self.assertEqual(graph_state['agent_state'], AgentState.RUNNING.value)
        self.assertTrue(graph_state['confirmation_mode'])
        self.assertEqual(len(graph_state['events']), 2)
        self.assertEqual(graph_state['inputs']['task'], 'Fix bug in auth.py')
        self.assertEqual(graph_state['outputs']['status'], 'in_progress')
        self.assertEqual(graph_state['delegate_level'], 1)
        self.assertEqual(graph_state['last_error'], 'Previous error message')
        self.assertEqual(graph_state['extra_data']['custom_field'], 'custom_value')
        
        # Verify control flags
        self.assertEqual(graph_state['iteration_flag']['current_value'], 5)
        self.assertEqual(graph_state['budget_flag']['current_value'], 10.5)
        
        # Convert back to State
        restored_state = graph_state_to_state(graph_state)
        
        # Verify restoration
        self.assertEqual(restored_state.session_id, original_state.session_id)
        self.assertEqual(restored_state.user_id, original_state.user_id)
        self.assertEqual(restored_state.agent_state, original_state.agent_state)
        self.assertTrue(restored_state.confirmation_mode)
        self.assertEqual(len(restored_state.history), 2)
        self.assertEqual(restored_state.inputs, original_state.inputs)
        self.assertEqual(restored_state.outputs, original_state.outputs)
        self.assertEqual(restored_state.delegate_level, original_state.delegate_level)
        self.assertEqual(restored_state.last_error, original_state.last_error)
        self.assertEqual(
            restored_state.iteration_flag.current_value,
            original_state.iteration_flag.current_value,
        )
        self.assertEqual(
            restored_state.budget_flag.current_value,
            original_state.budget_flag.current_value,
        )
    
    def test_round_trip_conversion(self):
        """Test that State -> Graph -> State preserves data."""
        iteration_flag = IterationControlFlag(
            limit_increase_amount=10,
            current_value=25,
            max_value=100,
        )
        
        original_state = State(
            session_id='round-trip-test',
            user_id='test-user',
            iteration_flag=iteration_flag,
            agent_state=AgentState.AWAITING_USER_INPUT,
            inputs={'command': 'ls -la'},
            outputs={'stdout': 'file1.txt\nfile2.py'},
        )
        
        # First conversion
        graph_state_1 = state_to_graph_state(original_state)
        restored_state_1 = graph_state_to_state(graph_state_1)
        
        # Second conversion
        graph_state_2 = state_to_graph_state(restored_state_1)
        restored_state_2 = graph_state_to_state(graph_state_2)
        
        # Verify data integrity across multiple conversions
        self.assertEqual(restored_state_1.session_id, restored_state_2.session_id)
        self.assertEqual(restored_state_1.user_id, restored_state_2.user_id)
        self.assertEqual(restored_state_1.agent_state, restored_state_2.agent_state)
        self.assertEqual(
            restored_state_1.iteration_flag.current_value,
            restored_state_2.iteration_flag.current_value,
        )
        self.assertEqual(restored_state_1.inputs, restored_state_2.inputs)
        self.assertEqual(restored_state_1.outputs, restored_state_2.outputs)
    
    def test_control_flags_serialization(self):
        """Test proper serialization of control flags."""
        iteration_flag = IterationControlFlag(
            limit_increase_amount=5,
            current_value=42,
            max_value=200,
        )
        
        budget_flag = BudgetControlFlag(
            limit_increase_amount=2.5,
            current_value=15.75,
            max_value=100.0,
        )
        
        state = State(
            session_id='flags-test',
            iteration_flag=iteration_flag,
            budget_flag=budget_flag,
        )
        
        graph_state = state_to_graph_state(state)
        
        # Verify iteration flag
        self.assertIsInstance(graph_state['iteration_flag'], dict)
        self.assertEqual(graph_state['iteration_flag']['current_value'], 42)
        self.assertEqual(graph_state['iteration_flag']['max_value'], 200)
        self.assertEqual(graph_state['iteration_flag']['limit_increase_amount'], 5)
        
        # Verify budget flag
        self.assertIsInstance(graph_state['budget_flag'], dict)
        self.assertEqual(graph_state['budget_flag']['current_value'], 15.75)
        self.assertEqual(graph_state['budget_flag']['max_value'], 100.0)
        self.assertEqual(graph_state['budget_flag']['limit_increase_amount'], 2.5)
        
        # Restore and verify
        restored_state = graph_state_to_state(graph_state)
        self.assertEqual(
            restored_state.iteration_flag.current_value,
            iteration_flag.current_value,
        )
        self.assertEqual(
            restored_state.budget_flag.current_value,
            budget_flag.current_value,
        )
    
    def test_event_history_serialization(self):
        """Test proper serialization of event history."""
        iteration_flag = IterationControlFlag(
            limit_increase_amount=10,
            current_value=0,
            max_value=100,
        )
        
        events = [
            MessageAction(content='First message'),
            NullObservation(content='First observation'),
            MessageAction(content='Second message'),
            NullObservation(content='Second observation'),
        ]
        
        state = State(
            session_id='events-test',
            iteration_flag=iteration_flag,
            history=events,
        )
        
        graph_state = state_to_graph_state(state)
        
        # Verify events are serialized
        self.assertEqual(len(graph_state['events']), 4)
        self.assertIsInstance(graph_state['events'][0], dict)
        self.assertEqual(graph_state['events'][0]['message'], 'First message')
        
        # Restore and verify
        restored_state = graph_state_to_state(graph_state)
        self.assertEqual(len(restored_state.history), 4)
        self.assertIsInstance(restored_state.history[0], MessageAction)
        self.assertEqual(restored_state.history[0].content, 'First message')
    
    def test_metrics_serialization(self):
        """Test proper serialization of metrics."""
        from openhands.llm.metrics import Metrics
        
        iteration_flag = IterationControlFlag(
            limit_increase_amount=10,
            current_value=0,
            max_value=100,
        )
        
        metrics = Metrics()
        metrics.add_cost(5.25)
        metrics.add_token_usage(
            prompt_tokens=100,
            completion_tokens=200,
            cache_read_tokens=0,
            cache_write_tokens=0,
            context_window=4096,
            response_id='test-response',
        )
        
        state = State(
            session_id='metrics-test',
            iteration_flag=iteration_flag,
            metrics=metrics,
        )
        
        graph_state = state_to_graph_state(state)
        
        # Verify metrics are serialized
        self.assertIsInstance(graph_state['metrics'], dict)
        self.assertIn('accumulated_cost', graph_state['metrics'])
        
        # Restore and verify
        restored_state = graph_state_to_state(graph_state)
        self.assertIsNotNone(restored_state.metrics)
        # Metrics should be restored (exact values depend on Metrics implementation)
    
    def test_none_budget_flag(self):
        """Test conversion when budget_flag is None."""
        iteration_flag = IterationControlFlag(
            limit_increase_amount=10,
            current_value=0,
            max_value=100,
        )
        
        state = State(
            session_id='no-budget-test',
            iteration_flag=iteration_flag,
            budget_flag=None,
        )
        
        graph_state = state_to_graph_state(state)
        self.assertIsNone(graph_state['budget_flag'])
        
        restored_state = graph_state_to_state(graph_state)
        self.assertIsNone(restored_state.budget_flag)
    
    def test_agent_state_enum_conversion(self):
        """Test conversion of AgentState enum."""
        iteration_flag = IterationControlFlag(
            limit_increase_amount=10,
            current_value=0,
            max_value=100,
        )
        
        for agent_state in [
            AgentState.LOADING,
            AgentState.RUNNING,
            AgentState.AWAITING_USER_INPUT,
            AgentState.FINISHED,
            AgentState.ERROR,
        ]:
            state = State(
                session_id=f'state-{agent_state.value}',
                iteration_flag=iteration_flag,
                agent_state=agent_state,
            )
            
            graph_state = state_to_graph_state(state)
            self.assertEqual(graph_state['agent_state'], agent_state.value)
            
            restored_state = graph_state_to_state(graph_state)
            self.assertEqual(restored_state.agent_state, agent_state)


if __name__ == '__main__':
    unittest.main()
