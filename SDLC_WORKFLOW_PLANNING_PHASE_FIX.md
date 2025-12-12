# SDLC Workflow Planning Phase Fix

**Date**: December 12, 2025
**Issue**: Planner agent was executing code during planning phase instead of just planning
**Status**: Fixed

## Problem Description

The SDLC workflow was exhibiting incorrect behavior where the planner agent was:
- Creating files (`welcome_back_app.py`)
- Running Python commands (`python -m py_compile`)
- Executing implementations

This was happening **during the planning phase** before planning was complete, which violates the intended workflow design.

## Root Cause

The planner agent in `workflows/sdlc.yaml` was configured with implementation tools:

```yaml
agents:
  - name: planner
    type: SWEAgent
    role: Requirements analysis and planning
    tools:
      - search_codebase
      - execute_bash      # ❌ ALLOWED CODE EXECUTION
      - str_replace_editor # ❌ ALLOWED FILE EDITING
      - think
      - workflow_control
```

### Why This Caused the Problem

The LangGraphController's dynamic tool filtering system provides agents with ONLY the tools listed in their configuration. When the planner had `execute_bash` and `str_replace_editor`, it could:

1. Execute bash commands to run Python scripts
2. Edit/create files directly
3. Implement solutions instead of planning them

The system message explicitly tells the agent:
```
You can ONLY use the tools listed above. Other tools are not available in this phase.
```

So the agent rightfully used the tools it was given, but those tools were inappropriate for the planning phase.

## Solution

Removed implementation tools from the planner agent:

```yaml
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

### What the Planner Can Now Do

1. **Search existing code** - Understand the codebase context
2. **Think/reason** - Analyze requirements and create plans
3. **Signal completion** - Call `workflow_control` to move to coding phase

### What the Planner Cannot Do

1. ❌ Execute bash commands
2. ❌ Edit or create files
3. ❌ Run Python scripts
4. ❌ Implement solutions

## Expected Behavior After Fix

### Planning Phase
The planner should:
1. Receive the user's request
2. Analyze requirements
3. Search codebase if needed for context
4. Create a written plan (in message form)
5. Call `workflow_control(action='complete', message='Planning complete')` to transition

### Coding Phase
Only then should the coder agent:
1. Receive the plan via context handoff
2. Use `str_replace_editor` to create/edit files
3. Use `execute_bash` to run/test code
4. Call `workflow_control` when implementation is complete

## Workflow Architecture

The SDLC workflow follows this phase structure:

```
┌─────────────────────────────────────────────────────┐
│ Planning Phase                                      │
│ Agent: planner                                       │
│ Tools: search_codebase, think, workflow_control     │
│ Purpose: Analyze requirements, create plan          │
└─────────────────────┬───────────────────────────────┘
                      │ workflow_control(action='complete')
                      ↓
┌─────────────────────────────────────────────────────┐
│ Coding Phase                                        │
│ Agent: coder                                         │
│ Tools: execute_bash, str_replace_editor, ...        │
│ Purpose: Implement the plan                          │
└─────────────────────┬───────────────────────────────┘
                      │ workflow_control(action='complete')
                      ↓
┌─────────────────────────────────────────────────────┐
│ Testing Phase                                       │
│ Agent: tester                                        │
│ Tools: execute_bash, pytest_coverage, ...           │
│ Purpose: Validate the implementation                 │
└─────────────────────┬───────────────────────────────┘
                      │ workflow_control(action='complete')
                      ↓
                    (continues to review, deployment)
```

## Key Design Principles

### 1. Tool Restriction = Phase Enforcement
Each phase has appropriate tools to enforce its responsibilities:
- **Planning**: No implementation tools = forces planning only
- **Coding**: Implementation tools = allows code creation
- **Testing**: Testing tools = allows validation

### 2. Explicit Phase Transitions
Agents must call `workflow_control` to signal completion:
```python
workflow_control(action='complete', message='Brief summary')
```

This is **MANDATORY** - the system message explicitly states:
```
**YOU MUST call workflow_control when your work is complete**
- DO NOT ask the user if they want to proceed.
```

### 3. Context Handoff
When transitioning phases, the conversation history is preserved so the next agent has context about what was planned/implemented.

## Testing the Fix

### Before Fix
```
User: "Create a welcome back message app in Python"
Planner: [Immediately creates welcome_back_app.py]
         [Runs python -m py_compile]
         [Executes implementation]
❌ Wrong phase behavior
```

### After Fix
```
User: "Create a welcome back message app in Python"
Planner: [Analyzes requirements]
         [Creates written plan]
         [Calls workflow_control(action='complete')]
Coder:   [Receives plan]
         [Creates welcome_back_app.py]
         [Implements solution]
✅ Correct phase behavior
```

## Verification Commands

```bash
cd /Users/manichand/agentic-ai-mani/opendevin

# Check workflow configuration
cat workflows/sdlc.yaml | grep -A 10 "name: planner"

# Rebuild and restart
docker compose down && docker compose up -d

# Monitor logs for workflow behavior
docker compose logs -f | grep -i "planning\|workflow"

# Access UI to test
# Navigate to: http://localhost:3000
```

## Related Files

- **Workflow Definition**: `workflows/sdlc.yaml`
- **Controller Implementation**: `openhands/controller/langgraph_controller.py`
- **Tool Filtering Logic**: `LangGraphController._get_tools_for_phase()`
- **System Message Generation**: `LangGraphController._get_system_message_for_phase()`

## References

- **AAIW-45**: Multi-Agent Workflow Enhancement project
- **Phase 2 Summary**: `AAIW-45_PHASE2_SUMMARY.md` - Tool filtering implementation
- **Phase 3 Summary**: `AAIW-45_PHASE3_SUMMARY.md` - Context handoff implementation
- **Quick Start**: `AAIW-45_PHASE2_QUICK_START.md` - Tool configuration guidance

## Lessons Learned

1. **Tool configuration is security**: Tools define what an agent CAN do, not what it SHOULD do
2. **Phase discipline**: Clear phase boundaries prevent premature implementation
3. **Explicit transitions**: Forcing `workflow_control` calls ensures proper handoffs
4. **System message clarity**: The mandatory instruction about calling `workflow_control` is critical

## Status

- ✅ Issue identified
- ✅ Root cause analyzed
- ✅ Solution implemented
- ✅ Docker rebuilt and restarted
- ⏳ Awaiting user testing

## Next Steps

1. Test the workflow with a new request in the UI
2. Verify the planner stays in planning mode
3. Confirm the coder does the implementation
4. Monitor for any other phase boundary issues
