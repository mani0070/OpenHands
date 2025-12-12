"""
Controller Factory for Phase 5 Production Cutover (AAIW-43)

This module provides a factory function to create the appropriate controller
based on configuration flags, enabling gradual rollout of StateGraphController.

Features:
- Feature flag support (use_stategraph_controller)
- A/B testing with percentage-based rollout
- Performance metrics collection
- Backward compatibility with AgentController
"""

from __future__ import annotations

import hashlib
import time
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from openhands.controller.agent import Agent
    from openhands.core.config import OpenHandsConfig
    from openhands.events import EventStream
    from openhands.server.services.conversation_stats import ConversationStats
    from openhands.storage.files import FileStore

from openhands.core.logger import openhands_logger as logger


def should_use_stategraph(
    config: OpenHandsConfig, session_id: str | None = None
) -> bool:
    """Determine if StateGraphController should be used based on config and A/B testing.

    Args:
        config: OpenHandsConfig instance with feature flags
        session_id: Session ID for consistent A/B assignment (optional)

    Returns:
        bool: True if StateGraphController should be used
    """
    agent_config = config.get_agent_config()

    # Check feature flag
    if not agent_config.use_stategraph_controller:
        return False

    # Get rollout percentage (0-100)
    rollout_percentage = agent_config.stategraph_controller_rollout_percentage

    # If 100%, always use StateGraph
    if rollout_percentage >= 100:
        return True

    # If 0%, never use StateGraph (unless explicitly set)
    if rollout_percentage <= 0:
        return False

    # For partial rollout, use deterministic hash-based assignment
    if session_id:
        # Hash session_id to get consistent assignment
        hash_value = int(hashlib.md5(session_id.encode()).hexdigest()[:8], 16)
        bucket = hash_value % 100
        return bucket < rollout_percentage
    else:
        # Without session_id, use simple percentage (non-deterministic)
        import random

        return random.randint(0, 99) < rollout_percentage


def create_agent_controller(
    agent: 'Agent',
    sid: str,
    event_stream: 'EventStream',
    conversation_stats: 'ConversationStats',
    config: 'OpenHandsConfig',
    iteration_delta: int,
    budget_per_task_delta: float | None = None,
    agent_to_llm_config: dict | None = None,
    agent_configs: dict | None = None,
    file_store: 'FileStore | None' = None,
    user_id: str | None = None,
    confirmation_mode: bool = False,
    headless_mode: bool = False,
    status_callback=None,
    initial_state=None,
    replay_events=None,
    security_analyzer=None,
):
    """Factory function to create appropriate controller based on configuration.

    This function implements the controller selection logic for Phase 5 rollout:
    1. Check if StateGraphController should be used (feature flag + A/B testing)
    2. Initialize appropriate modules (reflection, fireact, etc.)
    3. Create controller with proper dependencies
    4. Log metrics for monitoring

    Args:
        agent: Agent instance
        sid: Session ID
        event_stream: Event stream for communication
        conversation_stats: Conversation statistics tracker
        config: OpenHandsConfig with feature flags
        iteration_delta: Max iterations
        budget_per_task_delta: Max budget per task
        agent_to_llm_config: Agent-to-LLM config mapping
        agent_configs: Agent configurations
        file_store: File store instance
        user_id: User ID
        confirmation_mode: Whether confirmation mode is enabled
        headless_mode: Whether headless mode is enabled
        status_callback: Callback for status updates
        initial_state: Initial state (if restoring)
        replay_events: Events to replay
        security_analyzer: Security analyzer instance

    Returns:
        AgentController or StateGraphController instance
    """
    start_time = time.time()

    # Determine which controller to use
    use_stategraph = should_use_stategraph(config, sid)

    if use_stategraph:
        logger.info(
            f'[ControllerFactory] Using StateGraphController for session {sid} '
            f'(rollout: {config.get_agent_config().stategraph_controller_rollout_percentage}%)'
        )

        try:
            # Import StateGraphController
            from openhands.controller.stategraph_controller import (
                StateGraphController,
            )

            # Initialize modules for StateGraph
            from openhands.controller.stuck import StuckDetector
            from openhands.fireact.fireact_module import FireActModule
            from openhands.logging.trajectory_logger import TrajectoryLogger
            from openhands.reflection.reflection_module import ReflectionModule

            # Create module instances
            # Get LLM from agent
            llm = agent.llm

            reflection_module = ReflectionModule(
                llm=llm,
                max_reflections=3,
            )

            fireact_module = FireActModule(
                llm=llm,
                reflection_module=reflection_module,
                max_exploration_attempts=5,
                min_exploration_attempts=2,
            )

            # StuckDetector only takes state parameter
            # State will be set by controller after initialization
            stuck_detector = StuckDetector(state=None)

            trajectory_logger = None
            if config.trajectory_logging_enabled:
                db_path = config.trajectory_db_path or './logs/trajectories.db'
                trajectory_logger = TrajectoryLogger(
                    db_path=db_path,
                    session_id=sid,
                    user_id=user_id,
                )

            # Create StateGraphController
            controller = StateGraphController(
                agent=agent,
                reflection_module=reflection_module,
                fireact_module=fireact_module,
                stuck_detector=stuck_detector,
                security_analyzer=security_analyzer,
                trajectory_logger=trajectory_logger,
                sid=sid,
                user_id=user_id,
                event_stream=event_stream,
                conversation_stats=conversation_stats,
                file_store=file_store,
                iteration_delta=iteration_delta,
                budget_per_task_delta=budget_per_task_delta,
                agent_to_llm_config=agent_to_llm_config,
                agent_configs=agent_configs,
                confirmation_mode=confirmation_mode,
                headless_mode=headless_mode,
                status_callback=status_callback,
                initial_state=initial_state,
                replay_events=replay_events,
            )

            # Log metrics
            init_time = time.time() - start_time
            logger.info(
                f'[ControllerFactory] StateGraphController initialized in {init_time:.3f}s'
            )

            # Track controller type for monitoring
            controller._controller_type = 'StateGraphController'

            return controller

        except Exception as e:
            logger.error(
                f'[ControllerFactory] Failed to create StateGraphController: {e}. '
                'Falling back to AgentController.',
                exc_info=True,
            )
            # Fall through to create AgentController

    # Default: Use AgentController
    logger.info(f'[ControllerFactory] Using AgentController for session {sid}')

    from openhands.controller.agent_controller import AgentController

    controller = AgentController(
        sid=sid,
        user_id=user_id,
        file_store=file_store,
        event_stream=event_stream,
        conversation_stats=conversation_stats,
        agent=agent,
        iteration_delta=iteration_delta,
        budget_per_task_delta=budget_per_task_delta,
        agent_to_llm_config=agent_to_llm_config,
        agent_configs=agent_configs,
        confirmation_mode=confirmation_mode,
        headless_mode=headless_mode,
        status_callback=status_callback,
        initial_state=initial_state,
        replay_events=replay_events,
        security_analyzer=security_analyzer,
    )

    # Log metrics
    init_time = time.time() - start_time
    logger.info(f'[ControllerFactory] AgentController initialized in {init_time:.3f}s')

    # Track controller type for monitoring
    controller._controller_type = 'AgentController'

    return controller
