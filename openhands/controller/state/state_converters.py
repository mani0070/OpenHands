"""
State Conversion Utilities

Provides bidirectional conversion between State dataclass and AgentGraphState TypedDict.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from openhands.controller.state.state import State
    from openhands.server.services.conversation_stats import ConversationStats

from openhands.controller.state.control_flags import (
    BudgetControlFlag,
    IterationControlFlag,
)
from openhands.controller.state.langgraph_state import AgentGraphState
from openhands.core.schema import AgentState as AgentStateEnum
from openhands.events.serialization.event import event_from_dict, event_to_dict
from openhands.llm.metrics import Metrics


def state_to_graph_state(state: State) -> AgentGraphState:
    """Convert State dataclass to AgentGraphState TypedDict.
    
    Args:
        state: The State dataclass instance
        
    Returns:
        AgentGraphState dictionary ready for LangGraph
    """
    # Serialize events
    serialized_history = [event_to_dict(event) for event in state.history]
    
    # Serialize control flags
    iteration_flag_dict = {
        'limit_increase_amount': state.iteration_flag.limit_increase_amount,
        'current_value': state.iteration_flag.current_value,
        'max_value': state.iteration_flag.max_value,
    }
    
    budget_flag_dict = None
    if state.budget_flag:
        budget_flag_dict = {
            'limit_increase_amount': state.budget_flag.limit_increase_amount,
            'current_value': state.budget_flag.current_value,
            'max_value': state.budget_flag.max_value,
        }
    
    # Serialize metrics
    metrics_dict = state.metrics.get() if state.metrics else {}
    
    # Serialize parent metrics
    parent_metrics_dict = None
    if state.parent_metrics_snapshot:
        parent_metrics_dict = state.parent_metrics_snapshot.get()
    
    # Serialize strategy
    strategy_dict = None
    if state.strategy:
        if hasattr(state.strategy, 'to_dict'):
            strategy_dict = {
                'type': type(state.strategy).__name__,
                'data': state.strategy.to_dict(),
            }
        else:
            # Fallback for strategies without to_dict
            strategy_dict = {
                'type': type(state.strategy).__name__,
                'data': str(state.strategy),
            }
    
    # Serialize FireAct candidate
    fireact_candidate_dict = None
    if state.current_fireact_candidate:
        # FireAct candidate is complex, store as string for now
        fireact_candidate_dict = {
            'data': str(state.current_fireact_candidate)
        }
    
    # Create graph state
    graph_state = AgentGraphState(
        # Core identity
        session_id=state.session_id,
        user_id=state.user_id,
        
        # Execution state
        agent_state=state.agent_state.value,
        resume_state=state.resume_state.value if state.resume_state else None,
        
        # Control flags
        iteration_flag=iteration_flag_dict,
        budget_flag=budget_flag_dict,
        confirmation_mode=state.confirmation_mode,
        
        # Event history
        events=serialized_history,
        
        # Task I/O
        inputs=state.inputs,
        outputs=state.outputs,
        
        # Multi-agent
        delegate_level=state.delegate_level,
        start_id=state.start_id,
        end_id=state.end_id,
        parent_metrics_snapshot=parent_metrics_dict,
        parent_iteration=state.parent_iteration,
        
        # Error tracking
        last_error=state.last_error,
        
        # Metrics
        metrics=metrics_dict,
        
        # Module-specific
        strategy=strategy_dict,
        current_fireact_candidate=fireact_candidate_dict,
        current_fireact_action=state.current_fireact_action,
        
        # Extra data
        extra_data=state.extra_data,
        
        # Conversation stats (reference only)
        conversation_stats_id=(
            state.conversation_stats.id if state.conversation_stats else None
        ),
        
        # Initialize new fields with defaults
        pending_action=None,
        last_observation=None,
        stuck_detected=False,
        budget_exceeded=False,
        max_iterations_reached=False,
        error_count=0,
        recovery_attempted=False,
        reflection_count=0,
        reflection_needed=False,
        fireact_exploration_needed=False,
        security_risk_detected=False,
        security_risk_level="UNKNOWN",
        trajectory_id=None,
        trajectory_step=0,
        next_node=None,
        completion_reason=None,
    )
    
    return graph_state


def graph_state_to_state(
    graph_state: AgentGraphState,
    conversation_stats: ConversationStats | None = None,
) -> State:
    """Convert AgentGraphState TypedDict back to State dataclass.
    
    Args:
        graph_state: The AgentGraphState dictionary
        conversation_stats: ConversationStats object (not serialized in graph state)
        
    Returns:
        State dataclass instance
    """
    from openhands.controller.state.state import State
    
    # Deserialize control flags
    iteration_flag_data = graph_state['iteration_flag']
    iteration_flag = IterationControlFlag(
        limit_increase_amount=iteration_flag_data['limit_increase_amount'],
        current_value=iteration_flag_data['current_value'],
        max_value=iteration_flag_data['max_value'],
    )
    
    budget_flag = None
    if graph_state.get('budget_flag'):
        budget_flag_data = graph_state['budget_flag']
        budget_flag = BudgetControlFlag(
            limit_increase_amount=budget_flag_data['limit_increase_amount'],
            current_value=budget_flag_data['current_value'],
            max_value=budget_flag_data['max_value'],
        )
    
    # Deserialize events
    history = [
        event_from_dict(event_dict) for event_dict in graph_state.get('events', [])
    ]
    
    # Deserialize metrics - create new Metrics and set properties
    metrics_dict = graph_state.get('metrics', {})
    metrics = Metrics()
    if metrics_dict:
        metrics.accumulated_cost = metrics_dict.get('accumulated_cost', 0.0)
        metrics.max_budget_per_task = metrics_dict.get('max_budget_per_task')
        # Note: We don't restore the detailed lists here, just the accumulated cost
        # Full restoration could be added if needed
    
    # Deserialize parent metrics
    parent_metrics_snapshot = None
    if graph_state.get('parent_metrics_snapshot'):
        parent_metrics_dict = graph_state['parent_metrics_snapshot']
        parent_metrics_snapshot = Metrics()
        parent_metrics_snapshot.accumulated_cost = parent_metrics_dict.get(
            'accumulated_cost', 0.0
        )
        parent_metrics_snapshot.max_budget_per_task = parent_metrics_dict.get(
            'max_budget_per_task'
        )
    
    # Deserialize strategy
    strategy = None
    if graph_state.get('strategy'):
        # TODO: Implement proper strategy deserialization based on type
        # For now, store the dict directly
        strategy = graph_state['strategy']
    
    # Deserialize FireAct candidate
    current_fireact_candidate = None
    if graph_state.get('current_fireact_candidate'):
        # TODO: Implement proper deserialization
        current_fireact_candidate = graph_state['current_fireact_candidate']
    
    # Convert agent state enum
    agent_state = AgentStateEnum(graph_state['agent_state'])
    resume_state = None
    if graph_state.get('resume_state'):
        resume_state = AgentStateEnum(graph_state['resume_state'])
    
    # Create State object
    state = State(
        session_id=graph_state['session_id'],
        user_id=graph_state.get('user_id'),
        iteration_flag=iteration_flag,
        budget_flag=budget_flag,
        confirmation_mode=graph_state.get('confirmation_mode', False),
        history=history,
        inputs=graph_state.get('inputs', {}),
        outputs=graph_state.get('outputs', {}),
        agent_state=agent_state,
        resume_state=resume_state,
        delegate_level=graph_state.get('delegate_level', 0),
        start_id=graph_state.get('start_id', -1),
        end_id=graph_state.get('end_id', -1),
        parent_metrics_snapshot=parent_metrics_snapshot,
        parent_iteration=graph_state.get('parent_iteration', 100),
        last_error=graph_state.get('last_error', ''),
        metrics=metrics,
        strategy=strategy,
        current_fireact_candidate=current_fireact_candidate,
        current_fireact_action=graph_state.get('current_fireact_action', ''),
        extra_data=graph_state.get('extra_data', {}),
        conversation_stats=conversation_stats,
    )
    
    return state
