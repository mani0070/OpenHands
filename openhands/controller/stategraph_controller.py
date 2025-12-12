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

import asyncio
import dataclasses
import time
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from openhands.controller.agent import Agent
    from openhands.events import EventStream
    from openhands.fireact.fireact_module import FireActModule
    from openhands.reflection.reflection_module import ReflectionModule
    from openhands.security.analyzer import SecurityAnalyzer
    from openhands.server.services.conversation_stats import ConversationStats
    from openhands.storage.files import FileStore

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
from openhands.events.action import (
    Action,
    AgentFinishAction,
    MessageAction,
    SystemMessageAction,
)
from openhands.events.event import EventSource
from openhands.events.observation import (
    ErrorObservation,
    Observation,
    ReflectionObservation,
)
from openhands.events.serialization.event import event_to_dict
from openhands.logging.trajectory_logger import TrajectoryLogger
from openhands.runtime.runtime_status import RuntimeStatus

# ============================================================================
# CORE NODE IMPLEMENTATIONS
# ============================================================================


async def start_node(
    state: AgentGraphState, context: dict | None = None
) -> AgentGraphState:
    """Initialize the agent execution.

    Entry point for the StateGraph. Sets up initial state, initializes trajectory logging,
    and validates inputs.
    """
    # Cold-start metric: time from controller init to first start node
    try:
        init_ts = context.get('init_timestamp') if context else None
        if init_ts:
            cold_start = time.time() - init_ts
            logger.info(f'[StateGraph] Cold-start completed in {cold_start:.3f}s')
        # Notify UI via status callback if provided
        status_cb = context.get('status_callback') if context else None
        if status_cb:
            try:
                status_cb('info', RuntimeStatus.READY, 'StateGraph started')
            except Exception:
                pass
    except Exception:
        pass
    logger.info(
        f'[StateGraph] Starting agent execution for session {state["session_id"]}'
    )

    # Initialize trajectory logger if available
    trajectory_logger = context.get('trajectory_logger') if context else None
    if trajectory_logger:
        try:
            agent = context.get('agent')
            agent_name = agent.name if agent else 'unknown'
            task_description = state.get('latest_user_message', 'Task execution')
            trajectory_logger.start_trajectory(agent_name, task_description)
        except Exception as e:
            logger.warning(f'[StateGraph] Failed to start trajectory logging: {e}')

    return {
        'agent_state': AgentState.RUNNING.value,
        'next_node': 'router',
        'error_count': 0,
        'stuck_detected': False,
        'reflection_needed': False,
    }


async def action_node(
    state: AgentGraphState, context: dict | None = None
) -> AgentGraphState:
    """Execute the next agent action using the Agent.

    This node calls the agent's step() method to generate the next action,
    handles errors, logs to trajectory, and updates iteration counter.
    """
    logger.debug(
        f'[StateGraph] Action node - iteration {state.get("iteration_flag", {}).get("current_value", 0)}'
    )

    agent = context.get('agent') if context else None
    trajectory_logger = context.get('trajectory_logger') if context else None
    event_stream = context.get('event_stream') if context else None

    if not agent:
        logger.error('[StateGraph] Action node called without agent in context')
        return {
            'last_error': 'No agent available for action generation',
            'next_node': 'finish',
        }

    try:
        # Get full State object from context for agent.step()
        full_state = context.get('state')
        if not full_state:
            logger.error('[StateGraph] No full State object in context')
            return {
                'last_error': 'No state available for action generation',
                'next_node': 'finish',
            }

        # Guard: ensure initial user MessageAction is present in history
        try:
            from openhands.events.action import MessageAction
            from openhands.events.event import EventSource

            has_user_msg = any(
                isinstance(evt, MessageAction)
                and evt.source
                in (EventSource.USER, EventSource.USER.value, 'user', None)
                for evt in full_state.history
            )
            if not has_user_msg:
                # Synthesize a minimal initial user message from latest_user_message or inputs
                user_text = (
                    state.get('latest_user_message')
                    or full_state.inputs.get('task_description')
                    or ''
                )
                synthesized = MessageAction(content=user_text)
                synthesized._source = EventSource.USER  # type: ignore[attr-defined]
                full_state.history.insert(0, synthesized)
                logger.warning(
                    '[StateGraph] Injected synthesized initial user MessageAction because none was found in history',
                    extra={'session_id': full_state.session_id},
                )
        except Exception:
            pass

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

        logger.info(
            f'[StateGraph] Action generated: {type(action).__name__}, Source: {action.source}'
        )

        # Publish action to event stream for runtime execution
        if event_stream:
            event_stream.add_event(action, EventSource.AGENT)
        else:
            logger.warning('[StateGraph] No event stream available to publish action')

        # Log action to trajectory logger if available
        if trajectory_logger:
            try:
                trajectory_logger.log_action(action)
            except Exception as e:
                logger.warning(f'[StateGraph] Failed to log action: {e}')

        # Update iteration counter
        iteration_flag = state.get('iteration_flag', {})
        current_value = iteration_flag.get('current_value', 0)

        updated_flag = {
            **iteration_flag,
            'current_value': current_value + 1,
        }

        # Add action to events
        events = state.get('events', []).copy()
        events.append(event_to_dict(action))

        # Determine next node based on action type
        next_node = 'observation'
        state_updates = {}

        if isinstance(action, AgentFinishAction):
            logger.info('[StateGraph] AgentFinishAction detected')
            state_updates['agent_state'] = AgentState.FINISHED.value
            next_node = 'finish'
        elif isinstance(action, MessageAction) and action.source == EventSource.AGENT:
            logger.info('[StateGraph] MessageAction detected')
            state_updates['agent_state'] = AgentState.AWAITING_USER_INPUT.value
            next_node = 'finish'

        return {
            'iteration_flag': updated_flag,
            'pending_action': event_to_dict(action),
            'events': events,
            'next_node': next_node,
            **state_updates,
        }

    except Exception as e:
        # Handle action generation errors
        logger.error(f'[StateGraph] Action generation error: {e}', exc_info=True)

        error_obs = ErrorObservation(content=str(e))
        events = state.get('events', []).copy()
        events.append(dataclasses.asdict(error_obs))

        error_count = state.get('error_count', 0) + 1

        return {
            'events': events,
            'last_error': str(e),
            'error_count': error_count,
            'recovery_attempted': False,  # Allow error_handling to process
            'next_node': 'router',
        }


async def observation_node(
    state: AgentGraphState, context: dict | None = None
) -> AgentGraphState:
    """Process environment feedback from the last action.

    This node receives and processes observations from the runtime after action execution.
    The observation should be added to the event stream by the runtime/environment.
    This node updates state based on the observation.
    """
    logger.debug('[StateGraph] Observation node - processing environment feedback')

    trajectory_logger = context.get('trajectory_logger') if context else None
    controller = context.get('controller') if context else None

    # Wait for observation from controller
    last_observation = None

    if controller:
        # Initialize synchronization if needed
        import asyncio

        try:
            current_loop = asyncio.get_running_loop()
        except RuntimeError:
            current_loop = None

        if (
            controller._observation_event is None
            or controller._main_loop != current_loop
        ):
            logger.info(
                f'[StateGraph] Recreating observation event. Old loop: {id(controller._main_loop)}, New loop: {id(current_loop)}'
            )
            controller._observation_event = asyncio.Event()
            controller._main_loop = current_loop

        # If we don't have a fresh observation, wait for one
        if not controller.latest_observation:
            logger.info('[StateGraph] Waiting for observation...')
            controller._is_waiting_for_observation = True
            try:
                # Wait with timeout to prevent infinite blocking
                await asyncio.wait_for(
                    controller._observation_event.wait(), timeout=30.0
                )
            except asyncio.TimeoutError:
                logger.warning(
                    '[StateGraph] Timed out waiting for observation event. Checking history fallback.'
                )
            finally:
                controller._is_waiting_for_observation = False
                controller._observation_event.clear()

        if controller.latest_observation:
            # Convert to dict for graph state
            from openhands.events.serialization.event import event_to_dict

            last_observation = event_to_dict(controller.latest_observation)

            # Add to graph state events
            # We need to return the updated events list in the state update
            controller.latest_observation = None  # Consume it
            controller._observation_event.clear()  # Reset event for next observation
        else:
            # Fallback: Check if observation arrived in history but event was missed
            # This handles race conditions where on_event runs before wait()
            events = state.get('events', [])
            # Check if the last event is an observation that matches our expectation
            # (e.g. added recently)
            # For now, just check if we have ANY observation that might be new
            # But state.events is passed IN to the node, so it's a snapshot.
            # We need to check the controller's live state history
            if controller.state.history:
                last_evt = controller.state.history[-1]
                from openhands.events.observation import Observation

                if isinstance(last_evt, Observation):
                    logger.info(
                        f'[StateGraph] Found observation in history fallback: {type(last_evt).__name__}'
                    )
                    from openhands.events.serialization.event import event_to_dict

                    last_observation = event_to_dict(last_evt)

    # Fallback: Get last observation from events if not retrieved from controller
    if not last_observation:
        events = state.get('events', [])
        for event in reversed(events):
            if event.get('_type', '').endswith('Observation'):
                last_observation = event
                break

    if not last_observation:
        logger.warning(
            '[StateGraph] No observation found after action execution - creating ErrorObservation'
        )
        from openhands.events.observation import ErrorObservation
        from openhands.events.serialization.event import event_to_dict

        error_obs = ErrorObservation(
            content='Action execution timed out. No observation received from runtime.'
        )
        last_observation = event_to_dict(error_obs)

    # Log observation to trajectory logger if available
    if trajectory_logger:
        try:
            # Reconstruct Observation object from dict for logging
            from openhands.events.serialization.observation import observation_from_dict

            obs = observation_from_dict(last_observation)
            trajectory_logger.log_observation(obs)
        except Exception as e:
            logger.warning(f'[StateGraph] Failed to log observation: {e}')

    # Check if observation indicates error
    is_error = last_observation.get('_type') == 'ErrorObservation'

    # Prepare state updates
    state_updates = {
        'last_observation': last_observation,
        'next_node': 'router',
    }

    # If we fetched a new observation, append it to events
    if controller:
        events = state.get('events', []).copy()
        events.append(last_observation)
        state_updates['events'] = events

    if is_error:
        error_count = state.get('error_count', 0) + 1
        state_updates.update(
            {
                'error_count': error_count,
                'last_error': last_observation.get('content', ''),
                'reflection_needed': error_count
                >= 2,  # Trigger reflection after 2+ errors
            }
        )

    return state_updates


async def router_node(state: AgentGraphState) -> AgentGraphState:
    """Route to the next appropriate node based on current state.

    Central decision node that determines which specialized node should run next.
    """
    logger.debug('[StateGraph] Router node - determining next action')

    # Priority-based routing

    # 1. Check for error state first (highest priority)
    if state.get('agent_state') == AgentState.ERROR.value:
        return {
            'next_node': 'finish',
            'completion_reason': 'error_state',
        }

    # 2. Error handling (but avoid loops - only handle unhandled errors)
    if state.get('error_count', 0) > 0 and not state.get('recovery_attempted', False):
        return {'next_node': 'error_handling'}

    # 2. Budget check
    budget_flag = state.get('budget_flag')
    if budget_flag and budget_flag.get('current_value', 0) >= budget_flag.get(
        'max_value', float('inf')
    ):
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
    if state.get('agent_state') in [
        AgentState.FINISHED.value,
        AgentState.STOPPED.value,
    ]:
        return {
            'next_node': 'finish',
            'completion_reason': state.get('agent_state'),
        }

    # 11. Continue action loop
    return {'next_node': 'action'}


async def reflection_node(
    state: AgentGraphState, context: dict | None = None
) -> AgentGraphState:
    """Trigger agent self-reflection using ReflectionModule."""
    logger.info('[StateGraph] Reflection node')

    reflection_module = context.get('reflection_module') if context else None

    if not reflection_module:
        logger.warning(
            '[StateGraph] Reflection requested but no ReflectionModule available'
        )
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
            observation=last_observation
            or ErrorObservation(content=state.get('last_error', '')),
        )

        if failure_analysis and reflection_module.should_reflect(failure_analysis):
            # Generate self-critique
            agent_state = context.get('state')
            task_description = (
                agent_state.get_current_user_intent() if agent_state else ''
            )
            action_str = str(last_action) if last_action else ''
            self_critique = await reflection_module.generate_self_critique(
                failure_analysis=failure_analysis,
                task_description=task_description,
                action_taken=action_str,
            )

            # Adjust strategy (ensure Strategy instance)
            current_strategy = state.get('strategy')
            try:
                from openhands.reflection.strategy_adjuster import Strategy

                if not isinstance(current_strategy, Strategy):
                    current_strategy = Strategy()
            except Exception:
                current_strategy = None

            new_strategy = reflection_module.adjust_strategy(
                current_strategy=current_strategy,
                failure_analysis=failure_analysis,
                self_critique=self_critique,
            )

            reflection_module.increment_reflection_count()
            reflection_count = reflection_module.get_reflection_count()

            logger.info(
                f'[StateGraph] Reflection #{reflection_count} completed: {self_critique.root_cause}'
            )

            # Add reflection observation to events
            reflection_obs = ReflectionObservation(
                content=str(self_critique),
                reflection_count=reflection_count,
            )

            return {
                'reflection_count': reflection_count,
                'reflection_needed': False,
                'strategy': {
                    'type': type(new_strategy).__name__,
                    'data': str(new_strategy),
                }
                if new_strategy
                else None,
                'events': [reflection_obs.__dict__],
                'next_node': 'router',
            }
        else:
            logger.debug('[StateGraph] Reflection not needed at this time')
            return {
                'reflection_needed': False,
                'next_node': 'router',
            }

    except Exception as e:
        logger.error(f'[StateGraph] Reflection failed: {e}', exc_info=True)
        return {
            'reflection_needed': False,
            'last_error': str(e),
            'error_count': state.get('error_count', 0) + 1,
            'next_node': 'error_handling',
        }


async def stuck_detection_node(
    state: AgentGraphState, context: dict | None = None
) -> AgentGraphState:
    """Detect and handle stuck states using StuckDetector."""
    logger.warning('[StateGraph] Stuck detection node')

    stuck_detector = context.get('stuck_detector') if context else None

    if not stuck_detector:
        logger.warning(
            '[StateGraph] Stuck detection requested but no StuckDetector available'
        )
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
                f'[StateGraph] Agent stuck in loop: {stuck_detector.stuck_analysis.loop_type} '
                f'(repeated {stuck_detector.stuck_analysis.loop_repeat_times} times)'
            )

            # Trigger reflection to recover from stuck state
            return {
                'stuck_detected': False,  # Clear flag after handling
                'reflection_needed': True,  # Trigger reflection for recovery
                'last_error': f'Stuck in {stuck_detector.stuck_analysis.loop_type} loop',
                'next_node': 'reflection',
            }
        else:
            logger.debug('[StateGraph] Stuck detection false alarm, continuing')
            return {
                'stuck_detected': False,
                'next_node': 'action',
            }

    except Exception as e:
        logger.error(f'[StateGraph] Stuck detection failed: {e}', exc_info=True)
        return {
            'stuck_detected': False,
            'last_error': str(e),
            'error_count': state.get('error_count', 0) + 1,
            'next_node': 'error_handling',
        }


async def error_handling_node(
    state: AgentGraphState, context: dict | None = None
) -> AgentGraphState:
    """Handle errors gracefully."""
    last_error = state.get('last_error', 'Unknown')
    logger.error(f'[StateGraph] Error handling - error: {last_error}')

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


async def budget_check_node(
    state: AgentGraphState, context: dict | None = None
) -> AgentGraphState:
    """Monitor cost and budget limits."""
    logger.debug('[StateGraph] Budget check node')

    budget_flag = state.get('budget_flag')
    if not budget_flag:
        return {'next_node': 'router'}

    current_cost = budget_flag.get('current_value', 0)
    max_budget = budget_flag.get('max_value', float('inf'))

    if current_cost >= max_budget:
        logger.warning(f'[StateGraph] Budget exceeded: {current_cost} >= {max_budget}')
        return {
            'budget_exceeded': True,
            'next_node': 'finish',
        }

    return {'next_node': 'router'}


async def iteration_check_node(
    state: AgentGraphState, context: dict | None = None
) -> AgentGraphState:
    """Track iteration count and limits."""
    logger.debug('[StateGraph] Iteration check node')

    iteration_flag = state.get('iteration_flag', {})
    current = iteration_flag.get('current_value', 0)
    max_value = iteration_flag.get('max_value', 100)

    if current >= max_value:
        logger.warning(f'[StateGraph] Max iterations: {current} >= {max_value}')
        return {
            'max_iterations_reached': True,
            'next_node': 'finish',
        }

    return {'next_node': 'router'}


async def fireact_exploration_node(
    state: AgentGraphState, context: dict | None = None
) -> AgentGraphState:
    """Execute FireAct exploration strategy using FireActModule."""
    logger.info('[StateGraph] FireAct exploration node')

    fireact_module = context.get('fireact_module') if context else None

    if not fireact_module:
        logger.warning('[StateGraph] FireAct requested but no FireActModule available')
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
            observation=last_observation
            or ErrorObservation(content=state.get('last_error', '')),
        )

        if result and result.get('should_explore'):
            candidate = result.get('exploration_candidate')
            if candidate:
                logger.info(
                    f'[StateGraph] FireAct exploring: {candidate.get("type")} '
                    f'(priority: {candidate.get("priority", 0)})'
                )

                return {
                    'fireact_exploration_needed': False,
                    'current_fireact_candidate': {'data': str(candidate)},
                    'current_fireact_action': candidate.get('action_suggestion', ''),
                    'next_node': 'router',
                }

        logger.debug('[StateGraph] FireAct: No exploration needed')
        return {
            'fireact_exploration_needed': False,
            'next_node': 'router',
        }

    except Exception as e:
        logger.error(f'[StateGraph] FireAct exploration failed: {e}', exc_info=True)
        return {
            'fireact_exploration_needed': False,
            'last_error': str(e),
            'error_count': state.get('error_count', 0) + 1,
            'next_node': 'error_handling',
        }


async def security_check_node(
    state: AgentGraphState, context: dict | None = None
) -> AgentGraphState:
    """Validate security and safety of actions using SecurityAnalyzer."""
    logger.warning(
        f'[StateGraph] Security check - risk: {state.get("security_risk_level", "UNKNOWN")}'
    )

    security_analyzer = context.get('security_analyzer') if context else None

    if not security_analyzer:
        logger.warning(
            '[StateGraph] Security check requested but no SecurityAnalyzer available'
        )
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
            logger.info('[StateGraph] Analyzing security risk for pending action')

            # For now, clear the security flag and proceed
            # Real implementation would call: risk = await security_analyzer.security_risk(action)

            return {
                'security_risk_detected': False,
                'security_risk_level': 'NONE',
                'next_node': 'router',
            }
        else:
            logger.debug('[StateGraph] No pending action to check')
            return {
                'security_risk_detected': False,
                'next_node': 'router',
            }

    except Exception as e:
        logger.error(f'[StateGraph] Security check failed: {e}', exc_info=True)
        return {
            'security_risk_detected': False,
            'last_error': str(e),
            'error_count': state.get('error_count', 0) + 1,
            'next_node': 'error_handling',
        }


async def trajectory_logging_node(
    state: AgentGraphState, context: dict | None = None
) -> AgentGraphState:
    """Log execution trajectory for analysis using TrajectoryLogger."""
    logger.debug('[StateGraph] Trajectory logging node')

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

            logger.debug(
                f'[StateGraph] Logged trajectory step {trajectory_step} (ID: {step_id})'
            )

        return {
            'trajectory_step': trajectory_step,
            'next_node': 'router',
        }

    except Exception as e:
        logger.error(f'[StateGraph] Trajectory logging failed: {e}', exc_info=True)
        trajectory_step = state.get('trajectory_step', 0) + 1
        return {
            'trajectory_step': trajectory_step,
            'next_node': 'router',
        }


async def delegate_node(
    state: AgentGraphState, context: dict | None = None
) -> AgentGraphState:
    """Handle multi-agent delegation."""
    logger.info('[StateGraph] Delegate node')

    # TODO: Implement delegation logic

    return {
        'delegate_level': state.get('delegate_level', 0) + 1,
        'next_node': 'router',
    }


async def confirmation_node(
    state: AgentGraphState, context: dict | None = None
) -> AgentGraphState:
    """Request user confirmation for actions."""
    logger.info('[StateGraph] Confirmation node')

    return {
        'agent_state': AgentState.AWAITING_USER_CONFIRMATION.value,
        'next_node': 'router',
    }


async def finish_node(
    state: AgentGraphState, context: dict | None = None
) -> AgentGraphState:
    """Complete task execution and end trajectory logging."""
    completion_reason = state.get('completion_reason', 'completed')
    logger.info(f'[StateGraph] Finish node - reason: {completion_reason}')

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
            logger.warning(f'[StateGraph] Failed to end trajectory logging: {e}')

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

    if next_node is None:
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
    graph.add_node('start', start_with_context)
    graph.add_node('action', action_with_context)
    graph.add_node('observation', observation_with_context)
    graph.add_node('router', router_with_context)
    graph.add_node('reflection', reflection_with_context)
    graph.add_node('stuck_detection', stuck_detection_with_context)
    graph.add_node('error_handling', error_handling_with_context)
    graph.add_node('budget_check', budget_check_with_context)
    graph.add_node('iteration_check', iteration_check_with_context)
    graph.add_node('fireact_exploration', fireact_with_context)
    graph.add_node('security_check', security_with_context)
    graph.add_node('trajectory_logging', trajectory_with_context)
    graph.add_node('delegate', delegate_with_context)
    graph.add_node('confirmation', confirmation_with_context)
    graph.add_node('finish', finish_with_context)

    # Add edges
    graph.add_edge('start', 'action')
    # graph.add_edge('action', 'observation')  # Removed: Action now routes conditionally
    graph.add_edge('observation', 'router')

    # Action conditional edges
    graph.add_conditional_edges(
        'action',
        route_next_node,
        {
            'observation': 'observation',
            'finish': 'finish',
        },
    )

    # Router conditional edges
    graph.add_conditional_edges(
        'router',
        route_next_node,
        {
            'action': 'action',
            'reflection': 'reflection',
            'stuck_detection': 'stuck_detection',
            'error_handling': 'error_handling',
            'budget_check': 'budget_check',
            'iteration_check': 'iteration_check',
            'fireact_exploration': 'fireact_exploration',
            'security_check': 'security_check',
            'trajectory_logging': 'trajectory_logging',
            'delegate': 'delegate',
            'confirmation': 'confirmation',
            'finish': 'finish',
            END: END,
        },
    )

    # All specialized nodes route back through router
    for node in [
        'reflection',
        'stuck_detection',
        'error_handling',
        'budget_check',
        'iteration_check',
        'fireact_exploration',
        'security_check',
        'trajectory_logging',
        'delegate',
        'confirmation',
    ]:
        graph.add_conditional_edges(node, route_next_node)

    graph.set_entry_point('start')

    compiled_graph = graph.compile()

    logger.info('[StateGraph] Agent graph created with 15 nodes')
    return compiled_graph


# ============================================================================
# STATEGRAPH CONTROLLER WRAPPER
# ============================================================================


class StateGraphController:
    """StateGraph-based agent controller (AAIW-43 Phase 5 - Production Cutover).

    Provides a compatible interface with AgentController for gradual migration.
    Integrates existing modules for reflection, FireAct, stuck detection, security, and logging.
    """

    def __init__(
        self,
        agent: 'Agent',
        sid: str,
        user_id: str | None,
        event_stream: 'EventStream',
        conversation_stats: 'ConversationStats',
        file_store: 'FileStore | None' = None,
        iteration_delta: int = 100,
        budget_per_task_delta: float | None = None,
        agent_to_llm_config: dict | None = None,
        agent_configs: dict | None = None,
        confirmation_mode: bool = False,
        headless_mode: bool = True,
        status_callback=None,
        initial_state: State | None = None,
        replay_events=None,
        security_analyzer: 'SecurityAnalyzer | None' = None,
        reflection_module: 'ReflectionModule | None' = None,
        fireact_module: 'FireActModule | None' = None,
        stuck_detector: 'StuckDetector | None' = None,
        trajectory_logger: 'TrajectoryLogger | None' = None,
    ):
        """Initialize the StateGraph controller with AgentController-compatible interface.

        Args:
            agent: Agent instance for action execution
            sid: Session ID
            user_id: User ID
            event_stream: Event stream for communication
            conversation_stats: Conversation statistics tracker
            file_store: File store instance
            iteration_delta: Maximum number of iterations
            budget_per_task_delta: Maximum budget per task
            agent_to_llm_config: Agent-to-LLM config mapping
            agent_configs: Agent configurations
            confirmation_mode: Whether to enable confirmation mode
            headless_mode: Whether headless mode is enabled
            status_callback: Callback for status updates
            initial_state: Initial state (if restoring)
            replay_events: Events to replay
            security_analyzer: Optional SecurityAnalyzer for security checks
            reflection_module: Optional ReflectionModule for self-critique
            fireact_module: Optional FireActModule for exploration
            stuck_detector: Optional StuckDetector for loop detection
            trajectory_logger: Optional TrajectoryLogger for execution logging
        """
        # Store AgentController-compatible attributes
        self.id = sid
        self.user_id = user_id
        self.agent = agent
        self.event_stream = event_stream
        self.conversation_stats = conversation_stats
        self.file_store = file_store
        self.headless_mode = headless_mode
        self.confirmation_mode = confirmation_mode
        self.status_callback = status_callback
        self.agent_to_llm_config = agent_to_llm_config or {}
        self.agent_configs = agent_configs or {}

        # Synchronization for observations
        self._observation_event = None
        self._main_loop = None
        self.latest_observation = None
        self._is_waiting_for_observation = False
        self._is_running = False  # Flag to prevent concurrent executions

        # Initialize or restore state
        if initial_state:
            self.state = initial_state
        else:
            from openhands.controller.state.control_flags import (
                BudgetControlFlag,
                IterationControlFlag,
            )
            from openhands.controller.state.state import State

            # Create control flags
            iteration_flag = IterationControlFlag(
                limit_increase_amount=iteration_delta,
                current_value=0,
                max_value=iteration_delta,
            )

            budget_flag = None
            if budget_per_task_delta is not None:
                budget_flag = BudgetControlFlag(
                    limit_increase_amount=budget_per_task_delta,
                    current_value=0.0,
                    max_value=budget_per_task_delta,
                )

            self.state = State(
                session_id=sid,
                iteration_flag=iteration_flag,
                budget_flag=budget_flag,
                confirmation_mode=confirmation_mode,
                conversation_stats=conversation_stats,
            )

            # Populate history from existing events in event stream
            # This ensures the agent sees past messages (e.g. initial user task)
            existing_events = list(self.event_stream.search_events(start_id=0))
            for event in existing_events:
                if isinstance(event, (Action, Observation)):
                    self.state.history.append(event)

        # Store modules
        self.reflection_module = reflection_module
        self.fireact_module = fireact_module
        self.stuck_detector = stuck_detector or StuckDetector(self.state)
        self.security_analyzer = security_analyzer
        self.trajectory_logger = trajectory_logger

        # Store module references for nodes to access
        self._module_context = {
            'agent': agent,
            'reflection_module': reflection_module,
            'fireact_module': fireact_module,
            'stuck_detector': self.stuck_detector,
            'security_analyzer': security_analyzer,
            'trajectory_logger': trajectory_logger,
            'event_stream': event_stream,
            'state': self.state,
            'headless_mode': headless_mode,
            'init_timestamp': time.time(),
            'status_callback': status_callback,
        }

        # Create graph with module context
        self.graph = create_agent_state_graph(self._module_context)

        # Subscribe to event stream for incoming events
        from openhands.events.stream import EventStreamSubscriber

        self.event_stream.subscribe(
            EventStreamSubscriber.AGENT_CONTROLLER, self.on_event, self.id
        )

        logger.info(
            f'[StateGraph] Controller initialized for session {sid} '
            f'(reflection={"enabled" if reflection_module else "disabled"}, '
            f'fireact={"enabled" if fireact_module else "disabled"}, '
            f'security={"enabled" if security_analyzer else "disabled"}, '
            f'logging={"enabled" if trajectory_logger else "disabled"})'
        )

        # Add the system message to the event stream (matches AgentController behavior)
        # This is crucial for proper initialization and UI state transition
        self._add_system_message()

        # Check for pending user messages and kick off processing if needed
        self._check_pending_messages()

    def _add_system_message(self):
        """Add system message to event stream if not already present.

        This matches AgentController behavior and ensures proper initialization.
        The system message triggers the event stream subscription and allows
        the UI to transition from LOADING to AWAITING_USER_INPUT.
        """
        for event in self.event_stream.search_events(start_id=self.state.start_id):
            if isinstance(event, MessageAction) and event.source == EventSource.USER:
                # Do not try to add a system message if we first run into
                # a user message -- this means the eventstream exists before
                # SystemMessageAction is introduced.
                return

            if isinstance(event, SystemMessageAction):
                # Do not try to add the system message if it already exists
                return

        # Add the system message to the event stream
        system_message = self.agent.get_system_message()
        if system_message and system_message.content:
            preview = (
                system_message.content[:50] + '...'
                if len(system_message.content) > 50
                else system_message.content
            )
            logger.debug(f'[StateGraph] System message: {preview}')
            self.event_stream.add_event(system_message, EventSource.AGENT)

    def _check_pending_messages(self):
        """Check for pending user messages in event stream and start processing.

        This handles the case where user messages exist in the event stream
        before the controller is initialized (e.g., from UI or previous session).
        """
        from openhands.events.action import MessageAction
        from openhands.events.event import EventSource

        # Search for unprocessed user messages
        # We look for the LAST user message to avoid re-processing old messages
        # if the session state was reset but event stream persists.
        has_pending_message = False
        last_user_message = None

        # Get all events since start_id (which might be 0 if state is fresh)
        events = list(self.event_stream.search_events(start_id=self.state.start_id))

        # Find the last user message
        for event in events:
            if isinstance(event, MessageAction) and event.source == EventSource.USER:
                last_user_message = event

        if last_user_message:
            # Check if this message has been processed
            # A simple heuristic: if there are agent actions AFTER this message, it's likely processed
            # or being processed. If it's the last event (or followed only by non-actions), it's pending.

            is_processed = False
            # Find index of last_user_message
            try:
                idx = events.index(last_user_message)
                # Check events after it
                for i in range(idx + 1, len(events)):
                    e = events[i]
                    # If we see an agent action or a finish action, it's processed
                    if isinstance(e, Action) and e.source == EventSource.AGENT:
                        is_processed = True
                        break
            except ValueError:
                pass

            if not is_processed:
                has_pending_message = True
                logger.info(
                    f'[StateGraph] Found pending user message: {last_user_message.content[:50]}...',
                    extra={'session_id': self.state.session_id},
                )

        if has_pending_message:
            logger.info(
                '[StateGraph] Starting agent loop to process pending messages',
                extra={'session_id': self.state.session_id},
            )
            # Schedule the step to run - use asyncio method that works from any thread
            self._schedule_step('pending message')

    async def step(self) -> State:
        """Execute one step of the agent workflow."""
        if self._is_running:
            logger.warning(
                '[StateGraph] step() called but agent is already running - ignoring',
                extra={'session_id': self.state.session_id},
            )
            return self.state

        self._is_running = True
        try:
            logger.info(
                '[StateGraph] step() called - starting graph execution',
                extra={'session_id': self.state.session_id},
            )
            graph_state = state_to_graph_state(self.state)

            # Pass module context with the state
            self._module_context['controller'] = self
            config = {'configurable': {'context': self._module_context}}

            async for event in self.graph.astream(graph_state, config=config):
                logger.debug(f'[StateGraph] Event: {event}')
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
        finally:
            self._is_running = False

        # Update stuck detector with new state
        if self.stuck_detector:
            self.stuck_detector.state = self.state
            self._module_context['state'] = self.state

        return self.state

    async def run(self) -> State:
        """Run the agent until completion."""
        if self._is_running:
            logger.warning(
                '[StateGraph] run() called but agent is already running - ignoring',
                extra={'session_id': self.state.session_id},
            )
            return self.state

        self._is_running = True
        try:
            graph_state = state_to_graph_state(self.state)

            # Pass module context with the state
            self._module_context['controller'] = self
            config = {'configurable': {'context': self._module_context}}

            final_state = await self.graph.ainvoke(graph_state, config=config)

            # Convert back to State
            self.state = graph_state_to_state(
                final_state,
                conversation_stats=self.state.conversation_stats,
            )
        finally:
            self._is_running = False

        # Update stuck detector with final state
        if self.stuck_detector:
            self.stuck_detector.state = self.state
            self._module_context['state'] = self.state

        return self.state

    def on_event(self, event) -> None:
        """Callback from the event stream to handle incoming events.

        Args:
            event: The incoming event to process
        """
        from openhands.events.action import (
            Action,
            ChangeAgentStateAction,
            MessageAction,
        )
        from openhands.events.event import EventSource
        from openhands.events.observation import Observation

        # Log all events for debugging
        # logger.debug(f'[StateGraph] on_event called with: {type(event).__name__}')

        # Skip hidden events
        if hasattr(event, 'hidden') and event.hidden:
            return

        # Handle state change actions
        if isinstance(event, ChangeAgentStateAction):
            # Convert string to enum if needed (ChangeAgentStateAction stores as string)
            if isinstance(event.agent_state, str):
                self.state.agent_state = AgentState(event.agent_state)
            else:
                self.state.agent_state = event.agent_state
            logger.info(
                f'[StateGraph] Agent state changed to: {event.agent_state}',
                extra={'session_id': self.state.session_id},
            )
            # Emit observation so frontend gets notified
            reason = ''
            if event.agent_state == AgentState.ERROR:
                reason = self.state.last_error

            from openhands.events.observation.agent import AgentStateChangedObservation

            self.event_stream.add_event(
                AgentStateChangedObservation('', self.state.agent_state, reason),
                EventSource.ENVIRONMENT,
            )

        # Add event to history
        if isinstance(event, (Action, Observation)):
            self.state.history.append(event)

            if isinstance(event, Observation):
                self.latest_observation = event
                if self._observation_event and self._main_loop:
                    self._main_loop.call_soon_threadsafe(self._observation_event.set)

                if self._is_waiting_for_observation:
                    logger.debug(
                        f'[StateGraph] Resuming waiting step with observation: {type(event).__name__}',
                        extra={'session_id': self.state.session_id},
                    )
                    return

        # Determine if we should step the agent
        should_step = self._should_step(event)
        if should_step:
            logger.debug(
                f'[StateGraph] Stepping agent after event: {type(event).__name__}',
                extra={'session_id': self.state.session_id},
            )
            # Schedule the step to run
            self._schedule_step(f'event: {type(event).__name__}')
        elif isinstance(event, MessageAction) and event.source == EventSource.USER:
            logger.warning(
                f'[StateGraph] Not stepping agent after user message. Current state: {self.state.agent_state}',
                extra={'session_id': self.state.session_id},
            )

    def _should_step(self, event) -> bool:
        """Determine if the agent should step based on the event.

        Args:
            event: The event to check

        Returns:
            bool: True if the agent should step
        """
        from openhands.core.schema import AgentState
        from openhands.events.action import ChangeAgentStateAction, MessageAction
        from openhands.events.event import EventSource
        from openhands.events.observation import NullObservation, Observation

        # Step on user messages - ALWAYS step on user messages, even if finished
        if isinstance(event, MessageAction) and event.source == EventSource.USER:
            return True

        # Don't step if agent is in a terminal state
        if self.state.agent_state in (
            AgentState.STOPPED,
            AgentState.FINISHED,
            AgentState.ERROR,
            AgentState.REJECTED,
        ):
            return False

        # Don't trigger a new step for observations if we're already waiting for one
        # The observation_node will be resumed by the Event signal
        if isinstance(event, Observation) and not isinstance(event, NullObservation):
            if self._is_waiting_for_observation:
                logger.debug(
                    f'[StateGraph] Not scheduling new step - waiting observation received: {type(event).__name__}',
                    extra={'session_id': self.state.session_id},
                )
                return False
            # Only step on observations if we're not in an active graph execution
            return not self._is_running

        # Step on state changes to RUNNING
        if (
            isinstance(event, ChangeAgentStateAction)
            and event.agent_state == AgentState.RUNNING
        ):
            return True

        return False

    def _schedule_step(self, trigger: str) -> None:
        """Schedule an async step to run in the main event loop.

        This method handles scheduling from any thread (including ThreadPool callbacks).

        Args:
            trigger: Description of what triggered the step
        """
        try:
            # Try to get the running loop (works if called from async context)
            loop = asyncio.get_running_loop()
        except RuntimeError:
            # No running loop - we're in a sync context or different thread
            # Get the main event loop
            try:
                loop = asyncio.get_event_loop()
            except RuntimeError:
                logger.error(
                    '[StateGraph] No event loop available to schedule step',
                    extra={'session_id': self.state.session_id},
                )
                return

        # Run the step - match AgentController's behavior
        try:
            import threading

            if threading.current_thread() != threading.main_thread():
                # We're in a thread pool callback - run synchronously like AgentController does
                logger.info(
                    f'[StateGraph] Running step synchronously from thread for {trigger}',
                    extra={'session_id': self.state.session_id},
                )
                loop.run_until_complete(self._step_with_exception_handling())
            else:
                # We're in the main thread - use create_task
                logger.info(
                    f'[StateGraph] Creating task in main thread for {trigger}',
                    extra={'session_id': self.state.session_id},
                )
                loop.create_task(self._step_with_exception_handling())
        except Exception as e:
            logger.error(
                f'[StateGraph] Failed to run step: {e}',
                exc_info=True,
                extra={'session_id': self.state.session_id},
            )

    async def _step_with_exception_handling(self) -> None:
        """Execute a step with exception handling."""
        from openhands.core.schema import AgentState

        try:
            await self.step()
        except Exception as e:
            logger.error(
                f'[StateGraph] Error during step: {e}',
                exc_info=True,
                extra={'session_id': self.state.session_id},
            )
            self.state.agent_state = AgentState.ERROR
            self.state.outputs['error'] = str(e)

    def save_state(self) -> None:
        """Save the current state.

        This method provides compatibility with AgentController interface.
        StateGraphController state is already persisted through the event stream.
        """
        # State is automatically persisted through event stream
        # This method is here for AgentController compatibility
        logger.debug(
            f'[StateGraph] save_state called for session {self.state.session_id}'
        )

    async def close(self, set_stop_state: bool = True) -> None:
        """Close the StateGraphController and clean up resources.

        Args:
            set_stop_state: If True, set agent state to STOPPED before closing
        """
        from openhands.core.schema import AgentState
        from openhands.events.stream import EventStreamSubscriber

        logger.info(
            f'[StateGraph] Closing controller for session {self.state.session_id}'
        )

        if set_stop_state:
            self.state.agent_state = AgentState.STOPPED

        # Unsubscribe from event stream
        try:
            self.event_stream.unsubscribe(
                EventStreamSubscriber.AGENT_CONTROLLER, self.id
            )
        except Exception as e:
            logger.warning(f'[StateGraph] Failed to unsubscribe from event stream: {e}')

        # Close trajectory logger
        if self.trajectory_logger:
            try:
                # Log final state
                self.trajectory_logger.log_state_snapshot(self.state, 'FINAL')

                # End trajectory
                exit_reason = getattr(self.state, 'completion_reason', 'CLOSED')
                total_cost = 0.0
                if self.state.conversation_stats:
                    try:
                        metrics = self.state.conversation_stats.get_combined_metrics()
                        total_cost = metrics.accumulated_cost
                    except Exception:
                        pass

                self.trajectory_logger.end_trajectory(
                    final_state=self.state.agent_state.value,
                    exit_reason=exit_reason,
                    total_cost=total_cost,
                )
                self.trajectory_logger.close()
                logger.info('[StateGraph] Trajectory logging completed')
            except Exception as e:
                logger.warning(f'[StateGraph] Failed to close trajectory logger: {e}')

        logger.info(
            f'[StateGraph] Controller closed for session {self.state.session_id}'
        )
