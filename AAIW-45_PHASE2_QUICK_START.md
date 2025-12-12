# AAIW-45 Phase 2 Quick Start Guide
**Based on:** IMPLEMENTATION_PLAN_10_12_25.md & Phase 1 Completion
**Status:** Ready to Execute
**Estimated Time:** 3 days
**Prerequisites:** ✅ Phase 1 Complete (13/13 tests passing)

---

## Phase 2 Overview

**Objective**: Enable agent specialization through dynamic tool filtering and workflow control.

**Key Deliverables**:
1. WorkflowControl tool for phase transitions
2. Dynamic tool filtering in LangGraphController
3. System message updates per phase
4. Phase 2 integration tests
5. Phase 2 summary document

**Why Phase 2 Matters**:
- Phase 1 defined WHAT tools each agent should have
- Phase 2 implements HOW to enforce those restrictions at runtime
- Without Phase 2, all agents still have access to all tools

---

## Pre-Phase-2 Checklist

### Verify Phase 1 Completion
```bash
cd /Users/manichand/agentic-ai-mani/opendevin

# 1. Run validation script
poetry run python scripts/validate_phase1.py
# Expected: All 5 checks pass ✅

# 2. Run Phase 1 tests
poetry run pytest tests/unit/controller/test_controller_priority_system.py -v
# Expected: 11/11 PASSED ✅

# 3. Verify YAML structure
poetry run python -c "
import yaml
with open('workflows/sdlc.yaml') as f:
    config = yaml.safe_load(f)
    print(f'✅ {len(config[\"agents\"])} agents with tools')
    for agent in config['agents']:
        tools = agent.get('tools', [])
        print(f\"  - {agent['name']}: {len(tools)} tools\")
"
# Expected: 4 agents with 4-7 tools each ✅

# 4. Check ADR exists
cat docs/adr/ADR-001-multi-agent-tool-configuration.md | head -20
# Expected: ADR with "Dynamic Tool Filtering" decision ✅
```

### Environment State
- ✅ LangGraphController exists at `openhands/controller/langgraph_controller.py`
- ✅ Tool definitions in `openhands/agenthub/codeact_agent/tools/`
- ✅ StateGraphController stable (AAIW-43 complete)
- ✅ Test infrastructure in place

---

## Issue 2.1: Implement WorkflowControl Tool
**Time**: 2 days
**Priority**: High
**Complexity**: Medium

### Purpose
Give agents the ability to signal phase completion and request transitions.

### Design Decisions (from ADR-001)
- **Approach**: New tool class following existing tool pattern
- **Integration Point**: LangGraphController listens for tool invocations
- **Backward Compatibility**: Only available when workflow_path is set

### Implementation

#### Step 1: Create WorkflowControl Tool Class
**File**: `openhands/agenthub/codeact_agent/tools/workflow_control.py`

```python
"""Workflow control tool for multi-agent orchestration.

This tool allows agents to signal phase completion, request human input,
or fail a phase in multi-agent workflows managed by LangGraphController.
"""

import dataclasses
from typing import Literal

from openhands.core.logger import openhands_logger as logger


@dataclasses.dataclass
class WorkflowControlResult:
    """Result from a workflow control action."""

    action: Literal['complete', 'fail', 'human_input']
    message: str
    next_phase: str | None = None
    error: str | None = None


def mark_phase_complete(
    summary: str,
    next_phase: str | None = None
) -> WorkflowControlResult:
    """Mark the current workflow phase as complete.

    Args:
        summary: Brief summary of what was accomplished in this phase
        next_phase: Optional override for next phase (default: follows workflow)

    Returns:
        WorkflowControlResult indicating success

    Example:
        # At end of planning phase
        mark_phase_complete(
            summary="Created detailed implementation plan with 5 tasks",
            next_phase=None  # Follow workflow definition
        )
    """
    logger.info(
        f"[WorkflowControl] Phase marked complete: {summary}",
        extra={'next_phase': next_phase}
    )

    return WorkflowControlResult(
        action='complete',
        message=summary,
        next_phase=next_phase
    )


def request_human_input(question: str) -> WorkflowControlResult:
    """Request human intervention in the workflow.

    Args:
        question: The question or clarification needed from the user

    Returns:
        WorkflowControlResult indicating human input needed

    Example:
        request_human_input(
            "Should I use REST API or GraphQL for the backend?"
        )
    """
    logger.info(
        f"[WorkflowControl] Human input requested: {question}"
    )

    return WorkflowControlResult(
        action='human_input',
        message=question
    )


def fail_phase(reason: str, error_details: str | None = None) -> WorkflowControlResult:
    """Mark the current phase as failed.

    Args:
        reason: Why the phase failed
        error_details: Optional detailed error information

    Returns:
        WorkflowControlResult indicating failure

    Example:
        fail_phase(
            reason="Cannot proceed without database schema",
            error_details="schema.sql file missing from repository"
        )
    """
    logger.warning(
        f"[WorkflowControl] Phase failed: {reason}",
        extra={'error_details': error_details}
    )

    return WorkflowControlResult(
        action='fail',
        message=reason,
        error=error_details
    )


# Tool specification for LLM
WORKFLOW_CONTROL_SPEC = {
    'name': 'workflow_control',
    'description': (
        'Control multi-agent workflow execution. Use this tool to:\n'
        '- Mark your current phase as complete when finished\n'
        '- Request human input when clarification is needed\n'
        '- Fail the phase if you encounter blocking issues\n\n'
        'This tool is ONLY available in multi-agent workflows.'
    ),
    'parameters': {
        'type': 'object',
        'properties': {
            'action': {
                'type': 'string',
                'enum': ['complete', 'fail', 'human_input'],
                'description': 'The workflow control action to perform'
            },
            'message': {
                'type': 'string',
                'description': (
                    'For complete: Summary of accomplishments\n'
                    'For fail: Reason for failure\n'
                    'For human_input: Question for user'
                )
            },
            'next_phase': {
                'type': 'string',
                'description': 'Optional: Override next phase (default: follow workflow)',
                'optional': True
            },
            'error_details': {
                'type': 'string',
                'description': 'Optional: Detailed error info for failures',
                'optional': True
            }
        },
        'required': ['action', 'message']
    }
}


def workflow_control(
    action: Literal['complete', 'fail', 'human_input'],
    message: str,
    next_phase: str | None = None,
    error_details: str | None = None
) -> WorkflowControlResult:
    """Execute a workflow control action.

    This is the main entry point called by the LLM via tool invocation.

    Args:
        action: Which action to perform
        message: Context message for the action
        next_phase: Optional phase override
        error_details: Optional error details

    Returns:
        WorkflowControlResult with action outcome
    """
    if action == 'complete':
        return mark_phase_complete(message, next_phase)
    elif action == 'fail':
        return fail_phase(message, error_details)
    elif action == 'human_input':
        return request_human_input(message)
    else:
        raise ValueError(f"Unknown workflow action: {action}")
```

#### Step 2: Register Tool in CodeActAgent
**File**: `openhands/agenthub/codeact_agent/codeact_agent.py`

Find the `_get_tools()` method and add:

```python
def _get_tools(self) -> list[dict]:
    """Get the list of tools available to the agent."""
    tools = []

    # ... existing tool registrations ...

    # Add workflow control tool (only when in workflow mode)
    if hasattr(self, '_workflow_mode') and self._workflow_mode:
        from openhands.agenthub.codeact_agent.tools.workflow_control import (
            WORKFLOW_CONTROL_SPEC
        )
        tools.append(WORKFLOW_CONTROL_SPEC)

    return tools
```

#### Step 3: Add Tool Executor
**File**: `openhands/agenthub/codeact_agent/codeact_agent.py`

In the `step()` method, add handler for workflow_control:

```python
# In the tool execution section
if action.action == 'workflow_control':
    from openhands.agenthub.codeact_agent.tools.workflow_control import (
        workflow_control
    )
    result = workflow_control(**action.args)

    # Emit observation for LangGraphController to intercept
    observation = Observation(
        content=f"Workflow action: {result.action} - {result.message}",
        extras={'workflow_control': result}
    )
    return observation
```

### Testing

#### Unit Test: Tool Functions
**File**: `tests/unit/tools/test_workflow_control.py`

```python
"""Tests for workflow control tool."""

import pytest

from openhands.agenthub.codeact_agent.tools.workflow_control import (
    WorkflowControlResult,
    mark_phase_complete,
    request_human_input,
    fail_phase,
    workflow_control
)


class TestWorkflowControlFunctions:
    """Test individual workflow control functions."""

    def test_mark_phase_complete_basic(self):
        """Test marking phase complete with summary only."""
        result = mark_phase_complete("Planning finished")

        assert result.action == 'complete'
        assert result.message == "Planning finished"
        assert result.next_phase is None
        assert result.error is None

    def test_mark_phase_complete_with_override(self):
        """Test marking phase complete with next phase override."""
        result = mark_phase_complete(
            "Emergency fix needed",
            next_phase="hotfix"
        )

        assert result.action == 'complete'
        assert result.next_phase == "hotfix"

    def test_request_human_input(self):
        """Test requesting human input."""
        result = request_human_input("Which database?")

        assert result.action == 'human_input'
        assert result.message == "Which database?"

    def test_fail_phase_basic(self):
        """Test failing phase with reason only."""
        result = fail_phase("Missing dependencies")

        assert result.action == 'fail'
        assert result.message == "Missing dependencies"
        assert result.error is None

    def test_fail_phase_with_details(self):
        """Test failing phase with error details."""
        result = fail_phase(
            "Build failed",
            error_details="CompileError: missing import"
        )

        assert result.action == 'fail'
        assert result.message == "Build failed"
        assert result.error == "CompileError: missing import"


class TestWorkflowControlDispatcher:
    """Test the main workflow_control dispatcher."""

    def test_dispatch_complete(self):
        """Test dispatching complete action."""
        result = workflow_control('complete', "Done")

        assert result.action == 'complete'
        assert result.message == "Done"

    def test_dispatch_fail(self):
        """Test dispatching fail action."""
        result = workflow_control('fail', "Error", error_details="Details")

        assert result.action == 'fail'
        assert result.error == "Details"

    def test_dispatch_human_input(self):
        """Test dispatching human_input action."""
        result = workflow_control('human_input', "Question?")

        assert result.action == 'human_input'
        assert result.message == "Question?"

    def test_dispatch_invalid_action(self):
        """Test dispatching invalid action raises error."""
        with pytest.raises(ValueError, match="Unknown workflow action"):
            workflow_control('invalid_action', "Test")


class TestWorkflowControlSpec:
    """Test the tool specification."""

    def test_spec_structure(self):
        """Test the tool spec has required fields."""
        from openhands.agenthub.codeact_agent.tools.workflow_control import (
            WORKFLOW_CONTROL_SPEC
        )

        assert 'name' in WORKFLOW_CONTROL_SPEC
        assert 'description' in WORKFLOW_CONTROL_SPEC
        assert 'parameters' in WORKFLOW_CONTROL_SPEC
        assert WORKFLOW_CONTROL_SPEC['name'] == 'workflow_control'

    def test_spec_parameters(self):
        """Test the parameter schema."""
        from openhands.agenthub.codeact_agent.tools.workflow_control import (
            WORKFLOW_CONTROL_SPEC
        )

        params = WORKFLOW_CONTROL_SPEC['parameters']
        props = params['properties']

        # Required parameters
        assert 'action' in props
        assert 'message' in props
        assert params['required'] == ['action', 'message']

        # Optional parameters
        assert 'next_phase' in props
        assert 'error_details' in props

        # Action enum
        assert props['action']['enum'] == ['complete', 'fail', 'human_input']
```

#### Run Tests
```bash
poetry run pytest tests/unit/tools/test_workflow_control.py -v
# Expected: 13/13 PASSED
```

---

## Issue 2.2: Implement Dynamic Tool Filtering
**Time**: 1 day
**Priority**: High
**Complexity**: Medium

### Purpose
Filter agent tools based on current workflow phase, as defined in `workflows/sdlc.yaml`.

### Design (from ADR-001)
- **Approach**: Filter tools when generating system message
- **Safety**: Tools still exist at runtime, but LLM doesn't see them
- **When**: On phase transitions and initial state setup

### Implementation

#### Step 1: Add Tool Filtering Method
**File**: `openhands/controller/langgraph_controller.py`

Add this method to the `LangGraphController` class:

```python
def _get_tools_for_phase(self, phase_name: str) -> list[dict]:
    """Filter agent tools based on current workflow phase.

    Args:
        phase_name: The current workflow phase/state name

    Returns:
        List of tool specifications that should be visible to the agent

    Example:
        # In 'planning' phase with planner agent
        tools = self._get_tools_for_phase('planning')
        # Returns: [search_codebase, str_replace_editor, think, finish]
    """
    # Get the agent configured for this phase
    phase_config = self.workflow_config['workflow']['states'].get(phase_name)
    if not phase_config:
        logger.warning(f"Phase {phase_name} not found in workflow config")
        return self.agent.tools  # Return all tools as fallback

    agent_name = phase_config.get('agent')
    if not agent_name:
        logger.warning(f"No agent configured for phase {phase_name}")
        return self.agent.tools

    # Find the agent config in the workflow
    agent_config = None
    for agent in self.workflow_config.get('agents', []):
        if agent['name'] == agent_name:
            agent_config = agent
            break

    if not agent_config:
        logger.warning(f"Agent {agent_name} not found in workflow config")
        return self.agent.tools

    # Get allowed tools for this agent
    allowed_tool_names = agent_config.get('tools', [])

    # Filter the agent's tools to only include allowed ones
    all_tools = self.agent.tools if hasattr(self.agent, 'tools') else []
    filtered_tools = [
        tool for tool in all_tools
        if tool.get('function', {}).get('name') in allowed_tool_names
    ]

    logger.info(
        f"[ToolFilter] Phase: {phase_name}, Agent: {agent_name}, "
        f"Tools: {len(filtered_tools)}/{len(all_tools)} "
        f"({', '.join(t.get('function', {}).get('name', 'unknown') for t in filtered_tools)})"
    )

    return filtered_tools
```

#### Step 2: Override System Message Generation
**File**: `openhands/controller/langgraph_controller.py`

Add or modify the method that generates system messages:

```python
def _get_system_message_for_phase(
    self,
    phase_name: str,
    base_prompt: str | None = None
) -> str:
    """Generate system message with phase-specific tools.

    Args:
        phase_name: Current workflow phase
        base_prompt: Optional base prompt (default: use agent's prompt)

    Returns:
        System message with filtered tools and phase context
    """
    # Get phase-specific tools
    phase_tools = self._get_tools_for_phase(phase_name)

    # Get base prompt from agent if not provided
    if base_prompt is None:
        base_prompt = self.agent.prompt_manager.get_system_message()

    # Format tools for prompt
    tools_text = self._format_tools_for_prompt(phase_tools)

    # Get phase info
    phase_config = self.workflow_config['workflow']['states'].get(phase_name, {})
    agent_name = phase_config.get('agent', 'unknown')

    # Find agent role
    agent_role = "Agent"
    for agent in self.workflow_config.get('agents', []):
        if agent['name'] == agent_name:
            agent_role = agent.get('role', agent_name)
            break

    # Build phase-specific system message
    phase_context = f"""
# Current Workflow Phase: {phase_name.upper()}
# Your Role: {agent_role}

You are currently acting as the {agent_role} in a multi-agent workflow.
Your available tools for this phase are:

{tools_text}

**Important**: You can ONLY use the tools listed above. Other tools are not available in this phase.

When you complete your work in this phase, use the 'workflow_control' tool to signal completion:
```
workflow_control(action='complete', message='Brief summary of what you accomplished')
```

If you need human input:
```
workflow_control(action='human_input', message='Your question for the user')
```

If you encounter a blocking issue:
```
workflow_control(action='fail', message='Reason for failure', error_details='Details')
```

---

{base_prompt}
"""

    return phase_context


def _format_tools_for_prompt(self, tools: list[dict]) -> str:
    """Format tool list for inclusion in system prompt.

    Args:
        tools: List of tool specifications

    Returns:
        Formatted string with tool names and descriptions
    """
    if not tools:
        return "No tools available in this phase."

    lines = []
    for tool in tools:
        func = tool.get('function', {})
        name = func.get('name', 'unknown')
        desc = func.get('description', 'No description')

        # Truncate long descriptions
        if len(desc) > 100:
            desc = desc[:97] + "..."

        lines.append(f"- **{name}**: {desc}")

    return "\n".join(lines)
```

#### Step 3: Integrate with Phase Transitions
**File**: `openhands/controller/langgraph_controller.py`

Modify the step method to update system message on phase changes:

```python
def _on_phase_transition(self, new_phase: str) -> None:
    """Handle phase transition logic.

    Args:
        new_phase: The phase we're transitioning to
    """
    logger.info(f"[LangGraphController] Transitioning to phase: {new_phase}")

    # Update current phase
    self.current_phase = new_phase

    # Generate new system message with filtered tools
    new_system_message = self._get_system_message_for_phase(new_phase)

    # Update agent's system message
    # (Implementation depends on how agent stores system message)
    if hasattr(self.agent, 'prompt_manager'):
        self.agent.prompt_manager.system_message = new_system_message

    # Log the transition
    phase_config = self.workflow_config['workflow']['states'].get(new_phase, {})
    agent_name = phase_config.get('agent', 'unknown')

    logger.info(
        f"[LangGraphController] Phase transition complete: "
        f"{new_phase} (agent: {agent_name})"
    )
```

### Testing

#### Unit Test: Tool Filtering
**File**: `tests/unit/controller/test_langgraph_tool_filtering.py`

```python
"""Tests for LangGraphController tool filtering."""

import pytest
from unittest.mock import MagicMock, patch

from openhands.controller.langgraph_controller import LangGraphController


class TestToolFiltering:
    """Test dynamic tool filtering in LangGraphController."""

    @pytest.fixture
    def sample_workflow_with_tools(self):
        """Workflow config with tool specifications."""
        return {
            'name': 'Test Workflow',
            'agents': [
                {
                    'name': 'planner',
                    'type': 'SWEAgent',
                    'role': 'Planner',
                    'tools': ['search_codebase', 'str_replace_editor', 'think']
                },
                {
                    'name': 'coder',
                    'type': 'SWEAgent',
                    'role': 'Coder',
                    'tools': ['str_replace_editor', 'execute_bash', 'ipython', 'think']
                }
            ],
            'workflow': {
                'start': 'planning',
                'states': {
                    'planning': {'agent': 'planner', 'transitions': []},
                    'coding': {'agent': 'coder', 'transitions': []}
                }
            }
        }

    @pytest.fixture
    def mock_agent_with_tools(self):
        """Mock agent with a full tool list."""
        agent = MagicMock()
        agent.tools = [
            {'function': {'name': 'search_codebase', 'description': 'Search code'}},
            {'function': {'name': 'str_replace_editor', 'description': 'Edit files'}},
            {'function': {'name': 'execute_bash', 'description': 'Run bash'}},
            {'function': {'name': 'ipython', 'description': 'Run Python'}},
            {'function': {'name': 'think', 'description': 'Reasoning'}},
            {'function': {'name': 'git_branch', 'description': 'Git ops'}}
        ]
        return agent

    def test_filter_tools_for_planner_phase(
        self,
        sample_workflow_with_tools,
        mock_agent_with_tools
    ):
        """Test that planner only gets read-only tools."""
        controller = LangGraphController(sample_workflow_with_tools, MagicMock(), MagicMock())
        controller.agent = mock_agent_with_tools

        filtered = controller._get_tools_for_phase('planning')

        tool_names = [t['function']['name'] for t in filtered]
        assert len(tool_names) == 3
        assert 'search_codebase' in tool_names
        assert 'str_replace_editor' in tool_names
        assert 'think' in tool_names

        # Should NOT have execution tools
        assert 'execute_bash' not in tool_names
        assert 'ipython' not in tool_names

    def test_filter_tools_for_coder_phase(
        self,
        sample_workflow_with_tools,
        mock_agent_with_tools
    ):
        """Test that coder gets execution tools."""
        controller = LangGraphController(sample_workflow_with_tools, MagicMock(), MagicMock())
        controller.agent = mock_agent_with_tools

        filtered = controller._get_tools_for_phase('coding')

        tool_names = [t['function']['name'] for t in filtered]
        assert len(tool_names) == 4
        assert 'str_replace_editor' in tool_names
        assert 'execute_bash' in tool_names
        assert 'ipython' in tool_names
        assert 'think' in tool_names

        # Should NOT have search
        assert 'search_codebase' not in tool_names

    def test_filter_unknown_phase_returns_all_tools(
        self,
        sample_workflow_with_tools,
        mock_agent_with_tools
    ):
        """Test fallback when phase not found."""
        controller = LangGraphController(sample_workflow_with_tools, MagicMock(), MagicMock())
        controller.agent = mock_agent_with_tools

        filtered = controller._get_tools_for_phase('unknown_phase')

        # Should return all tools as fallback
        assert len(filtered) == len(mock_agent_with_tools.tools)

    def test_system_message_includes_filtered_tools(
        self,
        sample_workflow_with_tools,
        mock_agent_with_tools
    ):
        """Test that system message reflects filtered tools."""
        controller = LangGraphController(sample_workflow_with_tools, MagicMock(), MagicMock())
        controller.agent = mock_agent_with_tools

        system_msg = controller._get_system_message_for_phase('planning')

        # Should mention planner tools
        assert 'search_codebase' in system_msg
        assert 'str_replace_editor' in system_msg
        assert 'think' in system_msg

        # Should mention phase
        assert 'PLANNING' in system_msg or 'planning' in system_msg

        # Should include workflow_control instructions
        assert 'workflow_control' in system_msg
```

#### Integration Test
**File**: `tests/integration/test_workflow_tool_filtering.py`

```python
"""Integration test for workflow tool filtering."""

import pytest
import yaml

from openhands.controller.langgraph_controller import LangGraphController


class TestWorkflowToolFilteringIntegration:
    """Test tool filtering with real workflow files."""

    def test_sdlc_yaml_tool_filtering(self):
        """Test filtering with actual sdlc.yaml file."""
        # Load the real workflow
        with open('workflows/sdlc.yaml') as f:
            workflow = yaml.safe_load(f)

        # Create controller (with mocked dependencies)
        controller = LangGraphController(workflow, MagicMock(), MagicMock())

        # Mock agent with all possible tools
        controller.agent = MagicMock()
        controller.agent.tools = [
            {'function': {'name': tool, 'description': f'{tool} desc'}}
            for tool in [
                'search_codebase', 'execute_bash', 'str_replace_editor',
                'think', 'ipython', 'git_branch', 'pytest_coverage',
                'browser', 'finish'
            ]
        ]

        # Test each phase
        phases = workflow['workflow']['states'].keys()
        for phase in phases:
            if phase in ['human_input', 'end']:
                continue  # Skip special states

            filtered_tools = controller._get_tools_for_phase(phase)
            tool_names = [t['function']['name'] for t in filtered_tools]

            print(f"\nPhase '{phase}': {len(tool_names)} tools")
            print(f"  Tools: {', '.join(tool_names)}")

            # Verify filtering happened
            assert len(tool_names) < len(controller.agent.tools)
            assert len(tool_names) > 0
```

#### Run Tests
```bash
# Unit tests
poetry run pytest tests/unit/controller/test_langgraph_tool_filtering.py -v
# Expected: 5/5 PASSED

# Integration test
poetry run pytest tests/integration/test_workflow_tool_filtering.py -v
# Expected: 1/1 PASSED
```

---

## Phase 2 Completion Checklist

Before declaring Phase 2 complete, verify:

### Issue 2.1: WorkflowControl Tool
- [ ] File created: `openhands/agenthub/codeact_agent/tools/workflow_control.py`
- [ ] All 4 functions implemented: `mark_phase_complete`, `request_human_input`, `fail_phase`, `workflow_control`
- [ ] Tool registered in CodeActAgent `_get_tools()`
- [ ] Tool executor added to CodeActAgent `step()`
- [ ] Unit tests pass: `test_workflow_control.py` (13/13)

### Issue 2.2: Dynamic Tool Filtering
- [ ] Method added: `_get_tools_for_phase()` in LangGraphController
- [ ] Method added: `_get_system_message_for_phase()` in LangGraphController
- [ ] Method added: `_format_tools_for_prompt()` in LangGraphController
- [ ] Method added: `_on_phase_transition()` in LangGraphController
- [ ] Unit tests pass: `test_langgraph_tool_filtering.py` (5/5)
- [ ] Integration test passes: `test_workflow_tool_filtering.py` (1/1)

### Documentation
- [ ] Code comments added to all new methods
- [ ] Docstrings follow NumPy/Google style
- [ ] Phase 2 summary created: `AAIW-45_PHASE2_SUMMARY.md`
- [ ] Updated AAIW-45_INDEX.md with Phase 2 entry

### No Regressions
- [ ] All Phase 1 tests still pass (13/13)
- [ ] Validation script still passes (5/5)
- [ ] No new errors in existing LangGraphController tests

---

## Phase 2 Testing Commands

### Quick Validation
```bash
cd /Users/manichand/agentic-ai-mani/opendevin

# 1. Verify WorkflowControl tool exists
poetry run python -c "
from openhands.agenthub.codeact_agent.tools.workflow_control import (
    workflow_control, WORKFLOW_CONTROL_SPEC
)
print('✅ WorkflowControl tool imported successfully')
print(f'Tool name: {WORKFLOW_CONTROL_SPEC[\"name\"]}')
"

# 2. Run WorkflowControl tests
poetry run pytest tests/unit/tools/test_workflow_control.py -v

# 3. Run tool filtering tests
poetry run pytest tests/unit/controller/test_langgraph_tool_filtering.py -v

# 4. Run integration test
poetry run pytest tests/integration/test_workflow_tool_filtering.py -v

# 5. Verify all Phase 1 tests still pass
poetry run pytest tests/unit/controller/test_controller_priority_system.py -v
```

### Full Test Suite
```bash
# Run all AAIW-45 tests
poetry run pytest \
  tests/unit/controller/test_controller_priority_system.py \
  tests/unit/controller/test_langgraph_tool_filtering.py \
  tests/unit/tools/test_workflow_control.py \
  tests/integration/test_workflow_tool_filtering.py \
  -v

# Expected: 30/30 PASSED
# - Phase 1: 13 tests
# - Phase 2: 17 tests
```

### Manual Testing
```bash
# 1. Test tool filtering in Python
poetry run python -c "
import yaml
from unittest.mock import MagicMock
from openhands.controller.langgraph_controller import LangGraphController

# Load workflow
with open('workflows/sdlc.yaml') as f:
    workflow = yaml.safe_load(f)

# Create controller
config = MagicMock()
llm = MagicMock()
controller = LangGraphController(workflow, config, llm)

# Mock agent with tools
controller.agent = MagicMock()
controller.agent.tools = [
    {'function': {'name': 'search_codebase', 'description': 'Search'}},
    {'function': {'name': 'execute_bash', 'description': 'Bash'}},
    {'function': {'name': 'think', 'description': 'Think'}},
]

# Test filtering
for phase in ['planning', 'coding', 'testing', 'review']:
    tools = controller._get_tools_for_phase(phase)
    print(f'{phase}: {len(tools)} tools')
"

# 2. Test WorkflowControl actions
poetry run python -c "
from openhands.agenthub.codeact_agent.tools.workflow_control import (
    mark_phase_complete, request_human_input, fail_phase
)

result1 = mark_phase_complete('Planning complete')
print(f'✅ Complete: {result1.action} - {result1.message}')

result2 = request_human_input('Which database?')
print(f'✅ Human Input: {result2.action} - {result2.message}')

result3 = fail_phase('Missing file')
print(f'✅ Fail: {result3.action} - {result3.message}')
"
```

---

## Phase 2 Success Criteria

✅ **Definition of Done**:
1. WorkflowControl tool fully implemented and tested (13 tests pass)
2. Dynamic tool filtering working (6 tests pass)
3. System message updates per phase
4. No regressions in Phase 1 (13 tests still pass)
5. All 30 Phase 1+2 tests passing
6. Phase 2 summary document created

**Total Test Count**: 30 tests (13 Phase 1 + 17 Phase 2)

---

## Common Issues & Solutions

### Issue: Tool not registered
**Symptom**: LLM doesn't see workflow_control tool
**Solution**:
1. Check `_workflow_mode` flag is set in agent
2. Verify tool spec is added to tools list
3. Check agent.tools array in debugger

### Issue: Filtered tools empty
**Symptom**: Agent has 0 tools in phase
**Solution**:
1. Verify tool names in YAML match tool function names exactly
2. Check phase name matches workflow state name
3. Add logging to `_get_tools_for_phase()`

### Issue: System message not updating
**Symptom**: Agent still sees old tools
**Solution**:
1. Verify `_on_phase_transition()` is called
2. Check how agent stores system message
3. May need to update agent's prompt_manager directly

---

## Next Steps (Phase 3 Preview)

After Phase 2 completion:
1. Implement actual phase transitions in LangGraphController
2. Add context handoff between agents
3. Implement loop detection (test fail → coder)
4. Add human-in-the-loop handling

**Estimated Phase 3 Duration**: 2 days

---

## References

### Documentation
- Phase 1 Summary: `AAIW-45_PHASE1_SUMMARY.md`
- ADR-001: `docs/adr/ADR-001-multi-agent-tool-configuration.md`
- Original Plan: `IMPLEMENTATION_PLAN_10_12_25.md`

### Code References
- Existing Tools: `openhands/agenthub/codeact_agent/tools/`
- LangGraphController: `openhands/controller/langgraph_controller.py`
- CodeActAgent: `openhands/agenthub/codeact_agent/codeact_agent.py`

### Test Examples
- Tool Tests: `tests/unit/tools/`
- Controller Tests: `tests/unit/controller/`

---

**Phase 2 Status**: 🚀 **READY TO START**

**Prerequisites Met**: ✅ Phase 1 Complete (13/13 tests passing)

**Estimated Completion**: 3 days from start
