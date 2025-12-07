"""Export trajectories from SQLite to JSON format."""

import json
from pathlib import Path
from typing import Any

from openhands.core.logger import openhands_logger as logger
from openhands.storage.trajectory_db import TrajectoryDatabase


class TrajectoryExporter:
    """Exports trajectories to JSON format compatible with existing tools."""

    def __init__(self, db_path: str):
        """Initialize exporter with database path.
        
        Args:
            db_path: Path to the trajectory SQLite database.
        """
        self.db = TrajectoryDatabase(db_path)
        logger.info(f"TrajectoryExporter initialized with database: {db_path}")

    def export_trajectory(
        self,
        session_id: str,
        output_path: str | Path,
        include_state_snapshots: bool = False,
        include_llm_calls: bool = False,
        include_errors: bool = True,
    ) -> None:
        """Export a trajectory to JSON file.
        
        Args:
            session_id: Session ID of the trajectory to export.
            output_path: Path where JSON file will be written.
            include_state_snapshots: Whether to include state snapshots in export.
            include_llm_calls: Whether to include LLM call metrics in export.
            include_errors: Whether to include error records in export.
        """
        logger.info(f"Exporting trajectory {session_id} to {output_path}")
        
        trajectory_data = self._build_trajectory_dict(
            session_id, include_state_snapshots, include_llm_calls, include_errors
        )

        output_path = Path(output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)

        with open(output_path, 'w') as f:
            json.dump(trajectory_data, f, indent=2, default=str)
            
        logger.info(f"Successfully exported trajectory to {output_path}")

    def export_all_trajectories(
        self,
        output_dir: str | Path,
        include_state_snapshots: bool = False,
        include_llm_calls: bool = False,
    ) -> list[str]:
        """Export all trajectories to individual JSON files.
        
        Args:
            output_dir: Directory where JSON files will be written.
            include_state_snapshots: Whether to include state snapshots in export.
            include_llm_calls: Whether to include LLM call metrics in export.
            
        Returns:
            List of exported file paths.
        """
        output_dir = Path(output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)
        
        exported_files = []
        
        with self.db.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT session_id FROM trajectories ORDER BY start_time")
            session_ids = [row[0] for row in cursor.fetchall()]
            
        logger.info(f"Exporting {len(session_ids)} trajectories to {output_dir}")
        
        for session_id in session_ids:
            output_path = output_dir / f"{session_id}.json"
            try:
                self.export_trajectory(
                    session_id,
                    output_path,
                    include_state_snapshots,
                    include_llm_calls,
                )
                exported_files.append(str(output_path))
            except Exception as e:
                logger.error(f"Failed to export {session_id}: {e}", exc_info=True)
                
        logger.info(f"Exported {len(exported_files)} trajectories successfully")
        return exported_files

    def _build_trajectory_dict(
        self,
        session_id: str,
        include_state_snapshots: bool,
        include_llm_calls: bool,
        include_errors: bool,
    ) -> dict[str, Any]:
        """Build the trajectory dictionary from database.
        
        Args:
            session_id: Session ID to export.
            include_state_snapshots: Whether to include state snapshots.
            include_llm_calls: Whether to include LLM call data.
            include_errors: Whether to include error records.
            
        Returns:
            Dictionary containing complete trajectory data.
        """
        with self.db.get_connection() as conn:
            # Get trajectory metadata
            cursor = conn.cursor()
            cursor.execute(
                "SELECT * FROM trajectories WHERE session_id = ?", (session_id,)
            )
            traj = cursor.fetchone()

            if not traj:
                raise ValueError(f"Trajectory not found: {session_id}")

            # Get all steps
            steps = []
            cursor.execute(
                """
                SELECT * FROM trajectory_steps
                WHERE trajectory_id = ?
                ORDER BY step_number
            """,
                (traj['id'],),
            )
            
            for step_row in cursor.fetchall():
                step_data = self._build_step_dict(
                    conn, step_row, include_llm_calls
                )
                steps.append(step_data)

            result = {
                'session_id': traj['session_id'],
                'user_id': traj['user_id'],
                'agent_name': traj['agent_name'],
                'task_description': traj['task_description'],
                'start_time': traj['start_time'],
                'end_time': traj['end_time'],
                'final_state': traj['final_state'],
                'exit_reason': traj['exit_reason'],
                'total_steps': traj['total_steps'],
                'total_actions': traj['total_actions'],
                'total_cost': traj['total_cost'],
                'metadata': json.loads(traj['metadata']) if traj['metadata'] else {},
                'steps': steps,
            }

            if include_state_snapshots:
                result['state_snapshots'] = self._get_state_snapshots(
                    conn, traj['id']
                )

            if include_errors:
                result['errors'] = self._get_errors(conn, traj['id'])

            return result

    def _build_step_dict(
        self, conn, step_row, include_llm_calls: bool
    ) -> dict[str, Any]:
        """Build step dictionary with actions and observations.
        
        Args:
            conn: Database connection.
            step_row: Row from trajectory_steps table.
            include_llm_calls: Whether to include LLM call data.
            
        Returns:
            Dictionary containing step data.
        """
        step_id = step_row['id']

        # Get actions for this step
        actions = []
        cursor = conn.cursor()
        cursor.execute(
            """
            SELECT * FROM trajectory_actions
            WHERE step_id = ?
            ORDER BY timestamp
        """,
            (step_id,),
        )
        
        for action_row in cursor.fetchall():
            action_dict = {
                'event_id': action_row['event_id'],
                'type': action_row['action_type'],
                'data': json.loads(action_row['action_data']),
                'source': action_row['source'],
                'timestamp': action_row['timestamp'],
            }
            if action_row['thought']:
                action_dict['thought'] = action_row['thought']
            actions.append(action_dict)

        # Get observations for this step
        observations = []
        cursor.execute(
            """
            SELECT * FROM trajectory_observations
            WHERE step_id = ?
            ORDER BY timestamp
        """,
            (step_id,),
        )
        
        for obs_row in cursor.fetchall():
            obs_dict = {
                'event_id': obs_row['event_id'],
                'type': obs_row['observation_type'],
                'data': json.loads(obs_row['observation_data']),
                'timestamp': obs_row['timestamp'],
            }
            if obs_row['content']:
                obs_dict['content'] = obs_row['content']
            if obs_row['exit_code'] is not None:
                obs_dict['exit_code'] = obs_row['exit_code']
            observations.append(obs_dict)

        step_dict = {
            'step_number': step_row['step_number'],
            'global_iteration': step_row['global_iteration'],
            'agent_state': step_row['agent_state'],
            'delegate_level': step_row['delegate_level'],
            'timestamp': step_row['timestamp'],
            'actions': actions,
            'observations': observations,
        }

        # Optionally include LLM calls
        if include_llm_calls:
            cursor.execute(
                """
                SELECT * FROM trajectory_llm_calls
                WHERE step_id = ?
                ORDER BY timestamp
            """,
                (step_id,),
            )
            
            llm_calls = []
            for llm_row in cursor.fetchall():
                llm_calls.append({
                    'model_name': llm_row['model_name'],
                    'prompt_tokens': llm_row['prompt_tokens'],
                    'completion_tokens': llm_row['completion_tokens'],
                    'total_tokens': llm_row['total_tokens'],
                    'cost': llm_row['cost'],
                    'latency_ms': llm_row['latency_ms'],
                    'timestamp': llm_row['timestamp'],
                })
            if llm_calls:
                step_dict['llm_calls'] = llm_calls

        return step_dict

    def _get_state_snapshots(self, conn, trajectory_id: int) -> list[dict[str, Any]]:
        """Get state snapshots for a trajectory.
        
        Args:
            conn: Database connection.
            trajectory_id: ID of the trajectory.
            
        Returns:
            List of state snapshot dictionaries.
        """
        cursor = conn.cursor()
        cursor.execute(
            """
            SELECT * FROM trajectory_state_snapshots
            WHERE trajectory_id = ?
            ORDER BY timestamp
        """,
            (trajectory_id,),
        )
        
        snapshots = []
        for row in cursor.fetchall():
            snapshots.append({
                'snapshot_type': row['snapshot_type'],
                'state_data': json.loads(row['state_data']),
                'history_length': row['history_length'],
                'metrics': json.loads(row['metrics']) if row['metrics'] else None,
                'timestamp': row['timestamp'],
            })
        return snapshots

    def _get_errors(self, conn, trajectory_id: int) -> list[dict[str, Any]]:
        """Get errors for a trajectory.
        
        Args:
            conn: Database connection.
            trajectory_id: ID of the trajectory.
            
        Returns:
            List of error dictionaries.
        """
        cursor = conn.cursor()
        cursor.execute(
            """
            SELECT * FROM trajectory_errors
            WHERE trajectory_id = ?
            ORDER BY timestamp
        """,
            (trajectory_id,),
        )
        
        errors = []
        for row in cursor.fetchall():
            error_dict = {
                'error_type': row['error_type'],
                'error_message': row['error_message'],
                'recovery_attempted': bool(row['recovery_attempted']),
                'timestamp': row['timestamp'],
            }
            if row['stack_trace']:
                error_dict['stack_trace'] = row['stack_trace']
            if row['recovery_successful'] is not None:
                error_dict['recovery_successful'] = bool(row['recovery_successful'])
            errors.append(error_dict)
        return errors

    def get_trajectory_summary(self, session_id: str) -> dict[str, Any]:
        """Get a summary of a trajectory without full details.
        
        Args:
            session_id: Session ID of the trajectory.
            
        Returns:
            Dictionary containing trajectory summary.
        """
        with self.db.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                """
                SELECT 
                    session_id, agent_name, task_description,
                    start_time, end_time, final_state, exit_reason,
                    total_steps, total_actions, total_cost
                FROM trajectories
                WHERE session_id = ?
            """,
                (session_id,),
            )
            
            row = cursor.fetchone()
            if not row:
                raise ValueError(f"Trajectory not found: {session_id}")
                
            return dict(row)

    def list_trajectories(
        self,
        agent_name: str | None = None,
        final_state: str | None = None,
        limit: int | None = None,
    ) -> list[dict[str, Any]]:
        """List trajectories with optional filtering.
        
        Args:
            agent_name: Filter by agent name.
            final_state: Filter by final state.
            limit: Maximum number of results to return.
            
        Returns:
            List of trajectory summary dictionaries.
        """
        with self.db.get_connection() as conn:
            cursor = conn.cursor()
            
            query = """
                SELECT 
                    session_id, agent_name, task_description,
                    start_time, end_time, final_state,
                    total_steps, total_actions, total_cost
                FROM trajectories
                WHERE 1=1
            """
            params = []
            
            if agent_name:
                query += " AND agent_name = ?"
                params.append(agent_name)
                
            if final_state:
                query += " AND final_state = ?"
                params.append(final_state)
                
            query += " ORDER BY start_time DESC"
            
            if limit:
                query += " LIMIT ?"
                params.append(limit)
                
            cursor.execute(query, params)
            
            return [dict(row) for row in cursor.fetchall()]
