# Testing Phase File Edit Restriction

**Date:** 2025-01-30
**Commit:** 461f2475d
**Branch:** aaiw-43-langgraph-migration

## Problem

The tester agent was editing application code (e.g., `main.py`) during the testing phase, violating the separation of concerns principle. Testing phase should only create/edit test files, not modify application code.

## Root Cause

- Tester agent had `str_replace_editor` tool with no path restrictions
- Could edit ANY file in the workspace
- No validation logic to enforce phase-specific file access rules

## Solution

Added path validation in `LangGraphController._on_event()` to intercept `FileEditAction` events during testing phase:

### Implementation Details

**File:** `openhands/controller/langgraph_controller.py`

**Location:** Lines 902-945 in `_on_event()` method

**Logic:**
1. Detect if event is a `FileEditAction` with editing commands (`create`, `str_replace`, `insert`, `write`)
2. Check if current phase is `testing`
3. Validate file path starts with `tests/` or `workspace/tests/`
4. If path validation fails:
   - Block the action (return early without processing)
   - Create `ErrorObservation` with clear message
   - Add observation to event stream so agent sees it
   - Suggest transitioning back to coding phase for bug fixes

### Code Snippet

```python
# TESTING PHASE FILE EDIT RESTRICTION
# Block edits to files outside tests/ directory during testing phase
if (
    isinstance(event, FileEditAction)
    and self.current_workflow_state == 'testing'
    and event.command in ['create', 'str_replace', 'insert', 'write']
):
    # Normalize path to check if it's under tests/
    path = event.path.lstrip('/')
    if not path.startswith('tests/') and not path.startswith('workspace/tests/'):
        # Block the edit and return error observation
        error_msg = (
            f'❌ TESTING PHASE RESTRICTION: Cannot edit file outside tests/ directory.\n\n'
            f'You attempted to edit: {event.path}\n\n'
            f'During the testing phase, you can ONLY:\n'
            f'  ✅ Create/edit files in tests/ directory\n'
            f'  ✅ Run pytest and analyze results\n'
            f'  ✅ Search and view application code (read-only)\n\n'
            f'❌ You CANNOT edit application code during testing.\n\n'
            f'If you need to fix bugs in application code:\n'
            f'  1. Document the issues found during testing\n'
            f'  2. Call workflow_control(phase="coding", reason="bug fixes needed")\n'
            f'  3. Fix the bugs in the coding phase\n'
            f'  4. Return to testing phase to verify fixes'
        )
        logger.warning(
            f'[LangGraphController] Blocked edit to {event.path} during testing phase'
        )
        # Create error observation and add to event stream
        error_obs = ErrorObservation(
            content=error_msg,
            extras={'blocked_path': event.path, 'phase': 'testing'},
        )
        # Add to event stream so agent sees it
        self.event_stream.add_event(error_obs, EventSource.AGENT)
        return  # Don't process the action further
```

## Behavior

### ✅ Allowed in Testing Phase
- Create/edit files under `tests/` directory
- Run pytest and other test commands
- Search and view application code (read-only)
- Use `workflow_control` to transition phases

### ❌ Blocked in Testing Phase
- Edit application code (`main.py`, `src/*.py`, etc.)
- Create files outside `tests/` directory
- Any `str_replace_editor` operation on non-test files

### Error Message to Agent
When tester attempts to edit non-test files, they receive:
```
❌ TESTING PHASE RESTRICTION: Cannot edit file outside tests/ directory.

You attempted to edit: /workspace/main.py

During the testing phase, you can ONLY:
  ✅ Create/edit files in tests/ directory
  ✅ Run pytest and analyze results
  ✅ Search and view application code (read-only)

❌ You CANNOT edit application code during testing.

If you need to fix bugs in application code:
  1. Document the issues found during testing
  2. Call workflow_control(phase="coding", reason="bug fixes needed")
  3. Fix the bugs in the coding phase
  4. Return to testing phase to verify fixes
```

## Testing

1. Start workflow with LangGraph controller
2. Transition to testing phase
3. Attempt to edit `main.py` → Should be blocked with clear error
4. Attempt to create `tests/test_main.py` → Should succeed
5. Transition back to coding phase
6. Edit `main.py` → Should succeed (no restriction in coding phase)

## Related Issues

- **AAIW-43**: LangGraph migration and workflow improvements
- **Original Issue**: Tester editing application code when it should only create/edit test files

## Impact

- ✅ Enforces separation of concerns between coding and testing phases
- ✅ Prevents accidental corruption of application code during testing
- ✅ Clear guidance to agent on how to properly handle bug fixes
- ✅ No impact on other phases (coding, planning, etc.)
- ✅ Maintains workflow integrity

## Future Improvements

Could extend this pattern to:
1. Add similar restrictions for other phases (e.g., review phase should be read-only)
2. Make path patterns configurable in `workflows/sdlc.yaml`
3. Add file type restrictions (e.g., no editing `.env` files)
4. Implement allowlist/denylist per phase

## Deployment

**Status:** ✅ Committed and pushed
**Commit Hash:** 461f2475d
**Container:** Restarted successfully
**Branch:** aaiw-43-langgraph-migration
