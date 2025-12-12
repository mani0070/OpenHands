# ADR-001: Multi-Agent Tool Configuration Strategy

**Status:** Accepted  
**Date:** December 10, 2025  
**Context:** AAIW-45 Multi-Agent Workflow Implementation - Phase 1  
**Deciders:** Development Team

---

## Context and Problem Statement

The LangGraphController needs to support multi-agent workflows where different agents (Planner, Coder, Tester, Reviewer) have different capabilities. The core question is: **How should we restrict/configure which tools are available to each agent in each workflow phase?**

### Current State

- **Agent Tool Initialization**: All agents (CodeActAgent, SWEAgent) initialize their tools in `__init__()` via `_get_tools()` method
- **Tool Configuration**: Tools are controlled by agent config flags (`enable_cmd`, `enable_jupyter`, `enable_browsing`, etc.)
- **Tool Lists**: Each agent gets 10-15 tools based on these flags, all available throughout the agent's lifetime

### Problem

Multi-agent workflows require phase-specific tooling:
- **Planner** should have read-only tools (search, file_read)
- **Coder** needs write tools (edit, run, git)
- **Tester** needs execution tools (run_test, bash)
- **Reviewer** needs read-only tools (search, file_read, finish)

But agents are initialized once with a fixed tool list.

---

## Decision Drivers

1. **Minimal Refactoring**: Avoid modifying core Agent architecture (high risk)
2. **Backward Compatibility**: Don't break existing single-agent workflows
3. **Implementation Speed**: Phase 1 timeline is 2 days
4. **Testing Simplicity**: Changes should be easy to test in isolation
5. **Future Extensibility**: Should support eventual StateGraph migration

---

## Considered Options

### Option 1: Agent Reinitialization (Hard Path)
**Description**: Create a new Agent instance for each workflow phase with phase-specific config.

**Pros:**
- Clean separation of agent state per phase
- True tool isolation at runtime level
- No prompt engineering needed

**Cons:**
- ❌ Loses conversation history and agent state
- ❌ High complexity in state transfer logic
- ❌ Breaks existing Agent lifecycle assumptions
- ❌ Risk of memory leaks with multiple agent instances
- ❌ Estimated effort: 5+ days

**Code Example:**
```python
# In LangGraphController._transition_to_next_state()
old_agent = self.agent
phase_config = self._get_phase_config(next_state)
new_agent = self._create_agent_for_phase(phase_config)
# Transfer state??? (Complex!)
self.agent = new_agent
```

### Option 2: Dynamic Tool Filtering (Easy Path) ✅ SELECTED
**Description**: Filter the LLM's view of available tools via system prompt, while keeping all tools technically available at runtime.

**Pros:**
- ✅ Minimal code changes (only LangGraphController)
- ✅ No Agent class modifications
- ✅ Preserves conversation history and state
- ✅ Easy to test (compare system prompts)
- ✅ Backward compatible (only affects workflow mode)
- ✅ Estimated effort: 1 day

**Cons:**
- Tools are still "available" at runtime, just hidden from LLM
- Relies on LLM respecting tool list (which it does in practice)
- Slight security concern (LLM could theoretically call unlisted tools)

**Code Example:**
```python
# In LangGraphController
def _get_tools_for_phase(self, phase_name: str) -> list[dict]:
    """Filter tools based on current workflow phase."""
    all_tools = self.agent.tools
    allowed_tool_names = self.workflow_config['agents'][phase_name]['tools']
    return [t for t in all_tools if t['function']['name'] in allowed_tool_names]

# Override system message generation
def get_system_message(self, state: State) -> str:
    base_prompt = super().get_system_message(state)
    phase_tools = self._get_tools_for_phase(self.current_workflow_state)
    
    # Update tools in prompt
    tools_text = self._format_tools(phase_tools)
    return f"{base_prompt}\n\n## Available Tools for {self.current_workflow_state}:\n{tools_text}"
```

### Option 3: Hybrid Approach (Future Enhancement)
**Description**: Use tool filtering for Phase 1-3, migrate to agent reinitialization when StateGraph is fully integrated.

**Decision**: Deferred to Phase 5 (post-MVP)

---

## Decision Outcome

**Chosen Option:** **Option 2 - Dynamic Tool Filtering** (Easy Path)

### Rationale

1. **Risk/Reward**: Lowest implementation risk with acceptable functionality
2. **Timeline**: Can be completed in Phase 1 (2 days) as planned
3. **Validation**: Easy to test without complex state management
4. **Extensibility**: Doesn't block future migration to StateGraph or agent reinitialization

### Implementation Strategy

1. **Phase 1** (Current):
   - Add `tools` field to `workflows/sdlc.yaml` for each agent
   - Implement `_get_tools_for_phase()` in LangGraphController
   - Tool filtering happens at **prompt generation time** only

2. **Phase 2**:
   - Connect tool filtering to WorkflowControl tool
   - Update system messages on phase transition
   - Log filtered tool lists for debugging

3. **Phase 5** (Future):
   - Optional: Migrate to native LangGraph StateGraph
   - Optional: Implement true agent reinitialization with state transfer

---

## Consequences

### Positive

- ✅ **Fast Implementation**: Phase 1 can complete on schedule
- ✅ **Low Risk**: No changes to core Agent architecture
- ✅ **Testable**: Unit tests for tool filtering logic are straightforward
- ✅ **User-Visible**: Users see phase-specific tools in UI immediately

### Negative

- ⚠️ **Security**: Tools are hidden from LLM but still executable (mitigation: SecurityAnalyzer already validates actions)
- ⚠️ **Not "True" Tool Isolation**: Runtime still has all tools loaded (acceptable trade-off)

### Neutral

- 📝 **Future Work**: StateGraph migration can revisit this decision
- 📝 **Documentation**: Need to clearly document tool filtering approach

---

## Related Decisions

- **Controller Priority System**: LangGraphController takes precedence when `workflow_path` is set (mutually exclusive with StateGraphController)
- **StateGraph Migration**: Deferred to Phase 5, doesn't block multi-agent workflows
- **WorkflowControl Tool**: Will use filtered tool list in Phase 2 for validation

---

## Validation Criteria

Phase 1 success metrics:
1. ✅ Workflow YAML loads with tool configurations
2. ✅ `_get_tools_for_phase()` returns correct subset of tools
3. ✅ System prompts reflect phase-specific tool lists
4. ✅ All existing tests pass (no regressions)
5. ✅ Manual test: Planner agent doesn't see edit tools in UI

---

## References

- Implementation Plan: `IMPLEMENTATION_PLAN_10_12_25.md`
- Validation Report: `IMPLEMENTATION_PLAN_10_12_25_VALIDATION.md`
- Existing Tool System: `openhands/agenthub/codeact_agent/codeact_agent.py:_get_tools()`
- StateGraph Reference: `openhands/controller/stategraph_controller.py`

---

## Appendix: Tool Mapping

| Agent | Phase | Tools |
|-------|-------|-------|
| **Planner** | planning | search_codebase, execute_bash, str_replace_editor (read-only), think |
| **Coder** | coding | execute_bash, str_replace_editor, ipython, git_branch, pytest_coverage, search_codebase, think |
| **Tester** | testing | execute_bash, pytest_coverage, search_codebase, think |
| **Reviewer** | review | search_codebase, execute_bash, think, finish |

**Rationale for Tool Choices:**

- **search_codebase**: Universal - all agents need to understand codebase
- **execute_bash**: Needed for diagnostics (all phases) but Reviewer uses read-only commands
- **str_replace_editor**: Only Planner (for example snippets) and Coder (for implementation)
- **ipython**: Only Coder (for testing Python code interactively)
- **git_branch**: Only Coder (for version control operations)
- **pytest_coverage**: Coder (for quick checks) and Tester (primary responsibility)
- **think**: Universal - all agents benefit from explicit reasoning
- **finish**: Only Reviewer (ends workflow after approval)

---

**Last Updated:** December 10, 2025  
**Next Review:** Phase 5 (StateGraph Migration Planning)
