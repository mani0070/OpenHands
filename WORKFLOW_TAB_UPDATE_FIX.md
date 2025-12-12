# Workflow Tab Update Fix

## Problem
The workflow tab was not updating to show phase transitions even though:
- The agent was announcing phase transitions (e.g., "PHASE: PLANNING → CODING")
- The new tools for each phase were being shown correctly
- The workflow API endpoint was returning data

## Root Cause
The LangGraphController workflow system requires **explicit tool calls** to `workflow_control` to mark phases complete and trigger transitions. However:

1. **Agent wasn't using the tool**: Despite having `workflow_control` in its toolkit and clear instructions to use it, the agent was only announcing transitions in natural language without calling the tool.

2. **No fallback detection**: There was no mechanism to detect when an agent announces a phase transition in its message text and automatically complete the phase.

## Solution Implemented
Added **automatic phase transition detection** in `LangGraphController._on_event()` to parse agent messages for phase transition patterns:

```python
# Detect patterns like "PHASE: PLANNING → CODING" or "## PHASE: PLANNING → CODING"
transition_pattern = r'(?:##\s*)?PHASE:\s*(\w+)\s*→\s*(\w+)'
match = re.search(transition_pattern, event.content, re.IGNORECASE)

if match:
    from_phase = match.group(1).lower()
    to_phase = match.group(2).lower()

    # Verify it's a valid transition from current state
    if from_phase == self.current_workflow_state:
        # Mark current phase complete and transition
        self.mark_phase_complete(self.current_workflow_state)
```

This provides a **robust fallback** that works even when the agent forgets to call `workflow_control` explicitly.

## Files Modified
- `/openhands/controller/langgraph_controller.py` - Added phase transition detection in `_on_event()`

## Testing
### Expected Behavior (After Fix)
1. Start a new conversation with workflow enabled
2. Agent announces "PHASE: PLANNING → CODING" in message
3. Workflow tab automatically updates to show "Coding" phase
4. Agent proceeds with coding phase tools

### Verification Commands
```bash
# Check if phase transitions are detected
docker compose logs --tail=100 openhands | grep -i "detected phase transition"

# Check current workflow state via API
curl -s http://localhost:3000/api/conversations/<conversation_id>/workflow | jq '.current_state'
```

## Notes for Future Improvements
1. **Strengthen prompt adherence**: Update agent system prompts to make `workflow_control` usage more explicit and required.

2. **Add validation**: Detect when an agent completes work without calling `workflow_control` and prompt it to make the call.

3. **Monitoring**: Add metrics to track how often agents use `workflow_control` vs. relying on fallback detection.

4. **Multi-pattern support**: Extend detection to handle more transition announcement formats:
   - "Moving to coding phase"
   - "Transitioning from planning to coding"
   - "Now entering: coding"

## Related Documentation
- `AAIW-41_WORKFLOW_TAB_SUMMARY.md` - Original workflow tab implementation
- `AAIW-43_LANGGRAPH_MIGRATION_PLAN.md` - LangGraph controller architecture
- `/openhands/agenthub/codeact_agent/tools/workflow_control.py` - Workflow control tool implementation
