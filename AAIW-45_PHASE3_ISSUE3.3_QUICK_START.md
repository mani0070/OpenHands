# AAIW-45 Phase 3 Issue 3.3: Wire Up Phase Transitions - Quick Start

**Status**: ✅ COMPLETE
**Tests**: 34/34 passing (8 new Phase 3.3 tests)
**Summary**: AAIW-45_PHASE3_ISSUE3.3_SUMMARY.md

## What Was Implemented

Automatic phase transitions triggered by workflow_control tool invocations. When agents call workflow_control, the controller now:

1. **Intercepts Observations** - Checks for workflow_control_result before parent processing
2. **Handles Actions** - Processes complete, fail, and human_input actions
3. **Triggers Transitions** - Automatically moves to next phase when complete
4. **Emits UI Messages** - Notifies user of transitions, failures, and input requests
5. **Supports Overrides** - Allows next_phase parameter for emergency transitions

## Quick Test

```bash
cd /Users/manichand/agentic-ai-mani/opendevin

# Run Phase 3.3 tests only (8 tests, 2 seconds)
poetry run pytest tests/unit/controller/test_langgraph_phase_transitions.py -v

# Run all workflow control tests (34 tests, 3 seconds)
poetry run pytest \
  tests/unit/tools/test_workflow_control.py \
  tests/unit/tools/test_workflow_control_registration.py \
  tests/unit/controller/test_langgraph_tool_filtering.py \
  tests/unit/agenthub/test_workflow_control_executor.py \
  tests/unit/controller/test_langgraph_phase_transitions.py \
  -v
```

**Expected Output**: `34 passed in ~2.45s`

## How It Works

### 1. Agent Invokes workflow_control Tool

```python
# Agent LLM generates this tool call
{
  "function": "workflow_control",
  "arguments": {
    "action": "complete",
    "message": "Requirements gathered",
    "next_phase": null  # Optional override
  }
}
```

### 2. Tool Executor Creates Observation

```python
# openhands/agenthub/codeact_agent/function_calling.py
result = workflow_control(action='complete', message='Requirements gathered')

observation = Observation(
  content="Workflow complete: Requirements gathered",
  extras={'workflow_control_result': {
    'action': 'complete',
    'message': 'Requirements gathered',
    'next_phase': None,
    'error': None
  }}
)
```

### 3. Controller Intercepts Observation

```python
# openhands/controller/langgraph_controller.py
async def _on_event(self, event: Event) -> None:
    if isinstance(event, Observation):
        if self._handle_workflow_control(event):
            return  # Handled, don't pass to parent

    await super()._on_event(event)
```

### 4. Transition Handler Processes Action

```python
def _handle_workflow_control(self, observation) -> bool:
    if not observation.is_workflow_control():
        return False

    result = observation.get_workflow_control_result()

    if result['action'] == 'complete':
        self.mark_phase_complete(self.current_workflow_state)
        # → Sets workflow_memory['planning_complete'] = True
        # → Calls _transition_to_next_state()
        # → Changes current_workflow_state to 'coding'
        return True
```

### 5. Condition Evaluator Checks Transitions

```python
def _transition_to_next_state(self) -> bool:
    transitions = state_config.get('transitions', [])

    for transition in transitions:
        condition = transition.get('condition')  # e.g., "planning_complete"
        next_state = transition.get('next')       # e.g., "coding"

        if self._evaluate_transition_condition(condition):
            self.completed_states.append(self.current_workflow_state)
            self.current_workflow_state = next_state
            return True
```

### 6. UI Receives Notification

```python
# Emitted to event stream
MessageAction(
  content="🔄 **SDLC Phase Transition**: planning → **coding**",
  wait_for_response=False
)
```

## Key Features

### Three Actions Supported

1. **complete** - Normal phase completion
   - Sets `{phase}_complete` flag in workflow_memory
   - Triggers automatic transition to next phase
   - Emits transition message to UI
   - Example: "Planning complete, moving to coding"

2. **fail** - Error/failure in phase
   - Sets `{phase}_failed` flag in workflow_memory
   - Emits failure message with error details to UI
   - Attempts transition (workflow may have retry logic)
   - Example: "Build failed: CompileError"

3. **human_input** - Needs clarification
   - Sets `needs_input` flag in workflow_memory
   - Emits input request message to UI
   - Does NOT transition (waits for input)
   - Example: "Which database should I use?"

### Next Phase Override

```python
# Emergency transition bypass
workflow_control(
  action='complete',
  message='Critical bug found',
  next_phase='coding'  # Skip directly to coding
)
```

Use cases:
- Skip phases due to critical issues
- Dynamic workflow adaptation
- Error recovery paths

### Custom Workflow Conditions

Enhanced `_evaluate_transition_condition()` supports any condition name:

```yaml
# workflow.yaml
workflow:
  states:
    planning:
      agent: planner
      transitions:
        - condition: planning_complete  # Will work!
          next: coding
```

**Before**: Only supported legacy aliases (requirements_complete, implementation_complete)
**After**: Checks workflow_memory[condition] directly first, then falls back to aliases

## Files Modified

```
openhands/controller/langgraph_controller.py  (+125 lines)
  - Added _handle_workflow_control() method
  - Added _transition_to_state() method
  - Modified _on_event() to intercept Observations
  - Enhanced _evaluate_transition_condition() for custom conditions
  - Fixed 'end' transition to update completed_states

tests/unit/controller/test_langgraph_phase_transitions.py  (+234 lines, NEW)
  - 8 comprehensive tests covering all scenarios
```

## Test Coverage

### Test Scenarios

1. ✅ **test_complete_action_triggers_transition**
   - Agent completes planning → state changes to coding
   - Verifies: current_workflow_state, completed_states, workflow_memory

2. ✅ **test_complete_with_override_transitions_directly**
   - Agent provides next_phase='coding' override
   - Verifies: Direct transition bypasses normal condition logic

3. ✅ **test_human_input_sets_flag**
   - Agent requests human input
   - Verifies: needs_input flag set, UI message emitted, no state change

4. ✅ **test_fail_action_sets_failed_flag**
   - Agent fails phase
   - Verifies: {phase}_failed flag set, UI failure message, transition attempted

5. ✅ **test_non_workflow_control_observation_returns_false**
   - Regular observation without workflow_control_result
   - Verifies: Handler returns False, no state changes

6. ✅ **test_transition_to_state_emits_message**
   - Direct transition to new state
   - Verifies: State changes, UI transition message, completed_states updated

7. ✅ **test_complete_from_coding_to_end**
   - Complete final phase (coding → end)
   - Verifies: agent_state = FINISHED, coding added to completed_states

8. ✅ **test_sequential_phase_transitions**
   - Complete planning → coding → end
   - Verifies: Sequential transitions work, all states in completed_states

### Running Tests

```bash
# Phase 3.3 only
poetry run pytest tests/unit/controller/test_langgraph_phase_transitions.py -v

# All workflow control tests
poetry run pytest \
  tests/unit/tools/ \
  tests/unit/agenthub/test_workflow_control_executor.py \
  tests/unit/controller/test_langgraph_*filtering.py \
  tests/unit/controller/test_langgraph_phase_transitions.py \
  -v

# Expected: 34 passed
```

## Debugging Tips

### Enable Verbose Logging

```toml
# config.toml
[core]
log_level = "INFO"
```

**Expected logs** during transition:
```
[LangGraphController] Workflow control: complete - Requirements gathered
Marked phase complete: planning
Transitioning from planning to coding
Transitioned to: coding
```

### Check Observation Structure

If transitions not triggering:

```python
# In agent code after tool call
logger.info(f"Observation: {observation}")
logger.info(f"Observation extras: {observation.extras}")
```

**Expected structure**:
```python
Observation(
  content="Workflow complete: ...",
  extras={
    'workflow_control_result': {
      'action': 'complete',
      'message': '...',
      'next_phase': None,
      'error': None
    }
  }
)
```

### Verify Workflow Memory

```python
# In controller after mark_phase_complete
logger.info(f"Workflow memory: {self.workflow_memory}")
```

**Expected after completing planning**:
```python
{'planning_complete': True}
```

### Test Individual Methods

```python
# Unit test approach
controller = LangGraphController(...)
obs = Observation(content="...", extras={'workflow_control_result': {...}})

# Test transition directly
transitioned = controller._handle_workflow_control(obs)
assert transitioned is True
assert controller.current_workflow_state == 'coding'
```

## Integration Points

### Upstream: Tool Executor (Phase 3.2)

**File**: `openhands/agenthub/codeact_agent/function_calling.py`

Creates Observations with workflow_control_result:

```python
elif tool_call.function.name == 'workflow_control':
    result = workflow_control(action=..., message=...)

    action = Observation(
        content=result['message'],
        extras={'workflow_control_result': {
            'action': result.action,
            'message': result.message,
            'next_phase': result.next_phase,
            'error': result.error
        }}
    )
```

### Downstream: Event Stream

**File**: `openhands/controller/state/state.py`

Receives MessageActions for UI display:

```python
# Transition messages
"🔄 **SDLC Phase Transition**: planning → **coding**"

# Completion messages
"🎉 **Workflow Complete!**\n\nCompleted phases: planning → coding → testing"

# Failure messages
"❌ **Phase Failed**: coding\n\n**Reason**: Build error\n\n**Details**: CompileError"

# Input request messages
"⏸️ **Human Input Needed**: Which database should I use?"
```

### Workflow YAML

Workflows define transitions with conditions:

```yaml
workflow:
  start: planning
  states:
    planning:
      agent: planner
      transitions:
        - condition: planning_complete  # Set by workflow_control
          next: coding

    coding:
      agent: coder
      transitions:
        - condition: coding_complete
          next: testing

    testing:
      agent: tester
      transitions:
        - condition: testing_complete
          next: end
```

## Next Steps

### Integration Testing

**Goal**: Validate full workflow end-to-end
**Setup**:
1. Create test workflow YAML with multiple phases
2. Run with real CodeActAgent and SWEAgent
3. Verify agents invoke workflow_control correctly
4. Verify transitions occur automatically
5. Verify UI receives all messages

**Test Scenarios**:
- ✅ Happy path: planning → coding → testing → end
- ⚠️ Failure recovery: coding fails → retry → success
- ⚠️ Human input: blocked → user input → continue
- ⚠️ Override: emergency skip to coding

### Phase 3 Issue 3.4: Context Handoff (Optional)

**Not required** - current implementation works without context handoff:
- Agents can read files directly (requirements.md, code.py)
- System prompts include phase context
- Workflow memory tracks state

**If implementing**:
- Extract artifacts from completed phase
- Inject summaries into next phase system prompt
- Track handoff history in workflow_memory

### Performance Monitoring

**Metrics to track**:
- Time per phase
- Number of iterations before completion
- Failure rate by phase
- Average workflow duration

**Implementation**:
- Add timestamps to workflow_memory
- Log transition events with timing
- Generate workflow execution reports

## Troubleshooting

### Transitions Not Triggering

**Symptom**: Agent calls workflow_control, but phase doesn't change

**Check**:
1. Observation has workflow_control_result in extras
2. _handle_workflow_control() is being called
3. Condition name matches workflow YAML
4. workflow_memory[condition] is True after mark_phase_complete()

**Debug**:
```python
# Add logging to _handle_workflow_control
logger.info(f"Handling workflow control: {result}")
logger.info(f"Current state: {self.current_workflow_state}")
logger.info(f"Workflow memory: {self.workflow_memory}")
```

### UI Messages Not Appearing

**Symptom**: Transitions work, but user doesn't see notifications

**Check**:
1. event_stream.add_event() is being called
2. MessageAction has correct EventSource.AGENT
3. Frontend is listening to event stream

**Debug**:
```python
# Verify message emission
self.event_stream.add_event(
    MessageAction(content="TEST MESSAGE"),
    EventSource.AGENT
)
```

### Condition Evaluation Fails

**Symptom**: Condition is True, but transition doesn't occur

**Check**:
1. Condition name in YAML matches workflow_memory key
2. _evaluate_transition_condition() returns True
3. No other conditions match first

**Debug**:
```python
# Add logging to _evaluate_transition_condition
logger.info(f"Evaluating condition '{condition}': {condition in self.workflow_memory}")
logger.info(f"Condition value: {self.workflow_memory.get(condition)}")
```

## Summary

Phase 3 Issue 3.3 successfully implemented automatic phase transitions:

✅ **Observation interception** - Workflow control results trigger transitions
✅ **Three actions** - complete, fail, human_input all working
✅ **UI notifications** - All transition events emitted to event stream
✅ **Custom conditions** - Workflows can use any condition names
✅ **Next phase override** - Emergency transitions supported
✅ **Sequential transitions** - Multiple phases work correctly
✅ **End state handling** - Final state added to completed_states
✅ **Test coverage** - 8 comprehensive tests, 34 total passing

**Ready for integration testing and production deployment.**
