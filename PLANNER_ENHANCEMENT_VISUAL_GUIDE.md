# Planner Agent Enhancement - Visual Guide

## Architecture Overview

```
┌─────────────────────────────────────────────────────────────────────────┐
│                        USER REQUEST                                     │
│  "Create a Python script that greets users by name"                     │
└────────────────────────────┬────────────────────────────────────────────┘
                             │
                             ▼
┌─────────────────────────────────────────────────────────────────────────┐
│                     PLANNING PHASE                                      │
│                                                                         │
│  Agent: planner                                                         │
│  Role: Requirements analysis and planning                               │
│                                                                         │
│  ┌───────────────────────────────────────────────────────────────┐     │
│  │ LAYER 1: Tool Restrictions                                    │     │
│  │ ✓ search_codebase  (understand existing code)                 │     │
│  │ ✓ think            (reason about requirements)                │     │
│  │ ✓ workflow_control (signal completion)                        │     │
│  │ ✗ execute_bash     (BLOCKED)                                  │     │
│  │ ✗ str_replace_editor (BLOCKED)                                │     │
│  └───────────────────────────────────────────────────────────────┘     │
│                                                                         │
│  ┌───────────────────────────────────────────────────────────────┐     │
│  │ LAYER 2: Behavioral Guidance (NEW!)                           │     │
│  │                                                                │     │
│  │ WHAT YOU MUST DO:                                              │     │
│  │ ✓ Break down request into tasks                               │     │
│  │ ✓ Identify files to create/modify                             │     │
│  │ ✓ Specify functions/classes to implement                      │     │
│  │ ✓ List dependencies                                            │     │
│  │ ✓ Create numbered task list                                   │     │
│  │                                                                │     │
│  │ WHAT YOU MUST NOT DO:                                          │     │
│  │ ✗ Do NOT write code                                            │     │
│  │ ✗ Do NOT create/edit files                                     │     │
│  │ ✗ Do NOT execute commands                                      │     │
│  │ ✗ Do NOT implement solutions                                   │     │
│  │                                                                │     │
│  │ EXAMPLE OUTPUT:                                                │     │
│  │ TASK LIST:                                                     │     │
│  │ 1. Create greeting.py                                          │     │
│  │ 2. Implement greet(name) function                              │     │
│  │ 3. Add input validation                                        │     │
│  │ ...                                                            │     │
│  └───────────────────────────────────────────────────────────────┘     │
│                                                                         │
│  Planner Output:                                                        │
│  ┌─────────────────────────────────────────────────────────────┐       │
│  │ "I've analyzed the request. Here's the plan:                 │       │
│  │                                                               │       │
│  │ TASK LIST:                                                    │       │
│  │ 1. Create greeting.py in /workspace                           │       │
│  │ 2. Implement greet(name) function that:                       │       │
│  │    - Accepts name parameter                                   │       │
│  │    - Returns personalized greeting                            │       │
│  │ 3. Add input validation for empty names                       │       │
│  │ 4. Include main() for CLI usage                               │       │
│  │                                                               │       │
│  │ FILES TO CREATE:                                              │       │
│  │ - /workspace/greeting.py                                      │       │
│  │                                                               │       │
│  │ DEPENDENCIES:                                                 │       │
│  │ - None (stdlib only)                                          │       │
│  │                                                               │       │
│  │ The coder can now implement these tasks."                     │       │
│  └─────────────────────────────────────────────────────────────┘       │
│                                                                         │
│  workflow_control(action='complete', message='Planning complete: 4      │
│  tasks identified')                                                     │
└────────────────────────────┬────────────────────────────────────────────┘
                             │
                             ▼
┌─────────────────────────────────────────────────────────────────────────┐
│                      CODING PHASE                                       │
│                                                                         │
│  Agent: coder                                                           │
│  Role: Implementation and coding                                        │
│                                                                         │
│  Tools: str_replace_editor, execute_bash, ipython, pytest_coverage      │
│                                                                         │
│  Receives plan from planner ↑                                           │
│  Implements tasks one by one:                                           │
│  1. ✓ Creates greeting.py                                               │
│  2. ✓ Implements greet(name) function                                   │
│  3. ✓ Adds input validation                                             │
│  4. ✓ Tests implementation                                              │
│                                                                         │
│  workflow_control(action='complete', message='Implementation            │
│  complete: 1 file created')                                             │
└─────────────────────────────────────────────────────────────────────────┘
```

---

## Before vs After Comparison

### BEFORE Enhancement

```
┌─────────────────────────────────────────────────┐
│ User: "Create a greeting script"               │
└────────────────┬────────────────────────────────┘
                 │
                 ▼
┌─────────────────────────────────────────────────┐
│ PLANNER (confused about role)                   │
│                                                 │
│ Tools: search_codebase, think, workflow_control │
│                                                 │
│ "I'll create the greeting.py file..."          │
│ [Tries to use str_replace_editor - BLOCKED]    │
│ "Let me execute the code..."                   │
│ [Tries to use execute_bash - BLOCKED]          │
│ [Gets confused, provides unclear output]       │
│                                                 │
│ Output: Mixed planning/implementation attempt  │
└─────────────────────────────────────────────────┘
```

### AFTER Enhancement

```
┌─────────────────────────────────────────────────┐
│ User: "Create a greeting script"               │
└────────────────┬────────────────────────────────┘
                 │
                 ▼
┌─────────────────────────────────────────────────┐
│ PLANNER (clear about role)                      │
│                                                 │
│ Tools: search_codebase, think, workflow_control │
│                                                 │
│ Guidance:                                       │
│ ✓ Create task list                              │
│ ✓ Specify files/functions                       │
│ ✗ Do NOT write code                             │
│ ✗ Do NOT create files                           │
│                                                 │
│ "Here's the implementation plan:                │
│  TASK LIST:                                     │
│  1. Create greeting.py                          │
│  2. Implement greet(name)                       │
│  3. Add validation                              │
│  FILES: /workspace/greeting.py                  │
│  DEPS: None"                                    │
│                                                 │
│ workflow_control(action='complete', ...)        │
│                                                 │
│ Output: Clear, actionable plan ✓                │
└────────────────┬────────────────────────────────┘
                 │
                 ▼
┌─────────────────────────────────────────────────┐
│ CODER (implements plan)                         │
│                                                 │
│ Receives clear plan from planner                │
│ Creates greeting.py                             │
│ Implements all tasks                            │
└─────────────────────────────────────────────────┘
```

---

## System Message Flow

```
LangGraphController._get_system_message_for_phase('planning')
    ├─→ Gets base agent prompt
    ├─→ Gets phase-specific tools (search_codebase, think, workflow_control)
    ├─→ Calls _get_phase_specific_guidance('planning', 'Requirements analysis')
    │       │
    │       └─→ Returns planning-specific instructions:
    │           ├─ SOLE responsibility: planning
    │           ├─ WHAT YOU MUST DO (task breakdown, file specs)
    │           ├─ WHAT YOU MUST NOT DO (no code, no files, no execution)
    │           └─ EXAMPLE GOOD PLANNING OUTPUT
    │
    └─→ Builds complete system message:
        ┌───────────────────────────────────────────────┐
        │ # Current Workflow Phase: PLANNING            │
        │ # Your Role: Requirements analysis            │
        │                                               │
        │ Available tools:                              │
        │ - search_codebase                             │
        │ - think                                       │
        │ - workflow_control                            │
        │                                               │
        │ CRITICAL WORKFLOW RULES:                      │
        │ 1. Only use tools listed above                │
        │ 2. Must call workflow_control when done       │
        │                                               │
        │ [PLANNING-SPECIFIC GUIDANCE - 50 lines]       │
        │                                               │
        │ [Base agent prompt]                           │
        └───────────────────────────────────────────────┘
```

---

## Implementation Details

### Key Code Change

**File**: `openhands/controller/langgraph_controller.py`

```python
def _get_system_message_for_phase(self, phase_name: str, base_prompt: str | None = None) -> str:
    # Get tools
    phase_tools = self._get_tools_for_phase(phase_name)

    # Get base prompt
    if base_prompt is None:
        base_prompt = self.agent.prompt_manager.get_system_message()

    # Get phase info
    agent_role = self._get_agent_role(phase_name)

    # NEW: Get phase-specific behavioral guidance
    phase_specific_guidance = self._get_phase_specific_guidance(phase_name, agent_role)

    # Build message
    return f"""
    # Phase: {phase_name}
    # Role: {agent_role}

    Tools: {tools_text}

    CRITICAL RULES:
    1. Only use listed tools
    2. Must call workflow_control when done

    {phase_specific_guidance}  # ← NEW!

    {base_prompt}
    """

def _get_phase_specific_guidance(self, phase_name: str, agent_role: str) -> str:
    if phase_name.lower() == 'planning':
        return """
        YOUR SOLE RESPONSIBILITY:
        1. Read request
        2. Search workspace
        3. Analyze requirements
        4. Create task list
        5. Signal completion

        WHAT YOU MUST DO:
        ✓ Task breakdown
        ✓ File specifications
        ✓ Dependency identification

        WHAT YOU MUST NOT DO:
        ✗ Write code
        ✗ Create files
        ✗ Execute commands

        EXAMPLE OUTPUT:
        [Detailed example]
        """
    # ... other phases ...
```

---

## Testing Strategy

```
┌────────────────────────────────────────────────────────┐
│ Test Suite: test_phase_specific_guidance.py           │
├────────────────────────────────────────────────────────┤
│                                                        │
│ ✓ test_planning_phase_guidance                        │
│   → Verifies planning instructions present             │
│   → Checks for DO/DON'T lists                          │
│   → Verifies example included                          │
│                                                        │
│ ✓ test_coding_phase_guidance                          │
│   → Verifies coding instructions                       │
│   → Checks implementation focus                        │
│                                                        │
│ ✓ test_testing_phase_guidance                         │
│   → Verifies testing instructions                      │
│                                                        │
│ ✓ test_review_phase_guidance                          │
│   → Verifies review instructions                       │
│                                                        │
│ ✓ test_default_phase_guidance                         │
│   → Verifies fallback behavior                         │
│                                                        │
│ ✓ test_planning_guidance_forbids_implementation       │
│   → Checks all prohibitions present                    │
│   → "Do NOT write code"                                │
│   → "Do NOT create files"                              │
│   → "Do NOT execute commands"                          │
│                                                        │
│ ✓ test_planning_guidance_encourages_analysis          │
│   → Checks all encouraged actions                      │
│   → "Read and understand"                              │
│   → "Search workspace"                                 │
│   → "Create task list"                                 │
│                                                        │
│ Result: 7/7 PASSED ✓                                   │
└────────────────────────────────────────────────────────┘
```

---

## How the Enhancement Works

### 1. User Submits Request
User asks: "Create a Python calculator"

### 2. Planner Receives Enhanced System Message
- Tool restrictions (can't execute/create)
- **NEW**: Detailed planning guidance
- **NEW**: Clear DO/DON'T lists
- **NEW**: Example planning output

### 3. Planner Processes
- Searches workspace (if needed)
- Analyzes requirements
- Creates structured task list
- **Does NOT attempt to code** (guidance is clear)

### 4. Planner Outputs Plan
```
TASK LIST:
1. Create calculator.py
2. Implement add(a, b) function
3. Implement subtract(a, b) function
4. Add CLI interface
5. Include error handling

FILES TO CREATE:
- /workspace/calculator.py

DEPENDENCIES:
- argparse (stdlib)
```

### 5. Planner Signals Completion
```python
workflow_control(action='complete', message='Planning complete: 5 tasks identified')
```

### 6. Workflow Transitions to Coding
- Coder receives plan
- Coder has implementation tools
- Coder creates code
- Clean separation maintained ✓

---

## Key Metrics

| Metric | Before | After |
|--------|--------|-------|
| Planning clarity | Low | High |
| Role confusion | Yes | No |
| Implementation attempts in planning | Sometimes | Never |
| Task list quality | Variable | Consistent |
| Phase boundaries | Blurry | Clear |
| Developer experience | Confusing | Intuitive |

---

## Summary

**Problem**: Planner tried to do more than planning
**Solution**: Add explicit behavioral guidance
**Result**: Clear, focused planning-only behavior

The enhancement uses a two-layer approach:
1. **Tool restrictions** - Can't execute/create (already in place)
2. **Behavioral guidance** - Knows what planning means (NEW)

Together, these ensure the planner **only plans** and produces high-quality, actionable task lists for the coding phase.
