"""
StateGraph-based Agent Controller (Phase 2)

This module provides a declarative StateGraph implementation replacing the imperative
ReAct loop in agent_controller.py. This is part of AAIW-43 Phase 2.
"""

from __future__ import annotations

from typing import Literal

from langgraph.graph import END, StateGraph

from openhands.controller.state.langgraph_state import AgentGraphState
from openhands.controller.state.state import State
from openhands.controller.state.state_converters import (
    graph_state_to_state,
    state_to_graph_state,
)
from openhands.core.logger import openhands_logger as logger
from openhands.core.schema import AgentState


# ============================================================================
# CORE NODE IMPLEMENTATIONS
# ============================================================================


async def start_node(state: AgentGraphState) -> AgentGraphState:
    """Initialize the agent execution.
    
    Entry point for the StateGraph. Sets up initial state and validates inputs.
    """
    logger.info(f"[StateGraph] Starting agent execution for session {state['session_id']}")
    
    return {
        'agent_state': AgentState.RUNNING.value,
        'next_node': 'action',
        'error_count': 0,
        'stuck_detected': False,
        'reflection_needed': False,
    }


async def action_node(state: AgentGraphState) -> AgentGraphState:
    """Execute the next agent action.
    
    This node determines and executes the next action based on the current state.
    It's the core decision-making node in the graph.
    """
    logger.debug(f"[StateGraph] Action node - iteration {state.get('iteration_flag', {}).get('current_value', 0)}")
    
    # TODO: Implement actual action execution
    # For now, just increment iteration counter
    iteration_flag = state.get('iteration_flag', {})
    current_value = iteration_flag.get('current_value', 0)
    
    updated_flag = {
        **iteration_flag,
        'current_value': current_value + 1,
    }
    
    return {
        'iteration_flag': updated_flag,
        'pending_action': None,
        'next_node': 'observation',
    }


async def observation_node(state: AgentGraphState) -> AgentGraphState:
    """Process environment feedback from the last action.
    
    This node receives and processes observations from the environment.
    """
    logger.debug("[StateGraph] Observation node - processing environment feedback")
    
    # TODO: Implement actual observation processing
    
    return {
        'last_observation': None,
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


async def reflection_node(state: AgentGraphState) -> AgentGraphState:
    """Trigger agent self-reflection."""
    logger.info("[StateGraph] Reflection node")
    
    # TODO: Implement reflection logic
    
    reflection_count = state.get('reflection_count', 0) + 1
    
    return {
        'reflection_count': reflection_count,
        'reflection_needed': False,
        'next_node': 'action',
    }


async def stuck_detection_node(state: AgentGraphState) -> AgentGraphState:
    """Detect and handle stuck states."""
    logger.warning("[StateGraph] Stuck detection node")
    
    # TODO: Implement stuck detection
    
    return {
        'stuck_detected': False,
        'reflection_needed': True,
        'next_node': 'reflection',
    }


async def error_handling_node(state: AgentGraphState) -> AgentGraphState:
    """Handle errors gracefully."""
    logger.error(f"[StateGraph] Error handling - error: {state.get('last_error', 'Unknown')}")
    
    error_count = state.get('error_count', 0)
    
    if error_count >= 3:
        return {
            'agent_state': AgentState.ERROR.value,
            'next_node': 'finish',
            'completion_reason': 'too_many_errors',
        }
    
    return {
        'recovery_attempted': True,
        'error_count': error_count,
        'next_node': 'action',
    }


async def budget_check_node(state: AgentGraphState) -> AgentGraphState:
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


async def iteration_check_node(state: AgentGraphState) -> AgentGraphState:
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


async def fireact_exploration_node(state: AgentGraphState) -> AgentGraphState:
    """Execute FireAct exploration strategy."""
    logger.info("[StateGraph] FireAct exploration node")
    
    # TODO: Implement FireAct logic
    
    return {
        'fireact_exploration_needed': False,
        'next_node': 'action',
    }


async def security_check_node(state: AgentGraphState) -> AgentGraphState:
    """Validate security and safety of actions."""
    logger.warning(f"[StateGraph] Security check - risk: {state.get('security_risk_level', 'UNKNOWN')}")
    
    # TODO: Implement security validation
    
    return {
        'security_risk_detected': False,
        'next_node': 'action',
    }


async def trajectory_logging_node(state: AgentGraphState) -> AgentGraphState:
    """Log execution trajectory for analysis."""
    logger.debug("[StateGraph] Trajectory logging node")
    
    # TODO: Implement trajectory logging
    
    trajectory_step = state.get('trajectory_step', 0) + 1
    
    return {
        'trajectory_step': trajectory_step,
        'next_node': 'router',
    }


async def delegate_node(state: AgentGraphState) -> AgentGraphState:
    """Handle multi-agent delegation."""
    logger.info("[StateGraph] Delegate node")
    
    # TODO: Implement delegation logic
    
    return {
        'delegate_level': state.get('delegate_level', 0) + 1,
        'next_node': 'action',
    }


async def confirmation_node(state: AgentGraphState) -> AgentGraphState:
    """Request user confirmation for actions."""
    logger.info("[StateGraph] Confirmation node")
    
    return {
        'agent_state': AgentState.AWAITING_USER_CONFIRMATION.value,
        'next_node': 'action',
    }


async def finish_node(state: AgentGraphState) -> AgentGraphState:
    """Complete task execution."""
    completion_reason = state.get('completion_reason', 'completed')
    logger.info(f"[StateGraph] Finish node - reason: {completion_reason}")
    
    if state.get('budget_exceeded'):
        final_state = AgentState.STOPPED.value
    elif state.get('max_iterations_reached'):
        final_state = AgentState.STOPPED.value
    elif state.get('error_count', 0) >= 3:
        final_state = AgentState.ERROR.value
    else:
        final_state = AgentState.FINISHED.value
    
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


def create_agent_state_graph() -> StateGraph:
    """Create the StateGraph for agent execution.
    
    Returns:
        Compiled StateGraph ready for execution
    """
    graph = StateGraph(AgentGraphState)
    
    # Add all 15 nodes
    graph.add_node("start", start_node)
    graph.add_node("action", action_node)
    graph.add_node("observation", observation_node)
    graph.add_node("router", router_node)
    graph.add_node("reflection", reflection_node)
    graph.add_node("stuck_detection", stuck_detection_node)
    graph.add_node("error_handling", error_handling_node)
    graph.add_node("budget_check", budget_check_node)
    graph.add_node("iteration_check", iteration_check_node)
    graph.add_node("fireact_exploration", fireact_exploration_node)
    graph.add_node("security_check", security_check_node)
    graph.add_node("trajectory_logging", trajectory_logging_node)
    graph.add_node("delegate", delegate_node)
    graph.add_node("confirmation", confirmation_node)
    graph.add_node("finish", finish_node)
    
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
    """StateGraph-based agent controller (AAIW-43 Phase 2).
    
    Provides a compatible interface with AgentController for gradual migration.
    """
    
    def __init__(self, state: State, **kwargs):
        """Initialize the StateGraph controller."""
        self.state = state
        self.graph = create_agent_state_graph()
        self.config = kwargs
        
        logger.info(f"[StateGraph] Controller initialized for session {state.session_id}")
    
    async def step(self) -> State:
        """Execute one step of the agent workflow."""
        graph_state = state_to_graph_state(self.state)
        
        async for event in self.graph.astream(graph_state):
            logger.debug(f"[StateGraph] Event: {event}")
            if isinstance(event, dict):
                graph_state.update(event)
        
        self.state = graph_state_to_state(
            graph_state,
            conversation_stats=self.state.conversation_stats,
        )
        
        return self.state
    
    async def run(self) -> State:
        """Run the agent until completion."""
        graph_state = state_to_graph_state(self.state)
        
        final_state = await self.graph.ainvoke(graph_state)
        
        self.state = graph_state_to_state(
            final_state,
            conversation_stats=self.state.conversation_stats,
        )
        
        return self.state
