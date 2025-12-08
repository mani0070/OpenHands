# AAIW-43 Phase 1: State Schema Migration - Quick Start

**Goal:** Convert `State` dataclass to TypedDict + Annotated for LangGraph compatibility

## 🎯 Phase 1 Objectives

1. Create `AgentGraphState` TypedDict with complete field mapping
2. Implement reducer functions for list fields
3. Build bidirectional conversion utilities
4. Write comprehensive tests
5. Document the new state schema

---

## 📋 Task Checklist

### Task 1.1: Create langgraph_state.py

**File:** `openhands/controller/state/langgraph_state.py`

**Required Fields (from current State):**

```python
from typing import Annotated, TypedDict, Any
from langgraph.graph.message import add_messages

class AgentGraphState(TypedDict, total=False):
    """LangGraph-compatible state schema for agent controller.
    
    Replaces the State dataclass with TypedDict for LangGraph integration.
    Uses Annotated with reducer functions for list fields.
    """
    
    # === Core Identification ===
    session_id: str
    user_id: str | None
    
    # === Control Flags ===
    # Note: These are objects, need careful serialization
    iteration_flag: dict  # Serialized IterationControlFlag
    budget_flag: dict | None  # Serialized BudgetControlFlag
    confirmation_mode: bool
    
    # === Execution State ===
    agent_state: str  # AgentState enum value
    resume_state: str | None  # AgentState enum value
    
    # === Event History ===
    # Use add_messages reducer to append events
    history: Annotated[list[dict], add_messages]  # Serialized Events
    
    # === Task I/O ===
    inputs: dict
    outputs: dict
    
    # === Multi-Agent State ===
    delegate_level: int
    start_id: int
    end_id: int
    parent_metrics_snapshot: dict | None  # Serialized Metrics
    parent_iteration: int
    
    # === Error Tracking ===
    last_error: str
    
    # === Metrics ===
    metrics: dict  # Serialized Metrics
    
    # === Module-Specific State ===
    # Reflection
    strategy: dict | None  # Serialized Strategy
    
    # FireAct
    current_fireact_candidate: dict | None
    current_fireact_action: str
    
    # === Extra Data ===
    extra_data: dict[str, Any]
    
    # === Conversation Stats ===
    # Note: ConversationStats not saved, handled separately
    conversation_stats_id: str | None  # Reference only
```

**Custom Reducer Functions:**

```python
from typing import Sequence

def merge_events(
    existing: Sequence[dict], 
    new: Sequence[dict]
) -> list[dict]:
    """Merge event lists, avoiding duplicates by event ID."""
    existing_ids = {e.get('id') for e in existing if 'id' in e}
    merged = list(existing)
    
    for event in new:
        if event.get('id') not in existing_ids:
            merged.append(event)
            
    return merged


# Apply custom reducer
class AgentGraphState(TypedDict, total=False):
    history: Annotated[list[dict], merge_events]
    # ... other fields
```

---

### Task 1.2: Create Conversion Utilities

**File:** `openhands/controller/state/state_converters.py`

**Functions to Implement:**

#### 1. State → GraphState
```python
from openhands.controller.state.state import State
from openhands.controller.state.langgraph_state import AgentGraphState
from openhands.events.event import Event

def state_to_graph_state(state: State) -> AgentGraphState:
    """Convert State dataclass to AgentGraphState TypedDict.
    
    Args:
        state: The State dataclass instance
        
    Returns:
        AgentGraphState dictionary ready for LangGraph
    """
    # Serialize events
    serialized_history = [
        event.to_dict() for event in state.history
    ]
    
    # Serialize control flags
    iteration_flag_dict = {
        'limit_increase_amount': state.iteration_flag.limit_increase_amount,
        'current_value': state.iteration_flag.current_value,
        'max_value': state.iteration_flag.max_value,
    }
    
    budget_flag_dict = None
    if state.budget_flag:
        budget_flag_dict = {
            'limit_increase_amount': state.budget_flag.limit_increase_amount,
            'current_value': state.budget_flag.current_value,
            'max_value': state.budget_flag.max_value,
        }
    
    # Serialize metrics
    metrics_dict = state.metrics.to_dict() if state.metrics else {}
    
    # Serialize parent metrics
    parent_metrics_dict = None
    if state.parent_metrics_snapshot:
        parent_metrics_dict = state.parent_metrics_snapshot.to_dict()
    
    # Serialize strategy
    strategy_dict = None
    if state.strategy:
        strategy_dict = {
            'type': type(state.strategy).__name__,
            'data': state.strategy.to_dict() if hasattr(state.strategy, 'to_dict') else str(state.strategy)
        }
    
    # Serialize FireAct candidate
    fireact_candidate_dict = None
    if state.current_fireact_candidate:
        fireact_candidate_dict = {
            'data': str(state.current_fireact_candidate)  # Simplified
        }
    
    return AgentGraphState(
        session_id=state.session_id,
        user_id=state.user_id,
        iteration_flag=iteration_flag_dict,
        budget_flag=budget_flag_dict,
        confirmation_mode=state.confirmation_mode,
        history=serialized_history,
        inputs=state.inputs,
        outputs=state.outputs,
        agent_state=state.agent_state.value,
        resume_state=state.resume_state.value if state.resume_state else None,
        delegate_level=state.delegate_level,
        start_id=state.start_id,
        end_id=state.end_id,
        parent_metrics_snapshot=parent_metrics_dict,
        parent_iteration=state.parent_iteration,
        last_error=state.last_error,
        metrics=metrics_dict,
        strategy=strategy_dict,
        current_fireact_candidate=fireact_candidate_dict,
        current_fireact_action=state.current_fireact_action,
        extra_data=state.extra_data,
        conversation_stats_id=state.conversation_stats.id if state.conversation_stats else None,
    )
```

#### 2. GraphState → State
```python
from openhands.controller.state.control_flags import IterationControlFlag, BudgetControlFlag
from openhands.core.schema import AgentState as AgentStateEnum
from openhands.llm.metrics import Metrics
from openhands.events.serialization.event import event_from_dict

def graph_state_to_state(
    graph_state: AgentGraphState,
    conversation_stats: ConversationStats | None = None
) -> State:
    """Convert AgentGraphState TypedDict back to State dataclass.
    
    Args:
        graph_state: The AgentGraphState dictionary
        conversation_stats: ConversationStats object (not serialized in graph state)
        
    Returns:
        State dataclass instance
    """
    # Deserialize control flags
    iteration_flag_data = graph_state['iteration_flag']
    iteration_flag = IterationControlFlag(
        limit_increase_amount=iteration_flag_data['limit_increase_amount'],
        current_value=iteration_flag_data['current_value'],
        max_value=iteration_flag_data['max_value'],
    )
    
    budget_flag = None
    if graph_state.get('budget_flag'):
        budget_flag_data = graph_state['budget_flag']
        budget_flag = BudgetControlFlag(
            limit_increase_amount=budget_flag_data['limit_increase_amount'],
            current_value=budget_flag_data['current_value'],
            max_value=budget_flag_data['max_value'],
        )
    
    # Deserialize events
    history = [
        event_from_dict(event_dict)
        for event_dict in graph_state.get('history', [])
    ]
    
    # Deserialize metrics
    metrics = Metrics.from_dict(graph_state.get('metrics', {}))
    
    # Deserialize parent metrics
    parent_metrics_snapshot = None
    if graph_state.get('parent_metrics_snapshot'):
        parent_metrics_snapshot = Metrics.from_dict(graph_state['parent_metrics_snapshot'])
    
    # Deserialize strategy
    strategy = None
    if graph_state.get('strategy'):
        strategy_data = graph_state['strategy']
        # TODO: Implement strategy deserialization based on type
        # For now, store as dict
        strategy = strategy_data
    
    # Deserialize FireAct candidate
    current_fireact_candidate = None
    if graph_state.get('current_fireact_candidate'):
        # TODO: Implement proper deserialization
        current_fireact_candidate = graph_state['current_fireact_candidate']
    
    # Convert agent state enum
    agent_state = AgentStateEnum(graph_state['agent_state'])
    resume_state = None
    if graph_state.get('resume_state'):
        resume_state = AgentStateEnum(graph_state['resume_state'])
    
    # Create State object
    state = State(
        session_id=graph_state['session_id'],
        user_id=graph_state.get('user_id'),
        iteration_flag=iteration_flag,
        budget_flag=budget_flag,
        confirmation_mode=graph_state.get('confirmation_mode', False),
        history=history,
        inputs=graph_state.get('inputs', {}),
        outputs=graph_state.get('outputs', {}),
        agent_state=agent_state,
        resume_state=resume_state,
        delegate_level=graph_state.get('delegate_level', 0),
        start_id=graph_state.get('start_id', -1),
        end_id=graph_state.get('end_id', -1),
        parent_metrics_snapshot=parent_metrics_snapshot,
        parent_iteration=graph_state.get('parent_iteration', 100),
        last_error=graph_state.get('last_error', ''),
        metrics=metrics,
        strategy=strategy,
        current_fireact_candidate=current_fireact_candidate,
        current_fireact_action=graph_state.get('current_fireact_action', ''),
        extra_data=graph_state.get('extra_data', {}),
        conversation_stats=conversation_stats,
    )
    
    return state
```

---

### Task 1.3: Write Tests

**File:** `tests/unit/openhands/controller/state/test_state_converters.py`

**Test Cases:**

```python
import pytest
from openhands.controller.state.state import State
from openhands.controller.state.state_converters import (
    state_to_graph_state,
    graph_state_to_state
)
from openhands.controller.state.control_flags import IterationControlFlag, BudgetControlFlag
from openhands.core.schema import AgentState
from openhands.events.action import MessageAction
from openhands.events.observation import NullObservation

class TestStateConverters:
    """Test conversion between State and AgentGraphState."""
    
    def test_empty_state_conversion(self):
        """Test converting an empty state."""
        state = State(session_id="test-123")
        
        graph_state = state_to_graph_state(state)
        
        assert graph_state['session_id'] == "test-123"
        assert graph_state['history'] == []
        assert graph_state['delegate_level'] == 0
        
    def test_full_state_conversion(self):
        """Test converting a state with all fields populated."""
        # Create a full state
        state = State(
            session_id="test-456",
            user_id="user-789",
            iteration_flag=IterationControlFlag(100, 50, 100),
            budget_flag=BudgetControlFlag(10.0, 5.0, 10.0),
            confirmation_mode=True,
            agent_state=AgentState.RUNNING,
            delegate_level=2,
            last_error="Test error",
        )
        
        # Add some events
        state.history.append(MessageAction(content="Test message"))
        state.history.append(NullObservation(content=""))
        
        # Convert to graph state
        graph_state = state_to_graph_state(state)
        
        # Verify all fields
        assert graph_state['session_id'] == "test-456"
        assert graph_state['user_id'] == "user-789"
        assert graph_state['confirmation_mode'] is True
        assert graph_state['agent_state'] == AgentState.RUNNING.value
        assert graph_state['delegate_level'] == 2
        assert graph_state['last_error'] == "Test error"
        assert len(graph_state['history']) == 2
        
    def test_round_trip_conversion(self):
        """Test converting State → GraphState → State preserves data."""
        # Create original state
        original = State(
            session_id="test-round-trip",
            user_id="user-123",
            agent_state=AgentState.RUNNING,
        )
        original.history.append(MessageAction(content="Hello"))
        
        # Convert to graph state and back
        graph_state = state_to_graph_state(original)
        restored = graph_state_to_state(graph_state)
        
        # Verify key fields match
        assert restored.session_id == original.session_id
        assert restored.user_id == original.user_id
        assert restored.agent_state == original.agent_state
        assert len(restored.history) == len(original.history)
        
    def test_control_flags_serialization(self):
        """Test iteration and budget flags are properly serialized."""
        state = State(session_id="test-flags")
        state.iteration_flag = IterationControlFlag(100, 25, 100)
        state.budget_flag = BudgetControlFlag(5.0, 2.5, 5.0)
        
        graph_state = state_to_graph_state(state)
        
        assert graph_state['iteration_flag']['current_value'] == 25
        assert graph_state['budget_flag']['current_value'] == 2.5
        
        restored = graph_state_to_state(graph_state)
        
        assert restored.iteration_flag.current_value == 25
        assert restored.budget_flag.current_value == 2.5
        
    def test_metrics_serialization(self):
        """Test metrics are properly serialized."""
        from openhands.llm.metrics import Metrics
        
        state = State(session_id="test-metrics")
        state.metrics = Metrics()
        state.metrics.accumulated_cost = 1.50
        state.metrics.costs = [0.50, 1.00]
        
        graph_state = state_to_graph_state(state)
        restored = graph_state_to_state(graph_state)
        
        assert restored.metrics.accumulated_cost == 1.50
        assert len(restored.metrics.costs) == 2
        
    def test_event_history_serialization(self):
        """Test event history is properly serialized."""
        from openhands.events.action import CmdRunAction
        from openhands.events.observation import CmdOutputObservation
        
        state = State(session_id="test-events")
        
        # Add various event types
        action = CmdRunAction(command="ls -la")
        state.history.append(action)
        
        obs = CmdOutputObservation(content="file1.txt\nfile2.txt", command_id=1)
        state.history.append(obs)
        
        graph_state = state_to_graph_state(state)
        restored = graph_state_to_state(graph_state)
        
        assert len(restored.history) == 2
        assert isinstance(restored.history[0], CmdRunAction)
        assert isinstance(restored.history[1], CmdOutputObservation)
        assert restored.history[0].command == "ls -la"
```

---

### Task 1.4: Documentation

**File:** `openhands/controller/state/README.md`

Create comprehensive documentation explaining:
1. Why we need TypedDict for LangGraph
2. How the conversion works
3. What fields map where
4. How to extend the schema
5. Performance considerations

---

## 🧪 Testing Strategy

### Unit Tests
- Test each conversion function independently
- Test with minimal state
- Test with fully populated state
- Test round-trip conversions
- Test error cases (missing fields, invalid data)

### Integration Tests
- Test with real State objects from existing sessions
- Test serialization/deserialization with pickle
- Test with StateTracker save/load

### Performance Tests
- Benchmark conversion overhead
- Test with large event histories (1000+ events)
- Memory usage comparison

---

## ✅ Definition of Done

Phase 1 is complete when:

- [ ] `langgraph_state.py` created with complete TypedDict
- [ ] `state_converters.py` with bidirectional conversion
- [ ] All unit tests passing (>95% coverage)
- [ ] Integration tests passing
- [ ] Documentation complete
- [ ] Code review approved
- [ ] No performance regression (conversions <10ms)

---

## 🚀 Getting Started

### Step 1: Set up branch
```bash
cd /Users/manichand/agentic-ai-mani/opendevin
git checkout -b aaiw-43-phase1-state-schema
```

### Step 2: Create directory structure
```bash
mkdir -p openhands/controller/state
touch openhands/controller/state/langgraph_state.py
touch openhands/controller/state/state_converters.py
touch openhands/controller/state/README.md
```

### Step 3: Create test structure
```bash
mkdir -p tests/unit/openhands/controller/state
touch tests/unit/openhands/controller/state/test_state_converters.py
touch tests/unit/openhands/controller/state/test_langgraph_state.py
```

### Step 4: Install dependencies (if needed)
```bash
poetry add langgraph langchain-core
```

### Step 5: Start implementation
Begin with `langgraph_state.py` following the structure above.

---

## 💡 Tips & Best Practices

1. **Keep it Simple:** Start with basic field mapping, add complexity later
2. **Test Early:** Write tests as you implement conversion functions
3. **Handle Nulls:** Many fields can be None, handle gracefully
4. **Preserve Types:** Ensure type safety throughout conversions
5. **Document Decisions:** Add comments explaining non-obvious conversions
6. **Version Control:** Commit frequently with clear messages

---

## 🐛 Common Pitfalls to Avoid

1. **Don't lose data:** Ensure all State fields are represented
2. **Don't break pickle:** State objects are pickled for persistence
3. **Don't assume order:** Event history order is critical
4. **Don't forget validation:** Validate data after deserialization
5. **Don't ignore performance:** Large event histories need efficient handling

---

## 📞 Need Help?

- Review existing LangGraph examples in `openhands/controller/langgraph_poc/`
- Check LangGraph docs: https://langchain-ai.github.io/langgraph/
- Ask questions in team chat
- Reference similar conversions in codebase

---

**Ready to start? Begin with Task 1.1!** 🚀
