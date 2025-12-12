# Terminal State Fix for LangGraphController

## Problem
When the SDLC workflow reached the `end` phase (defined as `type: finish` in YAML), the controller would:
1. Successfully transition from `deployment → end`
2. Enter the `end` state as `current_workflow_state`
3. Try to run an agent step for the `end` phase
4. Find no agent configured (by design for terminal states)
5. Emit warning "No agent configured for phase end"
6. Wait indefinitely for input instead of finalizing

## Root Cause
The `_transition_to_next_state()` method correctly set `AgentState.FINISHED` when detecting `next_state == 'end'`, but **after** that transition completed, the main loop would call `_step()` with `current_workflow_state = 'end'`, attempting to run an agent that doesn't exist.

Terminal states (`type: finish` or `end`) should **not** try to execute agent steps—they should immediately finalize the workflow.

## Solution
Added `_is_terminal_state()` and overrode `_step()` in `LangGraphController` to:
1. Check if `current_workflow_state` is terminal before attempting agent step
2. If terminal, emit completion message and set `AgentState.FINISHED`
3. Return early without calling `super()._step()`

## Changes
**File**: `openhands/controller/langgraph_controller.py`

### Added Methods
```python
def _is_terminal_state(self) -> bool:
    """Check if current workflow state is terminal (finish)."""
    state_config = self._get_current_state_config()
    state_type = state_config.get('type', '')
    return state_type == 'finish' or self.current_workflow_state == 'end'

async def _step(self) -> None:
    """Override to check for terminal states before agent step."""
    if self._is_terminal_state():
        if self.state.agent_state != AgentState.FINISHED:
            # Finalize workflow
            self.completed_states.append(self.current_workflow_state)
            # Emit completion message
            self.state.agent_state = AgentState.FINISHED
        return
    await super()._step()
```

## Testing
After deploying this fix:
1. Run a workflow that completes successfully
2. Verify the `deployment → end` transition shows "🎉 Workflow Complete!"
3. Verify no "No agent configured for phase end" warning
4. Verify UI shows FINISHED state, not AWAITING_USER_INPUT

## Related Files
- `workflows/sdlc.yaml` - Defines `end: { type: finish }`
- `openhands/controller/agent_controller.py` - Parent `_step()` method
- `openhands/core/schema/agent.py` - `AgentState.FINISHED` enum

## Date
2025-12-12
