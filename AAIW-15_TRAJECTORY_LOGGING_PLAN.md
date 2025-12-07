# AAIW-15: Trajectory Logging and Storage - Implementation Plan

**Issue**: AAIW-15 - AAIMANI-11: Trajectory Logging and Storage  
**Status**: To Do  
**Priority**: High (Should be done before AAIW-14)  
**Date Created**: December 7, 2025

## Objective
Build a system to log complete agent execution trajectories to SQLite for debugging, analysis, and replay.

## Acceptance Criteria
1. ✅ SQLite database schema designed
2. ✅ TrajectoryLogger class implemented
3. ✅ Automatic logging on every agent step
4. ✅ Trajectory export to JSON implemented

---

## Background: Existing Infrastructure

### Current Event System
OpenHands already has a sophisticated event system:

**Key Components:**
- `EventStore`: File-based storage for events (JSON files per event)
- `EventStream`: Central hub for publishing/subscribing to events
- `State`: Maintains agent state with event history
- `StateTracker`: Manages state persistence and history filtering
- `AgentController`: Main control loop that processes events

**Event Flow:**
```
Agent → Action → EventStream → Runtime → Observation → EventStream → AgentController
                      ↓                          ↓
                  EventStore                 EventStore
```

### What's Missing?
The current system lacks:
1. **Unified trajectory view**: Events stored as separate files, hard to query
2. **Rich metadata**: No structured storage of execution context
3. **Easy replay**: JSON files exist but no structured query interface
4. **Performance analytics**: Can't easily analyze patterns across runs

---

## Architecture Design

### Database Schema

**Design Philosophy:**
- Normalize data for efficient querying
- Store rich metadata for debugging
- Enable trajectory reconstruction
- Support analytics and pattern detection

```sql
-- Main trajectory run table
CREATE TABLE trajectories (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id TEXT NOT NULL UNIQUE,
    user_id TEXT,
    agent_name TEXT NOT NULL,
    task_description TEXT,
    start_time TIMESTAMP NOT NULL,
    end_time TIMESTAMP,
    final_state TEXT,  -- 'FINISHED', 'ERROR', 'STOPPED', etc.
    exit_reason TEXT,
    total_steps INTEGER DEFAULT 0,
    total_actions INTEGER DEFAULT 0,
    total_cost REAL DEFAULT 0.0,
    metadata JSON,  -- Additional context (config, env vars, etc.)
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Individual steps in trajectory
CREATE TABLE trajectory_steps (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    trajectory_id INTEGER NOT NULL,
    step_number INTEGER NOT NULL,  -- Local step number
    global_iteration INTEGER,  -- Global iteration across all agents
    timestamp TIMESTAMP NOT NULL,
    agent_state TEXT NOT NULL,  -- 'RUNNING', 'AWAITING_USER_INPUT', etc.
    delegate_level INTEGER DEFAULT 0,
    FOREIGN KEY (trajectory_id) REFERENCES trajectories(id) ON DELETE CASCADE,
    UNIQUE(trajectory_id, step_number)
);

-- Actions taken by agent
CREATE TABLE trajectory_actions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    step_id INTEGER NOT NULL,
    event_id INTEGER NOT NULL,  -- ID from EventStore
    action_type TEXT NOT NULL,  -- 'CmdRunAction', 'FileEditAction', etc.
    action_data JSON NOT NULL,  -- Full action details
    source TEXT NOT NULL,  -- 'agent', 'user', 'environment'
    thought TEXT,  -- Agent's reasoning
    timestamp TIMESTAMP NOT NULL,
    FOREIGN KEY (step_id) REFERENCES trajectory_steps(id) ON DELETE CASCADE
);

-- Observations returned from environment
CREATE TABLE trajectory_observations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    step_id INTEGER NOT NULL,
    action_id INTEGER,  -- Link to action that caused this observation
    event_id INTEGER NOT NULL,
    observation_type TEXT NOT NULL,  -- 'CmdOutputObservation', etc.
    observation_data JSON NOT NULL,
    content TEXT,  -- Extracted content for easy querying
    exit_code INTEGER,  -- For command observations
    timestamp TIMESTAMP NOT NULL,
    FOREIGN KEY (step_id) REFERENCES trajectory_steps(id) ON DELETE CASCADE,
    FOREIGN KEY (action_id) REFERENCES trajectory_actions(id) ON DELETE SET NULL
);

-- State snapshots at key points
CREATE TABLE trajectory_state_snapshots (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    trajectory_id INTEGER NOT NULL,
    step_id INTEGER,
    snapshot_type TEXT NOT NULL,  -- 'INITIAL', 'CHECKPOINT', 'FINAL', 'ERROR'
    state_data JSON NOT NULL,  -- Full state serialization
    history_length INTEGER,
    metrics JSON,  -- LLM metrics, costs, etc.
    timestamp TIMESTAMP NOT NULL,
    FOREIGN KEY (trajectory_id) REFERENCES trajectories(id) ON DELETE CASCADE,
    FOREIGN KEY (step_id) REFERENCES trajectory_steps(id) ON DELETE SET NULL
);

-- LLM interactions for cost/performance analysis
CREATE TABLE trajectory_llm_calls (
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
);

-- Errors and failures
CREATE TABLE trajectory_errors (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    trajectory_id INTEGER NOT NULL,
    step_id INTEGER,
    error_type TEXT NOT NULL,
    error_message TEXT NOT NULL,
    stack_trace TEXT,
    recovery_attempted BOOLEAN DEFAULT FALSE,
    recovery_successful BOOLEAN,
    timestamp TIMESTAMP NOT NULL,
    FOREIGN KEY (trajectory_id) REFERENCES trajectories(id) ON DELETE CASCADE,
    FOREIGN KEY (step_id) REFERENCES trajectory_steps(id) ON DELETE SET NULL
);

-- Indexes for common queries
CREATE INDEX idx_trajectories_session ON trajectories(session_id);
CREATE INDEX idx_trajectories_user ON trajectories(user_id);
CREATE INDEX idx_trajectories_agent ON trajectories(agent_name);
CREATE INDEX idx_trajectories_state ON trajectories(final_state);
CREATE INDEX idx_trajectories_start_time ON trajectories(start_time);

CREATE INDEX idx_steps_trajectory ON trajectory_steps(trajectory_id);
CREATE INDEX idx_steps_number ON trajectory_steps(step_number);
CREATE INDEX idx_steps_timestamp ON trajectory_steps(timestamp);

CREATE INDEX idx_actions_step ON trajectory_actions(step_id);
CREATE INDEX idx_actions_type ON trajectory_actions(action_type);
CREATE INDEX idx_actions_event ON trajectory_actions(event_id);

CREATE INDEX idx_observations_step ON trajectory_observations(step_id);
CREATE INDEX idx_observations_action ON trajectory_observations(action_id);
CREATE INDEX idx_observations_type ON trajectory_observations(observation_type);

CREATE INDEX idx_errors_trajectory ON trajectory_errors(trajectory_id);
CREATE INDEX idx_errors_step ON trajectory_errors(step_id);
```

---

## Implementation Plan

### Phase 1: Core Infrastructure

#### 1.1 Database Manager

**File**: `openhands/storage/trajectory_db.py`

```python
"""Database connection and schema management for trajectory logging."""

import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Generator

class TrajectoryDatabase:
    """Manages SQLite database for trajectory storage."""
    
    def __init__(self, db_path: str | Path):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._connection: sqlite3.Connection | None = None
        
    def initialize(self):
        """Create database and schema if it doesn't exist."""
        with self.get_connection() as conn:
            self._create_schema(conn)
            
    @contextmanager
    def get_connection(self) -> Generator[sqlite3.Connection, None, None]:
        """Context manager for database connections."""
        if self._connection is None:
            self._connection = sqlite3.connect(
                self.db_path,
                detect_types=sqlite3.PARSE_DECLTYPES | sqlite3.PARSE_COLNAMES
            )
            self._connection.row_factory = sqlite3.Row
        yield self._connection
        
    def _create_schema(self, conn: sqlite3.Connection):
        """Execute schema creation SQL."""
        # Execute the schema SQL from above
        pass
```

#### 1.2 TrajectoryLogger Class

**File**: `openhands/logging/trajectory_logger.py`

```python
"""Main trajectory logging class for recording agent execution."""

from datetime import datetime
from typing import Any
import json

from openhands.storage.trajectory_db import TrajectoryDatabase
from openhands.events.event import Event, EventSource
from openhands.events.action import Action
from openhands.events.observation import Observation
from openhands.controller.state.state import State

class TrajectoryLogger:
    """Logs agent execution trajectories to SQLite database."""
    
    def __init__(self, db_path: str, session_id: str, user_id: str | None = None):
        self.db = TrajectoryDatabase(db_path)
        self.db.initialize()
        self.session_id = session_id
        self.user_id = user_id
        self.trajectory_id: int | None = None
        self.current_step_id: int | None = None
        self.step_counter = 0
        
    def start_trajectory(
        self, 
        agent_name: str, 
        task_description: str,
        metadata: dict | None = None
    ) -> int:
        """Start logging a new trajectory."""
        with self.db.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT INTO trajectories (
                    session_id, user_id, agent_name, task_description,
                    start_time, metadata
                ) VALUES (?, ?, ?, ?, ?, ?)
            """, (
                self.session_id,
                self.user_id,
                agent_name,
                task_description,
                datetime.now(),
                json.dumps(metadata) if metadata else None
            ))
            self.trajectory_id = cursor.lastrowid
            conn.commit()
        return self.trajectory_id
        
    def log_step(
        self,
        step_number: int,
        global_iteration: int,
        agent_state: str,
        delegate_level: int = 0
    ) -> int:
        """Log a new step in the trajectory."""
        if not self.trajectory_id:
            raise ValueError("Trajectory not started")
            
        with self.db.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT INTO trajectory_steps (
                    trajectory_id, step_number, global_iteration,
                    timestamp, agent_state, delegate_level
                ) VALUES (?, ?, ?, ?, ?, ?)
            """, (
                self.trajectory_id,
                step_number,
                global_iteration,
                datetime.now(),
                agent_state,
                delegate_level
            ))
            self.current_step_id = cursor.lastrowid
            conn.commit()
        return self.current_step_id
        
    def log_action(
        self,
        action: Action,
        thought: str | None = None
    ):
        """Log an action taken by the agent."""
        if not self.current_step_id:
            raise ValueError("No active step")
            
        with self.db.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT INTO trajectory_actions (
                    step_id, event_id, action_type, action_data,
                    source, thought, timestamp
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (
                self.current_step_id,
                action.id,
                type(action).__name__,
                json.dumps(action.__dict__),
                action.source.value if action.source else 'unknown',
                thought,
                datetime.now()
            ))
            conn.commit()
            
    def log_observation(
        self,
        observation: Observation,
        action_id: int | None = None
    ):
        """Log an observation from the environment."""
        if not self.current_step_id:
            raise ValueError("No active step")
            
        # Extract relevant content
        content = getattr(observation, 'content', None)
        exit_code = getattr(observation, 'exit_code', None)
        
        with self.db.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT INTO trajectory_observations (
                    step_id, action_id, event_id, observation_type,
                    observation_data, content, exit_code, timestamp
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                self.current_step_id,
                action_id,
                observation.id,
                type(observation).__name__,
                json.dumps(observation.__dict__),
                str(content) if content else None,
                exit_code,
                datetime.now()
            ))
            conn.commit()
            
    def log_state_snapshot(
        self,
        state: State,
        snapshot_type: str = 'CHECKPOINT'
    ):
        """Log a snapshot of the agent state."""
        if not self.trajectory_id:
            raise ValueError("Trajectory not started")
            
        # Extract metrics
        metrics = None
        if state.conversation_stats:
            metrics = {
                'total_cost': state.conversation_stats.total_cost,
                'total_tokens': state.conversation_stats.total_tokens
            }
            
        with self.db.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT INTO trajectory_state_snapshots (
                    trajectory_id, step_id, snapshot_type,
                    state_data, history_length, metrics, timestamp
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (
                self.trajectory_id,
                self.current_step_id,
                snapshot_type,
                json.dumps({
                    'agent_state': state.agent_state.value,
                    'delegate_level': state.delegate_level,
                    'iteration': state.iteration_flag.current_value
                }),
                len(state.history),
                json.dumps(metrics) if metrics else None,
                datetime.now()
            ))
            conn.commit()
            
    def log_llm_call(
        self,
        model_name: str,
        metrics: Any,
        action_id: int | None = None
    ):
        """Log LLM API call metrics."""
        if not self.current_step_id:
            return  # Optional logging
            
        with self.db.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT INTO trajectory_llm_calls (
                    step_id, action_id, model_name,
                    prompt_tokens, completion_tokens, total_tokens,
                    cost, latency_ms, timestamp
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                self.current_step_id,
                action_id,
                model_name,
                getattr(metrics, 'prompt_tokens', None),
                getattr(metrics, 'completion_tokens', None),
                getattr(metrics, 'total_tokens', None),
                getattr(metrics, 'cost', None),
                getattr(metrics, 'latency', None),
                datetime.now()
            ))
            conn.commit()
            
    def log_error(
        self,
        error_type: str,
        error_message: str,
        stack_trace: str | None = None,
        recovery_attempted: bool = False
    ):
        """Log an error that occurred during execution."""
        if not self.trajectory_id:
            return
            
        with self.db.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT INTO trajectory_errors (
                    trajectory_id, step_id, error_type, error_message,
                    stack_trace, recovery_attempted, timestamp
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (
                self.trajectory_id,
                self.current_step_id,
                error_type,
                error_message,
                stack_trace,
                recovery_attempted,
                datetime.now()
            ))
            conn.commit()
            
    def end_trajectory(
        self,
        final_state: str,
        exit_reason: str | None = None,
        total_cost: float = 0.0
    ):
        """Mark trajectory as complete."""
        if not self.trajectory_id:
            return
            
        with self.db.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                UPDATE trajectories
                SET end_time = ?,
                    final_state = ?,
                    exit_reason = ?,
                    total_steps = ?,
                    total_cost = ?
                WHERE id = ?
            """, (
                datetime.now(),
                final_state,
                exit_reason,
                self.step_counter,
                total_cost,
                self.trajectory_id
            ))
            conn.commit()
```

---

### Phase 2: Integration with AgentController

#### 2.1 Hook into Execution Flow

**File**: `openhands/controller/agent_controller.py` (modifications)

```python
from openhands.logging.trajectory_logger import TrajectoryLogger

class AgentController:
    def __init__(self, ...):
        # ... existing init ...
        
        # Initialize trajectory logger if configured
        self.trajectory_logger: TrajectoryLogger | None = None
        if config.trajectory_logging_enabled:
            db_path = config.trajectory_db_path or "./logs/trajectories.db"
            self.trajectory_logger = TrajectoryLogger(
                db_path=db_path,
                session_id=self.id,
                user_id=user_id
            )
            
    async def start(self):
        # ... existing start logic ...
        
        if self.trajectory_logger:
            self.trajectory_logger.start_trajectory(
                agent_name=self.agent.name,
                task_description=self._get_task_description(),
                metadata={
                    'config': self._get_config_metadata(),
                    'llm_model': self.llm.config.model
                }
            )
            
    async def _step(self):
        # ... existing step logic ...
        
        if self.trajectory_logger:
            self.trajectory_logger.log_step(
                step_number=self.state.get_local_step(),
                global_iteration=self.state.iteration_flag.current_value,
                agent_state=self.state.agent_state.value,
                delegate_level=self.state.delegate_level
            )
            
        # ... continue with step execution ...
        
    async def _handle_action(self, action: Action):
        # ... existing action handling ...
        
        if self.trajectory_logger:
            thought = self._extract_thought_from_action(action)
            self.trajectory_logger.log_action(action, thought)
            
    async def _handle_observation(self, observation: Observation):
        # ... existing observation handling ...
        
        if self.trajectory_logger:
            # Try to link to the action that caused this
            action_id = self._get_action_id_for_observation(observation)
            self.trajectory_logger.log_observation(observation, action_id)
            
    async def close(self):
        # ... existing close logic ...
        
        if self.trajectory_logger:
            self.trajectory_logger.log_state_snapshot(
                self.state,
                snapshot_type='FINAL'
            )
            self.trajectory_logger.end_trajectory(
                final_state=self.state.agent_state.value,
                exit_reason=self._get_exit_reason(),
                total_cost=self.state.conversation_stats.total_cost
            )
```

---

### Phase 3: Export to JSON

#### 3.1 Trajectory Exporter

**File**: `openhands/logging/trajectory_exporter.py`

```python
"""Export trajectories from SQLite to JSON format."""

import json
from pathlib import Path
from typing import Any

from openhands.storage.trajectory_db import TrajectoryDatabase

class TrajectoryExporter:
    """Exports trajectories to JSON format compatible with existing tools."""
    
    def __init__(self, db_path: str):
        self.db = TrajectoryDatabase(db_path)
        
    def export_trajectory(
        self,
        session_id: str,
        output_path: str | Path,
        include_state_snapshots: bool = False
    ):
        """Export a trajectory to JSON file."""
        trajectory_data = self._build_trajectory_dict(
            session_id,
            include_state_snapshots
        )
        
        output_path = Path(output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        
        with open(output_path, 'w') as f:
            json.dump(trajectory_data, f, indent=2)
            
    def _build_trajectory_dict(
        self,
        session_id: str,
        include_state_snapshots: bool
    ) -> dict[str, Any]:
        """Build the trajectory dictionary from database."""
        with self.db.get_connection() as conn:
            # Get trajectory metadata
            traj = conn.execute("""
                SELECT * FROM trajectories WHERE session_id = ?
            """, (session_id,)).fetchone()
            
            if not traj:
                raise ValueError(f"Trajectory not found: {session_id}")
                
            # Get all steps
            steps = []
            for step_row in conn.execute("""
                SELECT * FROM trajectory_steps
                WHERE trajectory_id = ?
                ORDER BY step_number
            """, (traj['id'],)):
                step_data = self._build_step_dict(conn, step_row)
                steps.append(step_data)
                
            result = {
                'session_id': traj['session_id'],
                'agent_name': traj['agent_name'],
                'task_description': traj['task_description'],
                'start_time': traj['start_time'],
                'end_time': traj['end_time'],
                'final_state': traj['final_state'],
                'total_steps': traj['total_steps'],
                'total_cost': traj['total_cost'],
                'metadata': json.loads(traj['metadata']) if traj['metadata'] else {},
                'steps': steps
            }
            
            if include_state_snapshots:
                result['state_snapshots'] = self._get_state_snapshots(
                    conn, traj['id']
                )
                
            return result
            
    def _build_step_dict(self, conn, step_row) -> dict:
        """Build step dictionary with actions and observations."""
        step_id = step_row['id']
        
        # Get actions for this step
        actions = []
        for action_row in conn.execute("""
            SELECT * FROM trajectory_actions
            WHERE step_id = ?
            ORDER BY timestamp
        """, (step_id,)):
            actions.append({
                'event_id': action_row['event_id'],
                'type': action_row['action_type'],
                'data': json.loads(action_row['action_data']),
                'thought': action_row['thought'],
                'timestamp': action_row['timestamp']
            })
            
        # Get observations for this step
        observations = []
        for obs_row in conn.execute("""
            SELECT * FROM trajectory_observations
            WHERE step_id = ?
            ORDER BY timestamp
        """, (step_id,)):
            observations.append({
                'event_id': obs_row['event_id'],
                'type': obs_row['observation_type'],
                'data': json.loads(obs_row['observation_data']),
                'content': obs_row['content'],
                'exit_code': obs_row['exit_code'],
                'timestamp': obs_row['timestamp']
            })
            
        return {
            'step_number': step_row['step_number'],
            'global_iteration': step_row['global_iteration'],
            'agent_state': step_row['agent_state'],
            'timestamp': step_row['timestamp'],
            'actions': actions,
            'observations': observations
        }
```

---

### Phase 4: Configuration

**File**: `openhands/core/config/openhands_config.py` (additions)

```python
@dataclass
class OpenHandsConfig:
    # ... existing fields ...
    
    # Trajectory logging configuration
    trajectory_logging_enabled: bool = True
    trajectory_db_path: str | None = None  # Defaults to ./logs/trajectories.db
    trajectory_log_state_snapshots: bool = True
    trajectory_log_llm_calls: bool = True
```

---

## Testing Strategy

### Unit Tests

**File**: `tests/unit/logging/test_trajectory_logger.py`

```python
import pytest
from pathlib import Path
from openhands.logging.trajectory_logger import TrajectoryLogger

def test_trajectory_lifecycle(tmp_path):
    """Test complete trajectory logging lifecycle."""
    db_path = tmp_path / "test.db"
    logger = TrajectoryLogger(str(db_path), "test-session")
    
    # Start trajectory
    traj_id = logger.start_trajectory("TestAgent", "Test task")
    assert traj_id > 0
    
    # Log step
    step_id = logger.log_step(0, 0, "RUNNING")
    assert step_id > 0
    
    # Log action
    # ... (create mock action and test)
    
    # End trajectory
    logger.end_trajectory("FINISHED")
    
def test_concurrent_trajectories(tmp_path):
    """Test multiple trajectories can be logged simultaneously."""
    # ...
    
def test_error_logging(tmp_path):
    """Test error logging functionality."""
    # ...
```

### Integration Tests

**File**: `tests/integration/test_trajectory_integration.py`

```python
async def test_trajectory_logged_during_agent_execution():
    """Test that trajectory is automatically logged during agent run."""
    # Run a simple agent task
    # Verify trajectory was logged to database
    # Verify all steps were captured
    # Verify export works
```

---

## Documentation

### 1. User Documentation

**File**: `docs/trajectory_logging.md`

```markdown
# Trajectory Logging

OpenHands can automatically log complete execution trajectories to a SQLite database.

## Configuration

Enable in `config.toml`:
```toml
[core]
trajectory_logging_enabled = true
trajectory_db_path = "./logs/trajectories.db"
```

## Querying Trajectories

... (examples of SQL queries)

## Exporting to JSON

... (usage examples)
```

### 2. Developer Documentation

Add docstrings to all classes and methods with examples.

---

## Migration and Backward Compatibility

- Trajectory logging is **opt-in** (enabled by default but can be disabled)
- Existing EventStore system remains unchanged
- JSON export maintains compatibility with existing trajectory format
- No breaking changes to existing APIs

---

## Benefits for AAIW-14

Once this is implemented, AAIW-14 (SWE-Bench test run) will benefit from:

1. **Rich debugging data**: Every step, action, and observation logged
2. **Failure analysis**: Easy to query failed instances
3. **Performance metrics**: LLM costs, latencies per instance
4. **Pattern detection**: SQL queries to find common failure modes
5. **Replay capability**: Export to JSON for replay with existing tools

---

## Timeline

| Task | Estimated Time | Dependencies |
|------|----------------|--------------|
| Database schema design | 2 hours | None |
| TrajectoryLogger implementation | 3 hours | Schema |
| AgentController integration | 2 hours | Logger |
| JSON export functionality | 1 hour | Logger |
| Unit tests | 2 hours | All above |
| Integration tests | 1 hour | All above |
| Documentation | 1 hour | All above |
| **Total** | **12 hours** | |

---

## Success Criteria Checklist

- [ ] Database schema created and tested
- [ ] TrajectoryLogger class implemented with all methods
- [ ] Automatic logging integrated into AgentController
- [ ] JSON export produces valid trajectory files
- [ ] Unit tests pass (>80% coverage)
- [ ] Integration test verifies end-to-end logging
- [ ] Configuration options work correctly
- [ ] Documentation complete
- [ ] Ready for use in AAIW-14

---

## Next Steps After Completion

1. Run AAIW-14 with trajectory logging enabled
2. Use SQL queries to analyze SWE-Bench results
3. Build AAIW-16 (Trajectory Replay UI) on top of this database
4. Add analytics dashboard for trajectory analysis

---

## Notes

### Design Decisions

1. **SQLite vs PostgreSQL**: Chose SQLite for simplicity, portability, and zero-setup
2. **Normalized schema**: Better for querying vs denormalized JSON blobs
3. **JSON fields**: Used for complex nested data (action_data, metadata)
4. **Indexes**: Added for common query patterns

### Potential Extensions

- Add full-text search on observations/actions
- Time-series analytics for performance trends
- Automatic failure pattern detection
- Integration with external analytics tools

---

## References

- Existing EventStore: `openhands/events/event_store.py`
- State management: `openhands/controller/state/state_tracker.py`
- AgentController: `openhands/controller/agent_controller.py`
- Event serialization: `openhands/events/serialization/event.py`
