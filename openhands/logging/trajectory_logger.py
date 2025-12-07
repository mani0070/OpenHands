"""Main trajectory logging class for recording agent execution."""

import json
import traceback
from datetime import datetime
from typing import Any

from openhands.controller.state.state import State
from openhands.core.logger import openhands_logger as logger
from openhands.events.action import Action
from openhands.events.observation import Observation
from openhands.storage.trajectory_db import TrajectoryDatabase


class TrajectoryLogger:
    """Logs agent execution trajectories to SQLite database.
    
    This class provides a high-level interface for logging complete agent execution
    trajectories including actions, observations, state changes, and metrics.
    """

    def __init__(
        self, db_path: str, session_id: str, user_id: str | None = None
    ) -> None:
        """Initialize trajectory logger.
        
        Args:
            db_path: Path to SQLite database file.
            session_id: Unique identifier for this trajectory session.
            user_id: Optional user identifier.
        """
        self.db = TrajectoryDatabase(db_path)
        self.db.initialize()
        self.session_id = session_id
        self.user_id = user_id
        self.trajectory_id: int | None = None
        self.current_step_id: int | None = None
        self.step_counter = 0
        self._last_action_id: int | None = None
        logger.info(
            f"TrajectoryLogger initialized for session {session_id}",
            extra={'session_id': session_id},
        )

    def start_trajectory(
        self,
        agent_name: str,
        task_description: str,
        metadata: dict | None = None,
    ) -> int:
        """Start logging a new trajectory.
        
        Args:
            agent_name: Name of the agent executing the task.
            task_description: Description of the task being performed.
            metadata: Optional metadata dictionary (config, environment, etc.).
            
        Returns:
            ID of the created trajectory record.
        """
        try:
            with self.db.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute(
                    """
                    INSERT INTO trajectories (
                        session_id, user_id, agent_name, task_description,
                        start_time, metadata
                    ) VALUES (?, ?, ?, ?, ?, ?)
                """,
                    (
                        self.session_id,
                        self.user_id,
                        agent_name,
                        task_description,
                        datetime.now(),
                        json.dumps(metadata) if metadata else None,
                    ),
                )
                self.trajectory_id = cursor.lastrowid
                conn.commit()
                logger.info(
                    f"Started trajectory {self.trajectory_id} for agent {agent_name}",
                    extra={'trajectory_id': self.trajectory_id, 'agent': agent_name},
                )
                return self.trajectory_id
        except Exception as e:
            logger.error(f"Failed to start trajectory: {e}", exc_info=True)
            raise

    def log_step(
        self,
        step_number: int,
        global_iteration: int,
        agent_state: str,
        delegate_level: int = 0,
    ) -> int:
        """Log a new step in the trajectory.
        
        Args:
            step_number: Local step number for this agent.
            global_iteration: Global iteration count across all agents.
            agent_state: Current agent state (e.g., 'RUNNING', 'AWAITING_USER_INPUT').
            delegate_level: Nesting level for delegate agents.
            
        Returns:
            ID of the created step record.
        """
        if not self.trajectory_id:
            raise ValueError("Trajectory not started. Call start_trajectory() first.")

        try:
            with self.db.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute(
                    """
                    INSERT INTO trajectory_steps (
                        trajectory_id, step_number, global_iteration,
                        timestamp, agent_state, delegate_level
                    ) VALUES (?, ?, ?, ?, ?, ?)
                """,
                    (
                        self.trajectory_id,
                        step_number,
                        global_iteration,
                        datetime.now(),
                        agent_state,
                        delegate_level,
                    ),
                )
                self.current_step_id = cursor.lastrowid
                self.step_counter += 1
                conn.commit()
                logger.debug(
                    f"Logged step {step_number} (id={self.current_step_id})",
                    extra={
                        'step_id': self.current_step_id,
                        'step_number': step_number,
                    },
                )
                return self.current_step_id
        except Exception as e:
            logger.error(f"Failed to log step: {e}", exc_info=True)
            raise

    def log_action(
        self, action: Action, thought: str | None = None
    ) -> int | None:
        """Log an action taken by the agent.
        
        Args:
            action: The action object to log.
            thought: Optional agent reasoning/thought process.
            
        Returns:
            ID of the created action record, or None if logging failed.
        """
        if not self.current_step_id:
            logger.warning("No active step, cannot log action")
            return None

        try:
            # Serialize action data
            action_dict = {}
            for key, value in action.__dict__.items():
                if not key.startswith('_'):
                    try:
                        # Test if value is JSON serializable
                        json.dumps(value)
                        action_dict[key] = value
                    except (TypeError, ValueError):
                        action_dict[key] = str(value)

            with self.db.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute(
                    """
                    INSERT INTO trajectory_actions (
                        step_id, event_id, action_type, action_data,
                        source, thought, timestamp
                    ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                    (
                        self.current_step_id,
                        action.id if hasattr(action, 'id') else -1,
                        type(action).__name__,
                        json.dumps(action_dict),
                        action.source.value if hasattr(action, 'source') and action.source else 'unknown',
                        thought,
                        datetime.now(),
                    ),
                )
                action_id = cursor.lastrowid
                self._last_action_id = action_id
                conn.commit()
                logger.debug(
                    f"Logged action {type(action).__name__} (id={action_id})",
                    extra={'action_id': action_id, 'action_type': type(action).__name__},
                )
                return action_id
        except Exception as e:
            logger.error(f"Failed to log action: {e}", exc_info=True)
            return None

    def log_observation(
        self, observation: Observation, action_id: int | None = None
    ) -> int | None:
        """Log an observation from the environment.
        
        Args:
            observation: The observation object to log.
            action_id: Optional ID of the action that caused this observation.
            
        Returns:
            ID of the created observation record, or None if logging failed.
        """
        if not self.current_step_id:
            logger.warning("No active step, cannot log observation")
            return None

        try:
            # Extract relevant content
            content = None
            if hasattr(observation, 'content'):
                content = observation.content
                if content and len(str(content)) > 10000:
                    content = str(content)[:10000] + "... (truncated)"

            exit_code = getattr(observation, 'exit_code', None)

            # Serialize observation data
            obs_dict = {}
            for key, value in observation.__dict__.items():
                if not key.startswith('_'):
                    try:
                        # Test if value is JSON serializable
                        json.dumps(value)
                        obs_dict[key] = value
                    except (TypeError, ValueError):
                        # Convert to string for non-serializable objects
                        if key == 'content' and value and len(str(value)) > 10000:
                            obs_dict[key] = str(value)[:10000] + "... (truncated)"
                        else:
                            obs_dict[key] = str(value)

            # Use last logged action ID if not provided
            if action_id is None:
                action_id = self._last_action_id

            with self.db.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute(
                    """
                    INSERT INTO trajectory_observations (
                        step_id, action_id, event_id, observation_type,
                        observation_data, content, exit_code, timestamp
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                    (
                        self.current_step_id,
                        action_id,
                        observation.id if hasattr(observation, 'id') else -1,
                        type(observation).__name__,
                        json.dumps(obs_dict),
                        str(content) if content else None,
                        exit_code,
                        datetime.now(),
                    ),
                )
                obs_id = cursor.lastrowid
                conn.commit()
                logger.debug(
                    f"Logged observation {type(observation).__name__} (id={obs_id})",
                    extra={
                        'observation_id': obs_id,
                        'observation_type': type(observation).__name__,
                    },
                )
                return obs_id
        except Exception as e:
            logger.error(f"Failed to log observation: {e}", exc_info=True)
            return None

    def log_state_snapshot(
        self, state: State, snapshot_type: str = 'CHECKPOINT'
    ) -> int | None:
        """Log a snapshot of the agent state.
        
        Args:
            state: The agent state object to snapshot.
            snapshot_type: Type of snapshot ('INITIAL', 'CHECKPOINT', 'FINAL', 'ERROR').
            
        Returns:
            ID of the created snapshot record, or None if logging failed.
        """
        if not self.trajectory_id:
            logger.warning("Trajectory not started, cannot log state snapshot")
            return None

        try:
            # Extract metrics
            metrics = None
            if state.conversation_stats:
                metrics = {
                    'total_cost': getattr(state.conversation_stats, 'total_cost', 0.0),
                    'total_tokens': getattr(
                        state.conversation_stats, 'total_tokens', 0
                    ),
                }

            # Build state data
            state_data = {
                'agent_state': state.agent_state.value if hasattr(state.agent_state, 'value') else str(state.agent_state),
                'delegate_level': state.delegate_level,
                'iteration': state.iteration_flag.current_value,
                'max_iterations': state.iteration_flag.max_value,
            }

            with self.db.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute(
                    """
                    INSERT INTO trajectory_state_snapshots (
                        trajectory_id, step_id, snapshot_type,
                        state_data, history_length, metrics, timestamp
                    ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                    (
                        self.trajectory_id,
                        self.current_step_id,
                        snapshot_type,
                        json.dumps(state_data),
                        len(state.history),
                        json.dumps(metrics) if metrics else None,
                        datetime.now(),
                    ),
                )
                snapshot_id = cursor.lastrowid
                conn.commit()
                logger.debug(
                    f"Logged state snapshot {snapshot_type} (id={snapshot_id})",
                    extra={'snapshot_id': snapshot_id, 'type': snapshot_type},
                )
                return snapshot_id
        except Exception as e:
            logger.error(f"Failed to log state snapshot: {e}", exc_info=True)
            return None

    def log_llm_call(
        self,
        model_name: str,
        metrics: Any,
        action_id: int | None = None,
    ) -> int | None:
        """Log LLM API call metrics.
        
        Args:
            model_name: Name of the LLM model used.
            metrics: Metrics object containing token usage and cost information.
            action_id: Optional ID of the action associated with this LLM call.
            
        Returns:
            ID of the created LLM call record, or None if logging failed.
        """
        if not self.current_step_id:
            return None  # Optional logging

        try:
            with self.db.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute(
                    """
                    INSERT INTO trajectory_llm_calls (
                        step_id, action_id, model_name,
                        prompt_tokens, completion_tokens, total_tokens,
                        cost, latency_ms, timestamp
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                    (
                        self.current_step_id,
                        action_id,
                        model_name,
                        getattr(metrics, 'prompt_tokens', None),
                        getattr(metrics, 'completion_tokens', None),
                        getattr(metrics, 'total_tokens', None),
                        getattr(metrics, 'cost', None),
                        getattr(metrics, 'latency', None),
                        datetime.now(),
                    ),
                )
                llm_call_id = cursor.lastrowid
                conn.commit()
                logger.debug(
                    f"Logged LLM call for {model_name} (id={llm_call_id})",
                    extra={'llm_call_id': llm_call_id, 'model': model_name},
                )
                return llm_call_id
        except Exception as e:
            logger.error(f"Failed to log LLM call: {e}", exc_info=True)
            return None

    def log_error(
        self,
        error_type: str,
        error_message: str,
        stack_trace: str | None = None,
        recovery_attempted: bool = False,
        recovery_successful: bool | None = None,
    ) -> int | None:
        """Log an error that occurred during execution.
        
        Args:
            error_type: Type/class name of the error.
            error_message: Error message text.
            stack_trace: Optional full stack trace.
            recovery_attempted: Whether recovery was attempted.
            recovery_successful: Whether recovery succeeded (if attempted).
            
        Returns:
            ID of the created error record, or None if logging failed.
        """
        if not self.trajectory_id:
            return None

        try:
            with self.db.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute(
                    """
                    INSERT INTO trajectory_errors (
                        trajectory_id, step_id, error_type, error_message,
                        stack_trace, recovery_attempted, recovery_successful, timestamp
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                    (
                        self.trajectory_id,
                        self.current_step_id,
                        error_type,
                        error_message,
                        stack_trace,
                        1 if recovery_attempted else 0,
                        1 if recovery_successful else (0 if recovery_successful is False else None),
                        datetime.now(),
                    ),
                )
                error_id = cursor.lastrowid
                conn.commit()
                logger.debug(
                    f"Logged error {error_type} (id={error_id})",
                    extra={'error_id': error_id, 'error_type': error_type},
                )
                return error_id
        except Exception as e:
            logger.error(f"Failed to log error: {e}", exc_info=True)
            return None

    def end_trajectory(
        self,
        final_state: str,
        exit_reason: str | None = None,
        total_cost: float = 0.0,
    ) -> None:
        """Mark trajectory as complete.
        
        Args:
            final_state: Final agent state ('FINISHED', 'ERROR', 'STOPPED', etc.).
            exit_reason: Optional reason for exit.
            total_cost: Total cost of the trajectory execution.
        """
        if not self.trajectory_id:
            logger.warning("Trajectory not started, cannot end")
            return

        try:
            with self.db.get_connection() as conn:
                cursor = conn.cursor()
                
                # Count total actions
                cursor.execute(
                    """
                    SELECT COUNT(*) FROM trajectory_actions
                    WHERE step_id IN (
                        SELECT id FROM trajectory_steps WHERE trajectory_id = ?
                    )
                """,
                    (self.trajectory_id,),
                )
                total_actions = cursor.fetchone()[0]
                
                cursor.execute(
                    """
                    UPDATE trajectories
                    SET end_time = ?,
                        final_state = ?,
                        exit_reason = ?,
                        total_steps = ?,
                        total_actions = ?,
                        total_cost = ?
                    WHERE id = ?
                """,
                    (
                        datetime.now(),
                        final_state,
                        exit_reason,
                        self.step_counter,
                        total_actions,
                        total_cost,
                        self.trajectory_id,
                    ),
                )
                conn.commit()
                logger.info(
                    f"Ended trajectory {self.trajectory_id} with state {final_state}",
                    extra={
                        'trajectory_id': self.trajectory_id,
                        'final_state': final_state,
                        'total_steps': self.step_counter,
                    },
                )
        except Exception as e:
            logger.error(f"Failed to end trajectory: {e}", exc_info=True)

    def close(self) -> None:
        """Close database connection."""
        self.db.close()
