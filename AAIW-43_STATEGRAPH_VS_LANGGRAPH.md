# StateGraphController vs LangGraphController

## Important Distinction

There are **TWO different LangGraph-based controllers** in OpenHands:

### 1. LangGraphController (Workflow-Based)
- **File**: `openhands/controller/langgraph_controller.py`
- **Purpose**: Multi-stage SDLC workflows (planning → implementation → testing → review)
- **Configuration**: `workflow_path` in config (e.g., `./workflows/sdlc.yaml`)
- **Log Message**: `"Using LangGraph controller with workflow: ./workflows/sdlc.yaml"`
- **Use Case**: Software development lifecycle automation

### 2. StateGraphController (Agent-Based)
- **File**: `openhands/controller/stategraph_controller.py`
- **Purpose**: Declarative agent execution with modules (reflection, fireact, stuck detection)
- **Configuration**: `use_stategraph_controller` feature flag
- **Log Message**: `"[ControllerFactory] Using StateGraphController for session..."`
- **Use Case**: Single-agent task execution with advanced features

## Priority in agent_session.py

```python
# 1st Priority: Workflow-based controller
if config.workflow_path:
    controller = LangGraphController(workflow_path=config.workflow_path, ...)

# 2nd Priority: Agent controller (factory chooses StateGraph or AgentController)
else:
    controller = create_agent_controller(config=config, ...)
```

## How to Test StateGraphController

### Option 1: Disable Workflow (Recommended)
```bash
cd /Users/manichand/agentic-ai-mani/opendevin

# Remove workflow configuration
export WORKFLOW_PATH=""

# Enable StateGraphController
export AGENT__USE_STATEGRAPH_CONTROLLER=true
export AGENT__STATEGRAPH_CONTROLLER_ROLLOUT_PERCENTAGE=100

docker compose restart
```

### Option 2: Edit config.toml
```toml
# Comment out or remove workflow_path
# workflow_path = "./workflows/sdlc.yaml"

[agent]
use_stategraph_controller = true
stategraph_controller_rollout_percentage = 100
```

### Option 3: Use Different Config Profile
Create `config_stategraph.toml`:
```toml
# No workflow_path

[agent]
use_stategraph_controller = true
stategraph_controller_rollout_percentage = 100
```

Then: `export CONFIG_FILE=config_stategraph.toml`

## Verification

### Current State (LangGraphController)
```bash
docker compose logs | grep -i "langgraph controller"
# Output: "Using LangGraph controller with workflow: ./workflows/sdlc.yaml"
```

### Expected State (StateGraphController)
```bash
docker compose logs | grep -i "stategraph"
# Expected: "[ControllerFactory] Using StateGraphController for session..."
```

## Quick Test Commands

```bash
cd /Users/manichand/agentic-ai-mani/opendevin

# Test StateGraphController
unset WORKFLOW_PATH
export AGENT__USE_STATEGRAPH_CONTROLLER=true
export AGENT__STATEGRAPH_CONTROLLER_ROLLOUT_PERCENTAGE=100
docker compose restart

# Verify
docker compose logs | tail -50 | grep -i "controllerfactory\|stategraph"

# Rollback to LangGraphController
export WORKFLOW_PATH="./workflows/sdlc.yaml"
docker compose restart
```

## Summary

- **Current Running**: `LangGraphController` (SDLC workflow)
- **What We Built**: `StateGraphController` (agent with modules)
- **To Switch**: Remove `workflow_path`, enable `use_stategraph_controller`
- **Both Use LangGraph**: But for different purposes (workflows vs agent nodes)
