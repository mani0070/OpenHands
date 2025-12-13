# Task Handoff Quick Start Guide

**Date**: December 12, 2025
**Purpose**: Test the new task handoff system between planner and coder agents

---

## What Was Implemented

✅ **Task Tracker Tool** enabled for all agents (planner, coder, tester, reviewer)
✅ **Task Extraction** from planning phase via task_tracker calls or message parsing
✅ **Task Handoff** via workflow_memory to coding phase
✅ **Dependency Tracking** automatically inferred from task descriptions
✅ **Next Task Identification** based on completed tasks and dependencies
✅ **UI Updates** showing task list with progress indicators

---

## How to Test

### 1. Access the Application

Open browser: http://localhost:3000

### 2. Test Simple Task Handoff

**User Request**:
```
Create a Python hello world application with:
- A main.py file
- A function that prints "Hello, World!"
- Command-line argument support for custom name
- Error handling
```

**Expected Planner Behavior**:
1. Analyzes the request
2. Uses `task_tracker` tool to create structured task list:
   ```python
   task_tracker(
       command='plan',
       task_list=[
           {"id": "task_1", "title": "Create main.py file", "status": "todo"},
           {"id": "task_2", "title": "Implement hello function", "status": "todo"},
           {"id": "task_3", "title": "Add argparse for CLI", "status": "todo"},
           {"id": "task_4", "title": "Add error handling", "status": "todo"},
           {"id": "task_5", "title": "Test with various inputs", "status": "todo"}
       ]
   )
   ```
3. Calls `workflow_control(action='complete', message='Planning complete: 5 tasks created')`

**Expected System Behavior**:
1. Controller extracts task list from task_tracker call
2. Stores in workflow_memory
3. Transitions to coding phase
4. Sends formatted task list to UI:
   ```
   📋 Task Handoff to CODING Phase

   → ⏳ Task 1: Create main.py file ← CURRENT TASK
      Status: Ready to start

   ⏳ Task 2: Implement hello function
      Status: Ready to start

   ...

   🎯 YOUR IMMEDIATE ACTION
   Start with: task_1 - Create main.py file
   ```

**Expected Coder Behavior**:
1. Sees formatted task list in system message
2. Starts with Task 1 (highlighted with →)
3. Creates main.py
4. Updates task_tracker: `task_1` status='done'
5. Automatically moves to Task 2
6. Implements hello function
7. Updates task_tracker: `task_2` status='done'
8. Continues until all tasks complete
9. Calls `workflow_control(action='complete', message='Implementation complete: 5 tasks done')`

### 3. Test Dependency Tracking

**User Request**:
```
Create a REST API with:
- Database schema
- User model (needs database schema)
- Authentication endpoints (needs user model)
- Input validation (needs user model)
- Integration tests (needs all of the above)
```

**Expected Planner Output**:
```python
task_tracker(
    command='plan',
    task_list=[
        {
            "id": "task_1",
            "title": "Design database schema",
            "status": "todo",
            "notes": "Define tables and relationships"
        },
        {
            "id": "task_2",
            "title": "Implement user model",
            "status": "todo",
            "notes": "Needs database schema (task 1)"
        },
        {
            "id": "task_3",
            "title": "Create auth endpoints",
            "status": "todo",
            "notes": "Requires user model (task 2)"
        },
        {
            "id": "task_4",
            "title": "Add input validation",
            "status": "todo",
            "notes": "Depends on user model (task 2)"
        },
        {
            "id": "task_5",
            "title": "Write integration tests",
            "status": "todo",
            "notes": "Needs all previous tasks (1, 2, 3, 4)"
        }
    ]
)
```

**Expected Dependency Detection**:
```python
# System automatically parses "needs", "requires", "depends on"
task_1: depends_on = []
task_2: depends_on = ['task_1']
task_3: depends_on = ['task_2']
task_4: depends_on = ['task_2']
task_5: depends_on = ['task_1', 'task_2', 'task_3', 'task_4']
```

**Expected Execution Order**:
1. task_1 (no dependencies)
2. task_2 (task_1 complete)
3. task_3 or task_4 (both only need task_2, can choose either)
4. task_4 or task_3 (whichever wasn't done)
5. task_5 (all dependencies met)

**UI Should Show**:
```
→ ✅ Task 1: Design database schema ← CURRENT TASK
   Status: ✓ Complete

⏳ Task 2: Implement user model
   Status: Ready to start

⏳ Task 3: Create auth endpoints
   Status: Waiting for task_2

⏳ Task 4: Add input validation
   Status: Waiting for task_2

⏳ Task 5: Write integration tests
   Status: Waiting for task_1, task_2, task_3, task_4
```

### 4. Test Fallback Parsing

**If planner doesn't use task_tracker** (testing backward compatibility):

Planner writes:
```
I've analyzed your request. Here's the implementation plan:

1. Create config.py with settings
2. Implement database connection
3. Add error logging
4. Write unit tests
```

**Expected System Behavior**:
1. `_parse_task_list_from_messages()` detects numbered list
2. Converts to structured format:
   ```python
   [
       {"id": "task_1", "title": "Create config.py with settings", "status": "todo"},
       {"id": "task_2", "title": "Implement database connection", "status": "todo"},
       {"id": "task_3", "title": "Add error logging", "status": "todo"},
       {"id": "task_4", "title": "Write unit tests", "status": "todo"}
   ]
   ```
3. Passes to coder as structured task list

---

## What to Monitor

### 1. Docker Logs

```bash
cd /Users/manichand/agentic-ai-mani/opendevin
docker compose logs -f | grep -E "task|Task|workflow|Workflow|phase|Phase"
```

**Look for**:
- `[LangGraphController] Extracted X tasks from planning phase`
- `[TaskTracker] Updated task list: X tasks, Y complete`
- `[LangGraphController] Phase transition complete: coding`
- Task dependency logs showing `depends_on` arrays

### 2. UI Messages

**In planning phase**, look for:
- Planner calling `task_tracker` tool
- Task list being created

**At transition**, look for:
- `📋 Task Handoff to CODING Phase` message
- Formatted task list with checkboxes
- `→ CURRENT TASK` marker

**In coding phase**, look for:
- Coder implementing tasks one by one
- Task status updates (todo → in_progress → done)
- Progress through task list

### 3. System Message Verification

**Planner should receive**:
```
**REQUIRED WORKFLOW**:
1. Analyze the user's request
2. Search the workspace if needed
3. **Call task_tracker with command='plan' and a structured task_list**
4. Call workflow_control(action='complete')
```

**Coder should receive**:
```
## 📋 TASK LIST

→ ⏳ Task 1: [task title] ← CURRENT TASK
   Status: Ready to start

...

## 🎯 YOUR IMMEDIATE ACTION
Start with: task_1 - [task title]
When complete, use task_tracker to mark it as done.
```

---

## Success Indicators

✅ **Planner uses task_tracker** - Check conversation for tool call
✅ **Task list extracted** - Check logs for "Extracted X tasks"
✅ **Task list in UI** - See formatted task list with checkboxes
✅ **Current task highlighted** - See → marker on first task
✅ **Coder starts with task_1** - Doesn't re-plan, just implements
✅ **Task status updates** - Tasks marked as done sequentially
✅ **Dependencies respected** - Tasks execute in correct order
✅ **No re-planning** - Coder doesn't ask "what should I do?"

---

## Troubleshooting

### Issue: Planner doesn't use task_tracker

**Symptom**: Planner writes numbered list in message instead

**Solution**: This is expected - fallback parsing will work. But to encourage task_tracker:
- Add more specific instructions in user prompt
- Example: "Please create a structured task plan using the task_tracker tool"

### Issue: No task list visible in coding phase

**Check**:
1. Docker logs: Did task extraction succeed?
   ```bash
   docker compose logs | grep "Extracted.*tasks"
   ```
2. Check workflow_memory in logs
3. Verify task_tracker tool is in planner's tool list

**Fix**: Restart containers to reload YAML config
```bash
docker compose down && docker compose up -d
```

### Issue: Tasks executing out of order

**Check**:
- Are dependencies detected correctly?
- Look for logs showing `depends_on` arrays

**Debug**:
```bash
docker compose logs | grep "depends_on"
```

### Issue: Coder re-plans instead of executing

**Possible causes**:
1. Task list not in system message (check logs)
2. Task list too vague (planner should be more specific)
3. System message formatting issue

**Fix**: Check system message in logs:
```bash
docker compose logs | grep -A 20 "Phase transition complete: coding"
```

---

## Validation Commands

### Check if task_tracker is available

```bash
# Should show task_tracker in planner's tools
docker compose logs | grep -i "task_tracker"
```

### Verify YAML loaded correctly

```bash
# Should show "Loaded workflow config: SDLC Workflow"
docker compose logs | grep "workflow config"
```

### Monitor task progress

```bash
# Real-time monitoring
docker compose logs -f --tail=100
```

---

## Expected Log Output

### On Planning Phase Start

```
[LangGraphController] Transitioning to phase: planning
[LangGraphController] Phase transition complete: planning (agent: planner)
```

### When Planner Uses task_tracker

```
[Agent] Calling tool: task_tracker with args: {"command": "plan", "task_list": [...]}
```

### On Planning Complete

```
[LangGraphController] Workflow control: complete - Planning complete: 5 tasks created
[LangGraphController] Marked phase complete: planning
[LangGraphController] Extracted 5 tasks from planning phase
  - Task task_1: Create main.py (depends_on: [])
  - Task task_2: Implement function (depends_on: ['task_1'])
```

### On Transition to Coding

```
[LangGraphController] Transitioning to phase: coding
[LangGraphController] Phase transition complete: coding (agent: coder)
```

### During Coding Phase

```
[TaskTracker] Updated task list: 5 tasks, 1 complete
[TaskTracker] Updated task list: 5 tasks, 2 complete
[TaskTracker] Updated task list: 5 tasks, 3 complete
```

### On Coding Complete

```
[LangGraphController] Workflow control: complete - Implementation complete: 5 tasks done
[LangGraphController] Marked phase complete: coding
```

---

## Quick Reference

### Task Structure

```python
{
    "id": "task_1",              # Unique identifier
    "title": "Create file X",    # Brief description
    "status": "todo",            # todo | in_progress | done
    "notes": "Details...",       # Optional context
    "depends_on": ["task_0"]     # Array of dependency task IDs
}
```

### Dependency Keywords Detected

- "after task X"
- "needs task X"
- "requires task X"
- "depends on task X"
- "(needs: task X)"

### Workflow Control Commands

```python
# Planning complete
workflow_control(action='complete', message='Planning complete: X tasks')

# Coding complete
workflow_control(action='complete', message='Implementation complete: X tasks done')

# Need help
workflow_control(action='human_input', message='Question...')

# Blocked
workflow_control(action='fail', message='Reason', error_details='Details')
```

---

## Next Test After Success

Once basic task handoff works:

1. **Complex dependencies** - Test with branching dependencies
2. **Task updates** - Test adding/removing tasks mid-execution
3. **Parallel tasks** - Multiple tasks with same dependencies
4. **Error recovery** - What happens if a task fails?
5. **Multi-phase** - Test task list visibility in testing/review phases

---

## Contact/Support

See main documentation:
- `TASK_DEPENDENCY_INVESTIGATION_REPORT.md` - Original analysis
- `TASK_HANDOFF_IMPLEMENTATION_SUMMARY.md` - Full implementation details
- `AAIW-43_PHASE4_DAY3_REDESIGN_QUICK_START.md` - StateGraph controller docs

**Ready to test!** 🚀

---

## End of Quick Start Guide
