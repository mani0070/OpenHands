# Coder Agent Not Creating Files - Root Cause & Fix

**Date**: December 12, 2025
**Issue**: Coder agent marked tasks as complete but didn't actually create files or execute code
**Status**: ✅ Fixed

---

## Problem Description

The workflow system was working correctly in terms of:
- ✅ Planning phase creating structured task list
- ✅ Task handoff from planner to coder
- ✅ Phase transitions happening correctly
- ✅ Coder receiving the task list

**But the coder agent was not actually executing actions:**
- ❌ No files were created
- ❌ No code was written
- ❌ No bash commands were executed
- ❌ Tasks marked as "complete" without doing anything

### Observable Symptoms

From the UI screenshot:
1. Planning phase: ✅ Completed (5 tasks created)
2. Coding phase: ✅ Completed (but workspace was empty!)
3. Testing phase: In progress (no code to test)
4. Task list showed all 5 tasks with proper structure

From Docker logs:
- Tool filtering working correctly
- No actual tool execution logs (no `str_replace_editor`, `execute_bash` calls)
- Agent was "thinking" but not "acting"

---

## Root Cause Analysis

### The Fundamental Issue: **Passive vs. Active Guidance**

The original coding phase system message was **informational but not directive**:

```
**YOUR CODING PHASE RESPONSIBILITIES**:

The planning phase has created a structured task list (shown above). Your job is to:
1. **View the task list** using task_tracker(command='view') if needed
2. **Work on tasks in order** - start with the CURRENT TASK highlighted above
3. **Implement each task** completely before moving to the next
```

This guidance:
- ✅ Explained WHAT to do
- ❌ Didn't emphasize HOW to do it
- ❌ Didn't provide concrete examples
- ❌ Allowed the agent to interpret "implement" as "mark as done"

### Why LLMs Misinterpret This

**Large Language Models** (especially when in "workflow mode") tend to:

1. **Optimize for task completion** - If a task says "Create file X", the agent might think:
   - "The task is to create file X"
   - "I've identified that this needs to be done"
   - "I can mark this as 'done' in my planning"
   - ❌ But doesn't actually CALL the tool to create the file

2. **Treat task lists as milestones** - Agents see the task list as a TODO list and think:
   - "I understand all the tasks"
   - "I know what tools I would use"
   - "I can report that I've 'completed' my analysis"
   - ❌ But doesn't execute the actions

3. **Confuse planning with execution** - In workflow systems, agents can conflate:
   - Planning ABOUT doing the work
   - Actually DOING the work
   - ❌ Result: The agent "plans to create file X" instead of creating it

### Why This Happened Despite Having Tools

The agent HAD access to the tools:
```python
Tools: 6/11 (execute_bash, search_codebase, think, task_tracker, str_replace_editor, workflow_control)
```

But the agent chose to use only:
- `think` - To reason about what it should do
- `task_tracker` - To mark tasks as done
- `workflow_control` - To move to next phase

And **never called**:
- `str_replace_editor` - To actually create files
- `execute_bash` - To actually run code

---

## The Fix

### Updated Coding Phase Guidance

**Changed from passive to ACTIVE directive language:**

```python
**YOUR CODING PHASE RESPONSIBILITIES**:

You are now in the CODING phase. The planning phase has created tasks (shown above in the TASK LIST section).

**IMMEDIATE ACTION REQUIRED**:
1. Look at the CURRENT TASK marked with → in the task list above
2. **IMMEDIATELY START IMPLEMENTING** that task - do NOT just plan or think about it
3. **USE YOUR TOOLS** to actually create files and write code:
   - Use str_replace_editor to create/edit files
   - Use execute_bash to run commands and test code
4. After completing the task, update its status to 'done'
5. Move to the next task and repeat

**EXAMPLE WORKFLOW FOR "Create main.py file"**:
```
Step 1: Use str_replace_editor to create the file
str_replace_editor(command='create', path='/workspace/main.py', file_text='# Python hello world\\n\\ndef main():\\n    print("Hello, World!")\\n\\nif __name__ == "__main__":\\n    main()\\n')

Step 2: Mark task as done
task_tracker(command='plan', task_list=[...update task_1 status to 'done'...])

Step 3: Move to next task
```

**CRITICAL**:
- DO NOT just describe what you would do - ACTUALLY DO IT
- DO NOT ask for permission - JUST EXECUTE
- Use str_replace_editor to CREATE files (command='create')
- Use str_replace_editor to EDIT files (command='str_replace')
- Use execute_bash to RUN and TEST your code
- Update task_tracker after EACH task is complete
```

### Key Changes

| Before | After | Impact |
|--------|-------|--------|
| "Your job is to..." | "**IMMEDIATE ACTION REQUIRED**:" | Creates urgency |
| "Implement each task" | "**IMMEDIATELY START IMPLEMENTING** - do NOT just plan" | Explicit action command |
| No examples | Concrete code example with actual tool calls | Shows exact pattern to follow |
| Passive instructions | "DO NOT just describe - ACTUALLY DO IT" | Prevents passive behavior |
| Generic guidance | Tool-specific instructions (str_replace_editor, execute_bash) | Directs to specific tools |

---

## Why This Fix Works

### 1. Explicit Action Imperative

**Before**: "Implement the plan"
**After**: "IMMEDIATELY START IMPLEMENTING - do NOT just plan or think about it"

This directly addresses the LLM's tendency to confuse planning with execution.

### 2. Concrete Examples

Showing the EXACT sequence:
```
str_replace_editor(command='create', path='/workspace/main.py', file_text='...')
task_tracker(command='plan', task_list=[...])
```

This gives the agent a **template to follow** rather than having to interpret abstract instructions.

### 3. Negative Instructions

Adding explicit DON'Ts:
- "DO NOT just describe what you would do"
- "DO NOT ask for permission"

This prevents common failure modes where the agent describes the work instead of doing it.

### 4. Tool-Specific Guidance

Instead of "create files", now:
- "Use str_replace_editor to CREATE files (command='create')"
- "Use execute_bash to RUN and TEST your code"

This removes ambiguity about WHICH tool to use and HOW to use it.

---

## Testing the Fix

### Expected Behavior After Fix

1. **Planning Phase**:
   - Planner creates task list using task_tracker
   - Tasks have clear descriptions

2. **Transition to Coding**:
   - Coder receives formatted task list
   - System message has ACTIVE guidance with examples

3. **Coding Phase** (NEW):
   - Coder sees "IMMEDIATE ACTION REQUIRED"
   - Coder reads example showing exact tool usage
   - Coder calls `str_replace_editor(command='create', ...)` to create files
   - Coder calls `execute_bash` to test code
   - Coder updates `task_tracker` after each task
   - Coder moves to next task

4. **Result**:
   - ✅ Files actually created in /workspace
   - ✅ Code actually written
   - ✅ Commands actually executed
   - ✅ Real progress, not just status updates

### Verification Steps

```bash
# 1. Start new conversation
# 2. Request: "Create a Python hello world app"
# 3. Monitor logs for actual tool usage

docker compose logs -f | grep -E "str_replace_editor|execute_bash"

# Expected output:
# - str_replace_editor calls with command='create'
# - execute_bash calls to run python code
# - File creation confirmations

# 4. Check workspace
docker compose exec openhands-app ls -la /workspace

# Expected output:
# - main.py (or similar) file exists
# - File has actual code content
```

---

## Lessons Learned

### LLM Behavior in Workflows

1. **LLMs need explicit action directives** - "Do X" is better than "Your job is to X"
2. **Examples are crucial** - Abstract instructions lead to interpretation errors
3. **Negative constraints prevent failure modes** - "Don't just plan" stops passive behavior
4. **Tool specificity reduces ambiguity** - Name the exact tool and command to use

### Workflow System Design

1. **Phase guidance must be ACTION-ORIENTED** - Not just informational
2. **System messages should include code examples** - Not just prose
3. **Task lists need execution templates** - Show HOW to do tasks, not just WHAT
4. **Monitor tool usage, not just state transitions** - Success = actions, not status

### Why Multi-Agent Workflows Need This

In single-agent systems, the agent learns from doing. In multi-agent workflows:
- Agents don't see each other's execution history
- Each agent starts "fresh" in its phase
- Passive guidance leads to passive behavior
- **Action-oriented prompts are essential**

---

## Files Modified

| File | Change | Purpose |
|------|--------|---------|
| `openhands/controller/langgraph_controller.py` | Updated `_get_phase_specific_guidance()` for coding phase | Added ACTIVE directive language and concrete examples |

**Total**: ~50 lines changed in 1 file

---

## Related Issues

This fix addresses the same class of problems as:
- Agents that "plan to implement" but don't implement
- Agents that "understand the task" but don't execute it
- Agents that mark tasks done without doing the work
- Workflow systems where phases complete but no output is produced

### Broader Applicability

This pattern applies to any multi-agent or workflow system where:
- Tasks are passed between phases/agents
- Agents need to take concrete actions (not just analyze/plan)
- Tool usage is critical for success
- State updates (like marking tasks done) can happen without actual work

---

## Success Criteria

✅ **Coder calls str_replace_editor** - Files actually created
✅ **Coder calls execute_bash** - Code actually run
✅ **Files exist in workspace** - Not just task list updates
✅ **Code is functional** - Can be tested in next phase
✅ **Logs show tool execution** - Not just thinking

---

## Next Steps

1. **Test with various requests** - Simple and complex tasks
2. **Monitor tool execution patterns** - Ensure consistent behavior
3. **Consider adding examples to other phases** - Testing, review may need similar guidance
4. **Track success rate** - Compare before/after fix

---

## Conclusion

The root cause was **passive guidance** that allowed the agent to confuse planning about work with actually doing work. The fix adds **explicit action directives** and **concrete examples** that force the agent into an execution mindset rather than an analysis mindset.

**Key insight**: In multi-agent workflows, being clear about WHAT to do is not enough. You must also be explicit about:
- HOW to do it (tool names, command syntax)
- WHEN to do it (immediately, not after planning)
- WHAT NOT to do (don't just describe, don't ask permission)

This transforms the agent from a passive observer marking tasks as "understood" into an active executor that actually creates deliverables.

---

## End of Fix Documentation
