# LangGraph POC Quick Start Guide

## Overview

This is a minimal proof-of-concept implementation demonstrating LangGraph integration with OpenHands' existing tool system. The POC validates that BashTool, EditFileTool, and BrowserTool can be successfully orchestrated through a LangGraph workflow.

## Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                    LangGraph POC Workflow                    │
├─────────────────────────────────────────────────────────────┤
│                                                               │
│  ┌──────────┐      ┌──────────┐      ┌──────────────────┐  │
│  │  Agent   │─────▶│  Tools   │─────▶│  Conditional     │  │
│  │  Node    │      │  Node    │      │  Edge (routing)  │  │
│  └──────────┘      └──────────┘      └──────────────────┘  │
│       ▲                                        │             │
│       │                                        │             │
│       └────────────────────────────────────────┘             │
│                                                               │
└─────────────────────────────────────────────────────────────┘
                           │
                           ▼
        ┌──────────────────────────────────────┐
        │   OpenHands Tool Adapters            │
        ├──────────────────────────────────────┤
        │  • bash_execute (CmdRunAction)       │
        │  • file_write (FileWriteAction)      │
        │  • browse_url (BrowseURLAction)      │
        └──────────────────────────────────────┘
                           │
                           ▼
        ┌──────────────────────────────────────┐
        │   OpenHands Runtime                  │
        └──────────────────────────────────────┘
```

## Quick Start

### 1. Basic Usage

```python
from openhands.controller.langgraph_poc import LangGraphPOCController
from openhands.core.config import OpenHandsConfig
from openhands.llm.llm_registry import LLMRegistry
from openhands.runtime import get_runtime_cls
from openhands.events import EventStream

# Initialize configuration
config = OpenHandsConfig.get_defaults()

# Initialize LLM
llm_registry = LLMRegistry(config)
llm = llm_registry.get_llm_from_config(config.get_llm_config())

# Initialize runtime
event_stream = EventStream('test')
RuntimeCls = get_runtime_cls(config.runtime)
runtime = RuntimeCls(
    config=config,
    event_stream=event_stream,
    llm_registry=llm_registry,
    sid='test'
)

# Initialize runtime
await runtime.ainit()

# Create POC controller
controller = LangGraphPOCController(runtime=runtime, llm=llm)

# Run a task
result = controller.run_task("Create a file named hello.py that prints 'Hello World'")

# Check results
print(f"Completed: {result['completed']}")
print(f"Messages: {len(result['messages'])}")

# Cleanup
await runtime.aclose()
```

### 2. Running the Integration Test

```bash
cd /path/to/opendevin

# Ensure virtual environment is activated
source .venv/bin/activate

# Run the integration test
python tests/integration/test_langgraph_poc.py
```

### 3. Running Unit Tests

```bash
# Run unit tests
pytest tests/unit/controller/test_langgraph_poc.py -v
```

## Available Tools

### 1. bash_execute

Execute bash commands in the runtime environment.

**Parameters:**
- `command` (str): The bash command to execute

**Example:**
```python
# Agent will use this tool like:
bash_execute(command="ls -la")
bash_execute(command="python script.py")
```

### 2. file_write

Create or overwrite files with content.

**Parameters:**
- `path` (str): File path (relative or absolute)
- `content` (str): Content to write

**Example:**
```python
# Agent will use this tool like:
file_write(path="hello.py", content="print('Hello World')")
```

### 3. browse_url

Browse URLs and retrieve content.

**Parameters:**
- `url` (str): The URL to browse

**Example:**
```python
# Agent will use this tool like:
browse_url(url="https://example.com")
```

## Acceptance Test

### Task
"Create a file named hello.py that contains: print('Hello World')"

### Expected Behavior

1. **Agent Node**: Receives task, decides to use `file_write` tool
2. **Tool Node**: Executes `FileWriteAction(path="hello.py", content="print('Hello World')")`
3. **Agent Node**: Verifies file creation, marks task complete
4. **End**: Workflow completes successfully

### Verification

```bash
# Check file exists
ls hello.py

# Check content
cat hello.py
# Output: print('Hello World')

# Execute file
python hello.py
# Output: Hello World
```

## Configuration

### Environment Variables

Set these in your environment or `.env` file:

```bash
# LLM Configuration
LLM_MODEL="gpt-4"
LLM_API_KEY="your-api-key"

# Runtime Configuration
RUNTIME="docker"  # or "local", "remote"
WORKSPACE_BASE="/tmp/openhands_workspace"
```

### OpenHands Config

The POC uses standard OpenHands configuration:

```python
config = OpenHandsConfig.get_defaults()
config.llm.model = "gpt-4"
config.runtime = "docker"
config.workspace_base = Path("/tmp/workspace")
```

## Troubleshooting

### Issue: Import errors for langchain/langgraph

**Solution**: These are expected in the IDE. The dependencies are installed at runtime.

```bash
# Verify dependencies
pip list | grep -E "langchain|langgraph"

# Should show:
# langchain      0.3.x
# langgraph      0.2.x
```

### Issue: Runtime initialization fails

**Solution**: Ensure Docker is running (for Docker runtime) or workspace directory exists (for Local runtime).

```bash
# Check Docker
docker ps

# Or use local runtime
config.runtime = "local"
```

### Issue: LLM API errors

**Solution**: Verify API key and model name are correct.

```bash
# Check environment
echo $LLM_API_KEY
echo $LLM_MODEL
```

### Issue: Task doesn't complete

**Solution**: Increase max_iterations or check logs.

```python
# Increase iterations
result = controller.run_task(task, max_iterations=20)

# Check logs
from openhands.core.logger import openhands_logger as logger
logger.setLevel("DEBUG")
```

## Streaming Output

For real-time progress updates, use streaming:

```python
for state_update in controller.run_task_stream(task):
    print(f"Update: {state_update}")
```

## Limitations

1. **Minimal Implementation**: This is a POC, not production-ready
2. **Simple State**: Only tracks messages, task, completion, and errors
3. **No Persistence**: State is not saved between runs
4. **Limited Error Recovery**: Basic error handling only
5. **No UI Integration**: Console/API only

## Next Steps

To extend this POC:

1. **Add More Tools**: Implement additional tool adapters
2. **Enhanced State**: Add more sophisticated state management
3. **Error Recovery**: Implement retry logic and error recovery
4. **UI Integration**: Connect to OpenHands web UI
5. **Persistence**: Add state persistence and resume capability

## API Reference

### LangGraphPOCController

**Methods:**

- `__init__(runtime, llm)`: Initialize controller
- `run_task(task, max_iterations)`: Run task synchronously
- `run_task_stream(task, max_iterations)`: Run task with streaming

### AgentState

**Fields:**

- `messages`: List of conversation messages
- `task`: Original task description
- `completed`: Boolean flag for completion
- `error`: Optional error message

### OpenHandsToolAdapter

**Methods:**

- `__init__(runtime)`: Initialize adapter
- `get_tools()`: Get list of LangGraph tools

## Support

For issues or questions:

1. Check logs in `openhands.log`
2. Review test cases in `tests/`
3. See main documentation in `AAIW-42_PHASE1_RESEARCH_SUMMARY.md`

---

**Version**: 1.0.0  
**Date**: December 8, 2025  
**Task**: AAIW-42
