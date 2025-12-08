# AAIW-43: Visual Guide - LangGraph Migration

## 🎨 Architecture Comparison

### Before: Imperative ReAct Loop

```
┌─────────────────────────────────────────────────────────────────┐
│                     AgentController                              │
│                                                                  │
│  def _step():                                                    │
│    ┌────────────────────────────────────────────────────────┐  │
│    │  1. if agent_state != RUNNING: return                   │  │
│    │  2. if pending_action: return                           │  │
│    │  3. log_trajectory()                                    │  │
│    │  4. if stuck_detected(): raise error                    │  │
│    │  5. run_control_flags()                                 │  │
│    │  6. action = agent.step(state)  ← ReAct loop           │  │
│    │  7. if context_exceeded: request_condensation()         │  │
│    │  8. if confirmation_mode: check_security()              │  │
│    │  9. if high_risk: set_confirmation_state()              │  │
│    │  10. event_stream.add_event(action)                     │  │
│    │  11. _pending_action = action                           │  │
│    │  12. wait_for_observation()                             │  │
│    │  13. handle_observation()                               │  │
│    │  14. update_metrics()                                   │  │
│    │  15. if error: reflect_or_explore()                     │  │
│    │  16. if finished: return                                │  │
│    │  17. else: goto step 1                                  │  │
│    └────────────────────────────────────────────────────────┘  │
│                                                                  │
│  Problems:                                                       │
│  ❌ Monolithic function (hard to test individual steps)         │
│  ❌ Complex error handling interleaved                          │
│  ❌ No execution visibility                                     │
│  ❌ Tight coupling between steps                                │
│  ❌ Difficult to extend                                         │
└─────────────────────────────────────────────────────────────────┘
```

### After: Declarative LangGraph StateGraph

```
┌─────────────────────────────────────────────────────────────────┐
│                  LangGraphAgentController                        │
│                                                                  │
│  self.graph = StateGraph(AgentGraphState)                       │
│                                                                  │
│  Nodes (Functions):                                             │
│  ┌────────────────┐ ┌────────────────┐ ┌────────────────┐     │
│  │initialization │ │  check_state   │ │pre_step_checks │     │
│  └────────────────┘ └────────────────┘ └────────────────┘     │
│  ┌────────────────┐ ┌────────────────┐ ┌────────────────┐     │
│  │  agent_step    │ │security_check  │ │confirm_check   │     │
│  └────────────────┘ └────────────────┘ └────────────────┘     │
│  ┌────────────────┐ ┌────────────────┐ ┌────────────────┐     │
│  │  emit_action   │ │   handle_obs   │ │ error_handler  │     │
│  └────────────────┘ └────────────────┘ └────────────────┘     │
│                                                                  │
│  Graph Flow:                                                     │
│     START → init → check → pre_check → agent_step               │
│                      ↑                      ↓                    │
│                      │                  security                 │
│                      │                      ↓                    │
│                      │                  confirm                  │
│                      │                      ↓                    │
│                      │                    emit                   │
│                      │                      ↓                    │
│                      │                  wait_obs                 │
│                      │                      ↓                    │
│                      │                 handle_obs                │
│                      │                      ↓                    │
│                      └──────────[continue?]─┘                    │
│                                    ↓                             │
│                                   END                            │
│                                                                  │
│  Benefits:                                                       │
│  ✅ Each node independently testable                            │
│  ✅ Clear execution visualization                               │
│  ✅ Built-in observability (LangSmith)                          │
│  ✅ Easy to add/modify nodes                                    │
│  ✅ Better error isolation                                      │
└─────────────────────────────────────────────────────────────────┘
```

---

## 🗺️ Complete Graph Flow Diagram

```
                              ┌─────────────┐
                              │    START    │
                              └──────┬──────┘
                                     │
                                     ▼
                          ┌──────────────────┐
                          │  initialization  │
                          │                  │
                          │ • Load state     │
                          │ • Init modules   │
                          │ • Subscribe      │
                          └────────┬─────────┘
                                   │
                                   ▼
                          ┌──────────────────┐
                    ┌────▶│   check_state    │◀────┐
                    │     │                  │     │
                    │     │ Routing logic:   │     │
                    │     │ • Delegate?      │     │
                    │     │ • Error?         │     │
                    │     │ • Finished?      │     │
                    │     │ • Need step?     │     │
                    │     └────┬─┬─┬─┬───────┘     │
                    │          │ │ │ │             │
         ┌──────────┼──────────┘ │ │ └──────┐      │
         │          │            │ │        │      │
         ▼          ▼            ▼ ▼        ▼      │
    ┌────────┐  ┌────────┐  ┌─────────┐  ┌────┐  │
    │delegate│  │ error  │  │pre_step │  │END │  │
    │handler │  │handler │  │ checks  │  └────┘  │
    └───┬────┘  └───┬────┘  └────┬────┘          │
        │           │             │               │
        │           │             ▼               │
        │           │      ┌─────────────┐        │
        │           │      │ agent_step  │        │
        │           │      │             │        │
        │           │      │agent.step() │        │
        │           │      └──────┬──────┘        │
        │           │             │               │
        │           │             ▼               │
        │           │      ┌─────────────┐        │
        │           │      │post_action  │        │
        │           │      │ processing  │        │
        │           │      └──────┬──────┘        │
        │           │             │               │
        │           │             ▼               │
        │           │      ┌─────────────┐        │
        │           │      │  security   │        │
        │           │      │   check     │        │
        │           │      └──────┬──────┘        │
        │           │             │               │
        │           │             ▼               │
        │           │      ┌─────────────┐        │
        │           │      │confirmation │        │
        │           │      │   check     │        │
        │           │      └──────┬──────┘        │
        │           │             │               │
        │           │             ▼               │
        │           │      ┌─────────────┐        │
        │           │      │emit_action  │        │
        │           │      └──────┬──────┘        │
        │           │             │               │
        │           │             ▼               │
        │           │      ┌─────────────┐        │
        │           │      │  wait_obs   │        │
        │           │      └──────┬──────┘        │
        │           │             │               │
        │           │             ▼               │
        │           │      ┌─────────────┐        │
        │           │      │ handle_obs  │        │
        │           │      └──────┬──────┘        │
        │           │             │               │
        │           │             ▼               │
        │           │      ┌─────────────┐        │
        │           │      │  should     │        │
        │           │      │ continue?   │        │
        │           │      └──┬───────┬──┘        │
        │           │         │       │           │
        │           │    yes  │       │ no        │
        │           │         │       └──────────▶END
        │           │         │                   
        │           │         └───────────────────┘
        │           │
        │           ▼
        │    ┌─────────────┐
        │    │ reflection  │
        │    │     or      │
        │    │  fireact    │
        │    │exploration  │
        │    └──────┬──────┘
        │           │
        └───────────┴───────────────────────────────┘
```

---

## 📦 State Transformation Flow

### State Dataclass → TypedDict Conversion

```
┌─────────────────────────────────────────────────────────────┐
│                    State (Dataclass)                        │
│                                                             │
│  @dataclass                                                 │
│  class State:                                               │
│    session_id: str                                          │
│    user_id: str | None                                      │
│    iteration_flag: IterationControlFlag  ◄─── Complex obj  │
│    budget_flag: BudgetControlFlag | None ◄─── Complex obj  │
│    history: list[Event]                  ◄─── Complex list │
│    agent_state: AgentState               ◄─── Enum         │
│    metrics: Metrics                      ◄─── Complex obj  │
│    ...                                                      │
│                                                             │
│  Problems for LangGraph:                                    │
│  ❌ Not serializable out of the box                        │
│  ❌ No built-in reducers for lists                         │
│  ❌ Complex nested objects                                 │
└─────────────────────────────────────────────────────────────┘
                             │
                             │ state_to_graph_state()
                             ▼
┌─────────────────────────────────────────────────────────────┐
│               AgentGraphState (TypedDict)                   │
│                                                             │
│  class AgentGraphState(TypedDict):                          │
│    session_id: str                                          │
│    user_id: str | None                                      │
│    iteration_flag: dict          ◄─── Serialized           │
│    budget_flag: dict | None      ◄─── Serialized           │
│    events: Annotated[            ◄─── With reducer!        │
│      list[dict],                                            │
│      add_messages                                           │
│    ]                                                        │
│    agent_state: str              ◄─── Enum value           │
│    metrics: dict                 ◄─── Serialized           │
│    ...                                                      │
│                                                             │
│  Benefits for LangGraph:                                    │
│  ✅ Fully serializable                                     │
│  ✅ Built-in list reducers                                 │
│  ✅ Simple types only                                      │
└─────────────────────────────────────────────────────────────┘
                             │
                             │ Used by StateGraph
                             ▼
┌─────────────────────────────────────────────────────────────┐
│                      StateGraph                             │
│                                                             │
│  workflow = StateGraph(AgentGraphState)                     │
│                                                             │
│  • Automatically handles state updates                      │
│  • Applies reducers to merge node outputs                   │
│  • Provides checkpointing                                   │
│  • Enables visualization                                    │
│  • Supports LangSmith tracing                               │
└─────────────────────────────────────────────────────────────┘
```

---

## 🔄 Node Execution Flow

### Example: Single Step Execution

```
User sends message: "Create hello.py"
          │
          ▼
    ┌──────────────────┐
    │  check_state     │  ◄─ Current state: agent_state="RUNNING"
    └────────┬─────────┘     No pending action, no delegate
             │
             │ Routes to "pre_step_checks"
             ▼
    ┌──────────────────┐
    │ pre_step_checks  │  ◄─ Checks:
    │                  │     ✅ State is RUNNING
    │ • Check stuck    │     ✅ Not stuck
    │ • Check budget   │     ✅ Budget OK
    │ • Check iter     │     ✅ Iterations OK
    │ • Log trajectory │     ✅ Logged
    └────────┬─────────┘
             │
             │ All checks pass
             ▼
    ┌──────────────────┐
    │   agent_step     │  ◄─ Calls agent.step(state)
    │                  │     Agent uses ReAct to decide
    │  action =        │     Returns: CmdRunAction("touch hello.py")
    │  agent.step()    │
    └────────┬─────────┘
             │
             │ Got action
             ▼
    ┌──────────────────┐
    │  post_action     │  ◄─ Action type: CmdRunAction
    │  processing      │     Not special (delegate/finish/reject)
    └────────┬─────────┘     Continue to security check
             │
             ▼
    ┌──────────────────┐
    │ security_check   │  ◄─ Analyze action
    │                  │     Result: MEDIUM risk
    │  analyzer.risk() │     (file creation is safe)
    └────────┬─────────┘
             │
             │ Risk assessed
             ▼
    ┌──────────────────┐
    │confirmation_check│  ◄─ confirmation_mode=False
    └────────┬─────────┘     No confirmation needed
             │
             ▼
    ┌──────────────────┐
    │  emit_action     │  ◄─ Add to event stream
    │                  │     Set pending_action
    │  event_stream    │     Increment iteration
    │  .add_event()    │     Log to trajectory
    └────────┬─────────┘
             │
             │ Action emitted
             ▼
    ┌──────────────────┐
    │   wait_obs       │  ◄─ Wait for runtime to execute
    └────────┬─────────┘     Block until observation received
             │
             │ Got observation
             ▼
    ┌──────────────────┐
    │  handle_obs      │  ◄─ Observation: CmdOutputObservation
    │                  │     exit_code=0, content=""
    │  Clear pending   │     Clear pending_action
    │  Update metrics  │     Update metrics
    │  Log trajectory  │     Log to trajectory
    └────────┬─────────┘
             │
             │ Observation processed
             ▼
    ┌──────────────────┐
    │ should_continue  │  ◄─ Check: agent_state="RUNNING"
    │                  │     No error, not finished
    └────────┬─────────┘     Decision: CONTINUE
             │
             │ Loop back
             ▼
    ┌──────────────────┐
    │  check_state     │  ◄─ Ready for next iteration
    └──────────────────┘
```

---

## 🧩 Phase 1: State Conversion

### Fields Mapping

```
State (Dataclass)                    AgentGraphState (TypedDict)
══════════════════                  ═════════════════════════════
session_id: str              →      session_id: str
user_id: str | None          →      user_id: str | None

iteration_flag:              →      iteration_flag: dict
  IterationControlFlag                {
    limit_increase_amount               "limit_increase_amount": int,
    current_value                       "current_value": int,
    max_value                           "max_value": int
                                      }

budget_flag:                 →      budget_flag: dict | None
  BudgetControlFlag | None            (same structure as above)

history: list[Event]         →      events: Annotated[
                                      list[dict],
                                      add_messages
                                    ]
                                    (Events serialized to dicts)

agent_state: AgentState      →      agent_state: str
  (Enum)                              (Enum.value)

metrics: Metrics             →      metrics: dict
  (Complex object)                    {
                                       "accumulated_cost": float,
                                       "costs": list[float],
                                       ...
                                     }

strategy: Strategy | None    →      strategy: dict | None
  (Complex object)                    (Serialized)

confirmation_mode: bool      →      confirmation_mode: bool
delegate_level: int          →      delegate_level: int
inputs: dict                 →      task_inputs: dict
outputs: dict                →      task_outputs: dict
last_error: str              →      last_error: str | None
...                          →      ...
```

### Conversion Functions

```python
# Direction 1: State → GraphState
graph_state = state_to_graph_state(state)
  ↓
• Serialize all complex objects to dicts
• Convert enums to string values
• Flatten nested structures
• Apply default values for missing fields

# Direction 2: GraphState → State
state = graph_state_to_state(graph_state, conversation_stats)
  ↓
• Deserialize dicts back to objects
• Convert string values back to enums
• Reconstruct nested structures
• Restore references (like conversation_stats)
```

---

## 📈 Migration Phases Visualization

```
Week 1          Week 2-3        Week 3          Week 4          Week 5          Week 6
═════════       ═══════════     ═════════       ═════════       ═════════       ═════════

┌─────────┐     ┌─────────┐     ┌─────────┐     ┌─────────┐     ┌─────────┐     ┌─────────┐
│ Phase 1 │     │ Phase 2 │     │ Phase 3 │     │ Phase 4 │     │ Phase 5 │     │ Phase 6 │
│         │     │         │     │         │     │         │     │         │     │         │
│ State   │────▶│  Nodes  │────▶│  Graph  │────▶│ Control │────▶│ Testing │────▶│ Rollout │
│ Schema  │     │  Impl   │     │  Build  │     │  -ler   │     │Validate │     │ Deploy  │
└─────────┘     └─────────┘     └─────────┘     └─────────┘     └─────────┘     └─────────┘
    │               │               │               │               │               │
    │               │               │               │               │               │
    ▼               ▼               ▼               ▼               ▼               ▼
TypedDict      15 Node          StateGraph     LangGraph      100% Tests      Feature
+ converters   functions        compiled       Controller     passing         Flag
+ tests        + tests          + tests        + backward     + benchmarks    rollout
                                               compat
                                               + tests

Deliverables:  Deliverables:  Deliverables:  Deliverables:  Deliverables:  Deliverables:
• TypedDict    • All nodes    • builder.py   • Controller   • All tests    • 0% → 100%
• Converters   • Node tests   • Graph viz    • API compat   • Performance  • Monitor
• Unit tests   • Docs         • Integration  • Feature      • Reports      • Rollback plan
• Docs                         tests          parity                       • Deprecate old
```

---

## 🎯 Testing Strategy Visualization

```
                        Testing Pyramid
                             ┌──┐
                            ╱    ╲
                           ╱ E2E  ╲
                          ╱ Tests  ╲
                         ╱───────────╲
                        ╱             ╲
                       ╱  Integration  ╲
                      ╱     Tests       ╲
                     ╱─────────────────────╲
                    ╱                       ╲
                   ╱       Unit Tests        ╲
                  ╱ (Each node, converters)   ╲
                 ╱_____________________________╲

Unit Tests (Base):
┌────────────────────────────────────────────────────┐
│ • Each node function independently                  │
│ • State conversion utilities                        │
│ • Reducer functions                                 │
│ • Error handling in nodes                           │
│ • Mock all dependencies                             │
│                                                     │
│ Coverage: >95%                                      │
└────────────────────────────────────────────────────┘

Integration Tests (Middle):
┌────────────────────────────────────────────────────┐
│ • Full graph execution for sample tasks             │
│ • Multi-agent delegation scenarios                  │
│ • Error recovery with reflection/FireAct            │
│ • State persistence and restoration                 │
│ • Event stream integration                          │
│                                                     │
│ Coverage: Key workflows                             │
└────────────────────────────────────────────────────┘

E2E Tests (Top):
┌────────────────────────────────────────────────────┐
│ • Complete task execution (hello.py)                │
│ • Real LLM interaction                              │
│ • Real runtime environment                          │
│ • Comparison with old controller                    │
│                                                     │
│ Coverage: Critical paths                            │
└────────────────────────────────────────────────────┘
```

---

## 🔍 Observability: Before vs After

### Before: Limited Visibility

```
┌─────────────────────────────────────────┐
│  AgentController                        │
│                                         │
│  Logging:                               │
│  • Log statements scattered throughout  │
│  • No structured execution trace        │
│  • Hard to visualize flow               │
│                                         │
│  Debugging:                             │
│  • Set breakpoints in monolithic _step()│
│  • Step through complex conditionals    │
│  • Hard to identify which step failed   │
│                                         │
│  Metrics:                               │
│  • Custom metrics collection            │
│  • No standard tracing format           │
└─────────────────────────────────────────┘
```

### After: Full Observability

```
┌─────────────────────────────────────────────────────────┐
│  LangGraphAgentController + LangSmith                   │
│                                                         │
│  Execution Visualization:                               │
│  ┌───────────────────────────────────────────────┐     │
│  │  Node: initialization      ✅ 45ms             │     │
│  │  Node: check_state         ✅ 2ms              │     │
│  │  Node: pre_step_checks     ✅ 12ms             │     │
│  │  Node: agent_step          ✅ 1234ms           │     │
│  │  Node: security_check      ✅ 67ms             │     │
│  │  Node: emit_action         ✅ 5ms              │     │
│  └───────────────────────────────────────────────┘     │
│                                                         │
│  State Snapshots:                                       │
│  • View state before/after each node                    │
│  • Compare state diffs                                  │
│  • Track value changes                                  │
│                                                         │
│  Tracing:                                               │
│  • LangSmith integration                                │
│  • OpenTelemetry compatible                             │
│  • Standard trace format                                │
│                                                         │
│  Debugging:                                             │
│  • Visual graph in LangSmith UI                         │
│  • Click on any node to see details                     │
│  • Replay execution                                     │
└─────────────────────────────────────────────────────────┘
```

---

## 🏗️ File Structure: Before vs After

### Before

```
openhands/controller/
  ├── agent_controller.py         (1840 lines - monolithic)
  ├── state/
  │   ├── state.py                (State dataclass)
  │   └── state_tracker.py
  ├── stuck.py
  └── replay.py
```

### After

```
openhands/controller/
  ├── agent_controller.py         (1840 lines - legacy, to be deprecated)
  ├── langgraph_agent_controller.py  (NEW - 400 lines, orchestration)
  │
  ├── state/
  │   ├── state.py                (State dataclass - kept for compatibility)
  │   ├── langgraph_state.py      (NEW - TypedDict for LangGraph)
  │   ├── state_converters.py     (NEW - bidirectional conversion)
  │   ├── state_tracker.py
  │   └── README.md               (NEW - documentation)
  │
  ├── graph/
  │   ├── __init__.py             (NEW)
  │   ├── builder.py              (NEW - graph construction)
  │   │
  │   └── nodes/
  │       ├── __init__.py         (NEW)
  │       ├── initialization.py   (NEW - init node)
  │       ├── routing.py          (NEW - check_state, routing logic)
  │       ├── execution.py        (NEW - agent_step, pre_checks, etc.)
  │       ├── error_handling.py   (NEW - error_handler, reflection)
  │       └── context.py          (NEW - NodeContext dataclass)
  │
  ├── stuck.py
  └── replay.py
```

---

## 📋 Checklist: Am I Ready to Start?

### Prerequisites

- [ ] Read all three documentation files:
  - [ ] AAIW-43_LANGGRAPH_MIGRATION_PLAN.md
  - [ ] AAIW-43_PHASE1_QUICKSTART.md
  - [ ] AAIW-43_ARCHITECTURE_DESIGN.md

- [ ] Understand current architecture:
  - [ ] Read `agent_controller.py` (at least key methods)
  - [ ] Understand `State` dataclass in `state.py`
  - [ ] Review existing LangGraph POC in `langgraph_poc/`

- [ ] Environment setup:
  - [ ] Python virtual environment activated
  - [ ] Dependencies installed (`langgraph`, `langchain-core`)
  - [ ] Development branch created
  - [ ] IDE configured with type checking

### Phase 1 Readiness

- [ ] Understand TypedDict vs dataclass differences
- [ ] Know what Annotated and reducers are
- [ ] Reviewed state field mapping
- [ ] Ready to write conversion functions
- [ ] Can write unit tests

### Questions Answered

- [ ] Why TypedDict instead of dataclass?
  - Answer: LangGraph requires TypedDict for state schema
  
- [ ] What is a reducer function?
  - Answer: Function that merges updates to list fields (e.g., add_messages)
  
- [ ] Do we keep the old State class?
  - Answer: Yes, for backward compatibility during migration
  
- [ ] How do we handle pickle serialization?
  - Answer: Convert to/from State for persistence

---

**Ready to start? Begin with Phase 1!**

See **AAIW-43_PHASE1_QUICKSTART.md** for detailed implementation steps.
