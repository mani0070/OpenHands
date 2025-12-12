# Planner Agent Enhancement: Focus on Planning Only

**Date**: December 12, 2025
**Status**: ✅ Implemented
**Objective**: Ensure the planner agent focuses solely on planning and doesn't attempt to implement solutions

---

## Problem Statement

The planner agent was previously trying to do more than just planning:
- Attempting to write code during planning phase
- Trying to create or edit files (when those tools were available)
- Blurring the line between planning and implementation

**Root Issue**: While tool restrictions prevented execution, the agent needed **explicit behavioral guidance** about what planning means and what its exact responsibilities are.

---

## Solution Overview

We've implemented a **two-layered approach** to ensure the planner stays focused:

### Layer 1: Tool Restrictions ✅ (Already Implemented)
- Planner only has: `search_codebase`, `think`, `workflow_control`
- Cannot execute bash commands
- Cannot create/edit files
- Cannot run code

### Layer 2: Explicit Planning Guidance ✅ (New Enhancement)
- Added phase-specific behavioral instructions
- Clear "DO" and "DON'T" lists for each phase
- Example of good planning output
- Explicit reminder that implementation is not the planner's job

---

## Implementation Details

### Changes Made

**File**: `openhands/controller/langgraph_controller.py`

1. **Added `_get_phase_specific_guidance()` method**
   - Provides customized instructions for each workflow phase
   - Planning phase gets detailed guidance on planning-only behavior
   - Other phases get appropriate role-specific guidance

2. **Enhanced `_get_system_message_for_phase()` method**
   - Now injects phase-specific guidance into system message
   - Combines tool restrictions with behavioral guidance
   - Creates a comprehensive instruction set for each phase

### Planning Phase Guidance

The planner now receives these explicit instructions:

```
**YOUR PLANNING PHASE RESPONSIBILITIES**:

As a planner, your SOLE responsibility is to:
1. Read and understand the user's request thoroughly
2. Search the workspace to understand existing code structure and context
3. Analyze requirements and identify what needs to be done
4. Create a detailed task list with clear, actionable steps for the coding agent
5. Signal completion by calling workflow_control

**WHAT YOU MUST DO**:
✓ Break down the request into specific, implementable tasks
✓ Identify files that need to be created or modified
✓ Specify exact functions/classes/modules to implement
✓ Note any dependencies or prerequisites
✓ Create a numbered task list in your response
✓ Use search_codebase to understand the existing workspace
✓ Use think to reason through complex requirements

**WHAT YOU MUST NOT DO**:
✗ Do NOT write any code - that's the coder's job
✗ Do NOT create or edit files - you cannot do this in planning phase
✗ Do NOT execute commands - you don't have those tools
✗ Do NOT implement solutions - only plan them
✗ Do NOT ask the user for approval to proceed - call workflow_control instead

**EXAMPLE GOOD PLANNING OUTPUT**:
[Detailed example of a proper plan with task list, files to create, dependencies]

**WHEN YOU'RE DONE**: Call workflow_control(action='complete', message='Planning complete: X tasks identified')
```

---

## How It Works

### Planning Phase Flow

1. **User submits request**: "Create a holiday welcome app in Python"

2. **Planner receives**:
   - User's request
   - System message with planning-specific guidance
   - Only planning tools (search_codebase, think, workflow_control)

3. **Planner analyzes**:
   - Reads and understands the request
   - Searches workspace for relevant context
   - Uses `think` tool to reason through requirements
   - Creates a detailed task list

4. **Planner outputs**:
   ```
   I've analyzed the request. Here's the implementation plan:

   TASK LIST:
   1. Create welcome_holiday.py in /workspace
   2. Implement main() function that:
      - Takes user's name as input
      - Displays personalized holiday greeting
      - Shows current date
   3. Add CLI argument parsing
   4. Include error handling
   5. Test the application

   FILES TO CREATE:
   - /workspace/welcome_holiday.py (main application)

   DEPENDENCIES:
   - datetime (stdlib)
   - argparse (stdlib)
   ```

5. **Planner signals completion**:
   ```python
   workflow_control(action='complete', message='Planning complete: 5 tasks identified')
   ```

6. **Workflow transitions to coding phase**
   - Coder receives the plan
   - Coder implements the tasks
   - Clear handoff with context preservation

---

## Benefits

### 1. Clear Phase Boundaries
- Planner knows exactly what planning means
- No confusion about whether to implement
- Clean separation of concerns

### 2. Better Planning Quality
- Agent focuses on creating detailed, actionable plans
- More thorough analysis before implementation
- Better task breakdown

### 3. Predictable Workflow
- Planning phase always produces a plan (not code)
- Coding phase always implements (not plans)
- Each agent knows its role

### 4. Easier Debugging
- If planning output contains code, it's immediately obvious something is wrong
- Clear contract for what each phase should produce
- Better observability

---

## Phase-Specific Guidance Summary

| Phase | Primary Responsibility | Key Tools | Output Format |
|-------|----------------------|-----------|---------------|
| **Planning** | Analyze requirements, create task list | search_codebase, think | Numbered task list, file specifications |
| **Coding** | Implement the plan | str_replace_editor, execute_bash | Working code files |
| **Testing** | Validate implementation | pytest_coverage, execute_bash | Test results, pass/fail status |
| **Review** | Quality assurance | search_codebase, execute_bash | Approval/rejection decision |

---

## Testing the Enhancement

### Test Scenario 1: Simple Request
```
User: "Create a Python script that says hello"

Expected Planner Output:
✓ Task list with specific steps
✓ File to create: hello.py
✓ Function to implement: main()
✓ workflow_control call to complete

Not Expected:
✗ Actual code implementation
✗ File creation
✗ Command execution
```

### Test Scenario 2: Complex Request
```
User: "Build a REST API for user management"

Expected Planner Output:
✓ Detailed task breakdown (models, routes, database, etc.)
✓ Architecture decisions (Flask vs FastAPI)
✓ File structure specification
✓ Dependencies list
✓ workflow_control call to complete

Not Expected:
✗ API implementation code
✗ Database schema creation
✗ Test execution
```

---

## Verification Commands

```bash
# Rebuild Docker to apply changes
cd /Users/manichand/agentic-ai-mani/opendevin
docker compose down && docker compose build && docker compose up -d

# Monitor planner behavior
docker compose logs -f | grep -A 20 "Planning Phase\|planner"

# Access UI and test
open http://localhost:3000
```

---

## Files Modified

1. **openhands/controller/langgraph_controller.py**
   - Added `_get_phase_specific_guidance()` method (140 lines)
   - Modified `_get_system_message_for_phase()` to inject guidance
   - Planning phase gets comprehensive planning-only instructions
   - Other phases get appropriate role-specific guidance

2. **workflows/sdlc.yaml** (No changes needed - already correct)
   - Planner tools: search_codebase, think, workflow_control ✓
   - Coder tools: str_replace_editor, execute_bash, etc. ✓

---

## Architecture Diagram

```
┌─────────────────────────────────────────────────────────────┐
│ User Request: "Create a holiday welcome app"               │
└─────────────────────────┬───────────────────────────────────┘
                          │
                          ▼
┌─────────────────────────────────────────────────────────────┐
│ PLANNING PHASE                                              │
│ Agent: planner                                              │
│ Tools: search_codebase, think, workflow_control             │
│                                                             │
│ System Message Includes:                                   │
│ ✓ Tool restrictions                                        │
│ ✓ Phase-specific planning guidance (NEW)                   │
│ ✓ DO/DON'T lists (NEW)                                     │
│ ✓ Example good planning output (NEW)                       │
│                                                             │
│ Agent Action:                                               │
│ 1. Searches workspace (if needed)                          │
│ 2. Analyzes requirements                                   │
│ 3. Creates detailed task list                              │
│ 4. Calls workflow_control(action='complete', ...)          │
│                                                             │
│ Output: Task list (NOT code)                               │
└─────────────────────────┬───────────────────────────────────┘
                          │
                          ▼
┌─────────────────────────────────────────────────────────────┐
│ CODING PHASE                                                │
│ Agent: coder                                                │
│ Tools: str_replace_editor, execute_bash, etc.               │
│                                                             │
│ Agent Action:                                               │
│ 1. Receives plan from planner                               │
│ 2. Implements tasks one by one                             │
│ 3. Creates/modifies files                                  │
│ 4. Tests implementation                                    │
│ 5. Calls workflow_control(action='complete', ...)          │
│                                                             │
│ Output: Working code                                        │
└─────────────────────────────────────────────────────────────┘
```

---

## Comparison: Before vs After

### Before Enhancement
```
Planner Output:
"I'll create the file now and implement the solution..."
[Tries to use str_replace_editor - blocked by tool restrictions]
[Confusion about role]
```

### After Enhancement
```
Planner Output:
"I've analyzed the request. Here's the implementation plan:

TASK LIST:
1. Create welcome_holiday.py with main() function
2. Implement greeting logic with name parameter
3. Add date display using datetime module
4. Include CLI argument parsing
5. Add error handling for edge cases

FILES TO CREATE:
- /workspace/welcome_holiday.py

DEPENDENCIES:
- datetime (stdlib)
- argparse (stdlib)

The coder can now implement these tasks."

[Calls workflow_control(action='complete', message='Planning complete: 5 tasks')]
```

---

## Key Principles Enforced

1. **Phase Discipline**: Each phase has a clear, single responsibility
2. **Explicit Boundaries**: DO/DON'T lists make expectations crystal clear
3. **Example-Driven**: Good planning example shows what success looks like
4. **Tool + Behavior**: Tool restrictions + behavioral guidance = robust separation
5. **No User Friction**: Agent doesn't ask for permission, just proceeds with workflow

---

## Future Enhancements (Optional)

### 1. Planning Quality Validation
Add a validation step that checks if planner output:
- Contains a numbered task list ✓
- Specifies files to create ✓
- Lists dependencies ✓
- Does NOT contain code blocks ✓

### 2. Plan Template
Provide a structured template for planning output:
```
## Requirements Analysis
[What user is asking for]

## Task Breakdown
1. [Task 1]
2. [Task 2]
...

## Files to Create/Modify
- [File path] - [Purpose]

## Dependencies
- [Library] - [Reason]

## Notes
[Any considerations]
```

### 3. Context Handoff Metadata
Structure the plan as JSON for better parsing by coder:
```json
{
  "requirements": "...",
  "tasks": ["task1", "task2"],
  "files": [{"path": "...", "purpose": "..."}],
  "dependencies": ["lib1", "lib2"]
}
```

---

## Conclusion

This enhancement transforms the planner from a "confused implementer" into a **focused planning specialist**. By combining:
- ✅ Tool restrictions (what the agent CAN'T do)
- ✅ Explicit guidance (what the agent SHOULD do)
- ✅ Clear examples (what good planning looks like)

We create a robust system where the planner **only plans**, and the workflow phases remain clean and predictable.

---

## Related Documentation

- **SDLC_WORKFLOW_PLANNING_PHASE_FIX.md** - Original tool restriction fix
- **AAIW-45_PHASE2_SUMMARY.md** - Tool filtering implementation
- **AAIW-45_PHASE3_SUMMARY.md** - Context handoff between phases
- **workflows/sdlc.yaml** - Workflow configuration

---

## Status

- ✅ Phase-specific guidance implemented
- ✅ Planning phase gets comprehensive instructions
- ✅ DO/DON'T lists added
- ✅ Example planning output included
- ✅ Code changes committed
- ⏳ Ready for Docker rebuild and testing

## Next Steps

1. Rebuild Docker container: `docker compose down && docker compose build && docker compose up -d`
2. Test with sample planning request
3. Verify planner outputs plan (not code)
4. Confirm clean handoff to coding phase
