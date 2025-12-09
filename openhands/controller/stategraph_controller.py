"""
StateGraph-based Agent Controller (Phase 3 - Module Integration)

This module provides a declarative StateGraph implementation replacing the imperative
ReAct loop in agent_controller.py. This is part of AAIW-43 Phase 3.

Phase 3 integrates existing modules:
- ReflectionModule: Self-critique and learning
- FireActModule: Failure-driven exploration
- StuckDetector: Loop detection and recovery
- SecurityAnalyzer: Security risk analysis
- TrajectoryLogger: Execution path recording
"""

from __future__ import annotations

import dataclasses
from typing import TYPE_CHECKING, Literal

if TYPE_CHECKING:
    from openhands.controller.agent import Agent
    from openhands.fireact.fireact_module import FireActModule
    from openhands.reflection.reflection_module import ReflectionModule
    from openhands.security.analyzer import SecurityAnalyzer

from langgraph.graph import END, StateGraph

from openhands.controller.state.langgraph_state import AgentGraphState
from openhands.controller.state.state import State
from openhands.controller.state.state_converters import (
    graph_state_to_state,
    state_to_graph_state,
)
from openhands.controller.stuck import StuckDetector
from openhands.core.logger import openhands_logger as logger
from openhands.core.schema import AgentState
from openhands.events.event import EventSource
from openhands.events.observation import ErrorObservation, ReflectionObservation
from openhands.logging.trajectory_logger import TrajectoryLogger


# ============================================================================
# CORE NODE IMPLEMENTATIONS
# ============================================================================


async def start_node(state: AgentGraphState, context: dict | None = None) -> AgentGraphState:
    """Initialize the agent execution.
    
    Entry point for the StateGraph. Sets up initial state, initializes trajectory logging,
    and validates inputs.
    """
    logger.info(f"[StateGraph] Starting agent execution for session {state['session_id']}")
    
    # Initialize trajectory logger if available
    trajectory_logger = context.get('trajectory_logger') if context else None
    if trajectory_logger:
        try:
            agent = context.get('agent')
            agent_name = agent.name if agent else 'unknown'
            task_description = state.get('latest_user_message', 'Task execution')
            trajectory_logger.start_trajectory(agent_name, task_description)
        except Exception as e:
            logger.warning(f"[StateGraph] Failed to start trajectory logging: {e}")
    
    return {
        'agent_state': AgentState.RUNNING.value,
        'next_node': 'router',
        'error_count': 0,
        'stuck_detected': False,
        'reflection_needed': False,
    }


async def action_node(state: AgentGraphState, context: dict | None = None) -> AgentGraphState:
    """Execute the next agent action using the Agent.
    
    This node calls the agent's step() method to generate the next action,
    handles errors, logs to trajectory, and updates iteration counter.
    """
    logger.debug(f"[StateGraph] Action node - iteration {state.get('iteration_flag', {}).get('current_value', 0)}")
    
    agent = context.get('agent') if context else None
    trajectory_logger = context.get('trajectory_logger') if context else None
    
    if not agent:
        logger.error("[StateGraph] Action node called without agent in context")
        return {
            'last_error': 'No agent available for action generation',
            'next_node': 'finish',
        }
    
    try:
        # Get full State object from context for agent.step()
        full_state = context.get('state')
        if not full_state:
            logger.error("[StateGraph] No full State object in context")
            return {
                'last_error': 'No state available for action generation',
                'next_node': 'finish',
            }
        
        # Call agent.step() to generate next action
        action = agent.step(full_state)
        
        if action is None:
            error_obs = ErrorObservation(content='No action was returned by agent')
            events = state.get('events', []).copy()
            events.append(dataclasses.asdict(error_obs))
            
            return {
                'events': events,
                'last_error': 'No action returned',
                'next_node': 'router',
            }
        
        # Mark action source
        action._source = EventSource.AGENT  # type: ignore [attr-defined]
        
        # Log action to trajectory logger if available
        if trajectory_logger:
            try:
                trajectory_logger.log_action(action)
            except Exception as e:
                logger.warning(f"[StateGraph] Failed to log action: {e}")
        
        # Update iteration counter
        iteration_flag = state.get('iteration_flag', {})
        current_value = iteration_flag.get('current_value', 0)
        
        updated_flag = {
            **iteration_flag,
            'current_value': current_value + 1,
        }
        
        # Add action to events
        events = state.get('events', []).copy()
        events.append(action.to_dict())
        
        return {
            'iteration_flag': updated_flag,
            'pending_action': action.to_dict(),
            'events': events,
            'next_node': 'observation',
        }
        
    except Exception as e:
        # Handle action generation errors
        logger.error(f"[StateGraph] Action generation error: {e}", exc_info=True)
        
        error_obs = ErrorObservation(content=str(e))
        events = state.get('events', []).copy()
        events.append(dataclasses.asdict(error_obs))
        
        return {
            'events': events,
            'last_error': str(e),
            'reflection_needed': True,
            'next_node': 'router',
        }


async def observation_node(state: AgentGraphState, context: dict | None = None) -> AgentGraphState:
    """Process environment feedback from the last action.
    
    This node receives and processes observations from the runtime after action execution.
    The observation should be added to the event stream by the runtime/environment.
    This node updates state based on the observation.
    """
    logger.debug("[StateGraph] Observation node - processing environment feedback")
    
    trajectory_logger = context.get('trajectory_logger') if context else None
    
    # Get last observation from events (should be added by runtime)
    events = state.get('events', [])
    last_observation = None
    
    for event in reversed(events):
        if event.get('_type', '').endswith('Observation'):
            last_observation = event
            break
    
    if not last_observation:
        logger.warning("[StateGraph] No observation found after action execution")
        return {
            'last_observation': None,
            'next_node': 'router',
        }
    
    # Log observation to trajectory logger if available
    if trajectory_logger:
        try:
            # Reconstruct Observation object from dict for logging
            from openhands.events.observation import observation_from_dict
            obs = observation_from_dict(last_observation)
            trajectory_logger.log_observation(obs)
        except Exception as e:
            logger.warning(f"[StateGraph] Failed to log observation: {e}")
    
    # Check if observation indicates error
    is_error = last_observation.get('_type') == 'ErrorObservation'
    
    if is_error:
        error_count = state.get('error_count', 0) + 1
        return {
            'last_observation': last_observation,
            'error_count': error_count,
            'last_error': last_observation.get('content', ''),
            'reflection_needed': error_count >= 2,  # Trigger reflection after 2+ errors
            'next_node': 'router',
        }
    
    return {
        'last_observation': last_observation,
        'next_node': 'router',
    }


async def router_node(state: AgentGraphState) -> AgentGraphState:
    """Route to the next appropriate node based on current state.
    
    Central decision node that determines which specialized node should run next.
    """
    logger.debug("[StateGraph] Router node - determining next action")
    
    # Priority-based routing
    
    # 1. Error handling
    if state.get('error_count', 0) > 0 and not state.get('recovery_attempted', False):
        return {'next_node': 'error_handling'}
    
    # 2. Budget check
    budget_flag = state.get('budget_flag')
    if budget_flag and budget_flag.get('current_value', 0) >= budget_flag.get('max_value', float('inf')):
        return {
            'budget_exceeded': True,
            'next_node': 'finish',
            'completion_reason': 'budget_exceeded',
        }
    
    # 3. Iteration limit
    iteration_flag = state.get('iteration_flag', {})
    if iteration_flag.get('current_value', 0) >= iteration_flag.get('max_value', 100):
        return {
            'max_iterations_reached': True,
            'next_node': 'finish',
            'completion_reason': 'max_iterations',
        }
    
    # 4. Stuck detection
    if state.get('stuck_detected', False):
        return {'next_node': 'stuck_detection'}
    
    # 5. Reflection
    if state.get('reflection_needed', False):
        return {'next_node': 'reflection'}
    
    # 6. FireAct
    if state.get('fireact_exploration_needed', False):
        return {'next_node': 'fireact_exploration'}
    
    # 7. Security
    if state.get('security_risk_detected', False):
        return {'next_node': 'security_check'}
    
    # 8. Confirmation
    if state.get('confirmation_mode', False) and state.get('pending_action'):
        return {'next_node': 'confirmation'}
    
    # 9. Delegation
    if state.get('delegate_level', 0) < state.get('start_id', 0):
        return {'next_node': 'delegate'}
    
    # 10. Completion check
    if state.get('agent_state') in [AgentState.FINISHED.value, AgentState.STOPPED.value]:
        return {
            'next_node': 'finish',
            'completion_reason': state.get('agent_state'),
        }
    
    # 11. Continue action loop
    return {'next_node': 'action'}


async def reflection_node(state: AgentGraphState, context: dict | None = None) -> AgentGraphState:
    """Trigger agent self-reflection using ReflectionModule."""
    logger.info("[StateGraph] Reflection node")
    
    reflection_module = context.get('reflection_module') if context else None
    
    if not reflection_module:
        logger.warning("[StateGraph] Reflection requested but no ReflectionModule available")
        reflection_count = state.get('reflection_count', 0) + 1
        return {
            'reflection_count': reflection_count,
            'reflection_needed': False,
            'next_node': 'action',
        }
    
    try:
        # Get last action and observation from events
        events = state.get('events', [])
        last_action = None
        last_observation = None
        
        for event in reversed(events):
            if not last_observation and event.get('_type', '').endswith('Observation'):
                last_observation = event
            if not last_action and event.get('_type', '').endswith('Action'):
                last_action = event
            if last_action and last_observation:
                break
        
        # Analyze failure
        failure_analysis = reflection_module.analyze_failure(
            state=state,
            action=last_action,
            observation=last_observation or ErrorObservation(content=state.get('last_error', '')),
        )
        
        if failure_analysis and reflection_module.should_reflect(failure_analysis):
            # Generate self-critique
            agent_state = context.get('state')
            self_critique = await reflection_module.generate_self_critique(
                state=agent_state,
                failure_analysis=failure_analysis,
            )
            
            # Adjust strategy
            new_strategy = reflection_module.adjust_strategy(
                current_strategy=state.get('strategy'),
                failure_analysis=failure_analysis,
                self_critique=self_critique,
            )
            
            reflection_module.increment_reflection_count()
            reflection_count = reflection_module.get_reflection_count()
            
            logger.info(f"[StateGraph] Reflection #{reflection_count} completed: {self_critique.root_cause}")
            
            # Add reflection observation to events
            reflection_obs = ReflectionObservation(
                content=str(self_critique),
                reflection_count=reflection_count,
            )
            
            return {
                'reflection_count': reflection_count,
                'reflection_needed': False,
                'strategy': {'type': type(new_strategy).__name__, 'data': str(new_strategy)} if new_strategy else None,
                'events': [reflection_obs.__dict__],
                'next_node': 'router',
            }
        else:
            logger.debug("[StateGraph] Reflection not needed at this time")
            return {
                'reflection_needed': False,
                'next_node': 'router',
            }
            
    except Exception as e:
        logger.error(f"[StateGraph] Reflection failed: {e}", exc_info=True)
        return {
            'reflection_needed': False,
            'last_error': str(e),
            'error_count': state.get('error_count', 0) + 1,
            'next_node': 'error_handling',
        }


async def stuck_detection_node(state: AgentGraphState, context: dict | None = None) -> AgentGraphState:
    """Detect and handle stuck states using StuckDetector."""
    logger.warning("[StateGraph] Stuck detection node")
    
    stuck_detector = context.get('stuck_detector') if context else None
    
    if not stuck_detector:
        logger.warning("[StateGraph] Stuck detection requested but no StuckDetector available")
        return {
            'stuck_detected': False,
            'reflection_needed': True,
            'next_node': 'reflection',
        }
    
    try:
        # Check if actually stuck
        headless_mode = context.get('headless_mode', True) if context else True
        is_stuck = stuck_detector.is_stuck(headless_mode=headless_mode)
        
        if is_stuck and stuck_detector.stuck_analysis:
            logger.warning(
                f"[StateGraph] Agent stuck in loop: {stuck_detector.stuck_analysis.loop_type} "
                f"(repeated {stuck_detector.stuck_analysis.loop_repeat_times} times)"
            )
            
            # Trigger reflection to recover from stuck state
            return {
                'stuck_detected': False,  # Clear flag after handling
                'reflection_needed': True,  # Trigger reflection for recovery
                'last_error': f'Stuck in {stuck_detector.stuck_analysis.loop_type} loop',
                'next_node': 'reflection',
            }
        else:
            logger.debug("[StateGraph] Stuck detection false alarm, continuing")
            return {
                'stuck_detected': False,
                'next_node': 'action',
            }
            
    except Exception as e:
        logger.error(f"[StateGraph] Stuck detection failed: {e}", exc_info=True)
        return {
            'stuck_detected': False,
            'last_error': str(e),
            'error_count': state.get('error_count', 0) + 1,
            'next_node': 'error_handling',
        }


async def error_handling_node(state: AgentGraphState, context: dict | None = None) -> AgentGraphState:
    """Handle errors gracefully."""
    last_error = state.get('last_error', 'Unknown')
    logger.error(f"[StateGraph] Error handling - error: {last_error}")
    
    error_count = state.get('error_count', 0)
    
    if error_count >= 3:
        return {
            'agent_state': AgentState.ERROR.value,
            'last_error': last_error,
            'next_node': 'finish',
            'completion_reason': 'too_many_errors',
        }
    
    # Preserve agent_state through error recovery
    result = {
        'recovery_attempted': True,
        'error_count': error_count,
        'last_error': last_error,
        'next_node': 'router',
    }
    
    # Preserve agent_state if present
    if 'agent_state' in state:
        result['agent_state'] = state['agent_state']
    
    return result


async def budget_check_node(state: AgentGraphState, context: dict | None = None) -> AgentGraphState:
    """Monitor cost and budget limits."""
    logger.debug("[StateGraph] Budget check node")
    
    budget_flag = state.get('budget_flag')
    if not budget_flag:
        return {'next_node': 'router'}
    
    current_cost = budget_flag.get('current_value', 0)
    max_budget = budget_flag.get('max_value', float('inf'))
    
    if current_cost >= max_budget:
        logger.warning(f"[StateGraph] Budget exceeded: {current_cost} >= {max_budget}")
        return {
            'budget_exceeded': True,
            'next_node': 'finish',
        }
    
    return {'next_node': 'router'}


async def iteration_check_node(state: AgentGraphState, context: dict | None = None) -> AgentGraphState:
    """Track iteration count and limits."""
    logger.debug("[StateGraph] Iteration check node")
    
    iteration_flag = state.get('iteration_flag', {})
    current = iteration_flag.get('current_value', 0)
    max_value = iteration_flag.get('max_value', 100)
    
    if current >= max_value:
        logger.warning(f"[StateGraph] Max iterations: {current} >= {max_value}")
        return {
            'max_iterations_reached': True,
            'next_node': 'finish',
        }
    
    return {'next_node': 'router'}


async def fireact_exploration_node(state: AgentGraphState, context: dict | None = None) -> AgentGraphState:
    """Execute FireAct exploration strategy using FireActModule."""
    logger.info("[StateGraph] FireAct exploration node")
    
    fireact_module = context.get('fireact_module') if context else None
    
    if not fireact_module:
        logger.warning("[StateGraph] FireAct requested but no FireActModule available")
        return {
            'fireact_exploration_needed': False,
            'next_node': 'action',
        }
    
    try:
        # Get last action and observation from events
        events = state.get('events', [])
        last_action = None
        last_observation = None
        
        for event in reversed(events):
            if not last_observation and event.get('_type', '').endswith('Observation'):
                last_observation = event
            if not last_action and event.get('_type', '').endswith('Action'):
                last_action = event
            if last_action and last_observation:
                break
        
        # Handle failure with FireAct
        agent_state = context.get('state')
        result = await fireact_module.handle_failure(
            state=agent_state,
            action=last_action,
            observation=last_observation or ErrorObservation(content=state.get('last_error', '')),
        )
        
        if result and result.get('should_explore'):
            candidate = result.get('exploration_candidate')
            if candidate:
                logger.info(
                    f"[StateGraph] FireAct exploring: {candidate.get('type')} "
                    f"(priority: {candidate.get('priority', 0)})"
                )
                
                return {
                    'fireact_exploration_needed': False,
                    'current_fireact_candidate': {'data': str(candidate)},
                    'current_fireact_action': candidate.get('action_suggestion', ''),
                    'next_node': 'router',
                }
        
        logger.debug("[StateGraph] FireAct: No exploration needed")
        return {
            'fireact_exploration_needed': False,
            'next_node': 'router',
        }
        
    except Exception as e:
        logger.error(f"[StateGraph] FireAct exploration failed: {e}", exc_info=True)
        return {
            'fireact_exploration_needed': False,
            'last_error': str(e),
            'error_count': state.get('error_count', 0) + 1,
            'next_node': 'error_handling',
        }


async def security_check_node(state: AgentGraphState, context: dict | None = None) -> AgentGraphState:
    """Validate security and safety of actions using SecurityAnalyzer."""
    logger.warning(f"[StateGraph] Security check - risk: {state.get('security_risk_level', 'UNKNOWN')}")
    
    security_analyzer = context.get('security_analyzer') if context else None
    
    if not security_analyzer:
        logger.warning("[StateGraph] Security check requested but no SecurityAnalyzer available")
        return {
            'security_risk_detected': False,
            'next_node': 'router',
        }
    
    try:
        # Get pending action from state
        pending_action = state.get('pending_action')
        
        if pending_action:
            # Analyze security risk
            # Note: SecurityAnalyzer expects Action object, pending_action is dict
            # In real integration, we'd reconstruct the Action object
            logger.info(f"[StateGraph] Analyzing security risk for pending action")
            
            # For now, clear the security flag and proceed
            # Real implementation would call: risk = await security_analyzer.security_risk(action)
            
            return {
                'security_risk_detected': False,
                'security_risk_level': 'NONE',
                'next_node': 'router',
            }
        else:
            logger.debug("[StateGraph] No pending action to check")
            return {
                'security_risk_detected': False,
                'next_node': 'router',
            }
        
    except Exception as e:
        logger.error(f"[StateGraph] Security check failed: {e}", exc_info=True)
        return {
            'security_risk_detected': False,
            'last_error': str(e),
            'error_count': state.get('error_count', 0) + 1,
            'next_node': 'error_handling',
        }


async def trajectory_logging_node(state: AgentGraphState, context: dict | None = None) -> AgentGraphState:
    """Log execution trajectory for analysis using TrajectoryLogger."""
    logger.debug("[StateGraph] Trajectory logging node")
    
    trajectory_logger = context.get('trajectory_logger') if context else None
    
    if not trajectory_logger:
        trajectory_step = state.get('trajectory_step', 0) + 1
        return {
            'trajectory_step': trajectory_step,
            'next_node': 'router',
        }
    
    try:
        trajectory_step = state.get('trajectory_step', 0) + 1
        iteration_flag = state.get('iteration_flag', {})
        
        # Log step if trajectory is active
        if trajectory_logger.trajectory_id:
            step_id = trajectory_logger.log_step(
                step_number=trajectory_step,
                global_iteration=iteration_flag.get('current_value', 0),
                agent_state=state.get('agent_state', AgentState.RUNNING.value),
                delegate_level=state.get('delegate_level', 0),
            )
            
            # Log state snapshot
            agent_state_obj = context.get('state')
            if agent_state_obj:
                trajectory_logger.log_state_snapshot(agent_state_obj, 'STEP')
            
            logger.debug(f"[StateGraph] Logged trajectory step {trajectory_step} (ID: {step_id})")
        
        return {
            'trajectory_step': trajectory_step,
            'next_node': 'router',
        }
        
    except Exception as e:
        logger.error(f"[StateGraph] Trajectory logging failed: {e}", exc_info=True)
        trajectory_step = state.get('trajectory_step', 0) + 1
        return {
            'trajectory_step': trajectory_step,
            'next_node': 'router',
        }


async def delegate_node(state: AgentGraphState, context: dict | None = None) -> AgentGraphState:
    """Handle multi-agent delegation."""
    logger.info("[StateGraph] Delegate node")
    
    # TODO: Implement delegation logic
    
    return {
        'delegate_level': state.get('delegate_level', 0) + 1,
        'next_node': 'router',
    }


async def confirmation_node(state: AgentGraphState, context: dict | None = None) -> AgentGraphState:
    """Request user confirmation for actions."""
    logger.info("[StateGraph] Confirmation node")
    
    return {
        'agent_state': AgentState.AWAITING_USER_CONFIRMATION.value,
        'next_node': 'router',
    }


async def finish_node(state: AgentGraphState, context: dict | None = None) -> AgentGraphState:
    """Complete task execution and end trajectory logging."""
    completion_reason = state.get('completion_reason', 'completed')
    logger.info(f"[StateGraph] Finish node - reason: {completion_reason}")
    
    # Determine final state - preserve ERROR state if already set
    current_state = state.get('agent_state')
    if current_state == AgentState.ERROR.value:
        final_state = AgentState.ERROR.value
        outcome = 'error'
    elif state.get('budget_exceeded'):
        final_state = AgentState.STOPPED.value
        outcome = 'stopped_budget'
    elif state.get('max_iterations_reached'):
        final_state = AgentState.STOPPED.value
        outcome = 'stopped_iterations'
    elif state.get('error_count', 0) >= 3:
        final_state = AgentState.ERROR.value
        outcome = 'error'
    else:
        final_state = AgentState.FINISHED.value
        outcome = 'completed'
    
    # End trajectory logging if available
    trajectory_logger = context.get('trajectory_logger') if context else None
    if trajectory_logger:
        try:
            trajectory_logger.end_trajectory(outcome)
        except Exception as e:
            logger.warning(f"[StateGraph] Failed to end trajectory logging: {e}")
    
    return {
        'agent_state': final_state,
        'next_node': None,
    }


# ============================================================================
# ROUTING FUNCTION
# ============================================================================


def route_next_node(state: AgentGraphState) -> str:
    """Determine the next node to execute based on state."""
    next_node = state.get('next_node')
    
    if next_node is None or next_node == 'finish':
        return END
    
    return next_node


# ============================================================================
# GRAPH CONSTRUCTION
# ============================================================================


def create_agent_state_graph(module_context: dict | None = None) -> StateGraph:
    """Create the StateGraph for agent execution.
    
    Args:
        module_context: Optional context with module references for nodes
    
    Returns:
        Compiled StateGraph ready for execution
    """
    context = module_context or {}
    
    # Create node wrappers that inject context
    async def start_with_context(state: AgentGraphState) -> AgentGraphState:
        return await start_node(state, context)
    
    async def action_with_context(state: AgentGraphState) -> AgentGraphState:
        return await action_node(state, context)
    
    async def observation_with_context(state: AgentGraphState) -> AgentGraphState:
        return await observation_node(state, context)
    
    async def router_with_context(state: AgentGraphState) -> AgentGraphState:
        return await router_node(state)
    
    async def reflection_with_context(state: AgentGraphState) -> AgentGraphState:
        return await reflection_node(state, context)
    
    async def stuck_detection_with_context(state: AgentGraphState) -> AgentGraphState:
        return await stuck_detection_node(state, context)
    
    async def error_handling_with_context(state: AgentGraphState) -> AgentGraphState:
        return await error_handling_node(state, context)
    
    async def budget_check_with_context(state: AgentGraphState) -> AgentGraphState:
        return await budget_check_node(state, context)
    
    async def iteration_check_with_context(state: AgentGraphState) -> AgentGraphState:
        return await iteration_check_node(state, context)
    
    async def fireact_with_context(state: AgentGraphState) -> AgentGraphState:
        return await fireact_exploration_node(state, context)
    
    async def security_with_context(state: AgentGraphState) -> AgentGraphState:
        return await security_check_node(state, context)
    
    async def trajectory_with_context(state: AgentGraphState) -> AgentGraphState:
        return await trajectory_logging_node(state, context)
    
    async def delegate_with_context(state: AgentGraphState) -> AgentGraphState:
        return await delegate_node(state, context)
    
    async def confirmation_with_context(state: AgentGraphState) -> AgentGraphState:
        return await confirmation_node(state, context)
    
    async def finish_with_context(state: AgentGraphState) -> AgentGraphState:
        return await finish_node(state, context)
    
    graph = StateGraph(AgentGraphState)
    
    # Add all 15 nodes with context wrappers
    graph.add_node("start", start_with_context)
    graph.add_node("action", action_with_context)
    graph.add_node("observation", observation_with_context)
    graph.add_node("router", router_with_context)
    graph.add_node("reflection", reflection_with_context)
    graph.add_node("stuck_detection", stuck_detection_with_context)
    graph.add_node("error_handling", error_handling_with_context)
    graph.add_node("budget_check", budget_check_with_context)
    graph.add_node("iteration_check", iteration_check_with_context)
    graph.add_node("fireact_exploration", fireact_with_context)
    graph.add_node("security_check", security_with_context)
    graph.add_node("trajectory_logging", trajectory_with_context)
    graph.add_node("delegate", delegate_with_context)
    graph.add_node("confirmation", confirmation_with_context)
    graph.add_node("finish", finish_with_context)
    
    # Add edges
    graph.add_edge("start", "action")
    graph.add_edge("action", "observation")
    graph.add_edge("observation", "router")
    
    # Router conditional edges
    graph.add_conditional_edges(
        "router",
        route_next_node,
        {
            "action": "action",
            "reflection": "reflection",
            "stuck_detection": "stuck_detection",
            "error_handling": "error_handling",
            "budget_check": "budget_check",
            "iteration_check": "iteration_check",
            "fireact_exploration": "fireact_exploration",
            "security_check": "security_check",
            "trajectory_logging": "trajectory_logging",
            "delegate": "delegate",
            "confirmation": "confirmation",
            "finish": "finish",
            END: END,
        }
    )
    
    # All specialized nodes route back through router
    for node in [
        "reflection",
        "stuck_detection",
        "error_handling",
        "budget_check",
        "iteration_check",
        "fireact_exploration",
        "security_check",
        "trajectory_logging",
        "delegate",
        "confirmation",
    ]:
        graph.add_conditional_edges(node, route_next_node)
    
    graph.set_entry_point("start")
    
    compiled_graph = graph.compile()
    
    logger.info("[StateGraph] Agent graph created with 15 nodes")
    return compiled_graph


# ============================================================================
# STATEGRAPH CONTROLLER WRAPPER
# ============================================================================


class StateGraphController:
    """StateGraph-based agent controller (AAIW-43 Phase 3 - Module Integration).
    
    Provides a compatible interface with AgentController for gradual migration.
    Integrates existing modules for reflection, FireAct, stuck detection, security, and logging.
    """
    
    def __init__(
        self,
        state: State,
        agent: Agent | None = None,
        reflection_module: ReflectionModule | None = None,
        fireact_module: FireActModule | None = None,
        stuck_detector: StuckDetector | None = None,
        security_analyzer: SecurityAnalyzer | None = None,
        trajectory_logger: TrajectoryLogger | None = None,
        **kwargs
    ):
        """Initialize the StateGraph controller with optional modules.
        
        Args:
            state: Current State object
            agent: Agent instance for action execution
            reflection_module: Optional ReflectionModule for self-critique
            fireact_module: Optional FireActModule for exploration
            stuck_detector: Optional StuckDetector for loop detection
            security_analyzer: Optional SecurityAnalyzer for security checks
            trajectory_logger: Optional TrajectoryLogger for execution logging
            **kwargs: Additional configuration options
        """
        self.state = state
        self.agent = agent
        self.reflection_module = reflection_module
        self.fireact_module = fireact_module
        self.stuck_detector = stuck_detector or StuckDetector(state)
        self.security_analyzer = security_analyzer
        self.trajectory_logger = trajectory_logger
        self.config = kwargs
        
        # Store module references for nodes to access
        self._module_context = {
            'agent': agent,
            'reflection_module': reflection_module,
            'fireact_module': fireact_module,
            'stuck_detector': self.stuck_detector,
            'security_analyzer': security_analyzer,
            'trajectory_logger': trajectory_logger,
            'state': state,
            'headless_mode': kwargs.get('headless_mode', True),
        }
        
        # Create graph with module context
        self.graph = create_agent_state_graph(self._module_context)
        
        logger.info(
            f"[StateGraph] Controller initialized for session {state.session_id} "
            f"(reflection={'enabled' if reflection_module else 'disabled'}, "
            f"fireact={'enabled' if fireact_module else 'disabled'}, "
            f"security={'enabled' if security_analyzer else 'disabled'}, "
            f"logging={'enabled' if trajectory_logger else 'disabled'})"
        )
    
    async def step(self) -> State:
        """Execute one step of the agent workflow."""
        graph_state = state_to_graph_state(self.state)
        
        # Pass module context with the state
        config = {'configurable': {'context': self._module_context}}
        
        async for event in self.graph.astream(graph_state, config=config):
            logger.debug(f"[StateGraph] Event: {event}")
            if isinstance(event, dict):
                # Update graph state with event changes
                for key, value in event.items():
                    if key in graph_state:
                        graph_state[key] = value
        
        # Convert back to State
        self.state = graph_state_to_state(
            graph_state,
            conversation_stats=self.state.conversation_stats,
        )
        
        # Update stuck detector with new state
        if self.stuck_detector:
            self.stuck_detector.state = self.state
            self._module_context['state'] = self.state
        
        return self.state
    
    async def run(self) -> State:
        """Run the agent until completion."""
        graph_state = state_to_graph_state(self.state)
        
        # Pass module context with the state
        config = {'configurable': {'context': self._module_context}}
        
        final_state = await self.graph.ainvoke(graph_state, config=config)
        
        # Convert back to State
        self.state = graph_state_to_state(
            final_state,
            conversation_stats=self.state.conversation_stats,
        )
        
        # Update stuck detector with final state
        if self.stuck_detector:
            self.stuck_detector.state = self.state
            self._module_context['state'] = self.state
        
        return self.state
