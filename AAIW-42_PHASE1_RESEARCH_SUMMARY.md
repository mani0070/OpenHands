# AAIW-42 Phase 1: Research Summary

## Task Overview
**Objective**: Implement a minimal LangGraph controller that integrates with existing OpenHands tools (BashTool, EditFileTool, BrowserTool) and can solve simple tasks.

**Date**: December 8, 2025  
**Status**: Phase 1 Complete - Research & Architecture Analysis

---

## Key Findings

### 1. Current Architecture

#### 1.1 Existing LangGraph Implementation
- **Discovery**: A `langgraph_controller.py` already exists in `/openhands/controller/`
- **Current Implementation**: Workflow-based SDLC controller (not POC-focused)
- **Purpose**: Manages SDLC workflow states (planning → coding → testing → review → deployment)
- **Approach**: Extends `AgentController` and delegates execution to standard agents

#### 1.2 Dependencies Already Installed
```toml
langchain = "^0.3.0"
langgraph = "^0.2.0"
```
✅ **No additional dependency installation needed**

### 2. Action System Architecture

#### 2.1 Core Action Classes
Located in `/openhands/events/action/`:

1. **CmdRunAction** (BashTool equivalent)
   - Path: `commands.py`
   - Properties: `command`, `is_input`, `blocking`, `cwd`
   - Usage: Execute shell commands
   - Example: `CmdRunAction(command="ls -la")`

2. **FileWriteAction** (EditFileTool equivalent)
   - Path: `files.py`
   - Properties: `path`, `content`, `start`, `end`
   - Usage: Write/edit files
   - Example: `FileWriteAction(path="hello.py", content="print('Hello')")`

3. **FileEditAction** (Advanced editing)
   - Path: `files.py`
   - Properties: `path`, `command`, `old_str`, `new_str`
   - Modes: LLM-based and ACI-based editing
   - Commands: view, create, str_replace, insert, undo_edit

4. **BrowseInteractiveAction** (BrowserTool equivalent)
   - Path: `browse.py`
   - Properties: `browser_actions`, `url`
   - Usage: Interactive browser control
   - Example: `BrowseURLAction(url="https://example.com")`

#### 2.2 Action Execution Flow
```
Action Created → Runtime.run_action() → Observation Returned
                      ↓
              EventStream.add_event()
```

### 3. Runtime Execution System

#### 3.1 Runtime Base Class
- Location: `/openhands/runtime/base.py`
- Key Method: `run_action(action: Action) -> Observation`
- Handles: Docker, Remote, Local, Kubernetes, CLI runtimes
- Action processing includes:
  - Timeout management
  - Security analysis
  - Event streaming
  - Error handling

#### 3.2 Observation Pattern
Every action returns an `Observation`:
- `CmdOutputObservation` - for command execution
- `FileReadObservation` - for file reads
- `ErrorObservation` - for errors
- `NullObservation` - for no-op actions

### 4. Agent System

#### 4.1 Base Agent Class
- Location: `/openhands/controller/agent.py`
- Key Method: `step(state: State) -> Action`
- Registry pattern for agent types
- Supports: CodeActAgent, SWEAgent, BrowsingAgent, etc.

#### 4.2 Agent Controller
- Location: `/openhands/controller/agent_controller.py`
- Manages agent lifecycle
- Handles event streams
- Processes action-observation loops
- ~1840 lines of complex logic

### 5. Current LangGraph Controller Analysis

#### 5.1 Strengths
- ✅ Workflow state management
- ✅ Phase transitions with conditions
- ✅ Event-driven architecture
- ✅ Integration with existing AgentController

#### 5.2 Limitations for POC
- ❌ Too complex for simple "create hello.py" test
- ❌ Workflow-focused (SDLC phases)
- ❌ Not tool-calling focused
- ❌ Requires workflow YAML configuration

### 6. Gap Analysis for POC

#### What We Need
1. **Minimal LangGraph Graph**: Simple agent → tool → conditional routing
2. **Tool Adapters**: Convert Actions to LangGraph tools
3. **State Management**: Simple state for agent reasoning
4. **Direct Tool Execution**: Use existing actions directly

#### What Exists
1. ✅ All required actions (Bash, File, Browser)
2. ✅ Runtime execution infrastructure
3. ✅ Event streaming system
4. ✅ LangGraph dependencies
5. ❌ Simple tool-calling LangGraph implementation

---

## Recommended Implementation Approach

### Option A: New Minimal POC Module
Create a separate, minimal LangGraph POC alongside existing controller:

```
openhands/controller/
├── langgraph_controller.py       # Existing workflow controller
├── langgraph_poc/                # NEW: Minimal POC
│   ├── __init__.py
│   ├── state.py                  # Simple agent state
│   ├── tools.py                  # Action → LangGraph tool adapters
│   ├── nodes.py                  # Agent & tool nodes
│   └── graph.py                  # Minimal graph construction
```

**Benefits**:
- No disruption to existing code
- Clear separation of concerns
- Easy to test and validate
- Can be integrated later if successful

### Option B: Extend Existing Controller
Add POC mode to existing `langgraph_controller.py`:

**Benefits**:
- Single codebase
- Reuse existing infrastructure

**Drawbacks**:
- More complex
- Risk of breaking existing workflow features

### Recommendation: **Option A**

---

## Tool Adapter Design

### LangGraph Tool Schema
```python
from langgraph.prebuilt import ToolNode
from langchain.tools import tool

@tool
def bash_tool(command: str) -> str:
    """Execute a bash command in the runtime environment."""
    action = CmdRunAction(command=command)
    obs = runtime.run_action(action)
    return obs.content

@tool
def edit_file_tool(path: str, content: str) -> str:
    """Create or edit a file with given content."""
    action = FileWriteAction(path=path, content=content)
    obs = runtime.run_action(action)
    return obs.content

@tool
def browse_tool(url: str) -> str:
    """Browse a URL and return the page content."""
    action = BrowseURLAction(url=url)
    obs = runtime.run_action(action)
    return obs.content
```

### Integration Points
- Access runtime via controller
- Convert observations to tool results
- Handle errors gracefully
- Maintain event stream consistency

---

## Minimal Graph Design

### State Schema
```python
from typing import TypedDict, Annotated
from langgraph.graph.message import add_messages

class AgentState(TypedDict):
    messages: Annotated[list, add_messages]
    task: str
    completed: bool
```

### Node Structure
```python
def agent_node(state: AgentState) -> AgentState:
    """Agent decides what to do next."""
    # Call LLM with task and available tools
    # Return updated state with tool calls
    pass

def tool_node(state: AgentState) -> AgentState:
    """Execute tools and return results."""
    # Execute tool calls from agent
    # Return observations
    pass
```

### Conditional Routing
```python
def should_continue(state: AgentState) -> str:
    """Determine if agent should continue or end."""
    if state["completed"]:
        return "end"
    if has_tool_calls(state):
        return "tools"
    return "agent"
```

### Graph Construction
```python
from langgraph.graph import StateGraph, END

graph = StateGraph(AgentState)
graph.add_node("agent", agent_node)
graph.add_node("tools", tool_node)
graph.add_edge("tools", "agent")
graph.add_conditional_edges("agent", should_continue, {
    "tools": "tools",
    "agent": "agent",
    "end": END
})
graph.set_entry_point("agent")
```

---

## Test Scenario Design

### Acceptance Test: "Create hello.py"

#### Input
```python
task = "Create a file named hello.py that prints 'Hello World'"
```

#### Expected Flow
1. **Agent Node**: Analyzes task → decides to use `edit_file_tool`
2. **Tool Node**: Executes `FileWriteAction(path="hello.py", content="print('Hello World')")`
3. **Agent Node**: Verifies completion → marks task complete
4. **End**: Returns success

#### Expected Output
```python
{
    "messages": [...],
    "task": "Create a file named hello.py...",
    "completed": True
}
```

#### Validation
```bash
# Verify file exists
ls hello.py

# Verify content
cat hello.py
# Output: print('Hello World')

# Execute file
python hello.py
# Output: Hello World
```

---

## Next Steps (Phase 2)

### Priority 1: Core Implementation
1. Create `openhands/controller/langgraph_poc/` module
2. Implement `state.py` - Define AgentState
3. Implement `tools.py` - Create tool adapters
4. Implement `nodes.py` - Agent and tool nodes
5. Implement `graph.py` - Build and compile graph

### Priority 2: Integration
1. Create controller wrapper for graph
2. Connect to runtime
3. Wire up event streaming
4. Add logging and monitoring

### Priority 3: Testing
1. Unit tests for each component
2. Integration test with "create hello.py"
3. Test all three tools (bash, edit, browse)
4. Error handling tests

### Priority 4: Documentation
1. Code documentation
2. Usage examples
3. Quick start guide
4. Architecture decisions

---

## Technical Considerations

### Runtime Access
- Need to pass runtime instance to tool adapters
- Consider dependency injection pattern
- Ensure thread safety

### Event Streaming
- Maintain compatibility with existing event system
- Log tool calls and observations
- Support UI updates

### Error Handling
- Graceful degradation on tool failures
- Retry logic for transient errors
- Clear error messages

### Security
- Validate tool inputs
- Sandbox command execution
- File path validation

### Performance
- Minimize LLM calls
- Cache tool results when appropriate
- Optimize state updates

---

## Risk Assessment

### Low Risk ✅
- Using existing, tested actions
- LangGraph dependencies already present
- Separate module (no breaking changes)

### Medium Risk ⚠️
- Runtime integration complexity
- State management edge cases
- Event stream consistency

### Mitigation
- Comprehensive testing
- Incremental development
- Clear rollback plan

---

## Estimated Effort

- **Phase 2 (Implementation)**: 4-6 hours
- **Phase 3 (Testing)**: 2-3 hours  
- **Phase 4 (Documentation)**: 1-2 hours

**Total**: 7-11 hours

---

## Conclusion

Phase 1 research reveals:

1. ✅ **Strong Foundation**: Existing action system is robust and well-designed
2. ✅ **Dependencies Ready**: LangGraph already installed
3. ✅ **Clear Path**: Minimal POC is achievable with tool adapters
4. ⚠️ **Implementation Needed**: New minimal module required for POC
5. 🎯 **Confidence Level**: High - All pieces are in place

**Ready to proceed to Phase 2: Implementation**
