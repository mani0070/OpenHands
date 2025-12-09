"""
Test helpers for StateGraph testing (AAIW-43 Phase 4).

Provides utility functions for creating test states, mocking modules,
and common test patterns.
"""

from typing import Any, Dict
from unittest.mock import AsyncMock, Mock

from openhands.controller.state.langgraph_state import AgentGraphState
from openhands.core.schema import AgentState


def create_test_state(**overrides: Any) -> AgentGraphState:
    """Create a complete test state with sensible defaults.
    
    Args:
        **overrides: Any fields to override in the default state
        
    Returns:
        Complete AgentGraphState with all required fields
        
    Example:
        state = create_test_state(
            session_id='test-123',
            error_count=2,
            reflection_needed=True
        )
    """
    default_state: AgentGraphState = {
        # Core identity
        'session_id': 'test-session',
        'user_id': None,
        
        # Execution state
        'agent_state': AgentState.RUNNING.value,
        'resume_state': None,
        
        # Control flags
        'iteration_flag': {'current_value': 0, 'max_value': 100, 'limit_increase_amount': 10},
        'budget_flag': None,
        'confirmation_mode': False,
        
        # Event history
        'events': [],
        
        # Task I/O
        'inputs': {},
        'outputs': {},
        
        # Multi-agent state
        'delegate_level': 0,
        'start_id': -1,
        'end_id': -1,
        'parent_metrics_snapshot': None,
        'parent_iteration': 100,
        
        # Error tracking
        'last_error': '',
        
        # Metrics
        'metrics': {},
        
        # Module-specific state
        'strategy': None,
        'current_fireact_candidate': None,
        'current_fireact_action': '',
        
        # Extra data
        'extra_data': {},
        
        # Execution control
        'pending_action': None,
        'last_observation': None,
        
        # Control flags for routing
        'stuck_detected': False,
        'budget_exceeded': False,
        'max_iterations_reached': False,
        
        # Recovery state
        'error_count': 0,
        'recovery_attempted': False,
        'reflection_count': 0,
        'reflection_needed': False,
        
        # FireAct exploration
        'fireact_exploration_needed': False,
        
        # Security
        'security_risk_detected': False,
        'security_risk_level': 'UNKNOWN',
        
        # Trajectory
        'trajectory_id': None,
        'trajectory_step': 0,
        
        # Routing control
        'next_node': None,
        'completion_reason': None,
        
        # Conversation stats
        'conversation_stats_id': None,
    }
    
    # Apply overrides
    default_state.update(overrides)
    
    return default_state


def create_async_reflection_mock():
    """Create a properly configured async ReflectionModule mock.
    
    Returns:
        Mock with async methods for analyze_failure, generate_self_critique, adjust_strategy
    """
    mock = Mock()
    
    # Create mock return values
    mock_failure_analysis = Mock()
    mock_failure_analysis.failure_type = 'action_failed'
    mock_failure_analysis.root_cause = 'Command execution error'
    mock_failure_analysis.context = {'action': 'CmdRunAction'}
    
    mock_critique = Mock()
    mock_critique.critique_text = 'Should use different approach'
    mock_critique.root_cause = 'Wrong command'
    mock_critique.mistakes = ['Used incorrect syntax']
    mock_critique.alternatives = ['Try alternative method']
    mock_critique.adjustments = ['Update strategy']
    
    mock_strategy = {'approach': 'revised', 'confidence': 0.8}
    
    # Set up async methods
    mock.analyze_failure = AsyncMock(return_value=mock_failure_analysis)
    mock.generate_self_critique = AsyncMock(return_value=mock_critique)
    mock.adjust_strategy = AsyncMock(return_value=mock_strategy)
    
    return mock


def create_async_fireact_mock():
    """Create a properly configured async FireActModule mock.
    
    Returns:
        Mock with async handle_failure method
    """
    mock = Mock()
    
    # Create mock exploration candidate
    mock_candidate = Mock()
    mock_candidate.description = 'Try alternative approach'
    mock_candidate.rationale = 'Current approach failing repeatedly'
    mock_candidate.expected_outcome = 'Better success rate'
    
    mock_result = {
        'should_explore': True,
        'exploration_candidate': mock_candidate,
    }
    
    # Set up async method
    mock.handle_failure = AsyncMock(return_value=mock_result)
    
    return mock


def create_stuck_detector_mock(is_stuck: bool = False):
    """Create a properly configured StuckDetector mock.
    
    Args:
        is_stuck: Whether the mock should detect as stuck
        
    Returns:
        Mock StuckDetector
    """
    mock = Mock()
    
    mock_analysis = Mock()
    mock_analysis.is_stuck = is_stuck
    mock_analysis.loop_type = 'repeated_action' if is_stuck else None
    mock_analysis.loop_repeat_times = 5 if is_stuck else 0
    
    mock.is_stuck.return_value = is_stuck
    mock.detect_and_analyze = Mock(return_value=mock_analysis)
    
    return mock


def create_trajectory_logger_mock():
    """Create a properly configured TrajectoryLogger mock.
    
    Returns:
        Mock TrajectoryLogger
    """
    mock = Mock()
    
    mock.start_trajectory = Mock(return_value='traj-123')
    mock.log_step = Mock()
    mock.end_trajectory = Mock()
    
    return mock


def create_security_analyzer_mock(risk_level: str = 'LOW'):
    """Create a properly configured SecurityAnalyzer mock.
    
    Args:
        risk_level: Risk level to return ('LOW', 'MEDIUM', 'HIGH')
        
    Returns:
        Mock SecurityAnalyzer
    """
    mock = Mock()
    
    mock_result = {
        'risk_level': risk_level,
        'risks': ['Command injection potential'] if risk_level == 'HIGH' else [],
    }
    
    mock.analyze = Mock(return_value=mock_result)
    
    return mock


def create_test_context(**overrides: Any) -> Dict[str, Any]:
    """Create a complete test context with mocked modules.
    
    Args:
        **overrides: Any context items to override
        
    Returns:
        Complete context dict with all modules
        
    Example:
        context = create_test_context(
            reflection_module=create_async_reflection_mock(),
            stuck_detector=create_stuck_detector_mock(is_stuck=True)
        )
    """
    from openhands.controller.state.state import State
    
    # Create default mocks
    mock_agent = Mock()
    mock_action = Mock()
    mock_action.to_dict.return_value = {'_type': 'CmdRunAction', 'command': 'test'}
    mock_agent.step.return_value = mock_action
    mock_agent.name = 'test_agent'
    
    default_context = {
        'agent': mock_agent,
        'reflection_module': create_async_reflection_mock(),
        'fireact_module': create_async_fireact_mock(),
        'stuck_detector': create_stuck_detector_mock(),
        'trajectory_logger': create_trajectory_logger_mock(),
        'security_analyzer': create_security_analyzer_mock(),
        'state': Mock(spec=State),
        'headless_mode': True,
    }
    
    # Apply overrides
    default_context.update(overrides)
    
    return default_context


# Common assertion helpers
def assert_state_has_fields(state: AgentGraphState, *fields: str):
    """Assert that state contains all specified fields.
    
    Args:
        state: State to check
        *fields: Field names to verify
        
    Raises:
        AssertionError: If any field is missing
    """
    for field in fields:
        assert field in state, f"State missing required field: {field}"


def assert_routing_to(state: AgentGraphState, expected_node: str):
    """Assert that state routes to expected node.
    
    Args:
        state: State with next_node set
        expected_node: Expected next node name
        
    Raises:
        AssertionError: If routing is incorrect
    """
    actual = state.get('next_node')
    assert actual == expected_node, f"Expected routing to '{expected_node}', got '{actual}'"
