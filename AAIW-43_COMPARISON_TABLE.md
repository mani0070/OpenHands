# AAIW-43: Quick Reference - Old vs New Architecture

## 📊 Side-by-Side Comparison

| Aspect | Current (Imperative) | Proposed (LangGraph) |
|--------|---------------------|---------------------|
| **Architecture** | Monolithic ReAct loop | Declarative StateGraph |
| **Lines of Code** | ~1840 lines in one file | ~1500 lines across multiple files |
| **Main Component** | `AgentController._step()` | `StateGraph` with 15 nodes |
| **State Management** | `State` dataclass | `AgentGraphState` TypedDict |
| **Control Flow** | Sequential if/else blocks | Graph edges and routing |
| **Testability** | Hard (monolithic) | Easy (per-node) |
| **Observability** | Basic logging | LangSmith + visualization |
| **Debugging** | Breakpoints in long method | Node-by-node inspection |
| **Extensibility** | Modify existing code | Add new nodes |
| **Error Handling** | Scattered throughout | Dedicated error_handler node |
| **Visualization** | None | Built-in graph viz |
| **Tracing** | Custom | Standard (OpenTelemetry) |

---

## 🔄 Core Operations Mapping

| Operation | Old Implementation | New Implementation |
|-----------|-------------------|-------------------|
| **Initialize Controller** | `__init__()` (150 lines) | `initialization` node |
| **Check if Should Step** | `should_step()` method | `check_state` routing node |
| **Pre-execution Checks** | Beginning of `_step()` | `pre_step_checks` node |
| **Get Agent Action** | `agent.step()` in `_step()` | `agent_step` node |
| **Security Analysis** | `_handle_security_analyzer()` | `security_check` node |
| **Confirmation Check** | Inline in `_step()` | `confirmation_check` node |
| **Emit Action** | Inline in `_step()` | `emit_action` node |
| **Handle Observation** | `_handle_observation()` | `handle_obs` node |
| **Error Recovery** | `_react_to_exception()` | `error_handler` + `reflection` nodes |
| **Delegation** | `start_delegate()` / `end_delegate()` | `delegate_handler` node |
| **State Transitions** | `set_agent_state_to()` | State updates in nodes |

---

## 📁 File Organization

| Component | Current Location | New Location |
|-----------|-----------------|--------------|
| **Main Controller** | `agent_controller.py` (1840 lines) | `langgraph_agent_controller.py` (400 lines) |
| **State Definition** | `controller/state/state.py` | `controller/state/langgraph_state.py` |
| **State Conversion** | N/A | `controller/state/state_converters.py` |
| **Node Functions** | Mixed in `agent_controller.py` | `controller/graph/nodes/*.py` |
| **Graph Builder** | N/A | `controller/graph/builder.py` |
| **Initialization Logic** | `__init__()` in agent_controller.py | `nodes/initialization.py` |
| **Routing Logic** | `should_step()` + if/else | `nodes/routing.py` |
| **Execution Logic** | Mixed in `_step()` | `nodes/execution.py` |
| **Error Handling** | `_react_to_exception()` | `nodes/error_handling.py` |

---

## 🎯 Method-to-Node Mapping

### Current Methods → New Nodes

```
AgentController Methods              LangGraph Nodes
═══════════════════════             ═══════════════════

__init__()                    →     initialization
  • Initialize modules               • Load state
  • Set up event stream              • Init modules
  • Subscribe to events              • Subscribe

should_step()                 →     check_state (routing)
  • Check delegate                   • Route to delegate?
  • Check agent state                • Route to error?
  • Check event type                 • Route to pre_checks?

_step()                       →     Multiple nodes:
  • Pre-checks                       pre_step_checks
  • Get action                       agent_step
  • Security check                   security_check
  • Confirmation                     confirmation_check
  • Emit action                      emit_action
  • Wait observation                 wait_obs
  • Handle observation               handle_obs

_handle_action()              →     post_action_processing
  • Process action type              • Handle special actions
  • Special handling                 • Route appropriately

_handle_observation()         →     handle_obs
  • Add to stream                    • Add to stream
  • Update metrics                   • Update metrics
  • Clear pending                    • Clear pending

_react_to_exception()         →     error_handler
  • Try reflection                   • Route to reflection
  • Try FireAct                      • Route to fireact
  • Set ERROR state                  • Set ERROR state

_perform_reflection()         →     reflection
  • Call reflection module           • Call reflection module
  • Generate strategy                • Generate strategy
  • Retry                            • Retry

start_delegate()              →     delegate_handler
  • Create delegate                  • Create delegate
  • Forward events                   • Forward events

_handle_security_analyzer()   →     security_check
  • Analyze risk                     • Analyze risk
  • Set risk level                   • Set risk level

set_agent_state_to()          →     (Handled in various nodes)
  • Change state                     • Update state field
  • Side effects                     • Emit events
```

---

## 📊 State Field Mapping

### State Dataclass → AgentGraphState TypedDict

| Old Field (State) | Type | New Field (AgentGraphState) | Type | Notes |
|-------------------|------|-----------------------------|------|-------|
| `session_id` | str | `session_id` | str | Direct copy |
| `user_id` | str \| None | `user_id` | str \| None | Direct copy |
| `iteration_flag` | IterationControlFlag | `iteration_flag` | dict | Serialized |
| `budget_flag` | BudgetControlFlag \| None | `budget_flag` | dict \| None | Serialized |
| `confirmation_mode` | bool | `confirmation_mode` | bool | Direct copy |
| `history` | list[Event] | `events` | Annotated[list[dict], add_messages] | Serialized + reducer |
| `inputs` | dict | `task_inputs` | dict | Renamed |
| `outputs` | dict | `task_outputs` | dict | Renamed |
| `agent_state` | AgentState | `agent_state` | str | Enum.value |
| `resume_state` | AgentState \| None | `resume_state` | str \| None | Enum.value |
| `delegate_level` | int | `delegate_level` | int | Direct copy |
| `start_id` | int | `start_event_id` | int | Renamed |
| `end_id` | int | `end_event_id` | int | Renamed |
| `parent_metrics_snapshot` | Metrics \| None | `parent_metrics` | dict \| None | Serialized + renamed |
| `parent_iteration` | int | `parent_iteration` | int | Direct copy |
| `extra_data` | dict[str, Any] | `extra_data` | dict[str, Any] | Direct copy |
| `last_error` | str | `last_error` | str \| None | Made optional |
| `metrics` | Metrics | `metrics` | dict | Serialized |
| `strategy` | Any | `reflection_strategy` | dict \| None | Serialized + renamed |
| `current_fireact_candidate` | Any | `fireact_candidate` | dict \| None | Serialized + renamed |
| `current_fireact_action` | str | `fireact_action` | str | Renamed |
| `conversation_stats` | ConversationStats \| None | `conversation_stats_id` | str \| None | Only ID stored |
| N/A | | `pending_action` | dict \| None | New field |
| N/A | | `last_observation` | dict \| None | New field |
| N/A | | `stuck_detected` | bool | New field |
| N/A | | `budget_exceeded` | bool | New field |
| N/A | | `max_iterations_reached` | bool | New field |
| N/A | | `error_count` | int | New field |
| N/A | | `recovery_attempted` | bool | New field |
| N/A | | `reflection_count` | int | New field |
| N/A | | `reflection_needed` | bool | New field |
| N/A | | `fireact_exploration_needed` | bool | New field |
| N/A | | `security_risk_detected` | bool | New field |
| N/A | | `security_risk_level` | str | New field |
| N/A | | `trajectory_id` | str \| None | New field |
| N/A | | `trajectory_step` | int | New field |
| N/A | | `next_node` | str \| None | New field |
| N/A | | `completion_reason` | str \| None | New field |

---

## 🔄 Control Flow Comparison

### Current: Sequential

```python
async def _step(self):
    # 1. Check state
    if self.get_agent_state() != AgentState.RUNNING:
        return
    
    # 2. Check pending
    if self._pending_action:
        return
    
    # 3. Log
    self.log(...)
    
    # 4. Stuck detection
    if self._is_stuck():
        raise AgentStuckInLoopError()
    
    # 5. Control flags
    self.state_tracker.run_control_flags()
    
    # 6. Get action
    action = self.agent.step(self.state)
    
    # 7. Security
    await self._handle_security_analyzer(action)
    
    # 8. Confirmation
    if self.confirmation_mode:
        # ... check risk
    
    # 9. Emit
    self.event_stream.add_event(action)
    
    # 10. Wait for observation
    # (handled by event system)
    
    # 11. Handle observation
    # (in _handle_observation)
```

### Proposed: Graph-Based

```python
# Graph definition
workflow = StateGraph(AgentGraphState)

# Add nodes
workflow.add_node("check_state", check_state)
workflow.add_node("pre_step_checks", pre_step_checks)
workflow.add_node("agent_step", agent_step)
workflow.add_node("security_check", security_check)
workflow.add_node("confirmation_check", confirmation_check)
workflow.add_node("emit_action", emit_action)
workflow.add_node("handle_obs", handle_obs)

# Define flow
workflow.set_entry_point("check_state")
workflow.add_edge("pre_step_checks", "agent_step")
workflow.add_edge("agent_step", "security_check")
workflow.add_edge("security_check", "confirmation_check")
workflow.add_edge("confirmation_check", "emit_action")
workflow.add_edge("emit_action", "handle_obs")

# Conditional routing
workflow.add_conditional_edges(
    "check_state",
    route_from_check_state,
    {
        "pre_step_checks": "pre_step_checks",
        "error": "error_handler",
        "end": END
    }
)

# Compile
app = workflow.compile()

# Execute
result = await app.ainvoke(initial_state)
```

---

## 🧪 Testing Comparison

| Testing Aspect | Current Approach | New Approach |
|----------------|-----------------|--------------|
| **Unit Testing** | Test entire _step() method | Test each node function |
| **Mocking** | Mock many things at once | Mock per-node dependencies |
| **Test Isolation** | Hard (interdependencies) | Easy (nodes independent) |
| **Test Coverage** | ~70% (hard to reach 100%) | >95% (each node testable) |
| **Integration Testing** | Full controller execution | Graph execution |
| **Debugging Tests** | Step through long method | Step through one node |
| **Test Maintainability** | Change in one place affects many tests | Change in one node affects few tests |

---

## 📈 Performance Comparison

| Metric | Expected Change | Notes |
|--------|----------------|-------|
| **Latency** | +0-5% | Small overhead from graph execution |
| **Memory** | +0-10% | Slightly more objects (nodes, graph) |
| **Throughput** | 0% | Should be identical |
| **Cold Start** | +50-100ms | Graph compilation one-time cost |
| **Hot Path** | 0% | Same agent.step() call |

---

## 🛠️ Development Experience

| Aspect | Current | New |
|--------|---------|-----|
| **Adding New Feature** | Modify _step() method | Add new node or modify one node |
| **Understanding Flow** | Read 1840 lines | Look at graph visualization |
| **Debugging Issue** | Trace through complex method | Identify failing node |
| **Testing Change** | Test entire controller | Test one node |
| **Code Review** | Review large file | Review small node file |
| **Onboarding** | Understand monolith | Understand graph + nodes |
| **Parallel Development** | Merge conflicts likely | Work on different nodes |

---

## 📚 Documentation Comparison

| Document Type | Current | New |
|---------------|---------|-----|
| **Architecture Doc** | ARCHITECTURE.md (general) | Detailed graph architecture |
| **Code Comments** | Inline comments | Node-level docstrings |
| **Flow Diagrams** | Manual (if any) | Auto-generated from graph |
| **API Reference** | Method-based | Node-based + graph API |
| **Examples** | Full controller examples | Per-node + graph examples |
| **Troubleshooting** | Generic debugging | Node-specific guides |

---

## 🎓 Learning Curve

### For Developers Already Familiar with OpenHands:

| Concept | Difficulty | Time to Learn |
|---------|-----------|---------------|
| **TypedDict vs Dataclass** | Easy | 30 minutes |
| **LangGraph Basics** | Medium | 2-4 hours |
| **StateGraph Construction** | Medium | 2-3 hours |
| **Node Functions** | Easy | 1 hour |
| **Reducers (add_messages)** | Easy | 1 hour |
| **Conditional Routing** | Medium | 1-2 hours |
| **LangSmith Tracing** | Easy | 1 hour |
| **Overall Migration Concept** | Medium | 4-6 hours |

**Total Onboarding Time:** ~1 day for full proficiency

---

## 🔑 Key Decisions Summary

| Decision | Rationale |
|----------|-----------|
| **Use LangGraph** | Industry standard, great tooling, built-in observability |
| **TypedDict for State** | Required by LangGraph, serializable, supports reducers |
| **15 Nodes** | Balance between granularity and complexity |
| **Keep State Dataclass** | Backward compatibility during migration |
| **Feature Flag Rollout** | Safe gradual deployment, easy rollback |
| **6-Week Timeline** | Allows thorough implementation and testing |
| **Phase 1: State Schema** | Foundation for everything else |

---

## ✅ Migration Checklist (Quick Reference)

### Phase 1: State Schema
- [ ] Create `langgraph_state.py`
- [ ] Create `state_converters.py`
- [ ] Write conversion tests
- [ ] Document state schema

### Phase 2: Nodes
- [ ] Create `nodes/` directory
- [ ] Implement 15 node functions
- [ ] Write node tests
- [ ] Document each node

### Phase 3: Graph
- [ ] Create `builder.py`
- [ ] Build StateGraph
- [ ] Add all edges
- [ ] Test graph execution

### Phase 4: Controller
- [ ] Create `langgraph_agent_controller.py`
- [ ] Implement public API
- [ ] Test backward compatibility
- [ ] Validate feature parity

### Phase 5: Testing
- [ ] Run all existing tests
- [ ] Add new integration tests
- [ ] Performance benchmarks
- [ ] Fix any regressions

### Phase 6: Rollout
- [ ] Add feature flag
- [ ] Deploy to staging
- [ ] Gradual production rollout
- [ ] Monitor metrics
- [ ] Deprecate old controller

---

## 🎯 Success Metrics (Quick Reference)

| Metric | Target | How to Measure |
|--------|--------|----------------|
| **Test Coverage** | >90% | `pytest --cov` |
| **All Tests Pass** | 100% | CI/CD pipeline |
| **Latency Increase** | <5% | Performance benchmarks |
| **Memory Increase** | <10% | Memory profiling |
| **Bug Reports** | 0 new | Issue tracker |
| **Team Velocity** | Maintained | Sprint metrics |

---

## 📞 Quick Help

| Need | Resource |
|------|----------|
| **Phase 1 Help** | AAIW-43_PHASE1_QUICKSTART.md |
| **Architecture Details** | AAIW-43_ARCHITECTURE_DESIGN.md |
| **Full Plan** | AAIW-43_LANGGRAPH_MIGRATION_PLAN.md |
| **Visual Guide** | AAIW-43_VISUAL_GUIDE.md |
| **Code Examples** | `openhands/controller/langgraph_poc/` |
| **Team Chat** | #aaiw-43 |

---

**This document is a quick reference. For complete details, see the full documentation.**
