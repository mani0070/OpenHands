"""Unit tests for trajectory logging functionality."""

import json
import tempfile
from pathlib import Path

import pytest

from openhands.controller.state.state import AgentState, State
from openhands.events.action import MessageAction
from openhands.events.event import EventSource
from openhands.events.observation import NullObservation
from openhands.logging.trajectory_exporter import TrajectoryExporter
from openhands.logging.trajectory_logger import TrajectoryLogger


class TestTrajectoryLogger:
    """Test TrajectoryLogger functionality."""

    @pytest.fixture
    def temp_db(self):
        """Create a temporary database for testing."""
        with tempfile.TemporaryDirectory() as tmpdir:
            db_path = Path(tmpdir) / "test_trajectories.db"
            yield str(db_path)

    def test_trajectory_lifecycle(self, temp_db):
        """Test complete trajectory logging lifecycle."""
        logger = TrajectoryLogger(temp_db, "test-session-001")

        # Start trajectory
        traj_id = logger.start_trajectory(
            "TestAgent",
            "Test task description",
            metadata={"test": "data"},
        )
        assert traj_id > 0
        assert logger.trajectory_id == traj_id

        # Log a step
        step_id = logger.log_step(
            step_number=0,
            global_iteration=0,
            agent_state="RUNNING",
            delegate_level=0,
        )
        assert step_id > 0
        assert logger.current_step_id == step_id

        # Log an action
        action = MessageAction(content="test message", wait_for_response=False)
        action._id = 1
        action._source = EventSource.AGENT
        action_id = logger.log_action(action, thought="test thought")
        assert action_id is not None

        # Log an observation
        observation = NullObservation(content="test observation")
        observation._id = 2
        obs_id = logger.log_observation(observation, action_id=action_id)
        assert obs_id is not None

        # End trajectory
        logger.end_trajectory("FINISHED", exit_reason="Completed successfully", total_cost=0.5)

        # Verify in database
        with logger.db.get_connection() as conn:
            cursor = conn.cursor()
            
            # Check trajectory record
            cursor.execute(
                "SELECT * FROM trajectories WHERE session_id = ?", ("test-session-001",)
            )
            traj = cursor.fetchone()
            assert traj is not None
            assert traj['agent_name'] == "TestAgent"
            assert traj['task_description'] == "Test task description"
            assert traj['final_state'] == "FINISHED"
            assert traj['total_steps'] == 1
            assert traj['total_cost'] == 0.5
            
            # Check step record
            cursor.execute(
                "SELECT * FROM trajectory_steps WHERE trajectory_id = ?", (traj_id,)
            )
            step = cursor.fetchone()
            assert step is not None
            assert step['step_number'] == 0
            assert step['agent_state'] == "RUNNING"
            
            # Check action record
            cursor.execute(
                "SELECT * FROM trajectory_actions WHERE step_id = ?", (step_id,)
            )
            action_rec = cursor.fetchone()
            assert action_rec is not None
            assert action_rec['action_type'] == "MessageAction"
            assert action_rec['thought'] == "test thought"
            
            # Check observation record
            cursor.execute(
                "SELECT * FROM trajectory_observations WHERE step_id = ?", (step_id,)
            )
            obs_rec = cursor.fetchone()
            assert obs_rec is not None
            assert obs_rec['observation_type'] == "NullObservation"

        logger.close()

    def test_multiple_steps(self, temp_db):
        """Test logging multiple steps in a trajectory."""
        logger = TrajectoryLogger(temp_db, "test-session-002")
        logger.start_trajectory("TestAgent", "Multi-step test")

        # Log multiple steps
        for i in range(3):
            step_id = logger.log_step(i, i, "RUNNING")
            action = MessageAction(content=f"step {i}", wait_for_response=False)
            action._id = i + 1
            action._source = EventSource.AGENT
            logger.log_action(action)

        logger.end_trajectory("FINISHED")

        # Verify step count
        with logger.db.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                """
                SELECT COUNT(*) FROM trajectory_steps 
                WHERE trajectory_id = ?
            """,
                (logger.trajectory_id,),
            )
            count = cursor.fetchone()[0]
            assert count == 3

        logger.close()

    def test_error_logging(self, temp_db):
        """Test error logging functionality."""
        logger = TrajectoryLogger(temp_db, "test-session-003")
        logger.start_trajectory("TestAgent", "Error test")
        logger.log_step(0, 0, "RUNNING")

        # Log an error
        error_id = logger.log_error(
            error_type="TestError",
            error_message="Something went wrong",
            stack_trace="line 1\nline 2",
            recovery_attempted=True,
            recovery_successful=False,
        )
        assert error_id is not None

        # Verify error in database
        with logger.db.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "SELECT * FROM trajectory_errors WHERE id = ?", (error_id,)
            )
            error = cursor.fetchone()
            assert error is not None
            assert error['error_type'] == "TestError"
            assert error['error_message'] == "Something went wrong"
            assert error['recovery_attempted'] == 1
            assert error['recovery_successful'] == 0

        logger.close()


class TestTrajectoryExporter:
    """Test TrajectoryExporter functionality."""

    @pytest.fixture
    def temp_db_with_data(self):
        """Create a temporary database with test data."""
        with tempfile.TemporaryDirectory() as tmpdir:
            db_path = Path(tmpdir) / "test_trajectories.db"
            
            # Create and populate database
            logger = TrajectoryLogger(str(db_path), "export-test-001")
            logger.start_trajectory("TestAgent", "Export test task")
            logger.log_step(0, 0, "RUNNING")
            
            action = MessageAction(content="test", wait_for_response=False)
            action._id = 1
            action._source = EventSource.AGENT
            logger.log_action(action)
            
            logger.end_trajectory("FINISHED")
            logger.close()
            
            yield str(db_path)

    def test_export_trajectory(self, temp_db_with_data):
        """Test exporting a trajectory to JSON."""
        with tempfile.TemporaryDirectory() as tmpdir:
            output_path = Path(tmpdir) / "exported_trajectory.json"
            
            exporter = TrajectoryExporter(temp_db_with_data)
            exporter.export_trajectory("export-test-001", output_path)
            
            # Verify exported file
            assert output_path.exists()
            
            with open(output_path, 'r') as f:
                data = json.load(f)
                
            assert data['session_id'] == "export-test-001"
            assert data['agent_name'] == "TestAgent"
            assert data['task_description'] == "Export test task"
            assert data['final_state'] == "FINISHED"
            assert len(data['steps']) == 1
            assert len(data['steps'][0]['actions']) == 1

    def test_get_trajectory_summary(self, temp_db_with_data):
        """Test getting a trajectory summary."""
        exporter = TrajectoryExporter(temp_db_with_data)
        summary = exporter.get_trajectory_summary("export-test-001")
        
        assert summary['session_id'] == "export-test-001"
        assert summary['agent_name'] == "TestAgent"
        assert summary['final_state'] == "FINISHED"

    def test_list_trajectories(self, temp_db_with_data):
        """Test listing trajectories."""
        exporter = TrajectoryExporter(temp_db_with_data)
        trajectories = exporter.list_trajectories()
        
        assert len(trajectories) == 1
        assert trajectories[0]['session_id'] == "export-test-001"
