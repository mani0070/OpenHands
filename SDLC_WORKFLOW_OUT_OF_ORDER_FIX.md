# SDLC Workflow Out-of-Order Execution Fix

**Date**: December 12, 2025
**Issue**: Workflow executing all phases out of order, completing before work is done
**Status**: Fixed - 2 critical bugs found and patched

---

## Problem Description

The SDLC workflow was exhibiting severe out-of-order execution:

1. ❌ All phases (Planning, Coding, Testing, Review, Deployment) showed as "Completed" immediately
2. ❌ Planner agent was creating files and running code during planning phase
3. ❌ Workflow raced through all transitions without waiting for actual work
4. ❌ Phases completed before agents even started their tasks

### Observed Behavior (Screenshot)
- **Planning**: Completed ✅
- **Coding**: Completed ✅
- **Testing**: Completed ✅
- **Review**: Completed ✅
- **Deployment**: Completed ✅
- **Current Phase**: End (In Progress)

But in the activity log:
- Agent edited `welcome_holiday.py` during planning
- Agent ran `python /workspace/welcome_holiday.py` during planning
- All phases transitioned automatically without agent signaling completion

---

## Root Causes Found

### Bug #1: Planner Had Implementation Tools ❌

**Location**: `workflows/sdlc.yaml` (lines 5-12)

```yaml
# BEFORE (BROKEN):
agents:
  - name: planner
    type: SWEAgent
    role: Requirements analysis and planning
    tools:
      - search_codebase
      - execute_bash      # ❌ WRONG - allows code execution
      - str_replace_editor # ❌ WRONG - allows file editing
      - think
      - workflow_control
```

**Impact**: The planner could execute bash and edit files, so it immediately started implementing instead of planning.

**Fix Applied**:
```yaml
# AFTER (FIXED):
agents:
  - name: planner
    type: SWEAgent
    role: Requirements analysis and planning
    tools:
      - search_codebase  # Can search existing code for context
      - think            # Can reason about requirements
      - workflow_control # Can signal completion and move to next phase
      # NOTE: No execute_bash or str_replace_editor - planning should not implement!
```

### Bug #2: Auto-Phase-Detection Triggering False Transitions ❌

**Location**: `openhands/controller/langgraph_controller.py` (lines 488-565)

The LangGraphController had auto-detection logic that completed phases whenever it saw patterns like:
- `"PHASE: PLANNING"` in agent messages
- `"PHASE 3: IMPLEMENT"` in agent messages
- `"PHASE: CODING → TESTING"` transitions

```python
# BROKEN CODE:
if isinstance(event, MessageAction) and event.source == EventSource.AGENT:
    # Detect patterns like "PHASE: PLANNING → CODING"
    transition_pattern = r'(?:##\s*)?PHASE:\s*(\w+)\s*→\s*(\w+)'
    match = re.search(transition_pattern, event.content, re.IGNORECASE)
    if match:
        from_phase = match.group(1).lower()
        to_phase = match.group(2).lower()
        # Auto-complete phase based on message!
        self.mark_phase_complete(self.current_workflow_state)
```

**Impact**:
- Agent would say "Planning for the project..."
- Controller detected "PLANNING" keyword
- Controller auto-completed planning phase
- Workflow transitioned to coding immediately
- This cascaded through all phases

**Fix Applied**:
```python
# DISABLED: Auto-phase-detection was causing premature transitions
# Agents MUST explicitly call workflow_control to transition phases
if False and isinstance(event, MessageAction) and event.source == EventSource.AGENT:
    # ... all auto-detection logic disabled
```

---

## How the Bugs Worked Together

```
User: "Create a holiday welcome app in Python"
  ↓
Planner starts (has execute_bash + str_replace_editor)
  ↓
Planner says: "I'll plan this... PLANNING the implementation"
  ↓
Auto-detection sees "PLANNING" keyword → marks planning complete
  ↓
Workflow transitions to Coding phase
  ↓
Coder says: "CODING the solution..."
  ↓
Auto-detection sees "CODING" → marks coding complete
  ↓
... cascades through all phases in milliseconds
  ↓
All phases completed, no actual work done ❌
```

---

## The Correct Workflow Flow

### Phase 1: Planning ✅
```
User: "Create a holiday welcome app in Python"
  ↓
Planner (tools: search_codebase, think, workflow_control)
  ↓
Planner analyzes requirements
Planner searches existing code for context
Planner creates written plan in message
  ↓
Planner EXPLICITLY calls:
  workflow_control(action='complete', message='Planning complete: 3 tasks identified')
  ↓
Controller detects WorkflowControlObservation
Controller marks planning complete
Controller transitions to coding
```

### Phase 2: Coding ✅
```
Coder (tools: str_replace_editor, execute_bash, ...)
  ↓
Coder receives plan via context handoff
Coder creates welcome_holiday.py
Coder implements solution
  ↓
Coder EXPLICITLY calls:
  workflow_control(action='complete', message='Implementation complete')
  ↓
Controller transitions to testing
```

### And so on... ✅

---

## Fixes Applied

### Fix #1: Tool Configuration
**File**: `workflows/sdlc.yaml`

Removed `execute_bash` and `str_replace_editor` from planner agent.

**Result**: Planner can now ONLY:
- Search code
- Think/reason
- Signal completion

### Fix #2: Disable Auto-Detection
**File**: `openhands/controller/langgraph_controller.py`

Wrapped auto-detection logic in `if False` to disable it completely.

**Result**: Phases can ONLY transition when:
1. Agent explicitly calls `workflow_control(action='complete', ...)`
2. Agent emits `WorkflowControlObservation`
3. Controller's `_handle_workflow_control()` method processes it

---

## Deployment

```bash
cd /Users/manichand/agentic-ai-mani/opendevin

# Rebuild with fixes
docker compose down
docker compose up -d --build

# Monitor for correct behavior
docker compose logs -f | grep -i "workflow\|planning\|transition"
```

---

## Testing the Fix

### Start New Conversation

1. Navigate to http://localhost:3000
2. **Important**: Start a NEW conversation (old one has bad state)
3. Ask: "Create a simple Python greeting app"

### Expected Behavior After Fix

```
┌─────────────────────────────────────────────────┐
│ Phase: Planning                                 │
│ Status: In Progress                             │
├─────────────────────────────────────────────────┤
│ Planner thinks...                               │
│ "I'll analyze the requirements..."              │
│ "This needs: 1. greeting function               │
│              2. user input                      │
│              3. formatted output"               │
│                                                 │
│ Then calls workflow_control(action='complete')  │
└─────────────────────────────────────────────────┘
                      ↓
┌─────────────────────────────────────────────────┐
│ Phase: Coding                                   │
│ Status: In Progress                             │
├─────────────────────────────────────────────────┤
│ Coder implements...                             │
│ Creates greeting.py                             │
│ Writes the code                                 │
│                                                 │
│ Then calls workflow_control(action='complete')  │
└─────────────────────────────────────────────────┘
```

### Warning Signs of Regression

If you see this again:
- ❌ All phases complete immediately
- ❌ Planner creating files
- ❌ "Auto-completed phase based on..." in logs
- ❌ Multiple phase transitions in 1 second

Then:
1. Check `workflows/sdlc.yaml` - verify planner has no implementation tools
2. Check `langgraph_controller.py` line 490 - verify auto-detection is disabled (`if False`)
3. Check Docker build included latest code

---

## Why This Design is Correct

### 1. Tool Restriction = Phase Discipline
Each phase gets ONLY tools appropriate for its role:
- **Planning**: No implementation tools → can't implement, must plan
- **Coding**: Implementation tools → can create/edit files
- **Testing**: Testing tools → can run tests

### 2. Explicit Transitions Only
Agents MUST call `workflow_control` - no magic, no auto-detection, no guessing.

### 3. Observable State Changes
Every transition creates a `WorkflowControlObservation` that:
- Is logged
- Is visible in UI
- Can be debugged
- Can be tested

### 4. System Message Enforcement
Each phase's system message explicitly states:

```
**CRITICAL WORKFLOW RULES**:
1. You can ONLY use the tools listed above.
2. **YOU MUST call workflow_control when your work is complete**
3. This is NOT optional.

**MANDATORY**: When you finish, IMMEDIATELY call:
workflow_control(action='complete', message='Brief summary')
```

---

## Architecture Principles

### Tool Configuration is Security
Tools define what agents CAN do, not what they SHOULD do:
```python
# Planner CANNOT implement
tools: [search_codebase, think, workflow_control]

# Coder CAN implement
tools: [str_replace_editor, execute_bash, ...]
```

### Explicit Over Implicit
```python
# ❌ IMPLICIT (broken):
"I'll plan this"  # controller guesses → auto-completes

# ✅ EXPLICIT (correct):
workflow_control(action='complete', message='...')  # clear intent
```

### Single Source of Truth
Phase transitions happen in ONE place:
```python
def _handle_workflow_control(self, observation):
    if action == 'complete':
        self.mark_phase_complete(self.current_workflow_state)
        # Transition occurs HERE and ONLY here
```

---

## Related Documentation

- **Original Issue**: `SDLC_WORKFLOW_PLANNING_PHASE_FIX.md` (partial fix)
- **Tool Implementation**: `AAIW-45_PHASE2_SUMMARY.md` (WorkflowControl tool)
- **Phase Transitions**: `AAIW-45_PHASE3_ISSUE3.3_SUMMARY.md` (transition wiring)
- **Tool Filtering**: `AAIW-45_PHASE2_QUICK_START.md` (Issue 2.2)
- **Workflow Design**: `IMPLEMENTATION_PLAN_10_12_25.md`

---

## Lessons Learned

### 1. Auto-Detection is Dangerous
"Helpful" auto-detection logic caused the entire workflow to break. Explicit is better than implicit.

### 2. Tool Configuration is Critical
The planner having implementation tools violated phase boundaries and broke the entire workflow model.

### 3. Test with Fresh State
Old conversations retain bad state - always test workflow fixes with a new conversation.

### 4. Log Everything
Without detailed logging, these bugs would have been impossible to diagnose.

---

## Status

- ✅ Bug #1 (Tool Configuration) - Fixed
- ✅ Bug #2 (Auto-Detection) - Fixed
- ✅ Code Changes - Applied
- ✅ Documentation - Created
- 🔄 Docker Rebuild - In Progress
- ⏳ User Testing - Awaiting

---

## Next Steps

1. **Complete Docker rebuild** - Wait for `docker compose up -d --build` to finish
2. **Start new conversation** - Old conversation has bad state
3. **Test workflow** - Verify planning phase stays in planning mode
4. **Monitor transitions** - Watch logs for proper `workflow_control` calls
5. **Verify phase boundaries** - Confirm each agent uses only its assigned tools

---

## Quick Verification Commands

```bash
# 1. Check planner tools
cat workflows/sdlc.yaml | grep -A 10 "name: planner" | grep tools -A 5

# Expected output (no execute_bash or str_replace_editor):
#   tools:
#     - search_codebase
#     - think
#     - workflow_control

# 2. Check auto-detection is disabled
grep -n "if False and isinstance" openhands/controller/langgraph_controller.py

# Expected output:
#   490:        if False and isinstance(event, MessageAction) and event.source == EventSource.AGENT:

# 3. Check service is running
docker compose ps

# Expected output:
#   openhands-app-   Up ...

# 4. Monitor workflow behavior (in new terminal)
docker compose logs -f | grep -E "workflow_control|phase transition|Transitioning to phase"
```

---

## Contact

If workflow still exhibits out-of-order execution:
1. Check both fixes are applied (see Quick Verification Commands above)
2. Verify Docker rebuild completed successfully
3. **Start a NEW conversation** - old ones have corrupted state
4. Check logs for "Auto-completed phase" messages (shouldn't exist)
5. Verify planner doesn't have execute_bash or str_replace_editor tools

---

**End of Fix Documentation**
