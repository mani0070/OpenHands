"""
State Management for LangGraph Integration

Defines the AgentGraphState TypedDict schema for LangGraph compatibility.
This replaces the State dataclass for use within LangGraph StateGraph workflows.
"""

from typing import Annotated, Any, Literal, TypedDict

# Custom reducer for event history
def merge_events(existing: list[dict], new: list[dict]) -> list[dict]:
    """Merge event lists, avoiding duplicates by event ID.
    
    Args:
        existing: Existing list of serialized events
        new: New list of serialized events to merge
        
    Returns:
        Merged list with no duplicate event IDs
    """
    existing_ids = {e.get('id') for e in existing if 'id' in e}
    merged = list(existing)
    
    for event in new:
        if event.get('id') not in existing_ids:
            merged.append(event)
            existing_ids.add(event.get('id'))
            
    return merged


class AgentGraphState(TypedDict, total=False):
    """LangGraph-compatible state schema for agent controller.
    
    Replaces the State dataclass with TypedDict for LangGraph integration.
    Uses Annotated with reducer functions for list fields.
    
    Fields are organized by purpose:
    - Core Identity: session_id, user_id
    - Execution State: agent_state, iteration, budget tracking
    - Event History: events with custom reducer
    - Control Flags: confirmation_mode, detection flags
    - Multi-Agent: delegation state
    - Error Handling: error tracking and recovery
    - Module-Specific: reflection, fireact, security, trajectory
    - Task I/O: inputs and outputs
    - Metrics: cost and token tracking
    - Metadata: event IDs, extra data
    """
    
    # ============================================================
    # CORE IDENTITY
    # ============================================================
    session_id: str
    user_id: str | None
    
    # ============================================================
    # EXECUTION STATE
    # ============================================================
    agent_state: Literal[
        "LOADING", "RUNNING", "PAUSED", "AWAITING_USER_INPUT",
        "AWAITING_USER_CONFIRMATION", "FINISHED", "STOPPED",
        "ERROR", "REJECTED", "USER_CONFIRMED", "USER_REJECTED"
    ]
    resume_state: str | None
    
    # ============================================================
    # CONTROL FLAGS (Serialized)
    # ============================================================
    iteration_flag: dict  # Serialized IterationControlFlag
    budget_flag: dict | None  # Serialized BudgetControlFlag
    confirmation_mode: bool
    
    # ============================================================
    # EVENT HISTORY (with custom reducer)
    # ============================================================
    events: Annotated[list[dict], merge_events]  # Serialized Events
    
    # ============================================================
    # TASK I/O
    # ============================================================
    inputs: dict
    outputs: dict
    
    # ============================================================
    # MULTI-AGENT STATE
    # ============================================================
    delegate_level: int
    start_id: int
    end_id: int
    parent_metrics_snapshot: dict | None  # Serialized Metrics
    parent_iteration: int
    
    # ============================================================
    # ERROR TRACKING
    # ============================================================
    last_error: str
    
    # ============================================================
    # METRICS
    # ============================================================
    metrics: dict  # Serialized Metrics
    
    # ============================================================
    # MODULE-SPECIFIC STATE
    # ============================================================
    # Reflection
    strategy: dict | None  # Serialized Strategy
    
    # FireAct
    current_fireact_candidate: dict | None
    current_fireact_action: str
    
    # ============================================================
    # EXTRA DATA
    # ============================================================
    extra_data: dict[str, Any]
    
    # ============================================================
    # EXECUTION CONTROL (new fields for graph routing)
    # ============================================================
    pending_action: dict | None  # Serialized Action waiting for observation
    last_observation: dict | None  # Most recent observation
    
    # Control flags for routing
    stuck_detected: bool
    budget_exceeded: bool
    max_iterations_reached: bool
    
    # Recovery state
    error_count: int
    recovery_attempted: bool
    reflection_count: int
    reflection_needed: bool
    
    # FireAct exploration
    fireact_exploration_needed: bool
    
    # Security
    security_risk_detected: bool
    security_risk_level: Literal["LOW", "MEDIUM", "HIGH", "UNKNOWN"]
    
    # Trajectory
    trajectory_id: str | None
    trajectory_step: int
    
    # Routing control
    next_node: str | None  # Override for next node (manual routing)
    completion_reason: str | None  # Why execution ended
    
    # Conversation stats reference (not serialized)
    conversation_stats_id: str | None
