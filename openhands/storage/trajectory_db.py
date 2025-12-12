"""Database connection and schema management for trajectory logging."""

import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Generator

from openhands.core.logger import openhands_logger as logger

# Database schema version for migrations
SCHEMA_VERSION = 1


class TrajectoryDatabase:
    """Manages SQLite database for trajectory storage.

    This class provides a persistent storage layer for agent execution trajectories,
    enabling detailed analysis, debugging, and replay of agent behavior.
    """

    def __init__(self, db_path: str | Path):
        """Initialize database connection.

        Args:
            db_path: Path to SQLite database file. Parent directories will be created
                    if they don't exist.
        """
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._connection: sqlite3.Connection | None = None
        logger.info(f'Initialized TrajectoryDatabase at {self.db_path}')

    def initialize(self) -> None:
        """Create database and schema if it doesn't exist."""
        with self.get_connection() as conn:
            self._create_schema(conn)
            logger.info('Database schema initialized')

    @contextmanager
    def get_connection(self) -> Generator[sqlite3.Connection, None, None]:
        """Context manager for database connections.

        Yields:
            SQLite connection with row factory configured.
        """
        if self._connection is None:
            self._connection = sqlite3.connect(
                str(self.db_path),
                detect_types=sqlite3.PARSE_DECLTYPES | sqlite3.PARSE_COLNAMES,
                check_same_thread=False,  # Allow multi-threaded access with proper synchronization
                timeout=5.0,
            )
            self._connection.row_factory = sqlite3.Row
            # Improve concurrency to avoid transient "database is locked" errors
            self._connection.execute('PRAGMA busy_timeout = 5000')
            self._connection.execute('PRAGMA journal_mode = WAL')
            # Enable foreign key constraints
            self._connection.execute('PRAGMA foreign_keys = ON')
        yield self._connection

    def _create_schema(self, conn: sqlite3.Connection) -> None:
        """Execute schema creation SQL.

        Args:
            conn: Database connection to execute schema on.
        """
        cursor = conn.cursor()

        # Schema version table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS schema_version (
                version INTEGER PRIMARY KEY,
                applied_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # Check if schema already exists
        cursor.execute(
            'SELECT version FROM schema_version ORDER BY version DESC LIMIT 1'
        )
        current_version = cursor.fetchone()
        if current_version and current_version[0] >= SCHEMA_VERSION:
            return

        # Main trajectory run table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS trajectories (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id TEXT NOT NULL UNIQUE,
                user_id TEXT,
                agent_name TEXT NOT NULL,
                task_description TEXT,
                start_time TIMESTAMP NOT NULL,
                end_time TIMESTAMP,
                final_state TEXT,
                exit_reason TEXT,
                total_steps INTEGER DEFAULT 0,
                total_actions INTEGER DEFAULT 0,
                total_cost REAL DEFAULT 0.0,
                metadata TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # Individual steps in trajectory
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS trajectory_steps (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                trajectory_id INTEGER NOT NULL,
                step_number INTEGER NOT NULL,
                global_iteration INTEGER,
                timestamp TIMESTAMP NOT NULL,
                agent_state TEXT NOT NULL,
                delegate_level INTEGER DEFAULT 0,
                FOREIGN KEY (trajectory_id) REFERENCES trajectories(id) ON DELETE CASCADE,
                UNIQUE(trajectory_id, step_number)
            )
        """)

        # Actions taken by agent
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS trajectory_actions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                step_id INTEGER NOT NULL,
                event_id INTEGER NOT NULL,
                action_type TEXT NOT NULL,
                action_data TEXT NOT NULL,
                source TEXT NOT NULL,
                thought TEXT,
                timestamp TIMESTAMP NOT NULL,
                FOREIGN KEY (step_id) REFERENCES trajectory_steps(id) ON DELETE CASCADE
            )
        """)

        # Observations returned from environment
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS trajectory_observations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                step_id INTEGER NOT NULL,
                action_id INTEGER,
                event_id INTEGER NOT NULL,
                observation_type TEXT NOT NULL,
                observation_data TEXT NOT NULL,
                content TEXT,
                exit_code INTEGER,
                timestamp TIMESTAMP NOT NULL,
                FOREIGN KEY (step_id) REFERENCES trajectory_steps(id) ON DELETE CASCADE,
                FOREIGN KEY (action_id) REFERENCES trajectory_actions(id) ON DELETE SET NULL
            )
        """)

        # State snapshots at key points
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS trajectory_state_snapshots (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                trajectory_id INTEGER NOT NULL,
                step_id INTEGER,
                snapshot_type TEXT NOT NULL,
                state_data TEXT NOT NULL,
                history_length INTEGER,
                metrics TEXT,
                timestamp TIMESTAMP NOT NULL,
                FOREIGN KEY (trajectory_id) REFERENCES trajectories(id) ON DELETE CASCADE,
                FOREIGN KEY (step_id) REFERENCES trajectory_steps(id) ON DELETE SET NULL
            )
        """)

        # LLM interactions for cost/performance analysis
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS trajectory_llm_calls (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                step_id INTEGER NOT NULL,
                action_id INTEGER,
                model_name TEXT NOT NULL,
                prompt_tokens INTEGER,
                completion_tokens INTEGER,
                total_tokens INTEGER,
                cost REAL,
                latency_ms REAL,
                timestamp TIMESTAMP NOT NULL,
                FOREIGN KEY (step_id) REFERENCES trajectory_steps(id) ON DELETE CASCADE,
                FOREIGN KEY (action_id) REFERENCES trajectory_actions(id) ON DELETE SET NULL
            )
        """)

        # Errors and failures
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS trajectory_errors (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                trajectory_id INTEGER NOT NULL,
                step_id INTEGER,
                error_type TEXT NOT NULL,
                error_message TEXT NOT NULL,
                stack_trace TEXT,
                recovery_attempted INTEGER DEFAULT 0,
                recovery_successful INTEGER,
                timestamp TIMESTAMP NOT NULL,
                FOREIGN KEY (trajectory_id) REFERENCES trajectories(id) ON DELETE CASCADE,
                FOREIGN KEY (step_id) REFERENCES trajectory_steps(id) ON DELETE SET NULL
            )
        """)

        # Create indexes for common queries
        cursor.execute(
            'CREATE INDEX IF NOT EXISTS idx_trajectories_session ON trajectories(session_id)'
        )
        cursor.execute(
            'CREATE INDEX IF NOT EXISTS idx_trajectories_user ON trajectories(user_id)'
        )
        cursor.execute(
            'CREATE INDEX IF NOT EXISTS idx_trajectories_agent ON trajectories(agent_name)'
        )
        cursor.execute(
            'CREATE INDEX IF NOT EXISTS idx_trajectories_state ON trajectories(final_state)'
        )
        cursor.execute(
            'CREATE INDEX IF NOT EXISTS idx_trajectories_start_time ON trajectories(start_time)'
        )

        cursor.execute(
            'CREATE INDEX IF NOT EXISTS idx_steps_trajectory ON trajectory_steps(trajectory_id)'
        )
        cursor.execute(
            'CREATE INDEX IF NOT EXISTS idx_steps_number ON trajectory_steps(step_number)'
        )
        cursor.execute(
            'CREATE INDEX IF NOT EXISTS idx_steps_timestamp ON trajectory_steps(timestamp)'
        )

        cursor.execute(
            'CREATE INDEX IF NOT EXISTS idx_actions_step ON trajectory_actions(step_id)'
        )
        cursor.execute(
            'CREATE INDEX IF NOT EXISTS idx_actions_type ON trajectory_actions(action_type)'
        )
        cursor.execute(
            'CREATE INDEX IF NOT EXISTS idx_actions_event ON trajectory_actions(event_id)'
        )

        cursor.execute(
            'CREATE INDEX IF NOT EXISTS idx_observations_step ON trajectory_observations(step_id)'
        )
        cursor.execute(
            'CREATE INDEX IF NOT EXISTS idx_observations_action ON trajectory_observations(action_id)'
        )
        cursor.execute(
            'CREATE INDEX IF NOT EXISTS idx_observations_type ON trajectory_observations(observation_type)'
        )

        cursor.execute(
            'CREATE INDEX IF NOT EXISTS idx_errors_trajectory ON trajectory_errors(trajectory_id)'
        )
        cursor.execute(
            'CREATE INDEX IF NOT EXISTS idx_errors_step ON trajectory_errors(step_id)'
        )

        # Record schema version
        cursor.execute(
            'INSERT OR REPLACE INTO schema_version (version) VALUES (?)',
            (SCHEMA_VERSION,),
        )

        conn.commit()

    def close(self) -> None:
        """Close database connection."""
        if self._connection:
            self._connection.close()
            self._connection = None
            logger.info('Database connection closed')
