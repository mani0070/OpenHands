# AAIW-43: LangGraph StateGraph Architecture Design

**Document Version:** 1.0  
**Last Updated:** December 8, 2025  
**Status:** Design Review

---

## 🎯 Executive Summary

This document details the technical architecture for replacing the imperative ReAct loop in `agent_controller.py` with a declarative LangGraph StateGraph. The new architecture maintains full backward compatibility while providing better modularity, testability, and observability.

---

## 🏛️ Architecture Overview

### Current Architecture (Imperative)

```
┌─────────────────────────────────────────────────────────────┐
│                      AgentController                         │
│  ┌────────────────────────────────────────────────────────┐ │
│  │              Monolithic _step() Method                 │ │
│  │                                                         │ │
│  │  1. Check state & pending actions                      │ │
│  │  2. Check stuck detection                              │ │
│  │  3. Run control flag checks                            │ │
│  │  4. Call agent.step() [ReAct loop]                     │ │
│  │  5. Get action                                          │ │
│  │  6. Security check                                      │ │
│  │  7. Confirmation check                                  │ │
│  │  8. Emit action                                         │ │
│  │  9. Wait for observation                                │ │
│  │  10. Handle observation                                 │ │
│  │  11. Update metrics                                     │ │
│  │  12. Check completion                                   │ │
│  │  13. Loop or return                                     │ │
│  │                                                         │ │
│  └────────────────────────────────────────────────────────┘ │
└─────────────────────────────────────────────────────────────┘

Issues:
- Hard to test individual steps
- Complex error handling scattered throughout
- Difficult to visualize execution flow
- No built-in observability
- Tight coupling between steps
```

### Proposed Architecture (Declarative)

```
┌─────────────────────────────────────────────────────────────┐
│                LangGraphAgentController                      │
│                                                              │
│  ┌────────────────────────────────────────────────────────┐ │
│  │                   StateGraph Workflow                   │ │
│  │                                                         │ │
│  │   START → initialization → check_state                 │ │
│  │              ↓                    ↓                      │ │
│  │         [routing logic]     [conditional edges]         │ │
│  │              ↓                    ↓                      │ │
│  │         Node: pre_step_checks                           │ │
│  │         Node: agent_step                                │ │
│  │         Node: security_check                            │ │
│  │         Node: emit_action                               │ │
│  │         Node: handle_obs                                │ │
│  │         Node: error_handler                             │ │
│  │              ↓                                           │ │
│  │         [continue or END]                               │ │
│  │                                                         │ │
│  └────────────────────────────────────────────────────────┘ │
│                                                              │
│  Built-in Features:                                         │
│  ✅ Visualization                                           │
│  ✅ Step-by-step debugging                                  │
│  ✅ State snapshots                                         │
│  ✅ LangSmith tracing                                       │
│  ✅ Checkpointing                                           │
└─────────────────────────────────────────────────────────────┘

Benefits:
- Each node is independently testable
- Clear execution flow via graph visualization
- Built-in observability and tracing
- Easy to add/remove nodes
- Better error isolation
```

---

## 📊 Detailed Graph Design

### State Schema

```python
from typing import Annotated, TypedDict, Literal
from langgraph.graph.message import add_messages

class AgentGraphState(TypedDict, total=False):
    """Complete state schema for LangGraph agent execution.
    
    This replaces the State dataclass with a LangGraph-compatible TypedDict.
    Fields are grouped by purpose for clarity.
    """
    
    # ============================================================
    # CORE IDENTITY
    # ============================================================
    session_id: str  # Unique session identifier
    user_id: str | None  # User identifier
    
    # ============================================================
    # EXECUTION STATE
    # ============================================================
    agent_state: Literal[
        "LOADING", "RUNNING", "PAUSED", "AWAITING_USER_INPUT",
        "AWAITING_USER_CONFIRMATION", "FINISHED", "STOPPED",
        "ERROR", "REJECTED", "USER_CONFIRMED", "USER_REJECTED"
    ]
    resume_state: str | None  # State to resume from
    
    # Current iteration and limits
    current_iteration: int
    max_iterations: int
    iteration_increase_amount: int
    
    # Budget tracking
    current_budget: float
    max_budget: float | None
    budget_increase_amount: float | None
    
    # ============================================================
    # EVENT HISTORY (with reducer)
    # ============================================================
    events: Annotated[list[dict], add_messages]  # All events (actions + observations)
    
    # ============================================================
    # PENDING EXECUTION
    # ============================================================
    pending_action: dict | None  # Serialized Action waiting for observation
    last_observation: dict | None  # Most recent observation
    
    # ============================================================
    # CONTROL FLAGS
    # ============================================================
    confirmation_mode: bool  # Whether to ask for user confirmation
    stuck_detected: bool  # Whether agent is stuck in loop
    budget_exceeded: bool  # Whether budget limit hit
    max_iterations_reached: bool  # Whether iteration limit hit
    
    # ============================================================
    # MULTI-AGENT / DELEGATION
    # ============================================================
    delegate_level: int  # Nesting level (0 = root agent)
    delegate_controller_state: dict | None  # Serialized delegate state
    parent_metrics: dict | None  # Metrics snapshot from parent
    parent_iteration: int  # Parent's iteration when delegated
    
    # ============================================================
    # ERROR HANDLING & RECOVERY
    # ============================================================
    last_error: str | None  # Most recent error message
    error_count: int  # Number of errors encountered
    recovery_attempted: bool  # Whether recovery was tried
    reflection_count: int  # Number of reflections performed
    
    # ============================================================
    # MODULE-SPECIFIC STATE
    # ============================================================
    # Reflection module
    reflection_needed: bool
    reflection_strategy: dict | None  # Serialized Strategy
    
    # FireAct module
    fireact_exploration_needed: bool
    fireact_candidate: dict | None  # Current exploration candidate
    fireact_action: str  # Action description for outcome tracking
    
    # Security
    security_risk_detected: bool
    security_risk_level: Literal["LOW", "MEDIUM", "HIGH", "UNKNOWN"]
    
    # Trajectory logging
    trajectory_id: str | None  # Current trajectory ID
    trajectory_step: int  # Step within trajectory
    
    # ============================================================
    # TASK I/O
    # ============================================================
    task_inputs: dict  # Original task inputs
    task_outputs: dict  # Final task outputs
    
    # ============================================================
    # METRICS
    # ============================================================
    metrics: dict  # Serialized Metrics (cost, tokens, etc.)
    
    # ============================================================
    # METADATA
    # ============================================================
    start_event_id: int  # First event ID in this agent's history
    end_event_id: int  # Last event ID in this agent's history
    extra_data: dict[str, Any]  # Extension point for custom data
    
    # ============================================================
    # ROUTING CONTROL
    # ============================================================
    next_node: str | None  # Override for next node (manual routing)
    completion_reason: str | None  # Why execution ended
```

---

## 🔄 Node Definitions

### 1. Initialization Node

```python
async def initialization(
    state: AgentGraphState,
    context: NodeContext
) -> AgentGraphState:
    """Initialize agent controller state.
    
    Responsibilities:
    - Load persisted state if resuming
    - Initialize modules (reflection, fireact, trajectory)
    - Set up event stream subscriptions
    - Validate configuration
    
    Returns:
        Updated state with initialization complete
    """
    logger.info(f"[initialization] Starting for session {state['session_id']}")
    
    # Load state from StateTracker if resuming
    if context.state_tracker.has_saved_state(state['session_id']):
        saved_state = context.state_tracker.load_state(state['session_id'])
        state.update(graph_state_to_dict(saved_state))
        logger.info(f"[initialization] Loaded saved state")
    
    # Initialize reflection module
    if context.config.enable_reflection:
        state['reflection_needed'] = False
        state['reflection_count'] = 0
        logger.info("[initialization] Reflection module enabled")
    
    # Initialize FireAct module
    if context.config.enable_fireact:
        state['fireact_exploration_needed'] = False
        logger.info("[initialization] FireAct module enabled")
    
    # Initialize trajectory logging
    if context.trajectory_logger:
        task_desc = _get_initial_task_description(state)
        trajectory_id = context.trajectory_logger.start_trajectory(
            agent_name=context.agent.name,
            task_description=task_desc,
        )
        state['trajectory_id'] = trajectory_id
        logger.info(f"[initialization] Started trajectory {trajectory_id}")
    
    # Subscribe to event stream
    context.event_stream.subscribe(
        EventStreamSubscriber.AGENT_CONTROLLER,
        lambda e: _on_event_callback(e, state, context),
        state['session_id']
    )
    
    logger.info("[initialization] Complete")
    return state
```

### 2. Check State Node (Routing)

```python
def check_state(
    state: AgentGraphState,
    context: NodeContext
) -> Literal["delegate", "handle_event", "pre_step_checks", "end", "error"]:
    """Main routing node - determines next node based on state.
    
    Routing logic:
    - If delegate exists and active → "delegate"
    - If agent_state is FINISHED/ERROR/STOPPED → "end"
    - If pending_action exists → "wait" (handled by conditional edge)
    - If error detected → "error"
    - Otherwise → "handle_event" or "pre_step_checks"
    
    Returns:
        Next node name
    """
    logger.debug(f"[check_state] Agent state: {state['agent_state']}")
    
    # Check for delegate
    if state.get('delegate_controller_state'):
        delegate_state = state['delegate_controller_state']['agent_state']
        if delegate_state not in ['FINISHED', 'ERROR', 'REJECTED']:
            logger.debug("[check_state] Routing to delegate")
            return "delegate"
    
    # Check terminal states
    if state['agent_state'] in ['FINISHED', 'ERROR', 'STOPPED', 'REJECTED']:
        logger.debug("[check_state] Routing to end")
        return "end"
    
    # Check for errors
    if state.get('last_error') and not state.get('recovery_attempted'):
        logger.debug("[check_state] Routing to error handler")
        return "error"
    
    # Check if we should step
    if state['agent_state'] == 'RUNNING' and not state.get('pending_action'):
        logger.debug("[check_state] Routing to pre_step_checks")
        return "pre_step_checks"
    
    # Check if we have a new event to handle
    if state.get('events') and len(state['events']) > state.get('last_processed_event_idx', 0):
        logger.debug("[check_state] Routing to handle_event")
        return "handle_event"
    
    # Default: wait for new event
    logger.debug("[check_state] No action needed, staying in check_state")
    return "check_state"  # Loop back to self
```

### 3. Pre-Step Checks Node

```python
async def pre_step_checks(
    state: AgentGraphState,
    context: NodeContext
) -> AgentGraphState:
    """Perform all pre-step validation and checks.
    
    Checks:
    - Agent state is RUNNING
    - No pending action
    - Not stuck in loop
    - Budget not exceeded
    - Iteration limit not reached
    
    Side effects:
    - Updates control flags
    - Logs trajectory step
    - May set error state
    
    Returns:
        Updated state, possibly with error set
    """
    logger.debug(f"[pre_step_checks] Iteration {state['current_iteration']}")
    
    # 1. Check agent state
    if state['agent_state'] != 'RUNNING':
        logger.warning(f"[pre_step_checks] Not RUNNING: {state['agent_state']}")
        state['next_node'] = 'check_state'
        return state
    
    # 2. Check pending action
    if state.get('pending_action'):
        logger.warning("[pre_step_checks] Pending action exists")
        state['next_node'] = 'wait_obs'
        return state
    
    # 3. Stuck detection
    if context.config.enable_stuck_detection:
        is_stuck = context.stuck_detector.is_stuck(
            state['events'],
            context.headless_mode
        )
        if is_stuck:
            logger.warning("[pre_step_checks] Agent stuck in loop")
            state['stuck_detected'] = True
            state['last_error'] = "Agent got stuck in a loop"
            state['next_node'] = 'error_handler'
            return state
    
    # 4. Budget check
    if state.get('max_budget'):
        if state['current_budget'] >= state['max_budget']:
            logger.warning("[pre_step_checks] Budget exceeded")
            state['budget_exceeded'] = True
            state['last_error'] = "Budget limit exceeded"
            state['next_node'] = 'error_handler'
            return state
    
    # 5. Iteration limit check
    if state['current_iteration'] >= state['max_iterations']:
        logger.warning("[pre_step_checks] Max iterations reached")
        state['max_iterations_reached'] = True
        state['last_error'] = "Maximum iterations reached"
        state['next_node'] = 'error_handler'
        return state
    
    # 6. Log trajectory step
    if state.get('trajectory_id') and context.trajectory_logger:
        context.trajectory_logger.log_step(
            step_number=state['trajectory_step'],
            global_iteration=state['current_iteration'],
            agent_state=state['agent_state'],
            delegate_level=state['delegate_level'],
        )
    
    logger.debug("[pre_step_checks] All checks passed")
    state['next_node'] = 'agent_step'
    return state
```

### 4. Agent Step Node

```python
async def agent_step(
    state: AgentGraphState,
    context: NodeContext
) -> AgentGraphState:
    """Execute agent.step() to get next action.
    
    This is the core ReAct step where the agent decides what to do next.
    
    Handles:
    - Replay mode
    - LLM errors
    - Action generation
    
    Returns:
        State with new action or error
    """
    logger.debug("[agent_step] Calling agent.step()")
    
    try:
        # Check replay mode
        if context.replay_manager and context.replay_manager.should_replay():
            action = context.replay_manager.step()
            logger.info("[agent_step] Replayed action from history")
        else:
            # Convert graph state to State object for agent
            agent_state = graph_state_to_state(state, context.conversation_stats)
            
            # Call agent.step() - this is where ReAct happens
            action = context.agent.step(agent_state)
            
            if action is None:
                raise LLMNoActionError("Agent returned no action")
        
        # Serialize action
        action._source = EventSource.AGENT
        state['pending_action'] = action.to_dict()
        
        logger.info(f"[agent_step] Generated action: {type(action).__name__}")
        state['next_node'] = 'post_action_processing'
        
    except (LLMMalformedActionError, LLMNoActionError, LLMResponseError) as e:
        logger.error(f"[agent_step] LLM error: {e}")
        
        # Add error observation to event stream
        error_obs = ErrorObservation(content=str(e))
        context.event_stream.add_event(error_obs, EventSource.AGENT)
        state['events'].append(error_obs.to_dict())
        
        state['last_error'] = str(e)
        state['error_count'] += 1
        state['next_node'] = 'error_handler'
        
    except ContextWindowExceededError as e:
        logger.error("[agent_step] Context window exceeded")
        
        if context.agent.config.enable_history_truncation:
            # Request condensation
            condensation_action = CondensationRequestAction()
            context.event_stream.add_event(condensation_action, EventSource.AGENT)
            state['events'].append(condensation_action.to_dict())
            state['next_node'] = 'check_state'
        else:
            state['last_error'] = "Context window exceeded"
            state['next_node'] = 'error_handler'
    
    return state
```

### 5. Post-Action Processing Node

```python
async def post_action_processing(
    state: AgentGraphState,
    context: NodeContext
) -> AgentGraphState:
    """Process the action before security/confirmation checks.
    
    Handles special action types:
    - AgentFinishAction
    - AgentRejectAction  
    - AgentDelegateAction
    - ChangeAgentStateAction
    - MessageAction
    
    Returns:
        State with updated fields based on action type
    """
    action_dict = state['pending_action']
    action_type = action_dict['action']
    
    logger.debug(f"[post_action_processing] Processing {action_type}")
    
    # Handle special action types
    if action_type == 'AgentFinishAction':
        state['task_outputs'] = action_dict.get('outputs', {})
        state['agent_state'] = 'FINISHED'
        state['completion_reason'] = 'agent_finished'
        logger.info("[post_action_processing] Agent finished")
        state['next_node'] = 'emit_action'
        
    elif action_type == 'AgentRejectAction':
        state['task_outputs'] = action_dict.get('outputs', {})
        state['agent_state'] = 'REJECTED'
        state['completion_reason'] = 'agent_rejected'
        logger.info("[post_action_processing] Agent rejected")
        state['next_node'] = 'emit_action'
        
    elif action_type == 'AgentDelegateAction':
        logger.info("[post_action_processing] Starting delegation")
        # Delegation handled in separate node
        state['next_node'] = 'delegate_handler'
        
    elif action_type == 'ChangeAgentStateAction':
        new_state = action_dict['agent_state']
        logger.info(f"[post_action_processing] State change to {new_state}")
        state['agent_state'] = new_state
        state['next_node'] = 'emit_action'
        
    elif action_type == 'MessageAction':
        if action_dict.get('wait_for_response'):
            logger.debug("[post_action_processing] Message waiting for response")
            state['agent_state'] = 'AWAITING_USER_INPUT'
        state['next_node'] = 'emit_action'
        
    else:
        # Regular action, proceed to security check
        logger.debug("[post_action_processing] Regular action")
        state['next_node'] = 'security_check'
    
    return state
```

### 6. Security Check Node

```python
async def security_check(
    state: AgentGraphState,
    context: NodeContext
) -> AgentGraphState:
    """Analyze action for security risks.
    
    Uses SecurityAnalyzer if configured, otherwise sets UNKNOWN risk.
    
    Returns:
        State with security_risk_level set
    """
    action_dict = state['pending_action']
    action = event_from_dict(action_dict)
    
    logger.debug(f"[security_check] Analyzing {type(action).__name__}")
    
    if context.security_analyzer:
        try:
            risk = await context.security_analyzer.security_risk(action)
            state['security_risk_level'] = risk.value
            logger.info(f"[security_check] Risk level: {risk.value}")
            
            if risk == ActionSecurityRisk.HIGH:
                state['security_risk_detected'] = True
                
        except Exception as e:
            logger.warning(f"[security_check] Security analysis failed: {e}")
            state['security_risk_level'] = 'UNKNOWN'
    else:
        # No analyzer configured - fail-safe to HIGH for certain action types
        if action_dict['action'] in ['CmdRunAction', 'IPythonRunCellAction']:
            state['security_risk_level'] = 'HIGH'
            state['security_risk_detected'] = True
            logger.warning("[security_check] No analyzer, defaulting to HIGH")
        else:
            state['security_risk_level'] = 'LOW'
    
    # Update pending action with risk level
    state['pending_action']['security_risk'] = state['security_risk_level']
    
    state['next_node'] = 'confirmation_check'
    return state
```

### 7. Confirmation Check Node

```python
async def confirmation_check(
    state: AgentGraphState,
    context: NodeContext
) -> AgentGraphState:
    """Check if user confirmation is needed.
    
    Confirmation required if:
    - confirmation_mode is enabled AND
    - action has HIGH security risk OR
    - security_risk is UNKNOWN and no analyzer configured
    
    Returns:
        State with agent_state possibly changed to AWAITING_USER_CONFIRMATION
    """
    if not state['confirmation_mode']:
        logger.debug("[confirmation_check] Confirmation mode disabled")
        state['next_node'] = 'emit_action'
        return state
    
    action_dict = state['pending_action']
    
    # Check if action is runnable
    if not action_dict.get('runnable', False):
        logger.debug("[confirmation_check] Action not runnable, skipping")
        state['next_node'] = 'emit_action'
        return state
    
    # Check security risk level
    risk_level = state['security_risk_level']
    requires_confirmation = (
        risk_level == 'HIGH' or
        (risk_level == 'UNKNOWN' and not context.security_analyzer)
    )
    
    if requires_confirmation:
        logger.info("[confirmation_check] Confirmation required")
        state['agent_state'] = 'AWAITING_USER_CONFIRMATION'
        state['pending_action']['confirmation_state'] = 'AWAITING_CONFIRMATION'
    else:
        logger.debug("[confirmation_check] Confirmation not required")
    
    state['next_node'] = 'emit_action'
    return state
```

### 8. Emit Action Node

```python
async def emit_action(
    state: AgentGraphState,
    context: NodeContext
) -> AgentGraphState:
    """Emit the action to the event stream.
    
    Side effects:
    - Adds action to event stream
    - Logs action
    - Updates metrics
    - Logs to trajectory
    
    Returns:
        State with action emitted
    """
    action_dict = state['pending_action']
    action = event_from_dict(action_dict)
    
    logger.debug(f"[emit_action] Emitting {type(action).__name__}")
    
    # Add to event stream
    context.event_stream.add_event(action, EventSource.AGENT)
    
    # Add to state history
    state['events'].append(action_dict)
    
    # Log action
    logger.info(f"[emit_action] {action}", extra={'msg_type': 'ACTION'})
    
    # Log to trajectory
    if state.get('trajectory_id') and context.trajectory_logger:
        thought = action_dict.get('thought')
        context.trajectory_logger.log_action(action, thought)
    
    # Increment iteration
    state['current_iteration'] += 1
    state['trajectory_step'] += 1
    
    # Update metrics
    _update_metrics(state, context)
    
    # Determine next step
    if action.runnable:
        # Wait for observation
        state['next_node'] = 'wait_obs'
    else:
        # Non-runnable action, go back to check_state
        state['pending_action'] = None
        state['next_node'] = 'check_state'
    
    return state
```

### 9. Handle Observation Node

```python
async def handle_obs(
    state: AgentGraphState,
    context: NodeContext
) -> AgentGraphState:
    """Process observation from action execution.
    
    Responsibilities:
    - Match observation to pending action
    - Update state
    - Clear pending action
    - Log observation
    
    Returns:
        State with observation processed
    """
    # Get latest observation from events
    obs_dict = state['last_observation']
    obs = event_from_dict(obs_dict)
    
    logger.debug(f"[handle_obs] Processing {type(obs).__name__}")
    
    # Add to event stream
    context.event_stream.add_event(obs, EventSource.ENVIRONMENT)
    
    # Add to state history
    state['events'].append(obs_dict)
    
    # Log observation
    logger.info(f"[handle_obs] {obs}", extra={'msg_type': 'OBSERVATION'})
    
    # Log to trajectory
    if state.get('trajectory_id') and context.trajectory_logger:
        result = obs_dict.get('content', '')
        exit_code = obs_dict.get('exit_code', 0)
        context.trajectory_logger.log_observation(obs, result, exit_code)
    
    # Clear pending action
    state['pending_action'] = None
    state['last_observation'] = None
    
    # Update metrics
    _update_metrics(state, context)
    
    # Continue to next iteration
    state['next_node'] = 'check_state'
    return state
```

### 10. Error Handler Node

```python
async def error_handler(
    state: AgentGraphState,
    context: NodeContext
) -> AgentGraphState:
    """Handle errors with reflection and FireAct.
    
    Error handling strategy:
    1. Check if reflection is enabled → reflection node
    2. Check if FireAct is enabled → fireact exploration
    3. Otherwise → set ERROR state and end
    
    Returns:
        State with error handling decision
    """
    error = state['last_error']
    logger.warning(f"[error_handler] Handling error: {error}")
    
    # Increment error count
    state['error_count'] += 1
    
    # Check if we've tried too many times
    if state['error_count'] > 3:
        logger.error("[error_handler] Too many errors, giving up")
        state['agent_state'] = 'ERROR'
        state['completion_reason'] = 'too_many_errors'
        state['next_node'] = 'end'
        return state
    
    # Try reflection if enabled
    if context.reflection_module and not state.get('reflection_needed'):
        logger.info("[error_handler] Attempting reflection")
        state['reflection_needed'] = True
        state['next_node'] = 'reflection'
        return state
    
    # Try FireAct exploration if enabled
    if context.fireact_module and not state.get('fireact_exploration_needed'):
        logger.info("[error_handler] Attempting FireAct exploration")
        state['fireact_exploration_needed'] = True
        state['next_node'] = 'fireact_exploration'
        return state
    
    # No recovery available
    logger.error("[error_handler] No recovery strategy available")
    state['agent_state'] = 'ERROR'
    state['completion_reason'] = 'unrecoverable_error'
    state['next_node'] = 'end'
    return state
```

### 11. Reflection Node

```python
async def reflection(
    state: AgentGraphState,
    context: NodeContext
) -> AgentGraphState:
    """Perform reflection on error/failure.
    
    Uses ReflectionModule to generate strategy for recovery.
    
    Returns:
        State with reflection results and strategy
    """
    logger.info("[reflection] Starting reflection process")
    
    try:
        # Get recent events for context
        recent_events = state['events'][-10:]  # Last 10 events
        
        # Call reflection module
        reflection_result = await context.reflection_module.reflect(
            error=state['last_error'],
            events=recent_events,
            state=graph_state_to_state(state, context.conversation_stats)
        )
        
        # Store strategy
        state['reflection_strategy'] = reflection_result['strategy']
        state['reflection_count'] += 1
        
        # Add reflection observation
        reflection_obs = ReflectionObservation(
            content=reflection_result['observation'],
            strategy=reflection_result['strategy']
        )
        context.event_stream.add_event(reflection_obs, EventSource.AGENT)
        state['events'].append(reflection_obs.to_dict())
        
        logger.info("[reflection] Reflection complete, retrying")
        
        # Clear error and retry
        state['last_error'] = None
        state['reflection_needed'] = False
        state['recovery_attempted'] = True
        state['next_node'] = 'check_state'
        
    except Exception as e:
        logger.error(f"[reflection] Reflection failed: {e}")
        state['next_node'] = 'error_handler'
    
    return state
```

---

## 🔄 Edge Definitions

### Conditional Edges

```python
def route_from_check_state(
    state: AgentGraphState,
    context: NodeContext
) -> str:
    """Route from check_state node based on conditions."""
    return check_state(state, context)


def route_from_should_continue(
    state: AgentGraphState,
    context: NodeContext
) -> Literal["check_state", "end"]:
    """Determine if agent should continue or end."""
    
    # Check terminal states
    if state['agent_state'] in ['FINISHED', 'ERROR', 'STOPPED', 'REJECTED']:
        return "end"
    
    # Check if manually routed
    if state.get('next_node') == 'end':
        return "end"
    
    # Continue execution
    return "check_state"
```

### Static Edges

```python
# In build_agent_graph():

# Static edges (always go to same next node)
workflow.add_edge('initialization', 'check_state')
workflow.add_edge('pre_step_checks', 'agent_step')
workflow.add_edge('agent_step', 'post_action_processing')
workflow.add_edge('post_action_processing', 'security_check')
workflow.add_edge('security_check', 'confirmation_check')
workflow.add_edge('confirmation_check', 'emit_action')
workflow.add_edge('emit_action', 'wait_obs')
workflow.add_edge('wait_obs', 'handle_obs')
workflow.add_edge('handle_obs', 'should_continue')
workflow.add_edge('reflection', 'should_continue')
workflow.add_edge('fireact_exploration', 'should_continue')

# Conditional edges
workflow.add_conditional_edges(
    'check_state',
    route_from_check_state,
    {
        'delegate': 'delegate_handler',
        'handle_event': 'handle_event',
        'pre_step_checks': 'pre_step_checks',
        'end': END,
        'error': 'error_handler'
    }
)

workflow.add_conditional_edges(
    'should_continue',
    route_from_should_continue,
    {
        'check_state': 'check_state',
        'end': END
    }
)
```

---

## 🧪 Testing Strategy

### Unit Testing Nodes

```python
import pytest
from openhands.controller.graph.nodes import pre_step_checks, agent_step
from openhands.controller.state.langgraph_state import AgentGraphState

@pytest.fixture
def mock_context():
    """Create mock NodeContext for testing."""
    return MockNodeContext(
        agent=MockAgent(),
        event_stream=MockEventStream(),
        state_tracker=MockStateTracker(),
        config=MockConfig()
    )

def test_pre_step_checks_stuck_detection(mock_context):
    """Test stuck detection in pre_step_checks."""
    # Setup
    state = AgentGraphState(
        session_id="test-123",
        agent_state="RUNNING",
        current_iteration=5,
        max_iterations=100,
        events=[/* repetitive events */]
    )
    
    mock_context.stuck_detector.is_stuck = lambda *args: True
    
    # Execute
    result = await pre_step_checks(state, mock_context)
    
    # Assert
    assert result['stuck_detected'] is True
    assert result['last_error'] == "Agent got stuck in a loop"
    assert result['next_node'] == 'error_handler'


def test_agent_step_llm_error(mock_context):
    """Test agent_step handles LLM errors."""
    # Setup
    state = AgentGraphState(
        session_id="test-456",
        agent_state="RUNNING",
        events=[]
    )
    
    mock_context.agent.step = Mock(side_effect=LLMNoActionError("No action"))
    
    # Execute
    result = await agent_step(state, mock_context)
    
    # Assert
    assert result['last_error'] == "No action"
    assert result['error_count'] > 0
    assert result['next_node'] == 'error_handler'
```

### Integration Testing Graph

```python
import pytest
from openhands.controller.graph.builder import build_agent_graph

@pytest.mark.asyncio
async def test_full_graph_execution():
    """Test complete graph execution for simple task."""
    # Setup
    runtime = await setup_test_runtime()
    llm = create_test_llm()
    
    graph = build_agent_graph(
        agent=create_test_agent(llm),
        event_stream=EventStream("test"),
        state_tracker=StateTracker(),
        config=OpenHandsConfig.get_defaults()
    )
    
    # Initial state
    initial_state = AgentGraphState(
        session_id="test-789",
        agent_state="LOADING",
        events=[
            MessageAction(content="Create hello.py").to_dict()
        ]
    )
    
    # Execute graph
    final_state = await graph.ainvoke(initial_state)
    
    # Assertions
    assert final_state['agent_state'] == 'FINISHED'
    assert final_state['completion_reason'] is not None
    assert len(final_state['events']) > 1
```

---

## 📊 Observability & Monitoring

### LangSmith Integration

```python
from langsmith import Client

def build_agent_graph_with_tracing(
    agent: Agent,
    event_stream: EventStream,
    **kwargs
) -> CompiledGraph:
    """Build graph with LangSmith tracing enabled."""
    
    # Initialize LangSmith client
    client = Client()
    
    # Build graph
    workflow = StateGraph(AgentGraphState)
    # ... add nodes ...
    
    # Compile with tracing
    app = workflow.compile(
        checkpointer=MemorySaver(),  # For state persistence
        debug=True,  # Enable debug mode
    )
    
    # Configure tracing
    app = app.with_config({
        "callbacks": [
            LangsmithCallbackHandler(
                project_name="openhands-agent-controller",
                client=client
            )
        ]
    })
    
    return app
```

### Custom Metrics

```python
from openhands.core.metrics import metrics_collector

def emit_node_metrics(node_name: str, duration_ms: float, state: AgentGraphState):
    """Emit metrics for node execution."""
    metrics_collector.record_histogram(
        "node.execution_time",
        duration_ms,
        tags={
            "node": node_name,
            "session": state['session_id'],
            "agent_state": state['agent_state']
        }
    )
    
    metrics_collector.increment_counter(
        "node.executions",
        tags={"node": node_name}
    )
```

---

## 🚀 Migration Path

### Step 1: Add Feature Flag
```python
# openhands/core/config.py
@dataclass
class AgentConfig:
    use_langgraph_controller: bool = False
```

### Step 2: Controller Factory
```python
def create_agent_controller(
    agent: Agent,
    config: OpenHandsConfig,
    **kwargs
) -> AgentController:
    """Factory to create appropriate controller."""
    
    if config.agent_config.use_langgraph_controller:
        from openhands.controller.langgraph_agent_controller import (
            LangGraphAgentController
        )
        return LangGraphAgentController(agent, config, **kwargs)
    else:
        from openhands.controller.agent_controller import AgentController
        return AgentController(agent, config, **kwargs)
```

### Step 3: Gradual Rollout
- Week 1: Internal testing (0% production)
- Week 2: Canary deployment (5% production)
- Week 3: Expand to 25% production
- Week 4: Expand to 50% production
- Week 5: Expand to 100% production
- Week 6: Remove old controller

---

## 📚 References

- LangGraph Documentation: https://langchain-ai.github.io/langgraph/
- TypedDict: https://docs.python.org/3/library/typing.html#typing.TypedDict
- Current agent_controller.py: Line 104-1840
- Current State class: openhands/controller/state/state.py

---

**Next Steps:**
1. Review and approve this design
2. Begin Phase 1: State Schema Migration
3. Set up development environment
4. Create implementation tickets

**Questions?** Contact the team in #aaiw-43 channel.
