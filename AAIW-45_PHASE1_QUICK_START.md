# Phase 1 Quick Start Guide
**Based on:** IMPLEMENTATION_PLAN_10_12_25_VALIDATION.md
**Status:** Ready to Execute
**Estimated Time:** 2 days

---

## Pre-Phase-1 Checklist ✅

### Verified Environment State:
- ✅ LangGraph version: **0.2.76** (installed)
- ✅ Test files exist: `test_langgraph_controller.py`, `test_langgraph_poc.py`
- ✅ Config status: `workflow_path` is **commented out** (StateGraphController is active)
- ✅ Existing workflow: `workflows/sdlc.yaml` exists with 4 agents
- ✅ Controller priority system: Verified in `agent_session.py:429`

---

## Phase 1 Goals

**Objective**: Establish the workflow structure and ensure the controller can load enhanced configuration.

**Deliverables**:
1. Enhanced `workflows/sdlc.yaml` with tool configurations
2. Validated controller priority system with tests
3. Architecture Decision Record (ADR) for tool configuration strategy
4. Phase 1 summary document

---

## Issue 1.1: Enhance SDLC Workflow Definition
**Time**: 4 hours
**Priority**: High

### Current State
```yaml
# workflows/sdlc.yaml (current)
agents:
  - name: planner
    type: SWEAgent
    role: Requirements analysis and planning
  - name: coder
    type: SWEAgent
    role: Implementation and coding
  - name: tester
    type: SWEAgent
    role: Testing and validation
  - name: reviewer
    type: SWEAgent
    role: Code review and quality assurance
```

### Target State
```yaml
# workflows/sdlc.yaml (enhanced)
agents:
  - name: planner
    type: SWEAgent
    role: Requirements analysis and planning
    tools:
      - str_replace_editor  # File reading/editing
      - search_codebase     # Code search
      - think               # Planning/reasoning
      - finish              # Completion

  - name: researcher
    type: SWEAgent
    role: Technical research and documentation
    tools:
      - browser             # Web browsing
      - search_codebase     # Code search
      - str_replace_editor  # File reading
      - think
      - finish

  - name: coder
    type: SWEAgent
    role: Implementation and coding
    tools:
      - str_replace_editor  # Primary editing tool
      - llm_based_edit      # AI-assisted editing
      - cmd_run             # Bash commands
      - ipython             # Python execution
      - git_branch          # Git operations
      - think
      - finish

  - name: tester
    type: SWEAgent
    role: Testing and validation
    tools:
      - cmd_run             # Run tests
      - pytest_coverage     # Coverage analysis
      - ipython             # Test execution
      - str_replace_editor  # Read test files
      - think
      - finish

  - name: reviewer
    type: SWEAgent
    role: Code review and quality assurance
    tools:
      - str_replace_editor  # Read code
      - search_codebase     # Code analysis
      - git_branch          # View diffs
      - think
      - finish
```

### Available Tools Reference
From `openhands/agenthub/codeact_agent/tools/`:
- `bash.py` → `cmd_run` (bash commands)
- `browser.py` → `browser` (web browsing)
- `ipython.py` → `ipython` (Python execution)
- `str_replace_editor.py` → `str_replace_editor` (file editing)
- `llm_based_edit.py` → `llm_based_edit` (AI editing)
- `search_codebase.py` → `search_codebase` (code search)
- `git_branch.py` → `git_branch` (git operations)
- `pytest_coverage.py` → `pytest_coverage` (test coverage)
- `task_tracker.py` → `task_tracker` (task management)
- `think.py` → `think` (reasoning/planning)
- `finish.py` → `finish` (completion signal)

### Implementation Steps
1. Open `workflows/sdlc.yaml`
2. Add `researcher` agent (new)
3. Add `tools` array to each agent
4. Verify YAML syntax: `python -c "import yaml; yaml.safe_load(open('workflows/sdlc.yaml'))"`

### Testing
```bash
# Test workflow loading
cd /Users/manichand/agentic-ai-mani/opendevin
poetry run python -c "
from openhands.controller.langgraph_controller import LangGraphController
import yaml
with open('workflows/sdlc.yaml') as f:
    config = yaml.safe_load(f)
    print('✅ Agents:', [a['name'] for a in config['agents']])
    for agent in config['agents']:
        print(f\"  - {agent['name']}: {len(agent.get('tools', []))} tools\")
"
```

---

## Issue 1.2: Validate Controller Priority System
**Time**: 4 hours
**Priority**: High

### Current Priority Logic
```python
# openhands/server/session/agent_session.py:429
if config.workflow_path:
    controller = LangGraphController(workflow_path=config.workflow_path, ...)
else:
    controller = create_agent_controller(...)  # Uses StateGraph if enabled
```

### Required Test Cases

#### Test 1: Workflow Path Priority
```python
# tests/unit/controller/test_controller_priority.py (NEW FILE)
import pytest
from openhands.core.config import OpenHandsConfig

def test_workflow_path_takes_priority():
    """When workflow_path is set, LangGraphController should be used."""
    config = OpenHandsConfig()
    config.workflow_path = "./workflows/sdlc.yaml"
    config.agents['agent'].use_stategraph_controller = True  # Should be ignored

    # Create controller via agent_session logic
    # Assert: LangGraphController is instantiated
    # Assert: StateGraphController is NOT instantiated
```

#### Test 2: Factory Fallback
```python
def test_factory_fallback_when_no_workflow():
    """When workflow_path is None, factory should be used."""
    config = OpenHandsConfig()
    config.workflow_path = None
    config.agents['agent'].use_stategraph_controller = True

    # Create controller
    # Assert: create_agent_controller() was called
    # Assert: StateGraphController is instantiated
```

#### Test 3: Mutual Exclusivity Warning
```python
def test_config_validation_warns_on_conflict():
    """Should warn if both workflow_path and use_stategraph_controller are set."""
    config = OpenHandsConfig()
    config.workflow_path = "./workflows/sdlc.yaml"
    config.agents['agent'].use_stategraph_controller = True

    # Validate config
    # Assert: Warning logged about mutual exclusivity
```

### Add Validation to OpenHandsConfig
```python
# openhands/core/config/openhands_config.py (ADD METHOD)
def validate_controller_config(self) -> None:
    """Validate controller configuration for conflicts."""
    if self.workflow_path and self.get_agent_config().use_stategraph_controller:
        logger.warning(
            "⚠️ Both workflow_path and use_stategraph_controller are set. "
            "workflow_path takes priority; StateGraphController will be bypassed."
        )
```

Call in `model_post_init()`:
```python
def model_post_init(self, __context: Any) -> None:
    super().model_post_init(__context)
    if not OpenHandsConfig.defaults_dict:
        OpenHandsConfig.defaults_dict = model_defaults_to_dict(self)
    self.validate_controller_config()  # ADD THIS
```

### Testing
```bash
# Run new tests
poetry run pytest tests/unit/controller/test_controller_priority.py -v

# Manual validation
export WORKFLOW_PATH="./workflows/sdlc.yaml"
export AGENT__USE_STATEGRAPH_CONTROLLER=true
docker compose restart
# Check logs for warning message
docker compose logs openhands | grep "workflow_path takes priority"
```

---

## Issue 1.3: Architecture Decision Record
**Time**: 2 hours
**Priority**: Medium

### Template: ADR-001-multi-agent-tool-configuration.md

```markdown
# ADR-001: Multi-Agent Tool Configuration Strategy

**Status**: Accepted
**Date**: 2025-12-10
**Deciders**: [Team]
**Context**: AAIW-45 Phase 1 - Multi-Agent SDLC Workflow

## Context

OpenHands needs to support phase-specific tool availability in multi-agent workflows.
During planning phase, agents should have different tools than during coding phase.

## Decision Drivers

1. **Agent Architecture**: Agent class initializes tools at creation time
2. **Safety**: Avoid runtime errors from tool hot-swapping
3. **Simplicity**: Minimize changes to existing agent code
4. **Performance**: Avoid recreating agent instances per phase

## Considered Options

### Option 1: Dynamic Tool Filtering (SELECTED)
**Approach**: Filter tools when generating system message

**Pros**:
- ✅ No agent reinitialization needed
- ✅ Safe - doesn't affect runtime tool execution
- ✅ Simple to implement
- ✅ Backward compatible

**Cons**:
- ⚠️ Tools still executable if agent somehow invokes them (edge case)
- ⚠️ Requires updating tool list in system message per phase

**Implementation**:
```python
class LangGraphController:
    def _get_tools_for_phase(self, phase_name: str) -> list:
        """Filter agent tools based on current workflow phase."""
        all_tools = self.agent.tools
        allowed_tools = self._get_current_state_config().get('tools', [])
        return [t for t in all_tools if t['function']['name'] in allowed_tools]

    def _inject_phase_context(self, event: Event):
        """Override to inject phase-filtered tools."""
        # Update agent's system message with filtered tools
        filtered_tools = self._get_tools_for_phase(self.current_workflow_state)
        # Regenerate system message with filtered tools
```

### Option 2: Agent Reinitialization per Phase
**Approach**: Create new Agent instance when transitioning phases

**Pros**:
- ✅ Clean separation - each phase gets fresh agent
- ✅ Tools truly unavailable (not just filtered)

**Cons**:
- ❌ Loses agent state (conversation history, memory)
- ❌ Complex state migration required
- ❌ Performance overhead
- ❌ High risk of bugs

**Rejected**: Too risky for Phase 1-3. Consider for future optimization.

### Option 3: Runtime Tool Registry Modification
**Approach**: Modify agent.tools array at runtime

**Pros**:
- ✅ Direct control over available tools

**Cons**:
- ❌ Mutation of agent state during execution (risky)
- ❌ Potential race conditions
- ❌ Breaks agent's internal assumptions

**Rejected**: Too brittle.

## Decision

**Selected**: Option 1 - Dynamic Tool Filtering

**Rationale**: Balances safety, simplicity, and performance. Minimal changes to existing
agent architecture. Can be enhanced later without breaking changes.

## Consequences

### Positive
- Phase-specific tooling without agent reinitialization
- Easy rollback (remove tool filtering logic)
- Testable in isolation

### Negative
- Tools technically remain callable in runtime (mitigated by prompt engineering)
- Requires updating system message on every phase transition

### Mitigation
- Add runtime validation: If agent calls filtered tool, emit warning and block execution
- Clear documentation in system prompt about available tools

## Implementation Plan

Phase 2 (Issue 2.2):
1. Add `_get_tools_for_phase()` method to LangGraphController
2. Override `_on_event()` to inject filtered tools before agent.step()
3. Add unit tests for tool filtering logic
4. Add integration test: Verify planner can't use `cmd_run`

## References

- IMPLEMENTATION_PLAN_10_12_25.md (Section 2.1)
- openhands/agenthub/codeact_agent/codeact_agent.py (tool initialization)
- openhands/controller/agent.py (Agent base class)
```

### Location
Create at: `/Users/manichand/agentic-ai-mani/opendevin/docs/adr/ADR-001-multi-agent-tool-configuration.md`

---

## Phase 1 Completion Checklist

Before moving to Phase 2, verify:

- [ ] **Issue 1.1 Complete**
  - [ ] `workflows/sdlc.yaml` has 5 agents (added researcher)
  - [ ] Each agent has `tools` array defined
  - [ ] YAML syntax validated (loads without error)
  - [ ] Unit test added: `test_workflow_loads_with_tools()`

- [ ] **Issue 1.2 Complete**
  - [ ] Test file created: `tests/unit/controller/test_controller_priority.py`
  - [ ] All 3 test cases pass
  - [ ] Config validation warning implemented
  - [ ] Manual test: Warning appears when both configs set

- [ ] **Issue 1.3 Complete**
  - [ ] ADR-001 created in `docs/adr/`
  - [ ] Team reviewed and approved decision
  - [ ] Linked from main docs

- [ ] **Documentation**
  - [ ] Phase 1 summary created: `AAIW-45_PHASE1_SUMMARY.md`
  - [ ] Updated `.github/copilot-instructions.md` with AAIW-45 reference

- [ ] **No Regressions**
  - [ ] All existing LangGraphController tests pass
  - [ ] Manual test: Load SDLC workflow in UI, see phases displayed
  - [ ] Config.toml validated: No syntax errors

---

## Phase 1 Testing Commands

### Quick Validation
```bash
cd /Users/manichand/agentic-ai-mani/opendevin

# 1. Validate YAML syntax
poetry run python -c "import yaml; yaml.safe_load(open('workflows/sdlc.yaml'))"

# 2. Run controller tests
poetry run pytest tests/unit/controller/test_langgraph_controller.py -v

# 3. Run new priority tests
poetry run pytest tests/unit/controller/test_controller_priority.py -v

# 4. Check config validation
poetry run python -c "
from openhands.core.config import load_openhands_config
config = load_openhands_config()
config.workflow_path = './workflows/sdlc.yaml'
config.agents['agent'].use_stategraph_controller = True
config.validate_controller_config()
"
```

### Full Integration Test
```bash
# 1. Enable workflow
sed -i '' 's/# workflow_path/workflow_path/' config.toml

# 2. Restart system
docker compose down
docker compose up -d

# 3. Check logs
docker compose logs -f openhands | grep -i "workflow\|langgraph"

# 4. Test in UI
# - Navigate to http://localhost:3000
# - Open Workflow tab
# - Verify 5 agents displayed
# - Start conversation, check phase transitions
```

---

## Phase 1 Success Criteria

✅ **Definition of Done**:
1. Enhanced workflow YAML loads successfully
2. Controller priority tests pass (100%)
3. ADR approved and documented
4. No regressions in existing tests
5. Manual test: Workflow displays correctly in UI

---

## Next Steps (Phase 2 Preview)

After Phase 1 completion:
1. Review ADR-001 decision with team
2. Plan Phase 2 kickoff (WorkflowControl tool + dynamic filtering)
3. Create Phase 2 branch: `feature/aaiw-45-phase2`

**Estimated Phase 2 Start**: After Phase 1 validation (2 days from now)

---

## Contact & Support

- **Documentation**: See IMPLEMENTATION_PLAN_10_12_25_VALIDATION.md
- **Architecture Questions**: Refer to ADR-001
- **Blockers**: Create GitHub issue with `AAIW-45` label

---

**Phase 1 Status**: 🚀 **READY TO START**
