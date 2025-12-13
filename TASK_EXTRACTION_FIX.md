# Task Extraction Fix - Phase 1 Critical Bug

## Issue Summary
Tasks created by the planner agent were not being captured in `workflow_memory['task_list']`, causing the workflow to block with the error:
```
[TaskEnforcement] Cannot complete planning without tasks
```

## Root Cause Analysis

### What Was Happening
1. ✅ Planner agent calls `task_tracker` tool correctly
2. ✅ `function_calling.py` creates `TaskTrackingAction` with task list
3. ✅ Runtime processes `TaskTrackingAction` and returns `TaskTrackingObservation`
4. ❌ **BUT** `_extract_task_list_from_planning()` was NOT finding the tasks

### Why It Failed
The extraction logic in `langgraph_controller.py` was looking for the wrong event type:

**Before (BROKEN):**
```python
for event in self.event_stream.get_events():
    if isinstance(event, Action):
        if hasattr(event, 'tool') and event.tool == 'task_tracker':
            # Extract from tool args
```

**Problem:**
- `TaskTrackingAction` does NOT have a `tool` attribute
- It's a standalone Action with `action == ActionType.TASK_TRACKING`
- The extraction was looking for MessageAction with tool="task_tracker", not TaskTrackingAction

### Code Flow (Before Fix)
```
Agent → TaskTrackingAction (command='plan', task_list=[...])
    ↓
Runtime → TaskTrackingObservation
    ↓
Controller._extract_task_list_from_planning()
    ↓
Searches for: event.tool == 'task_tracker'  ❌ NOT FOUND
    ↓
Returns: empty list
    ↓
mark_phase_complete('planning')
    ↓
Checks: task_list is empty
    ↓
ERROR: "Cannot complete planning without tasks"
```

## Solution

Updated `_extract_task_list_from_planning()` to check for `TaskTrackingAction` events directly:

**After (FIXED):**
```python
from openhands.events.action.agent import TaskTrackingAction

for event in self.event_stream.get_events():
    if isinstance(event, TaskTrackingAction):
        if event.command == 'plan' and event.task_list:
            task_list = event.task_list
            logger.info(f'[TaskExtraction] Found TaskTrackingAction with {len(task_list)} tasks')
            break
```

### Code Flow (After Fix)
```
Agent → TaskTrackingAction (command='plan', task_list=[...])
    ↓
Runtime → TaskTrackingObservation
    ↓
Controller._extract_task_list_from_planning()
    ↓
Searches for: isinstance(event, TaskTrackingAction) ✅ FOUND
    ↓
Extracts: task_list from event.task_list
    ↓
Returns: task_list with N tasks
    ↓
mark_phase_complete('planning')
    ↓
Checks: task_list has N tasks ✅
    ↓
Stores: workflow_memory['task_list'] = task_list
    ↓
SUCCESS: Planning phase complete, transitions to coding
```

## File Changed
- `openhands/controller/langgraph_controller.py` (lines 1183-1205)

## Impact
- ✅ Tasks are now properly extracted from TaskTrackingAction events
- ✅ Planning phase can complete successfully
- ✅ Workflow can transition to coding phase
- ✅ Coding agent receives task list to work on

## Testing
1. Start a new conversation
2. Ask agent to create a Python hello world with tasks
3. Verify in logs:
   - `[TaskExtraction] Found TaskTrackingAction with N tasks`
   - `Marked phase complete: planning`
   - Workflow transitions to coding phase
   - Tasks appear in Workflow UI

## Related Files
- `openhands/events/action/agent.py` - TaskTrackingAction definition
- `openhands/runtime/base.py` - TaskTrackingAction runtime handler
- `openhands/agenthub/codeact_agent/function_calling.py` - task_tracker tool
