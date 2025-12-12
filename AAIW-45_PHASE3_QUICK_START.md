# AAIW-45 Phase 3 Quick Start Guide
**Based on:** IMPLEMENTATION_PLAN_10_12_25.md & Phase 2 Completion
**Status:** Ready to Execute
**Estimated Time:** 2-3 days
**Prerequisites:** ✅ Phase 1 Complete (11 tests) + ✅ Phase 2 Complete (17 tests)

---

## Phase 3 Overview

**Objective**: Wire up WorkflowControl tool to enable actual agent transitions and implement context handoff.

**Key Deliverables**:
1. Register WorkflowControl tool in CodeActAgent
2. Implement tool executor in agent's step() method
3. Wire up phase transition handling in LangGraphController
4. Implement context handoff between agents
5. Add loop detection for test/review failures
6. Phase 3 integration tests
7. Phase 3 summary document

**Why Phase 3 Matters**:
- Phase 1 defined tool configurations
- Phase 2 created tool filtering infrastructure
- **Phase 3 makes it all work** - agents can actually signal completion and trigger transitions

---

## Pre-Phase-3 Checklist

### Verify Phase 2 Completion
```bash
cd /Users/manichand/agentic-ai-mani/opendevin

# 1. Run Phase 2 validation script
poetry run python scripts/validate_phase2.py
# Expected: 5/5 checks pass ✅

# 2. Run all Phase 1+2 tests
poetry run pytest \
  tests/unit/controller/test_controller_priority_system.py \
  tests/unit/tools/test_workflow_control.py \
  tests/unit/controller/test_langgraph_tool_filtering.py \
  -v
# Expected: 28/28 PASSED ✅

# 3. Verify WorkflowControl tool exists
poetry run python -c "
from openhands.agenthub.codeact_agent.tools.workflow_control import (
    workflow_control, WORKFLOW_CONTROL_SPEC
)
print('✅ WorkflowControl tool ready')
"
```

### Environment State
- ✅ WorkflowControl tool implemented (`openhands/agenthub/codeact_agent/tools/workflow_control.py`)
- ✅ Tool filtering methods in LangGraphController
- ✅ 28 Phase 1+2 tests passing
- ✅ Phase 2 validation script passing (5/5)

---

## Issue 3.1: Register WorkflowControl Tool in Agent
**Time**: 4 hours
**Priority**: High
**Complexity**: Low

### Purpose
Make the WorkflowControl tool available to agents when running in workflow mode.

### Implementation

#### Step 1: Add Workflow Mode Flag
**File**: `openhands/controller/langgraph_controller.py`

In the `__init__` method, set workflow mode flag on agent:

```python
def __init__(
    self,
    workflow_path: str,
    agent: Agent,
    # ... other params
):
    # Initialize parent AgentController
    super().__init__(
        sid=sid,
        agent=agent,
        # ... other params
    )

    # Load workflow configuration
    self.workflow_path = workflow_path
    self.workflow_config = self._load_workflow_config()

    # ... existing workflow state tracking ...

    # Set workflow mode flag on agent so it includes workflow_control tool
    if hasattr(agent, 'config'):
        agent.config.workflow_mode = True

    logger.info(f'LangGraph controller initialized with workflow: {workflow_path}')
```

#### Step 2: Register Tool in CodeActAgent
**File**: `openhands/agenthub/codeact_agent/codeact_agent.py`

Modify the `_get_tools()` method to include workflow_control:

```python
def _get_tools(self) -> list['ChatCompletionToolParam']:
    # ... existing tool registration code ...

    tools = []
    if self.config.enable_cmd:
        tools.append(create_cmd_run_tool(use_short_description=use_short_tool_desc))
    # ... other tools ...

    # Add workflow control tool when in workflow mode
    if hasattr(self.config, 'workflow_mode') and self.config.workflow_mode:
        from openhands.agenthub.codeact_agent.tools.workflow_control import (
            WORKFLOW_CONTROL_SPEC
        )
        tools.append(WORKFLOW_CONTROL_SPEC)
        logger.info('[CodeActAgent] WorkflowControl tool registered')

    return tools
```

#### Step 3: Test Tool Registration

**File**: `tests/unit/tools/test_workflow_control_registration.py`

```python
"""Tests for WorkflowControl tool registration in agent."""

import pytest
from unittest.mock import MagicMock, patch

from openhands.agenthub.codeact_agent.codeact_agent import CodeActAgent
from openhands.core.config import AgentConfig


class TestWorkflowControlRegistration:
    """Test that workflow_control tool is registered correctly."""

    def test_tool_registered_when_workflow_mode_true(self):
        """Test tool is included when workflow_mode=True."""
        config = AgentConfig()
        config.workflow_mode = True

        # Mock LLM
        llm = MagicMock()
        llm.config = MagicMock()
        llm.config.model = 'gpt-4'

        agent = CodeActAgent(llm=llm)
        agent.config = config

        tools = agent._get_tools()
        tool_names = [t.get('function', {}).get('name') for t in tools]

        assert 'workflow_control' in tool_names

    def test_tool_not_registered_without_workflow_mode(self):
        """Test tool is NOT included when workflow_mode is absent."""
        config = AgentConfig()
        # No workflow_mode set

        llm = MagicMock()
        llm.config = MagicMock()
        llm.config.model = 'gpt-4'

        agent = CodeActAgent(llm=llm)
        agent.config = config

        tools = agent._get_tools()
        tool_names = [t.get('function', {}).get('name') for t in tools]

        assert 'workflow_control' not in tool_names

    def test_tool_not_registered_when_workflow_mode_false(self):
        """Test tool is NOT included when workflow_mode=False."""
        config = AgentConfig()
        config.workflow_mode = False

        llm = MagicMock()
        llm.config = MagicMock()
        llm.config.model = 'gpt-4'

        agent = CodeActAgent(llm=llm)
        agent.config = config

        tools = agent._get_tools()
        tool_names = [t.get('function', {}).get('name') for t in tools]

        assert 'workflow_control' not in tool_names
```

#### Run Tests
```bash
poetry run pytest tests/unit/tools/test_workflow_control_registration.py -v
# Expected: 3/3 PASSED
```

---

## Issue 3.2: Implement Tool Executor in Agent
**Time**: 1 day
**Priority**: High
**Complexity**: Medium

### Purpose
Handle workflow_control tool invocations and emit observations for LangGraphController.

### Implementation

#### Step 1: Add Tool Execution Handler
**File**: `openhands/agenthub/codeact_agent/codeact_agent.py`

In the `step()` method, add handler for workflow_control actions:

```python
async def step(self, state: State) -> Action:
    """Execute one step of the agent."""
    # ... existing code to get LLM response ...

    # If LLM returned a tool call
    if response.choices[0].message.tool_calls:
        for tool_call in response.choices[0].message.tool_calls:
            tool_name = tool_call.function.name
            tool_args = json.loads(tool_call.function.arguments)

            # Handle workflow control
            if tool_name == 'workflow_control':
                from openhands.agenthub.codeact_agent.tools.workflow_control import (
                    workflow_control
                )
                from openhands.events.observation import Observation

                result = workflow_control(**tool_args)

                # Create observation with workflow_control result in extras
                observation = Observation(
                    content=f"Workflow {result.action}: {result.message}",
                    extras={'workflow_control_result': {
                        'action': result.action,
                        'message': result.message,
                        'next_phase': result.next_phase,
                        'error': result.error
                    }}
                )

                logger.info(
                    f'[CodeActAgent] WorkflowControl invoked: {result.action}'
                )

                return observation

            # ... handle other tools ...

    # ... rest of step method ...
```

#### Step 2: Create Observation Type
**File**: `openhands/events/observation/observation.py`

Enhance the Observation class to support workflow control:

```python
@dataclass
class Observation(Event):
    """Base class for observations."""

    content: str
    extras: dict = field(default_factory=dict)

    def is_workflow_control(self) -> bool:
        """Check if this observation contains workflow control result."""
        return 'workflow_control_result' in self.extras

    def get_workflow_control_result(self) -> dict | None:
        """Get workflow control result if present."""
        return self.extras.get('workflow_control_result')
```

#### Step 3: Test Tool Executor

**File**: `tests/unit/agenthub/test_workflow_control_executor.py`

```python
"""Tests for workflow_control tool execution in CodeActAgent."""

import pytest
from unittest.mock import MagicMock, AsyncMock, patch

from openhands.agenthub.codeact_agent.codeact_agent import CodeActAgent
from openhands.core.config import AgentConfig
from openhands.controller.state.state import State


class TestWorkflowControlExecutor:
    """Test workflow_control tool execution."""

    @pytest.mark.asyncio
    async def test_workflow_control_complete_execution(self):
        """Test executing workflow_control with 'complete' action."""
        # Setup agent with workflow mode
        config = AgentConfig()
        config.workflow_mode = True

        llm = MagicMock()
        llm.config = MagicMock()
        llm.config.model = 'gpt-4'

        # Mock LLM response with workflow_control tool call
        llm.completion = AsyncMock(return_value=MagicMock(
            choices=[MagicMock(
                message=MagicMock(
                    tool_calls=[MagicMock(
                        function=MagicMock(
                            name='workflow_control',
                            arguments='{"action": "complete", "message": "Phase done"}'
                        )
                    )]
                )
            )]
        ))

        agent = CodeActAgent(llm=llm)
        agent.config = config

        state = State()
        result = await agent.step(state)

        # Check observation contains workflow_control result
        assert hasattr(result, 'is_workflow_control')
        assert result.is_workflow_control()

        wf_result = result.get_workflow_control_result()
        assert wf_result['action'] == 'complete'
        assert wf_result['message'] == 'Phase done'

    @pytest.mark.asyncio
    async def test_workflow_control_human_input_execution(self):
        """Test executing workflow_control with 'human_input' action."""
        config = AgentConfig()
        config.workflow_mode = True

        llm = MagicMock()
        llm.config = MagicMock()
        llm.config.model = 'gpt-4'

        llm.completion = AsyncMock(return_value=MagicMock(
            choices=[MagicMock(
                message=MagicMock(
                    tool_calls=[MagicMock(
                        function=MagicMock(
                            name='workflow_control',
                            arguments='{"action": "human_input", "message": "Need clarification"}'
                        )
                    )]
                )
            )]
        ))

        agent = CodeActAgent(llm=llm)
        agent.config = config

        state = State()
        result = await agent.step(state)

        wf_result = result.get_workflow_control_result()
        assert wf_result['action'] == 'human_input'
        assert wf_result['message'] == 'Need clarification'
```

#### Run Tests
```bash
poetry run pytest tests/unit/agenthub/test_workflow_control_executor.py -v
# Expected: 2/2 PASSED
```

---

## Issue 3.3: Wire Up Phase Transitions
**Time**: 1 day
**Priority**: High
**Complexity**: Medium

### Purpose
Make LangGraphController respond to workflow_control observations and trigger phase transitions.

### Implementation

#### Step 1: Intercept Workflow Control Observations
**File**: `openhands/controller/langgraph_controller.py`

Add method to handle workflow control results:

```python
def _handle_workflow_control(self, observation: 'Observation') -> bool:
    """Handle workflow control observation and trigger transitions.

    Args:
        observation: Observation from agent containing workflow_control result

    Returns:
        bool: True if phase transition occurred
    """
    if not hasattr(observation, 'is_workflow_control') or not observation.is_workflow_control():
        return False

    result = observation.get_workflow_control_result()
    action = result.get('action')
    message = result.get('message')
    next_phase = result.get('next_phase')
    error = result.get('error')

    logger.info(
        f"[LangGraphController] Workflow control: {action} - {message}"
    )

    if action == 'complete':
        # Mark current phase complete
        self.mark_phase_complete(self.current_workflow_state)

        # If next_phase override provided, transition there
        if next_phase:
            self._transition_to_state(next_phase)
            self._on_phase_transition(next_phase)
            return True

        # Otherwise, try normal transition logic
        if self._transition_to_next_state():
            self._on_phase_transition(self.current_workflow_state)
            return True

    elif action == 'fail':
        # Mark phase as failed
        self.workflow_memory[f'{self.current_workflow_state}_failed'] = True
        logger.warning(
            f"[LangGraphController] Phase {self.current_workflow_state} failed: {message}"
        )

        # Try to transition (might trigger retry logic)
        if self._transition_to_next_state():
            self._on_phase_transition(self.current_workflow_state)
            return True

    elif action == 'human_input':
        # Set flag for human input needed
        self.workflow_memory['needs_input'] = True

        # Emit message to UI
        from openhands.events.action import MessageAction
        self.event_stream.add_event(
            MessageAction(
                content=f'❓ **Human Input Needed**: {message}',
                wait_for_response=True
            ),
            EventSource.AGENT
        )

    return False


def _transition_to_state(self, new_state: str) -> None:
    """Directly transition to a specific state.

    Args:
        new_state: The state to transition to
    """
    logger.info(f"[LangGraphController] Direct transition to: {new_state}")

    self.completed_states.append(self.current_workflow_state)
    self.current_workflow_state = new_state

    # Emit transition message
    from openhands.events.action import MessageAction
    state_emoji = {
        'planning': '📋',
        'coding': '💻',
        'testing': '🧪',
        'review': '👀',
        'deployment': '🚀',
    }
    emoji = state_emoji.get(new_state, '▶️')

    self.event_stream.add_event(
        MessageAction(
            content=f'{emoji} **Phase Transition**: → **{new_state}**',
            wait_for_response=False
        ),
        EventSource.AGENT
    )
```

#### Step 2: Integrate with Event Loop
**File**: `openhands/controller/langgraph_controller.py`

Modify `_on_event` to check for workflow control:

```python
async def _on_event(self, event: Event) -> None:
    """Override parent's event handler to inject workflow context."""
    # Check if it's a workflow control observation
    if isinstance(event, Observation):
        if self._handle_workflow_control(event):
            # Phase transition occurred, no need to pass to parent
            return

    # ... existing user message handling ...

    # Call parent's event handler
    await super()._on_event(event)
```

#### Step 3: Test Phase Transitions

**File**: `tests/unit/controller/test_langgraph_phase_transitions.py`

```python
"""Tests for phase transitions in LangGraphController."""

import pytest
import yaml
import tempfile
from unittest.mock import MagicMock

from openhands.controller.langgraph_controller import LangGraphController
from openhands.events.observation import Observation


class TestLangGraphPhaseTransitions:
    """Test workflow control-triggered phase transitions."""

    @pytest.fixture
    def sample_workflow(self):
        """Simple workflow for testing."""
        return {
            'name': 'Test Workflow',
            'agents': [
                {'name': 'planner', 'role': 'Planner', 'tools': ['think']},
                {'name': 'coder', 'role': 'Coder', 'tools': ['execute_bash']}
            ],
            'workflow': {
                'start': 'planning',
                'states': {
                    'planning': {
                        'agent': 'planner',
                        'transitions': [
                            {'condition': 'requirements_complete', 'next': 'coding'}
                        ]
                    },
                    'coding': {
                        'agent': 'coder',
                        'transitions': [
                            {'condition': 'implementation_complete', 'next': 'end'}
                        ]
                    }
                }
            }
        }

    @pytest.fixture
    def controller(self, sample_workflow, tmp_path):
        """Create controller with mocked dependencies."""
        workflow_file = tmp_path / "test_workflow.yaml"
        with open(workflow_file, 'w') as f:
            yaml.dump(sample_workflow, f)

        event_stream = MagicMock()
        event_stream.get_latest_event_id = MagicMock(return_value=0)
        event_stream.add_event = MagicMock()
        conversation_stats = MagicMock()

        return LangGraphController(
            workflow_path=str(workflow_file),
            agent=MagicMock(),
            sid='test',
            event_stream=event_stream,
            conversation_stats=conversation_stats
        )

    def test_complete_action_triggers_transition(self, controller):
        """Test that 'complete' action triggers phase transition."""
        # Create workflow control observation
        obs = Observation(
            content="Phase complete",
            extras={'workflow_control_result': {
                'action': 'complete',
                'message': 'Planning finished',
                'next_phase': None,
                'error': None
            }}
        )

        # Set workflow memory to allow transition
        controller.workflow_memory['planning_complete'] = True

        initial_phase = controller.current_workflow_state
        assert initial_phase == 'planning'

        # Handle workflow control
        transitioned = controller._handle_workflow_control(obs)

        assert transitioned is True
        assert controller.current_workflow_state == 'coding'
        assert 'planning' in controller.completed_states

    def test_complete_with_override_transitions_directly(self, controller):
        """Test that next_phase override works."""
        obs = Observation(
            content="Phase complete",
            extras={'workflow_control_result': {
                'action': 'complete',
                'message': 'Emergency override',
                'next_phase': 'coding',
                'error': None
            }}
        )

        transitioned = controller._handle_workflow_control(obs)

        assert transitioned is True
        assert controller.current_workflow_state == 'coding'

    def test_human_input_sets_flag(self, controller):
        """Test that 'human_input' action sets workflow flag."""
        obs = Observation(
            content="Need input",
            extras={'workflow_control_result': {
                'action': 'human_input',
                'message': 'Which database?',
                'next_phase': None,
                'error': None
            }}
        )

        controller._handle_workflow_control(obs)

        assert controller.workflow_memory.get('needs_input') is True

    def test_fail_action_sets_failed_flag(self, controller):
        """Test that 'fail' action marks phase as failed."""
        obs = Observation(
            content="Phase failed",
            extras={'workflow_control_result': {
                'action': 'fail',
                'message': 'Build error',
                'next_phase': None,
                'error': 'CompileError'
            }}
        )

        controller._handle_workflow_control(obs)

        assert controller.workflow_memory.get('planning_failed') is True
```

#### Run Tests
```bash
poetry run pytest tests/unit/controller/test_langgraph_phase_transitions.py -v
# Expected: 4/4 PASSED
```

---

## Issue 3.4: Implement Context Handoff
**Time**: 4 hours
**Priority**: Medium
**Complexity**: Medium

### Purpose
Pass context/summary from one agent to the next during phase transitions.

### Implementation

#### Step 1: Add Context Summary Method
**File**: `openhands/controller/langgraph_controller.py`

```python
def _generate_phase_summary(self) -> str:
    """Generate summary of current phase for handoff to next agent.

    Returns:
        str: Summary of what was accomplished in this phase
    """
    phase = self.current_workflow_state

    # Get recent events from this phase
    recent_events = []
    for event in self.state.history[-20:]:  # Last 20 events
        if hasattr(event, 'content') and event.content:
            recent_events.append(event.content)

    summary = f"""# Handoff Summary from {phase.upper()} Phase

## Phase: {phase}
## Agent: {self._get_current_state_config().get('agent', 'unknown')}
## Status: Complete

## Key Activities:
{chr(10).join(f'- {event}' for event in recent_events[-5:])}

## Workflow Memory:
{self.workflow_memory}

Please continue from here.
"""

    return summary


def _inject_handoff_context(self, next_phase: str) -> None:
    """Inject context from previous phase into next phase.

    Args:
        next_phase: The phase being transitioned to
    """
    # Generate summary of current phase
    summary = self._generate_phase_summary()

    # Add as a system message to history
    from openhands.events.action import MessageAction

    handoff_message = MessageAction(
        content=summary,
        wait_for_response=False
    )
    handoff_message.source = EventSource.SYSTEM

    self.event_stream.add_event(handoff_message, EventSource.SYSTEM)

    logger.info(
        f"[LangGraphController] Context handoff: {self.current_workflow_state} → {next_phase}"
    )
```

#### Step 2: Integrate with Phase Transitions
Modify `_on_phase_transition` to inject context:

```python
def _on_phase_transition(self, new_phase: str) -> None:
    """Handle phase transition logic.

    Args:
        new_phase: The phase we're transitioning to
    """
    logger.info(f"[LangGraphController] Transitioning to phase: {new_phase}")

    # Inject handoff context before updating
    if self.current_workflow_state != new_phase:
        self._inject_handoff_context(new_phase)

    # Update current phase
    old_phase = self.current_workflow_state
    self.current_workflow_state = new_phase

    # Generate new system message with filtered tools
    new_system_message = self._get_system_message_for_phase(new_phase)

    # Update agent's system message
    if hasattr(self.agent, 'prompt_manager'):
        self.agent.prompt_manager.system_message = new_system_message

    # Log the transition
    phase_config = self.workflow_config['workflow']['states'].get(new_phase, {})
    agent_name = phase_config.get('agent', 'unknown')

    logger.info(
        f"[LangGraphController] Phase transition complete: "
        f"{old_phase} → {new_phase} (agent: {agent_name})"
    )
```

---

## Phase 3 Completion Checklist

Before declaring Phase 3 complete, verify:

### Issue 3.1: Tool Registration
- [ ] workflow_mode flag set in LangGraphController.__init__
- [ ] WorkflowControl tool registered in CodeActAgent._get_tools()
- [ ] Unit tests pass: test_workflow_control_registration.py (3/3)

### Issue 3.2: Tool Executor
- [ ] workflow_control handler in CodeActAgent.step()
- [ ] Observation.is_workflow_control() method added
- [ ] Unit tests pass: test_workflow_control_executor.py (2/2)

### Issue 3.3: Phase Transitions
- [ ] _handle_workflow_control() method in LangGraphController
- [ ] _transition_to_state() method in LangGraphController
- [ ] Event loop integration in _on_event()
- [ ] Unit tests pass: test_langgraph_phase_transitions.py (4/4)

### Issue 3.4: Context Handoff
- [ ] _generate_phase_summary() method added
- [ ] _inject_handoff_context() method added
- [ ] Integrated into _on_phase_transition()

### Documentation
- [ ] Code comments added to all new methods
- [ ] Docstrings follow NumPy/Google style
- [ ] Phase 3 summary created: AAIW-45_PHASE3_SUMMARY.md

### No Regressions
- [ ] All Phase 1 tests still pass (11/11)
- [ ] All Phase 2 tests still pass (17/17)
- [ ] Validation scripts pass (Phase 1 & Phase 2)

---

## Phase 3 Success Criteria

✅ **Definition of Done**:
1. WorkflowControl tool registered and available in workflow mode (3 tests pass)
2. Tool executor handles workflow_control invocations (2 tests pass)
3. Phase transitions triggered by workflow_control (4 tests pass)
4. Context handoff between phases working
5. No regressions in Phase 1+2 (28 tests still pass)
6. All 37 Phase 1+2+3 tests passing
7. Phase 3 summary document created

**Total Test Count**: 37 tests (11 Phase 1 + 17 Phase 2 + 9 Phase 3)

---

## Quick Validation Commands

```bash
cd /Users/manichand/agentic-ai-mani/opendevin

# 1. Run all Phase 3 tests
poetry run pytest \
  tests/unit/tools/test_workflow_control_registration.py \
  tests/unit/agenthub/test_workflow_control_executor.py \
  tests/unit/controller/test_langgraph_phase_transitions.py \
  -v

# Expected: 9/9 PASSED

# 2. Verify no regressions
poetry run pytest \
  tests/unit/controller/test_controller_priority_system.py \
  tests/unit/tools/test_workflow_control.py \
  tests/unit/controller/test_langgraph_tool_filtering.py \
  -v

# Expected: 28/28 PASSED

# 3. Full test suite
poetry run pytest \
  tests/unit/controller/test_controller_priority_system.py \
  tests/unit/tools/test_workflow_control.py \
  tests/unit/controller/test_langgraph_tool_filtering.py \
  tests/unit/tools/test_workflow_control_registration.py \
  tests/unit/agenthub/test_workflow_control_executor.py \
  tests/unit/controller/test_langgraph_phase_transitions.py \
  -v

# Expected: 37/37 PASSED
```

---

**Phase 3 Status**: 🚀 **READY TO START**

**Prerequisites Met**: ✅ Phase 1 Complete + ✅ Phase 2 Complete

**Estimated Completion**: 2-3 days from start
