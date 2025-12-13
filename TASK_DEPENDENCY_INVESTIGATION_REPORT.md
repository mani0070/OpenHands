# Task Dependency Investigation Report

**Date**: December 12, 2025
**Issue**: Coding agent not understanding task dependencies; all SDLC steps appear to be doing planning activity
**Investigation Status**: Complete
**Changes Made**: None (investigation only)

---

## Executive Summary

The investigation reveals that the SDLC workflow is **configured correctly** with proper phase separation, but there are **critical gaps in how tasks and dependencies are communicated between phases**. The system has the infrastructure for multi-phase execution but lacks mechanisms to explicitly pass structured task lists and dependency information from planning to subsequent phases.

### Key Findings

1. ✅ **Workflow Structure is Sound**: The LangGraphController correctly separates phases (planning → coding → testing → review → deployment)
2. ✅ **Tool Filtering Works**: Each phase has appropriate tool restrictions (planner cannot execute code)
3. ❌ **No Explicit Task Handoff**: There is no mechanism to pass the planner's task list to subsequent phases
4. ❌ **No Dependency Tracking**: The system does not parse or track task dependencies
5. ⚠️ **Context Passing is Implicit**: Phases rely on conversation history rather than structured data

---

## Current Architecture Analysis

### 1. Controller Selection (Priority Order)

Based on `config.toml` and `openhands/server/session/agent_session.py`:

```
IF workflow_path is set (config.toml line 6):
    → LangGraphController (SDLC workflow mode)
ELSE IF use_stategraph_controller = true:
    → StateGraphController (new ReAct loop)
ELSE:
    → AgentController (legacy controller)
```

**Current Configuration**:
```toml
workflow_path = "./workflows/sdlc.yaml"  # ← THIS IS ACTIVE
```

**Result**: The system is using **LangGraphController** with the SDLC workflow.

### 2. SDLC Workflow Configuration

**File**: `workflows/sdlc.yaml`

```yaml
workflow:
  start: planning
  states:
    planning:
      agent: planner
      transitions:
        - condition: requirements_complete
          next: coding
    coding:
      agent: coder
      transitions:
        - condition: implementation_complete
          next: testing
    # ... testing → review → deployment → end
```

**Agent Tool Configuration**:

| Phase | Agent | Available Tools | Can Execute Code? | Can Edit Files? |
|-------|-------|----------------|-------------------|-----------------|
| Planning | planner | search_codebase, think, workflow_control | ❌ No | ❌ No |
| Coding | coder | execute_bash, str_replace_editor, ipython, git_branch, pytest_coverage, search_codebase, think, workflow_control | ✅ Yes | ✅ Yes |
| Testing | tester | execute_bash, pytest_coverage, search_codebase, think, workflow_control | ✅ Yes | ❌ No |
| Review | reviewer | search_codebase, execute_bash, think, finish, workflow_control | ✅ Yes | ❌ No |

**Analysis**: Tool filtering is working correctly. The planner **cannot** execute code or edit files (tools were previously removed per `SDLC_WORKFLOW_PLANNING_PHASE_FIX.md`).

### 3. Phase Transition Mechanism

**File**: `openhands/controller/langgraph_controller.py`

**How Transitions Work**:

```python
# Step 1: Agent completes work and calls workflow_control
workflow_control(action='complete', message='Planning complete: 3 tasks identified')

# Step 2: Controller receives WorkflowControlObservation
def _handle_workflow_control(self, observation):
    if action == 'complete':
        self.mark_phase_complete(self.current_workflow_state)
        # Triggers transition based on workflow.yaml conditions

# Step 3: Controller transitions to next phase
def mark_phase_complete(self, phase):
    self.workflow_memory[f'{phase}_complete'] = True
    transitioned = self._transition_to_next_state()
    if transitioned:
        self._on_phase_transition(new_phase)
```

**What Happens During Transition**:
```python
def _on_phase_transition(self, new_phase):
    # 1. Update current phase
    self.current_workflow_state = new_phase

    # 2. Generate new system message with filtered tools
    new_system_message = self._get_system_message_for_phase(new_phase)

    # 3. Update agent's prompt
    if hasattr(self.agent, 'prompt_manager'):
        self.agent.prompt_manager.system_message = new_system_message
```

**Critical Gap Identified**: The transition only updates the system message and tools. It does **NOT**:
- Extract the task list from planning phase
- Pass structured tasks to coding phase
- Track task dependencies
- Mark tasks as in-progress/done

---

## How Context is Currently Passed Between Phases

### Current Method: Implicit Context via Conversation History

The LangGraphController uses the **event stream** to maintain conversation history:

```python
# From langgraph_controller.py
def __init__(self, event_stream, ...):
    self.event_stream = event_stream  # Shared across all phases
```

**What This Means**:

1. **Planning Phase** (planner agent):
   - Receives user request
   - Creates a written plan (as a MessageAction)
   - Calls `workflow_control(action='complete', message='Planning complete')`
   - The plan is stored in event_stream as a message

2. **Coding Phase** (coder agent):
   - Receives the **same event_stream** with all previous messages
   - The agent's LLM sees the conversation history including the planner's message
   - Coder must **parse the planner's text message** to understand what to do
   - No structured task list is provided

**Example Flow**:

```
User: "Create a holiday welcome app in Python"
  ↓
[PLANNING PHASE]
Planner: "I'll create a plan for this. Here are the tasks:
1. Create welcome_holiday.py
2. Implement main() function
3. Add CLI argument parsing
..."
Planner: workflow_control(action='complete', message='Planning complete: 3 tasks')
  ↓
[TRANSITION TO CODING]
System updates tools and system message
  ↓
[CODING PHASE]
Coder sees conversation history:
  - User message: "Create a holiday welcome app in Python"
  - Planner message: "I'll create a plan for this. Here are the tasks: 1. Create..."

Coder must:
  - Read and understand the planner's natural language output
  - Infer task order and dependencies
  - Decide which task to do first
```

---

## The Problem: Why All Phases Appear to Be Planning

### Hypothesis: Agents Don't Receive Structured Task Lists

**What You Observed**:
> "all sdlc steps are doing same planner activity"

**Why This Happens**:

1. **No Task Tracker Integration**:
   - The SDLC workflow does **NOT** use the `task_tracker` tool
   - The `task_tracker` tool is available in CodeAct agent but not enabled in workflow mode
   - See `openhands/agenthub/codeact_agent/tools/task_tracker.py`:
     ```python
     # This tool provides structured task management
     # But it's NOT in the workflow YAML tool lists
     ```

2. **Agents Re-Plan Instead of Execute**:
   - Without a structured task list, each agent starts fresh
   - The coding agent sees the conversation but has no explicit "Task #1: Create file X"
   - So the coding agent often **re-analyzes** the requirements instead of executing tasks
   - This makes it look like "all phases are doing planning"

3. **No Dependency Awareness**:
   - Even if the planner says "Task 1 must be done before Task 2"
   - The coder has no mechanism to track which tasks are complete
   - The coder can't mark tasks as "in progress" or "done"
   - So it may repeat work or work out of order

### Evidence from Code

**Planner's System Message** (`langgraph_controller.py` line 817):
```python
**YOUR PLANNING PHASE RESPONSIBILITIES**:
1. **Read and understand** the user's request thoroughly
2. **Search the workspace** to understand existing code structure
3. **Analyze requirements** and identify what needs to be done
4. **Create a detailed task list** with clear, actionable steps
5. **Signal completion** by calling workflow_control
```

**Coder's System Message** (`langgraph_controller.py` line 869):
```python
**YOUR CODING PHASE RESPONSIBILITIES**:
You will receive a detailed plan from the planner. Your job is to:
1. **Implement the plan exactly** as specified
2. **Create/modify files** as identified in the task list  # ← References task list
3. **Write clean, working code** following best practices
4. **Test your implementation** to ensure it works
5. **Signal completion** when all tasks are done
```

**The Disconnect**: The coder's prompt says "implement the plan exactly as specified" and "as identified in the task list", but:
- ❌ No structured task list is provided
- ❌ The coder must parse natural language from event stream
- ❌ No way to mark tasks as complete
- ❌ No way to track dependencies

---

## Root Cause Analysis

### Why Task Dependencies Are Not Working

| Component | Expected Behavior | Actual Behavior | Impact |
|-----------|------------------|-----------------|--------|
| **Task Handoff** | Planner creates structured task list → Passed to coder | Planner writes tasks in natural language message → Coder reads from conversation history | Coder may misinterpret or re-plan |
| **Dependency Tracking** | System tracks "Task 1 must complete before Task 2" | No tracking - all tasks appear equal | Coder may work out of order |
| **Task State** | Tasks marked as not_started → in_progress → done | No state tracking | Coder doesn't know what's complete |
| **Task Visibility** | Coder sees "Next task: Create file X.py" | Coder sees "Here are 5 tasks..." and must choose | Ambiguity in execution order |

### Why It Works Sometimes

The system **can** work correctly when:

1. **Simple linear tasks**: If the planner says "1. Create file, 2. Add function, 3. Test it"
   - The coder can follow the natural language instructions
   - No complex dependencies

2. **Smart LLM**: If using a powerful model (GPT-4, Claude)
   - The LLM can parse the planner's message
   - The LLM infers dependencies from context
   - But this is **unreliable** and **model-dependent**

3. **Single-phase work**: If the task is simple enough
   - The planner might do all the work in planning
   - Then there's nothing left for coder (appears broken)

---

## Missing Components

### 1. Structured Task List Propagation

**What's Missing**:
```python
# Current: No mechanism to extract or pass task list
def _on_phase_transition(self, new_phase):
    self.current_workflow_state = new_phase
    new_system_message = self._get_system_message_for_phase(new_phase)
    # ❌ Task list is not extracted or passed

# Needed: Task extraction and propagation
def _on_phase_transition(self, new_phase):
    # Extract task list from planning phase output
    task_list = self._extract_task_list_from_phase('planning')

    # Pass to next phase's context
    self.workflow_memory['current_task_list'] = task_list

    # Update system message with task list
    new_system_message = self._get_system_message_for_phase(
        new_phase,
        task_list=task_list
    )
```

### 2. Dependency Graph Parsing

**What's Missing**:
- No parser for "Task 1 must be done before Task 2"
- No validation that dependencies are met before starting a task
- No topological sort of tasks based on dependencies

**Example Needed**:
```python
# Parse planner output to extract dependencies
task_graph = {
    "task_1": {"name": "Create file", "depends_on": []},
    "task_2": {"name": "Add function", "depends_on": ["task_1"]},
    "task_3": {"name": "Add tests", "depends_on": ["task_1", "task_2"]},
}

# Provide next executable task
next_task = get_next_task(task_graph, completed_tasks)
```

### 3. Task State Tracking

**What's Missing**:
```python
# No tracking of task states
task_states = {
    "task_1": "done",
    "task_2": "in_progress",
    "task_3": "not_started",
}
```

### 4. Task Tracker Tool Integration

**Available but Not Used**:

The codebase has a `task_tracker` tool (`openhands/agenthub/codeact_agent/tools/task_tracker.py`):

```python
TASK_TRACKER_TOOL_NAME = 'task_tracker'

# Commands:
# - view: Shows current task list
# - plan: Creates or updates task list
# - update: Marks tasks as complete
```

**But**: This tool is **not enabled** in `workflows/sdlc.yaml`:

```yaml
agents:
  - name: planner
    tools:
      - search_codebase
      - think
      - workflow_control
      # ❌ task_tracker is NOT here
```

---

## Evidence from Recent Fixes

### Previous Fix: Planner Executing Code

**Document**: `SDLC_WORKFLOW_PLANNING_PHASE_FIX.md`

**Problem**: Planner was creating files and running code during planning phase

**Cause**: Planner had `execute_bash` and `str_replace_editor` tools

**Fix**: Removed those tools from planner's configuration

**Result**: Planner now can only plan, not execute

**Relevance**: This fix proves tool filtering works, but it also reveals that the planner's output (the plan) is **not structured** - it's just text in a message.

### Previous Fix: Auto-Phase Detection

**Document**: `SDLC_WORKFLOW_OUT_OF_ORDER_FIX.md`

**Problem**: Workflow was racing through all phases without waiting for work to complete

**Cause**: Auto-detection logic triggered phase transitions when agents mentioned phase names in messages

**Fix**: Disabled auto-detection - agents must explicitly call `workflow_control`

**Result**: Phases only transition when agent signals completion

**Relevance**: This ensures phases execute in order, but it doesn't help with task dependencies **within** a phase.

---

## Docker Logs Analysis

**Current State** (from logs):
```
openhands-app-  | 19:12:14 - openhands:WARNING: langgraph_controller.py:674 - No agent configured for phase end
openhands-app-  | INFO:     172.66.0.243:58952 - "GET /api/conversations/891a49764a3e4e56a9a66e1c6b3ed4f0/workflow HTTP/1.1" 200 OK
```

**Analysis**:
- The warning "No agent configured for phase end" is expected (end is a terminal state)
- The workflow is active and responding to UI requests
- No errors related to task execution
- But no logs showing task-by-task execution either

**Conclusion**: The system is running but there's no evidence of structured task tracking in the logs.

---

## Comparison: What Should Happen vs. What Happens

### Ideal Flow with Task Dependencies

```
User: "Create a REST API with user auth and data validation"
  ↓
[PLANNING PHASE]
Planner analyzes requirements
Planner creates structured task list:
  Task 1: Design database schema (depends: [])
  Task 2: Implement user model (depends: [Task 1])
  Task 3: Create auth endpoints (depends: [Task 2])
  Task 4: Add validation middleware (depends: [Task 2])
  Task 5: Write tests (depends: [Task 2, Task 3, Task 4])
Planner calls workflow_control(action='complete')
  ↓
[CODING PHASE - Task Execution]
System: "Current task: Task 1 - Design database schema"
Coder: Creates schema file
Coder: Marks Task 1 as complete
  ↓
System: "Current task: Task 2 - Implement user model (Task 1 is done)"
Coder: Implements model
Coder: Marks Task 2 as complete
  ↓
System: "Tasks 3 and 4 are ready (parallel execution possible)"
System: "Current task: Task 3 - Create auth endpoints"
Coder: Implements endpoints
Coder: Marks Task 3 as complete
  ↓
... continues until all tasks done
```

### Actual Flow (Current Implementation)

```
User: "Create a REST API with user auth and data validation"
  ↓
[PLANNING PHASE]
Planner analyzes requirements
Planner writes message:
  "I'll create a REST API. Here's the plan:
   1. Design database schema
   2. Implement user model (needs schema first)
   3. Create auth endpoints (needs user model)
   4. Add validation (needs user model)
   5. Write tests (needs everything else)
  "
Planner calls workflow_control(action='complete')
  ↓
[CODING PHASE - Ambiguous Execution]
Coder reads conversation history
Coder sees planner's message (as text)
Coder interprets the plan (may or may not understand dependencies)
Coder decides what to do first (no system guidance)

Possible outcomes:
  ✓ Coder follows the numbered list and does tasks in order
  ✗ Coder starts with Task 3 because it looks important
  ✗ Coder re-plans the work instead of executing
  ✗ Coder asks user "which task should I do first?"
```

---

## Recommendations

### Immediate Issues to Address

1. **Task List Extraction**
   - Parse planner's output to extract structured task list
   - Store in `workflow_memory['task_list']`
   - Format: List of dicts with `{id, name, description, status, depends_on}`

2. **Task Handoff to Coding Phase**
   - When transitioning to coding, inject task list into system message
   - Example: "You have 5 tasks to complete. Current task: Task 1 - Design schema"

3. **Enable Task Tracker Tool**
   - Add `task_tracker` to all agents' tool lists in `workflows/sdlc.yaml`
   - Allow agents to explicitly mark tasks as done

4. **Dependency Validation**
   - Before executing a task, check that all `depends_on` tasks are complete
   - Prevent out-of-order execution

5. **Task State UI**
   - Show task list with checkboxes in the workflow tab
   - Update in real-time as agent marks tasks complete

### Medium-Term Improvements

1. **Natural Language Dependency Parsing**
   - Use LLM to extract dependencies from planner's natural language
   - "Task 2 needs Task 1" → `{"task_2": {"depends_on": ["task_1"]}}`

2. **Parallel Task Execution**
   - Identify tasks with no dependencies or completed dependencies
   - Allow agent to work on multiple independent tasks

3. **Task Persistence**
   - Store task list in database or file
   - Survive session restarts

### Long-Term Enhancements

1. **Visual Task Graph**
   - Show dependency graph in UI
   - Highlight critical path

2. **Task Estimation**
   - Ask planner to estimate task duration
   - Show progress bar based on completed tasks

3. **Task Validation**
   - After coding phase, verify all tasks from planning are complete
   - Flag if coder skipped tasks

---

## Technical Implementation Suggestions

### 1. Add Task Extraction Method

**File**: `openhands/controller/langgraph_controller.py`

```python
def _extract_task_list_from_phase(self, phase_name: str) -> list[dict]:
    """Extract structured task list from phase output.

    Returns:
        List of tasks: [
            {
                "id": "task_1",
                "name": "Create file X",
                "description": "...",
                "status": "not_started",
                "depends_on": [],
            },
            ...
        ]
    """
    # Option 1: Parse planner's last message with regex
    # Option 2: Use LLM to extract structured tasks
    # Option 3: Require planner to call task_tracker tool
    pass
```

### 2. Update System Message Generation

**File**: `openhands/controller/langgraph_controller.py`

```python
def _get_system_message_for_phase(self, phase_name: str, task_list: list[dict] | None = None):
    # ... existing code ...

    if phase_name == 'coding' and task_list:
        # Add task list to system message
        task_text = self._format_task_list(task_list)
        phase_context += f"\n\n**TASK LIST**:\n{task_text}\n"

        # Identify next task
        next_task = self._get_next_task(task_list)
        if next_task:
            phase_context += f"\n**CURRENT TASK**: {next_task['id']} - {next_task['name']}\n"

    return phase_context
```

### 3. Enable Task Tracker Tool

**File**: `workflows/sdlc.yaml`

```yaml
agents:
  - name: planner
    tools:
      - search_codebase
      - think
      - workflow_control
      - task_tracker  # ← ADD THIS

  - name: coder
    tools:
      - execute_bash
      - str_replace_editor
      - task_tracker  # ← ADD THIS
      # ... other tools
```

---

## Conclusion

### Summary of Findings

| Aspect | Status | Details |
|--------|--------|---------|
| **Workflow Structure** | ✅ Working | Phases execute in correct order (planning → coding → testing → review → deployment) |
| **Tool Filtering** | ✅ Working | Each phase has appropriate tool restrictions |
| **Phase Transitions** | ✅ Working | Agents must explicitly call workflow_control to transition |
| **Task Handoff** | ❌ Not Implemented | No mechanism to pass structured task list from planner to coder |
| **Dependency Tracking** | ❌ Not Implemented | No parsing or enforcement of task dependencies |
| **Task State Management** | ❌ Not Implemented | No tracking of which tasks are complete/in-progress |
| **Task Visibility** | ❌ Poor | Coder must parse natural language from conversation history |

### Why "All Phases Appear to Be Planning"

1. **No Structured Task List**: Coder receives plan as text, not as structured data
2. **No Clear Next Task**: Coder must decide which task to do first
3. **Re-Analysis Pattern**: Without clear guidance, coder often re-analyzes requirements
4. **LLM Behavior**: Some models default to "planning mode" when uncertain

### The Core Issue

**The SDLC workflow has phase separation (planning vs. coding vs. testing), but it lacks task-level orchestration within and across phases.**

It's like having a construction project where:
- ✅ You have separate phases: Design → Build → Inspect
- ✅ You move from one phase to the next at the right time
- ❌ But the builders don't have blueprints (structured task list)
- ❌ And they can't see which parts are already built (no state tracking)
- ❌ So they keep asking "what should we build?" (re-planning behavior)

---

## Next Steps for Fixing This Issue

**To make the coding agent understand task dependencies**, you need to:

1. **Add task extraction** from planning phase output
2. **Pass structured task list** to coding phase via workflow_memory
3. **Inject task list** into coder's system message
4. **Enable task_tracker tool** so agents can mark tasks complete
5. **Parse dependencies** from planner's output or have planner specify them explicitly
6. **Validate dependencies** before allowing task execution

**Estimated Effort**:
- Basic task handoff: 4-8 hours
- Dependency parsing: 8-16 hours
- Full task state management: 16-24 hours

**Priority**: **HIGH** - This is core to multi-agent workflow functionality

---

## Appendix: Key Files

| File | Purpose | Current State |
|------|---------|---------------|
| `config.toml` | Configuration | workflow_path = "./workflows/sdlc.yaml" (ACTIVE) |
| `workflows/sdlc.yaml` | Workflow definition | Phases defined, tools filtered, NO task_tracker |
| `openhands/controller/langgraph_controller.py` | Workflow controller | Phase transitions work, NO task extraction |
| `openhands/controller/controller_factory.py` | Controller selection | LangGraphController chosen when workflow_path set |
| `openhands/agenthub/codeact_agent/tools/task_tracker.py` | Task management tool | Available but NOT enabled in workflow |
| `openhands/server/session/agent_session.py` | Session management | Creates LangGraphController when workflow_path set |

**End of Report**
