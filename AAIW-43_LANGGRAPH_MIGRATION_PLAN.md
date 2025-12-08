# AAIW-43: Replace agent_controller.py with LangGraph StateGraph

**Status:** In Progress  
**Created:** December 8, 2025  
**Scope:** Full replacement of the ReAct loop in `agent_controller.py` with LangGraph StateGraph

---

## 🎯 Objective

Migrate the existing imperative ReAct loop in `agent_controller.py` to a declarative LangGraph StateGraph-based architecture while maintaining backward compatibility and all existing functionality.

## 📋 Current Architecture Analysis

### Current agent_controller.py Structure

**Core Components:**
1. **AgentController Class** (~1840 lines)
   - Main control loop with ReAct pattern
   - Event-driven architecture via EventStream
   - State management via State object
   - Multi-agent delegation support
   - Reflection & FireAct modules integration
   - Trajectory logging
   - Security analysis
   - Confirmation mode
   - Loop detection & recovery

2. **Key Methods:**
   - `__init__()` - Initialization with multiple integrations
   - `step()` / `_step()` - Main ReAct loop execution
   - `on_event()` / `_on_event()` - Event handling
   - `_handle_action()` - Action processing
   - `_handle_observation()` - Observation processing
   - `set_agent_state_to()` - State transitions
   - `start_delegate()` / `end_delegate()` - Multi-agent orchestration
   - `_react_to_exception()` - Error handling with reflection/FireAct
   - Security, trajectory logging, confirmation handlers

3. **State Management (openhands/controller/state/state.py):**
   ```python
   @dataclass
   class State:
       session_id: str
       user_id: str | None
       iteration_flag: IterationControlFlag
       conversation_stats: ConversationStats | None
       budget_flag: BudgetControlFlag | None
       confirmation_mode: bool
       history: list[Event]
       inputs: dict
       outputs: dict
       agent_state: AgentState
       delegate_level: int
       start_id: int
       end_id: int
       parent_metrics_snapshot: Metrics | None
       parent_iteration: int
       extra_data: dict[str, Any]
       last_error: str
       metrics: Metrics
       strategy: Any  # Reflection strategy
       current_fireact_candidate: Any
       current_fireact_action: str
   ```

4. **Integration Points:**
   - EventStream (event pub/sub)
   - StateTracker (state persistence)
   - StuckDetector / EnhancedStuckDetector
   - ReflectionModule
   - FireActModule
   - TrajectoryLogger
   - SecurityAnalyzer
   - ConversationStats
   - ReplayManager

### Current Control Flow

```
User Message → on_event() → should_step() → _step()
                                               ↓
                                         Check state
                                               ↓
                                    Check pending action
                                               ↓
                                      Log trajectory
                                               ↓
                                   Stuck detection
                                               ↓
                                  Control flag checks
                                               ↓
                                    agent.step() ← ReAct loop
                                               ↓
                                      Get Action
                                               ↓
                                   Security check
                                               ↓
                                 Confirmation check
                                               ↓
                                   Add to stream
                                               ↓
                              Wait for Observation
                                               ↓
                            _handle_observation()
                                               ↓
                                    Update state
                                               ↓
                                  Loop continues
```

---

## 🏗️ Target Architecture: LangGraph StateGraph

### Design Principles

1. **Backward Compatibility**: Existing interfaces must work unchanged
2. **Gradual Migration**: Support both old and new patterns during transition
3. **Feature Parity**: All current features must be preserved
4. **Event System Integration**: Continue using EventStream
5. **State Persistence**: Maintain current state serialization

### Proposed StateGraph Design

```python
# New state schema (TypedDict + Annotated)
from typing import Annotated, TypedDict
from langgraph.graph.message import add_messages

class AgentGraphState(TypedDict):
    """LangGraph state schema for agent controller."""
    
    # Core execution state
    session_id: str
    agent_state: AgentState
    iteration: int
    
    # Message/Event history (with reducer)
    events: Annotated[list[Event], add_messages]
    
    # Pending execution
    pending_action: Action | None
    last_observation: Observation | None
    
    # Control flags
    confirmation_mode: bool
    stuck_detected: bool
    budget_exceeded: bool
    max_iterations_reached: bool
    
    # Multi-agent
    delegate_level: int
    delegate_controller: AgentController | None
    
    # Integrations
    reflection_needed: bool
    fireact_exploration_needed: bool
    security_risk_detected: bool
    
    # Error handling
    last_error: str | None
    recovery_attempted: bool
    
    # Outputs
    task_outputs: dict
    completion_reason: str | None
```

### Graph Node Structure

```
                    START
                      ↓
              ┌──────────────┐
              │ initialization│
              └──────┬────────┘
                     ↓
              ┌──────────────┐
              │  check_state  │ ← Main routing node
              └──────┬────────┘
                     ↓
         ┌───────────┴────────────┐
         ↓                         ↓
    ┌─────────┐            ┌─────────────┐
    │delegate?│            │handle_event │
    └────┬────┘            └──────┬──────┘
         ↓                         ↓
    ┌─────────┐            ┌─────────────┐
    │delegate │            │pre_step     │
    │_handler │            │_checks      │
    └────┬────┘            └──────┬──────┘
         │                         ↓
         │                  ┌─────────────┐
         │                  │agent_step   │ ← Call agent.step()
         │                  └──────┬──────┘
         │                         ↓
         │                  ┌─────────────┐
         │                  │post_action  │
         │                  │_processing  │
         │                  └──────┬──────┘
         │                         ↓
         │                  ┌─────────────┐
         │                  │security_    │
         │                  │check        │
         │                  └──────┬──────┘
         │                         ↓
         │                  ┌─────────────┐
         │                  │confirmation │
         │                  │_check       │
         │                  └──────┬──────┘
         │                         ↓
         │                  ┌─────────────┐
         │                  │emit_action  │
         │                  └──────┬──────┘
         │                         ↓
         │                  ┌─────────────┐
         │                  │wait_obs     │
         │                  └──────┬──────┘
         │                         ↓
         │                  ┌─────────────┐
         │                  │handle_obs   │
         │                  └──────┬──────┘
         │                         ↓
         └─────────────────────────┤
                                   ↓
                          ┌────────────────┐
                          │error_handler   │
                          └────────┬────────┘
                                   ↓
                          ┌────────────────┐
                          │should_continue │ ← Conditional routing
                          └────────┬────────┘
                                   ↓
                    ┌──────────────┼──────────────┐
                    ↓              ↓               ↓
            ┌──────────┐   ┌──────────┐    ┌──────────┐
            │reflection│   │  retry   │    │   END    │
            └────┬─────┘   └────┬─────┘    └──────────┘
                 │               │
                 └───────┬───────┘
                         ↓
                  ┌─────────────┐
                  │check_state  │ (loop back)
                  └─────────────┘
```

### Node Definitions

1. **initialization**
   - Load state from StateTracker
   - Initialize modules (reflection, fireact, trajectory)
   - Set up event stream subscriptions
   - Return initial graph state

2. **check_state**
   - Route based on agent_state
   - Check for delegate
   - Check for pending actions
   - Determine next node

3. **delegate_handler**
   - Forward events to delegate
   - Check delegate completion
   - Handle delegate results
   - Return to parent

4. **handle_event**
   - Process incoming event
   - Update state history
   - Determine if step needed

5. **pre_step_checks**
   - Stuck detection
   - Budget checks
   - Iteration limit checks
   - Log trajectory step

6. **agent_step**
   - Call `agent.step(state)`
   - Handle replay mode
   - Catch LLM errors
   - Return action

7. **post_action_processing**
   - Process action type
   - Handle special actions (delegate, finish, reject)
   - Update state

8. **security_check**
   - Run security analyzer if available
   - Set security risk level
   - Log security decisions

9. **confirmation_check**
   - Check if confirmation needed
   - Set confirmation state
   - Update agent_state if needed

10. **emit_action**
    - Add action to event stream
    - Set pending_action
    - Log action

11. **wait_obs**
    - Check for observation
    - Timeout handling
    - Return when observation received

12. **handle_obs**
    - Process observation
    - Update metrics
    - Clear pending_action
    - Log observation

13. **error_handler**
    - Catch exceptions
    - Run reflection if enabled
    - Run FireAct exploration if enabled
    - Determine recovery strategy

14. **should_continue**
    - Check completion conditions
    - Check error conditions
    - Route to next node or END

15. **reflection**
    - Run reflection module
    - Generate reflection observation
    - Update strategy

16. **retry**
    - Retry after error
    - Apply recovery strategy
    - Loop back to check_state

---

## 🔄 Migration Strategy

### Phase 1: State Schema Migration (Week 1)

**Goal:** Convert `State` dataclass to TypedDict + Annotated

**Files:**
- `openhands/controller/state/langgraph_state.py` (new)

**Tasks:**
1. Create `AgentGraphState` TypedDict with all fields from current `State`
2. Add reducer functions for list fields (events, etc.)
3. Create conversion utilities:
   ```python
   def state_to_graph_state(state: State) -> AgentGraphState:
       """Convert old State to new AgentGraphState"""
       
   def graph_state_to_state(graph_state: AgentGraphState) -> State:
       """Convert new AgentGraphState to old State"""
   ```

**Deliverables:**
- [ ] `langgraph_state.py` with complete TypedDict definition
- [ ] Conversion utilities
- [ ] Unit tests for conversions
- [ ] Documentation

### Phase 2: Node Implementation (Week 2-3)

**Goal:** Implement all graph nodes as standalone functions

**Files:**
- `openhands/controller/graph/nodes/__init__.py` (new)
- `openhands/controller/graph/nodes/initialization.py` (new)
- `openhands/controller/graph/nodes/routing.py` (new)
- `openhands/controller/graph/nodes/execution.py` (new)
- `openhands/controller/graph/nodes/error_handling.py` (new)

**Tasks:**
1. Extract logic from `AgentController` methods into node functions
2. Each node signature: `async def node_name(state: AgentGraphState, context: NodeContext) -> AgentGraphState`
3. Nodes to implement:
   - ✅ initialization
   - ✅ check_state
   - ✅ delegate_handler
   - ✅ handle_event
   - ✅ pre_step_checks
   - ✅ agent_step
   - ✅ post_action_processing
   - ✅ security_check
   - ✅ confirmation_check
   - ✅ emit_action
   - ✅ handle_obs
   - ✅ error_handler
   - ✅ reflection
   - ✅ should_continue (conditional edge function)

**Deliverables:**
- [ ] All node functions implemented
- [ ] Node unit tests
- [ ] Node documentation

### Phase 3: Graph Construction (Week 3)

**Goal:** Build the StateGraph

**Files:**
- `openhands/controller/graph/builder.py` (new)
- `openhands/controller/graph/__init__.py` (new)

**Tasks:**
1. Create `build_agent_graph()` function
2. Add all nodes to StateGraph
3. Define edges and conditional routing
4. Compile graph
5. Add visualization support

**Code:**
```python
from langgraph.graph import StateGraph, END
from openhands.controller.graph.nodes import *
from openhands.controller.state.langgraph_state import AgentGraphState

def build_agent_graph(
    agent: Agent,
    event_stream: EventStream,
    state_tracker: StateTracker,
    **kwargs
) -> CompiledGraph:
    """Build the agent controller StateGraph."""
    
    # Create context object with dependencies
    context = NodeContext(
        agent=agent,
        event_stream=event_stream,
        state_tracker=state_tracker,
        **kwargs
    )
    
    # Build graph
    workflow = StateGraph(AgentGraphState)
    
    # Add nodes
    workflow.add_node("initialization", lambda s: initialization(s, context))
    workflow.add_node("check_state", lambda s: check_state(s, context))
    workflow.add_node("delegate_handler", lambda s: delegate_handler(s, context))
    # ... add all other nodes
    
    # Set entry point
    workflow.set_entry_point("initialization")
    
    # Add conditional routing
    workflow.add_conditional_edges(
        "check_state",
        lambda s: route_from_check_state(s, context),
        {
            "delegate": "delegate_handler",
            "handle_event": "handle_event",
            "end": END,
            "error": "error_handler"
        }
    )
    
    # Add more edges...
    
    # Compile
    return workflow.compile()
```

**Deliverables:**
- [ ] `builder.py` with complete graph construction
- [ ] Graph visualization export
- [ ] Integration tests

### Phase 4: Controller Integration (Week 4)

**Goal:** Create new LangGraphAgentController

**Files:**
- `openhands/controller/langgraph_agent_controller.py` (new)

**Tasks:**
1. Create `LangGraphAgentController` class extending base interfaces
2. Maintain same public API as `AgentController`
3. Internally use compiled StateGraph
4. Bridge event system with graph execution

**Code:**
```python
from openhands.controller.graph.builder import build_agent_graph

class LangGraphAgentController:
    """AgentController using LangGraph StateGraph for execution."""
    
    def __init__(self, agent, event_stream, **kwargs):
        self.agent = agent
        self.event_stream = event_stream
        # ... initialize all components
        
        # Build the graph
        self.graph = build_agent_graph(
            agent=agent,
            event_stream=event_stream,
            state_tracker=self.state_tracker,
            **kwargs
        )
        
        # Initialize state
        self.graph_state = self._initialize_graph_state()
        
    def step(self) -> None:
        """Execute one step using the graph."""
        # Convert to async
        asyncio.create_task(self._step())
        
    async def _step(self) -> None:
        """Execute graph step."""
        try:
            # Run one iteration of the graph
            result = await self.graph.ainvoke(
                self.graph_state,
                config={"recursion_limit": 1}
            )
            self.graph_state = result
        except Exception as e:
            # Handle errors
            await self._react_to_exception(e)
    
    def on_event(self, event: Event) -> None:
        """Handle incoming events."""
        # Update graph state with event
        self.graph_state["events"].append(event)
        
        # Determine if should step
        if self.should_step(event):
            self.step()
    
    # Implement all other AgentController methods...
```

**Deliverables:**
- [ ] Complete `LangGraphAgentController` implementation
- [ ] Backward compatibility tests
- [ ] Feature parity validation

### Phase 5: Testing & Validation (Week 5)

**Goal:** Ensure feature parity and stability

**Tests:**
1. **Unit Tests**
   - All node functions
   - State conversions
   - Graph routing logic

2. **Integration Tests**
   - Basic task execution
   - Multi-agent delegation
   - Error handling with reflection
   - FireAct exploration
   - Confirmation mode
   - Security analysis
   - Trajectory logging

3. **Regression Tests**
   - Run existing test suite
   - Compare outputs with old controller
   - Performance benchmarking

**Deliverables:**
- [ ] 100% test coverage for new code
- [ ] All existing tests passing
- [ ] Performance report

### Phase 6: Feature Flag Rollout (Week 6)

**Goal:** Safe production deployment

**Implementation:**
1. Add feature flag in config:
   ```python
   # openhands/core/config.py
   class AgentConfig:
       use_langgraph_controller: bool = False  # Default off
   ```

2. Controller factory:
   ```python
   # openhands/controller/__init__.py
   def create_controller(agent, config, **kwargs):
       if config.agent_config.use_langgraph_controller:
           from openhands.controller.langgraph_agent_controller import (
               LangGraphAgentController
           )
           return LangGraphAgentController(agent, **kwargs)
       else:
           from openhands.controller.agent_controller import AgentController
           return AgentController(agent, **kwargs)
   ```

3. Gradual rollout:
   - Week 1: Internal testing only
   - Week 2: 10% of traffic
   - Week 3: 50% of traffic
   - Week 4: 100% of traffic
   - Week 5: Remove old controller

**Deliverables:**
- [ ] Feature flag implementation
- [ ] Monitoring dashboard
- [ ] Rollback procedure
- [ ] Migration guide

---

## 📊 Success Metrics

1. **Functional:**
   - ✅ All existing tests pass
   - ✅ Feature parity achieved
   - ✅ No regression in existing functionality

2. **Performance:**
   - ⚡ Latency: Within 5% of current implementation
   - 📈 Memory: No significant increase
   - 🔄 Throughput: Maintain or improve

3. **Code Quality:**
   - 📝 100% type hints
   - 🧪 >90% test coverage
   - 📚 Complete documentation
   - 🎯 Reduced complexity (cyclomatic)

4. **Maintainability:**
   - 🔧 Easier to add new nodes
   - 🐛 Clearer error traces
   - 📊 Better observability (LangSmith integration)
   - 🎨 Visualization support

---

## 🚧 Risk Mitigation

### Risk 1: Breaking Changes
**Mitigation:**
- Feature flag for gradual rollout
- Comprehensive test suite
- Parallel running during transition

### Risk 2: Performance Regression
**Mitigation:**
- Benchmark suite
- Load testing
- Profiling before/after

### Risk 3: Complex Debugging
**Mitigation:**
- LangSmith integration for graph visualization
- Detailed logging at each node
- Graph execution replay

### Risk 4: State Serialization Issues
**Mitigation:**
- Careful conversion utilities
- Version migration support
- Fallback to old format

---

## 🔗 Dependencies

### Required Packages
```toml
[tool.poetry.dependencies]
langgraph = "^0.2.0"
langchain-core = "^0.3.0"
```

### Internal Dependencies
- `openhands.controller.agent`
- `openhands.controller.state.state`
- `openhands.events`
- `openhands.reflection`
- `openhands.fireact`
- `openhands.logging.trajectory_logger`
- `openhands.security.analyzer`

---

## 📚 Documentation Updates

1. **Architecture Documentation**
   - Update ARCHITECTURE.md with LangGraph integration
   - Add graph visualization diagrams
   - Document node responsibilities

2. **Developer Guide**
   - How to add new nodes
   - How to modify routing logic
   - Debugging graph execution

3. **Migration Guide**
   - For users: Feature flag usage
   - For developers: Extending the controller
   - Breaking changes (if any)

---

## 🎯 Next Steps

1. **Immediate (This Week):**
   - [ ] Review and approve this plan
   - [ ] Set up development branch
   - [ ] Create Phase 1 tickets

2. **Short-term (Week 1-2):**
   - [ ] Implement Phase 1: State Schema
   - [ ] Begin Phase 2: Node Implementation

3. **Medium-term (Week 3-4):**
   - [ ] Complete Phase 2 & 3
   - [ ] Begin Phase 4: Controller Integration

4. **Long-term (Week 5-6):**
   - [ ] Testing & Validation
   - [ ] Feature flag rollout

---

## 📝 Open Questions

1. **State Persistence:**
   - How to handle pickle serialization with TypedDict?
   - Do we need custom serializers?

2. **Backward Compatibility:**
   - Should we support loading old State objects?
   - Migration path for existing sessions?

3. **Performance:**
   - Is there overhead from LangGraph execution?
   - Should we optimize hot paths?

4. **Observability:**
   - Do we want LangSmith integration from day 1?
   - Custom telemetry for graph execution?

5. **Multi-Agent:**
   - Should delegates also use LangGraph?
   - How to share graph instances?

---

## 🤝 Collaboration

**Team Assignments:**
- **Phase 1-2:** Backend team
- **Phase 3:** Architecture + Backend
- **Phase 4:** Full team review
- **Phase 5:** QA + Backend
- **Phase 6:** DevOps + Backend

**Reviews:**
- Architecture review after Phase 3
- Code review for all phases
- Security review before Phase 6

---

## 📊 Timeline Summary

| Phase | Duration | Deliverables |
|-------|----------|--------------|
| Phase 1: State Schema | Week 1 | TypedDict, converters, tests |
| Phase 2: Nodes | Week 2-3 | All node implementations |
| Phase 3: Graph | Week 3 | Compiled StateGraph |
| Phase 4: Controller | Week 4 | LangGraphAgentController |
| Phase 5: Testing | Week 5 | Full test suite |
| Phase 6: Rollout | Week 6 | Production deployment |

**Total Estimated Time:** 6 weeks

---

## 🎉 Expected Benefits

1. **Better Code Organization:** Clear separation of concerns via nodes
2. **Easier Testing:** Each node is independently testable
3. **Enhanced Observability:** Built-in graph visualization and tracing
4. **Improved Maintainability:** Declarative graph structure vs. imperative loops
5. **Flexibility:** Easy to add new nodes and routing logic
6. **Debugging:** Clear execution path and state snapshots
7. **Performance:** Potential for parallel node execution in future
8. **Standards:** Aligns with industry best practices (LangChain ecosystem)

---

**Implementation Owner:** TBD  
**Architecture Review:** Required  
**Security Review:** Required  
**Sign-off Required:** Tech Lead, Product Owner
