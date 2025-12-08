# State Schema Migration (Phase 1)

This directory contains the LangGraph state schema implementation for AAIW-43.

## Overview

The state schema migration replaces the imperative `State` dataclass with a LangGraph-compatible `AgentGraphState` TypedDict. This enables declarative workflow management while maintaining backward compatibility.

## Files

### `langgraph_state.py`
Defines the `AgentGraphState` TypedDict schema with 35+ fields organized by purpose:

- **Core Identity**: `session_id`, `user_id`
- **Execution State**: `agent_state`, `resume_state`
- **Control Flags**: `iteration_flag`, `budget_flag`, `confirmation_mode`
- **Event History**: `events` (with custom `merge_events` reducer)
- **Task I/O**: `inputs`, `outputs`
- **Multi-Agent**: `delegate_level`, `start_id`, `end_id`, etc.
- **Error Tracking**: `last_error`
- **Metrics**: `metrics`
- **Module-Specific**: `strategy`, `current_fireact_candidate`, `current_fireact_action`
- **Extra Data**: `extra_data`
- **Execution Control**: 15 new fields for routing decisions

### `state_converters.py`
Provides bidirectional conversion utilities:

- `state_to_graph_state(state: State) -> AgentGraphState`: Converts State dataclass to TypedDict
  - Serializes control flags to dicts
  - Converts events to dict representation
  - Handles metrics, strategy, and FireAct data
  - Initializes new execution control fields with defaults

- `graph_state_to_state(graph_state: AgentGraphState, conversation_stats: ConversationStats | None) -> State`: Converts TypedDict back to State
  - Deserializes control flags to objects
  - Reconstructs events from dicts
  - Restores metrics, strategy objects
  - Handles optional conversation_stats

## Usage

### Converting State to GraphState

```python
from openhands.controller.state.state import State
from openhands.controller.state.state_converters import state_to_graph_state

# Create or load existing state
state = State(session_id='test-123', iteration_flag=...)

# Convert to LangGraph-compatible format
graph_state = state_to_graph_state(state)

# Use in LangGraph workflow
result = graph.invoke(graph_state)
```

### Converting GraphState back to State

```python
from openhands.controller.state.state_converters import graph_state_to_state

# Get updated state from LangGraph
updated_graph_state = graph.invoke(initial_graph_state)

# Convert back to State for compatibility
updated_state = graph_state_to_state(
    updated_graph_state,
    conversation_stats=state.conversation_stats  # Pass original if needed
)
```

### Using in AgentController

```python
class AgentController:
    def __init__(self, ...):
        self.state = State(...)
        self.graph = create_agent_graph()  # LangGraph StateGraph
        
    async def step(self):
        # Convert to graph state
        graph_state = state_to_graph_state(self.state)
        
        # Execute LangGraph workflow
        updated_graph_state = await self.graph.ainvoke(graph_state)
        
        # Convert back
        self.state = graph_state_to_state(
            updated_graph_state,
            conversation_stats=self.state.conversation_stats
        )
```

## Design Decisions

### TypedDict vs Dataclass
- LangGraph requires TypedDict for state schema
- Enables runtime type checking and validation
- Allows custom reducer functions (e.g., `merge_events`)

### Serialization Strategy
Complex objects are serialized to dicts:
- **IterationControlFlag/BudgetControlFlag**: Dict with `{limit_increase_amount, current_value, max_value}`
- **Events**: List of dicts via `event.to_dict()`
- **Metrics**: Dict via `metrics.to_dict()`
- **Strategy**: Dict with `{type, data}` for type-aware deserialization
- **AgentState enum**: String value for JSON compatibility

### Custom Reducer
The `merge_events` reducer appends new events to history:
```python
def merge_events(existing: list[dict], new: list[dict]) -> list[dict]:
    """Custom reducer that appends new events to existing history."""
    return existing + new
```

This enables LangGraph to accumulate events across graph executions.

### Backward Compatibility
- All existing State fields are preserved in AgentGraphState
- Conversion utilities maintain data integrity
- Tests verify round-trip conversion accuracy

## Testing

Run unit tests:
```bash
pytest tests/unit/openhands/controller/state/test_state_converters.py -v
```

Test coverage:
```bash
pytest tests/unit/openhands/controller/state/test_state_converters.py --cov=openhands/controller/state --cov-report=html
```

Target: >95% coverage, conversion performance <10ms

## Migration Path

**Phase 1 (Current)**: State schema foundation
- ✅ `AgentGraphState` TypedDict
- ✅ Bidirectional converters
- ✅ Unit tests
- ✅ Documentation

**Phase 2 (Week 2)**: Core node implementation
- Implement 15 nodes (action, observation, reflection, etc.)
- Create `langgraph_controller.py` wrapper

**Phase 3 (Week 3)**: Module integration
- Integrate ReflectionModule, FireActModule, etc.
- Add error handling, security checks

**Phase 4 (Week 4)**: Feature parity testing
- Comprehensive integration tests
- Performance benchmarking

**Phase 5 (Week 5)**: Parallel testing
- Feature flag for graph-based controller
- A/B testing with existing controller

**Phase 6 (Week 6)**: Full rollout
- Replace `agent_controller.py` with LangGraph implementation
- Cleanup legacy code

## Performance Considerations

- Conversion overhead: <10ms per operation
- Memory: ~20% increase due to dict serialization
- Event history: Use reducer for efficient appending (O(1) per event)

## Troubleshooting

### "TypeError: 'type' object is not subscriptable"
Ensure Python 3.10+ or add `from __future__ import annotations`

### "KeyError" during conversion
Check that all required fields are present in AgentGraphState

### Event deserialization fails
Verify event types are registered in `openhands.events.serialization`

### Metrics mismatch after round-trip
Ensure Metrics has `to_dict()` and `from_dict()` methods

## References

- [AAIW-43 Master Plan](../../AAIW-43_LANGGRAPH_MIGRATION_PLAN.md)
- [Architecture Design](../../AAIW-43_ARCHITECTURE_DESIGN.md)
- [Phase 1 Quick Start](../../AAIW-43_PHASE1_QUICKSTART.md)
- [LangGraph Documentation](https://langchain-ai.github.io/langgraph/)
