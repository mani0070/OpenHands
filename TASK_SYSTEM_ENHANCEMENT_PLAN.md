# Task System Enhancement Plan
**Status Review & Implementation Roadmap**

## Current Implementation Status ✅

### ✅ COMPLETED Features

1. **Basic Dependency Parsing** (Regex-based)
   - Location: `_add_task_dependencies()` in `langgraph_controller.py`
   - Patterns: "after task X", "needs task X", "requires task X", "depends on task X"
   - Status: ✅ **IMPLEMENTED** - Basic regex pattern matching

2. **Dependency-Aware Task Execution**
   - Location: `_get_next_task()` in `langgraph_controller.py`
   - Logic: Checks if dependencies are completed before suggesting next task
   - Status: ✅ **IMPLEMENTED** - Single task selection with dependency check

3. **In-Memory Task Persistence**
   - Location: `workflow_memory` dictionary in `langgraph_controller.py`
   - Stores: `task_list`, `completed_task_ids`, `current_task_id`
   - Status: ✅ **IMPLEMENTED** - Session-scoped memory only

4. **Task Status Tracking**
   - Location: `_on_event()` tracking task_tracker calls
   - Updates: `workflow_memory['task_list']` and `completed_task_ids`
   - Status: ✅ **IMPLEMENTED** - Basic tracking

5. **Task Display in UI**
   - Location: `_emit_task_list_to_ui()` and `_format_task_list_for_prompt()`
   - Shows: Task list with dependencies and status
   - Status: ✅ **IMPLEMENTED** - Text-based display

6. **Task Summary on Phase Transition**
   - Location: `_emit_coding_task_summary()`
   - Shows: Summary when entering coding phase
   - Status: ✅ **JUST ADDED** - Acknowledges planner's work

---

## Medium-Term Improvements

### 1. Natural Language Dependency Parsing (LLM-based)
**Priority: HIGH** | **Effort: Medium** | **Status: ❌ NOT IMPLEMENTED**

**Current State:**
- Uses regex patterns only: `r'needs\s+(?:task\s+)?(\d+)'`
- Cannot parse: "Task 2 needs Task 1 to be complete first"
- Cannot parse: "This should be done after creating the database schema"

**Proposed Enhancement:**
```python
def _extract_dependencies_with_llm(self, task_list: list[dict]) -> list[dict]:
    """Use LLM to extract dependencies from natural language.

    Example prompts:
    - "Analyze: 'Implement user login (needs database setup)'"
    - Expected: {"depends_on": ["task_1"]} if task_1 is "database setup"
    """
    # Use lightweight LLM call per task
    # Extract dependency references from notes/title
    # Match to existing task IDs
```

**Implementation Steps:**
1. Create `_extract_dependencies_with_llm()` method
2. Add system prompt for dependency extraction
3. Use lightweight model (e.g., GPT-4o-mini) to minimize cost
4. Parse LLM response to extract task ID references
5. Fallback to regex if LLM fails
6. Add caching to avoid re-processing same tasks

**Files to Modify:**
- `openhands/controller/langgraph_controller.py` - Add new method
- Call from `_add_task_dependencies()` as enhancement layer

---

### 2. Parallel Task Execution
**Priority: HIGH** | **Effort: High** | **Status: ⚠️ PARTIAL**

**Current State:**
- `_get_next_task()` returns **single task**
- Coder agent works on tasks sequentially
- No concurrent task execution

**Proposed Enhancement:**
```python
def _get_next_tasks(self, task_list: list[dict], max_parallel: int = 3) -> list[dict]:
    """Get multiple independent tasks that can be worked on in parallel.

    Returns up to max_parallel tasks where:
    - All dependencies are met
    - Tasks don't conflict (e.g., editing same file)
    """
    ready_tasks = []
    completed_ids = self.workflow_memory.get('completed_task_ids', [])

    for task in task_list:
        if len(ready_tasks) >= max_parallel:
            break

        task_id = task.get('id')
        depends_on = task.get('depends_on', [])

        # Skip if already done
        if task_id in completed_ids or task.get('status') == 'done':
            continue

        # Check dependencies
        if all(dep in completed_ids for dep in depends_on):
            # Check for conflicts with other ready_tasks
            if not self._conflicts_with(task, ready_tasks):
                ready_tasks.append(task)

    return ready_tasks

def _conflicts_with(self, task: dict, other_tasks: list[dict]) -> bool:
    """Check if task conflicts with other tasks (e.g., same file)."""
    # Extract file paths from task notes/title
    # Check for overlapping file modifications
    pass
```

**Implementation Steps:**
1. Modify guidance to instruct coder to work on multiple tasks
2. Add conflict detection (file-level granularity)
3. Update task_tracker to handle multiple in-progress tasks
4. Modify UI to show multiple active tasks
5. Add task interleaving logic (switch if blocked)

**Challenges:**
- File locking/conflict detection
- LLM context management (tracking multiple tasks)
- Error attribution (which task caused the failure?)

---

### 3. Task Persistence (Database/File)
**Priority: MEDIUM** | **Effort: Medium** | **Status: ❌ NOT IMPLEMENTED**

**Current State:**
- Tasks stored in `workflow_memory` (in-memory dict)
- Lost on session restart
- No historical tracking

**Proposed Enhancement:**
```python
# Option 1: File-based persistence (simpler)
def _save_task_list_to_file(self, task_list: list[dict]) -> None:
    """Save task list to workspace/.openhands/tasks.json."""
    import json
    task_file = Path(self.runtime.workspace_path) / '.openhands' / 'tasks.json'
    task_file.parent.mkdir(parents=True, exist_ok=True)

    with open(task_file, 'w') as f:
        json.dump({
            'task_list': task_list,
            'completed_ids': self.workflow_memory['completed_task_ids'],
            'current_phase': self.current_workflow_state,
            'updated_at': datetime.utcnow().isoformat()
        }, f, indent=2)

def _load_task_list_from_file(self) -> list[dict]:
    """Load task list from workspace/.openhands/tasks.json."""
    # Restore on controller initialization
    pass

# Option 2: Database persistence (more robust)
# Use existing database/session.py infrastructure
# Add Task table: id, conversation_id, task_id, title, status, depends_on, created_at
```

**Implementation Steps:**
1. **Phase 1: File-based** (quick win)
   - Save to `.openhands/tasks.json` on task_tracker calls
   - Load on controller init if file exists
   - Add timestamp + conversation_id for tracking

2. **Phase 2: Database** (production-ready)
   - Create `Task` model in `database/tables.py`
   - Add foreign key to `ConversationMetadata`
   - Migrate existing file-based tasks to DB
   - Add query methods for task analytics

**Files to Modify:**
- `openhands/controller/langgraph_controller.py` - Add save/load methods
- `openhands/storage/database/tables.py` - Add Task model (Phase 2)

---

## Long-Term Enhancements

### 4. Visual Task Graph
**Priority: LOW** | **Effort: High** | **Status: ❌ NOT IMPLEMENTED**

**Proposed Enhancement:**
- Use **React Flow** or **D3.js** in frontend
- Render tasks as nodes, dependencies as edges
- Highlight critical path (longest dependency chain)
- Show current task, completed tasks, blocked tasks

**Implementation Steps:**
1. Add `/api/tasks/<conversation_id>` endpoint
2. Return task list with dependency graph data
3. Create `TaskGraphView.tsx` component in frontend
4. Integrate with workflow tab (AAIW-41)
5. Add real-time updates via websocket

**Files to Create:**
- `openhands/server/routes/tasks.py` - New API endpoint
- `frontend/src/components/WorkflowTab/TaskGraph.tsx`

---

### 5. Task Estimation & Progress Bar
**Priority: LOW** | **Effort: Medium** | **Status: ❌ NOT IMPLEMENTED**

**Proposed Enhancement:**
```yaml
# In planner's task_tracker call:
task_list:
  - id: task_1
    title: Create database schema
    estimated_minutes: 15  # NEW FIELD
    status: todo
  - id: task_2
    title: Implement API endpoints
    estimated_minutes: 30  # NEW FIELD
    status: todo
```

**UI Display:**
```
Overall Progress: ████████░░░░░░░░░░ 45% (45 min / 100 min)

Task 1: Create database schema ✓ (15 min)
Task 2: Implement API endpoints ⏳ (30 min, 50% complete)
Task 3: Write tests ⏸ (20 min, waiting for Task 2)
```

**Implementation Steps:**
1. Update planner guidance to include `estimated_minutes`
2. Track actual time spent per task
3. Calculate progress: `sum(completed_estimates) / sum(all_estimates)`
4. Add progress bar to UI
5. Learn from actual vs estimated (ML model for future estimates)

---

### 6. Task Validation
**Priority: MEDIUM** | **Effort: Low** | **Status: ❌ NOT IMPLEMENTED**

**Current Issue:**
- Coder may skip tasks silently
- No verification that all planned tasks are complete

**Proposed Enhancement:**
```python
def _validate_all_tasks_complete(self) -> bool:
    """Check if all tasks from planning are complete before moving to testing.

    Returns:
        bool: True if all tasks done, False if missing tasks
    """
    task_list = self.workflow_memory.get('task_list', [])
    completed_ids = self.workflow_memory.get('completed_task_ids', [])

    incomplete_tasks = []
    for task in task_list:
        task_id = task.get('id')
        status = task.get('status', 'todo')

        if task_id not in completed_ids and status != 'done':
            incomplete_tasks.append(task)

    if incomplete_tasks:
        # Emit warning to UI
        self.event_stream.add_event(
            MessageAction(
                content=f"⚠️ **Incomplete Tasks Warning**\n\n"
                        f"{len(incomplete_tasks)} tasks not completed:\n" +
                        "\n".join(f"- {t['title']}" for t in incomplete_tasks) +
                        "\n\nPlease complete before testing.",
                wait_for_response=False
            ),
            EventSource.AGENT
        )
        return False

    return True
```

**Implementation Steps:**
1. Add `_validate_all_tasks_complete()` method
2. Call from `mark_phase_complete()` when transitioning coding → testing
3. Block transition if validation fails
4. Emit warning with list of incomplete tasks
5. Add option to force proceed (user override)

**Files to Modify:**
- `openhands/controller/langgraph_controller.py` - Add validation

---

## Implementation Priority Ranking

| Feature | Priority | Effort | Impact | Quick Win? | Recommended Phase |
|---------|----------|--------|--------|------------|-------------------|
| Task Validation | HIGH | Low | High | ✅ YES | **Phase 1** |
| LLM Dependency Parsing | HIGH | Medium | High | ⚠️ | **Phase 1** |
| Task Persistence (File) | MEDIUM | Low | Medium | ✅ YES | **Phase 1** |
| Parallel Task Execution | HIGH | High | High | ❌ | **Phase 2** |
| Task Persistence (DB) | MEDIUM | Medium | Medium | ⚠️ | **Phase 2** |
| Progress Bar & Estimation | LOW | Medium | Low | ⚠️ | **Phase 3** |
| Visual Task Graph | LOW | High | Medium | ❌ | **Phase 3** |

---

## Recommended Implementation Plan

### **Phase 1: Quick Wins** (1-2 days)
Focus on high-impact, low-effort improvements:

1. **Task Validation** ✅
   - Prevent phase transition with incomplete tasks
   - ~2-3 hours

2. **File-based Task Persistence** ✅
   - Save to `.openhands/tasks.json`
   - ~3-4 hours

3. **Enhanced Dependency Parsing (LLM)** ⚠️
   - Add LLM layer on top of regex
   - ~4-6 hours

**Total: ~10-13 hours**

### **Phase 2: Core Enhancements** (3-5 days)

4. **Parallel Task Execution** (if needed)
   - Requires conflict detection
   - ~16-20 hours

5. **Database Task Persistence**
   - Production-ready storage
   - ~8-10 hours

**Total: ~24-30 hours**

### **Phase 3: Polish & UX** (5-7 days)

6. **Visual Task Graph**
   - React component + D3.js
   - ~20-24 hours

7. **Progress Bar & Estimation**
   - Time tracking + ML estimates
   - ~12-16 hours

**Total: ~32-40 hours**

---

## Next Steps

Would you like me to:

1. **Start Phase 1** immediately (Task Validation + File Persistence)?
2. **Implement LLM Dependency Parsing** first?
3. **Focus on Parallel Task Execution** for maximum throughput?
4. **Create detailed specs** for one specific feature?

Let me know which features are most critical for your workflow!
