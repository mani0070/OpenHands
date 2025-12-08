# Testing LangGraph POC in OpenHands UI

## Overview

This guide explains how to test the LangGraph POC implementation through the OpenHands web UI. There are two approaches:

1. **Option A**: Direct Integration (Requires code changes)
2. **Option B**: Standalone Testing (No UI changes needed)

---

## Option A: UI Integration (Recommended for Testing)

### Step 1: Create a Controller Wrapper

The LangGraph POC needs to be wrapped in an AgentController-compatible interface for UI integration.

Create: `openhands/controller/langgraph_poc_controller_wrapper.py`

```python
"""
AgentController wrapper for LangGraph POC

This wrapper allows the LangGraph POC to be used in place of the standard
AgentController in the OpenHands UI.
"""

from openhands.controller.agent_controller import AgentController
from openhands.controller.langgraph_poc import LangGraphPOCController
from openhands.controller.agent import Agent
from openhands.core.config import AgentConfig, LLMConfig
from openhands.events import EventStream
from openhands.server.services.conversation_stats import ConversationStats
from openhands.storage.files import FileStore
from openhands.core.logger import openhands_logger as logger


class LangGraphPOCWrapper(AgentController):
    """Wrapper that makes LangGraph POC compatible with AgentController interface."""
    
    def __init__(
        self,
        agent: Agent,
        sid: str,
        event_stream: EventStream,
        conversation_stats: ConversationStats,
        file_store: FileStore | None = None,
        user_id: str | None = None,
        iteration_delta: int = 100,
        budget_per_task_delta: float | None = None,
        agent_to_llm_config: dict[str, LLMConfig] | None = None,
        agent_configs: dict[str, AgentConfig] | None = None,
        confirmation_mode: bool = False,
        headless_mode: bool = False,
        status_callback=None,
        initial_state=None,
        replay_events=None,
        security_analyzer=None,
    ):
        # Initialize parent AgentController
        super().__init__(
            sid=sid,
            agent=agent,
            event_stream=event_stream,
            conversation_stats=conversation_stats,
            file_store=file_store,
            user_id=user_id,
            iteration_delta=iteration_delta,
            budget_per_task_delta=budget_per_task_delta,
            agent_to_llm_config=agent_to_llm_config,
            agent_configs=agent_configs,
            confirmation_mode=confirmation_mode,
            headless_mode=headless_mode,
            status_callback=status_callback,
            initial_state=initial_state,
            replay_events=replay_events,
            security_analyzer=security_analyzer,
        )
        
        # Initialize LangGraph POC controller
        self.langgraph_poc = None
        logger.info("LangGraph POC Wrapper initialized")
    
    def _init_langgraph_poc(self):
        """Lazy initialization of LangGraph POC controller."""
        if self.langgraph_poc is None and self.runtime:
            self.langgraph_poc = LangGraphPOCController(
                runtime=self.runtime,
                llm=self.agent.llm
            )
            logger.info("LangGraph POC controller initialized")
    
    async def _step(self) -> None:
        """Override step to use LangGraph POC for task execution."""
        # Ensure LangGraph POC is initialized
        self._init_langgraph_poc()
        
        # For now, delegate to parent AgentController
        # In a full integration, we would intercept messages and route to LangGraph
        await super()._step()
```

### Step 2: Modify Agent Session

Edit: `openhands/server/session/agent_session.py`

Find the `_create_controller` method (around line 420-470) and add the LangGraph POC option:

```python
def _create_controller(
    self,
    agent: Agent,
    config: OpenHandsConfig,
    max_iterations: int,
    max_budget_per_task: float | None = None,
    agent_to_llm_config: dict[str, LLMConfig] | None = None,
    agent_configs: dict[str, AgentConfig] | None = None,
    replay_events: list[Event] | None = None,
) -> tuple[AgentController, bool]:
    """Creates a controller instance"""
    
    # ... existing code ...
    
    # Add this section for LangGraph POC
    if config.enable_langgraph_poc:  # New config flag
        from openhands.controller.langgraph_poc_controller_wrapper import LangGraphPOCWrapper
        controller = LangGraphPOCWrapper(
            agent=agent,
            sid=self.sid,
            event_stream=self.event_stream,
            conversation_stats=self.conversation_stats,
            file_store=self.file_store,
            user_id=self.user_id,
            iteration_delta=int(max_iterations),
            budget_per_task_delta=max_budget_per_task,
            agent_to_llm_config=agent_to_llm_config,
            agent_configs=agent_configs,
            confirmation_mode=config.security.confirmation_mode,
            headless_mode=False,
            status_callback=self._status_callback,
            initial_state=initial_state,
            replay_events=replay_events,
            security_analyzer=self.runtime.security_analyzer if self.runtime else None,
        )
        self.logger.info("Using LangGraph POC Wrapper")
        return controller, restored_state
    
    # ... rest of existing code (workflow_path check, default AgentController) ...
```

### Step 3: Add Configuration Option

Edit: `openhands/core/config/app_config.py`

Add the new config flag:

```python
@dataclass
class AppConfig(Config):
    # ... existing fields ...
    
    enable_langgraph_poc: bool = False
    """Enable LangGraph POC controller (experimental)"""
```

### Step 4: Start OpenHands UI

```bash
cd /Users/manichand/agentic-ai-mani/opendevin

# Set environment variable to enable LangGraph POC
export ENABLE_LANGGRAPH_POC=true

# Start the server
make start-backend

# In another terminal, start the frontend
make start-frontend
```

### Step 5: Test in UI

1. Open browser to `http://localhost:3000`
2. Start a new session
3. Send a message: "Create a file named hello.py that prints 'Hello World'"
4. Watch the LangGraph POC execute the task
5. Verify the file was created in the workspace

---

## Option B: Standalone API Testing (Easier)

This approach doesn't require UI changes - test via API calls.

### Step 1: Create API Test Script

Create: `test_langgraph_poc_api.py`

```python
#!/usr/bin/env python3
"""
Test LangGraph POC via OpenHands API

This script starts a minimal OpenHands session and tests the LangGraph POC
without using the full UI.
"""

import asyncio
import requests
import json
from pathlib import Path

API_BASE = "http://localhost:3000/api"

async def test_via_api():
    """Test LangGraph POC through API calls."""
    
    print("\\n" + "="*70)
    print("Testing LangGraph POC via API")
    print("="*70 + "\\n")
    
    # 1. Create a new conversation
    print("📝 Creating conversation...")
    response = requests.post(
        f"{API_BASE}/conversations",
        json={
            "github_token": None,
            "selected_repository": None,
        },
        headers={"Content-Type": "application/json"}
    )
    
    if response.status_code != 200:
        print(f"❌ Failed to create conversation: {response.text}")
        return
    
    conversation_id = response.json()["conversation_id"]
    print(f"✅ Conversation created: {conversation_id}")
    
    # 2. Send a message
    print("\\n💬 Sending message...")
    message = "Create a file named hello.py that contains: print('Hello World')"
    
    response = requests.post(
        f"{API_BASE}/conversations/{conversation_id}/messages",
        json={
            "content": message,
            "source": "user"
        },
        headers={"Content-Type": "application/json"}
    )
    
    if response.status_code != 200:
        print(f"❌ Failed to send message: {response.text}")
        return
    
    print(f"✅ Message sent: {message}")
    
    # 3. Monitor events
    print("\\n⏳ Monitoring events...\\n")
    
    event_url = f"{API_BASE}/conversations/{conversation_id}/events"
    
    with requests.get(event_url, stream=True) as r:
        for line in r.iter_lines():
            if line:
                try:
                    event_data = json.loads(line.decode('utf-8'))
                    event_type = event_data.get('type', 'unknown')
                    print(f"📨 Event: {event_type}")
                    
                    # Check for completion
                    if event_type == 'agent_state_changed':
                        state = event_data.get('data', {}).get('agent_state')
                        if state in ['FINISHED', 'AWAITING_USER_INPUT']:
                            print(f"\\n✅ Task complete! State: {state}")
                            break
                    
                    # Show tool usage
                    if event_type == 'action':
                        action_type = event_data.get('data', {}).get('action')
                        if action_type == 'FileWriteAction':
                            path = event_data.get('data', {}).get('path', 'unknown')
                            print(f"   📝 Writing file: {path}")
                    
                except json.JSONDecodeError:
                    continue
                except KeyboardInterrupt:
                    print("\\n⚠️ Interrupted by user")
                    break
    
    print("\\n" + "="*70)
    print("Test Complete")
    print("="*70 + "\\n")

if __name__ == '__main__':
    asyncio.run(test_via_api())
```

### Step 2: Start OpenHands

```bash
cd /Users/manichand/agentic-ai-mani/opendevin

# Start OpenHands (in background or separate terminal)
docker compose up -d

# Wait for services to be ready
sleep 10
```

### Step 3: Run API Test

```bash
python test_langgraph_poc_api.py
```

---

## Option C: Docker-Based Testing (Most Isolated)

Test the POC in a containerized environment.

### Step 1: Build Docker Image

```bash
cd /Users/manichand/agentic-ai-mani/opendevin

# Build with LangGraph POC included
docker compose build
```

### Step 2: Update Docker Compose

Edit: `docker-compose.yml`

Add environment variable:

```yaml
services:
  app:
    environment:
      - ENABLE_LANGGRAPH_POC=true
    # ... rest of config ...
```

### Step 3: Start and Test

```bash
# Start services
docker compose up -d

# Check logs for LangGraph POC initialization
docker compose logs -f app | grep -i "langgraph"

# Open UI
open http://localhost:3000

# Send test message in UI
```

---

## Verification Steps

After running tests, verify the POC worked:

### 1. Check File Creation

```bash
# Find the workspace directory
ls -la /tmp/workspace_*

# Or check in Docker
docker compose exec app ls -la /workspace/hello.py
docker compose exec app cat /workspace/hello.py
```

### 2. Check Logs

```bash
# Application logs
tail -f openhands.log | grep -i "langgraph"

# Docker logs
docker compose logs app | grep -i "langgraph"

# Look for:
# - "[LangGraphPOCController] Initializing controller"
# - "[bash_execute] Executing command"
# - "[file_write] Writing to file"
# - "[LangGraphPOCController] Task: Create a file"
# - "[LangGraphPOCController] Completed: True"
```

### 3. Check Events

In the UI, you should see:
- Agent thinking messages
- Tool call indicators
- File write confirmation
- Task completion message

---

## Troubleshooting

### Issue: "LangGraph POC not found"

**Solution**: Ensure the module is in Python path

```bash
export PYTHONPATH="/Users/manichand/agentic-ai-mani/opendevin:$PYTHONPATH"
```

### Issue: "Runtime not initialized"

**Solution**: The wrapper needs the runtime. Ensure runtime is created before controller:

```python
# In agent_session.py, ensure runtime exists
if not self.runtime:
    raise RuntimeError("Runtime must be initialized before LangGraph POC")
```

### Issue: "Tool execution fails"

**Solution**: Check runtime connection

```bash
# Test runtime separately
python -c "
from openhands.runtime import get_runtime_cls
from openhands.core.config import OpenHandsConfig
config = OpenHandsConfig.get_defaults()
RuntimeCls = get_runtime_cls(config.runtime)
print(f'Runtime class: {RuntimeCls}')
"
```

### Issue: "UI doesn't show LangGraph activity"

**Solution**: Enable debug logging in frontend

Edit: `frontend/src/services/settings.ts`

```typescript
export const LOG_LEVEL = 'debug';
```

---

## Recommended Testing Sequence

1. **Start Simple**: Use Option B (API testing) first
2. **Verify Logs**: Check that LangGraph POC is being called
3. **Test Tools**: Verify bash, file_write, browse_url all work
4. **UI Integration**: Move to Option A for full UI testing
5. **Docker Test**: Use Option C for production-like testing

---

## Quick Start Commands

```bash
# Terminal 1: Start OpenHands
cd /Users/manichand/agentic-ai-mani/opendevin
docker compose up

# Terminal 2: Test API
cd /Users/manichand/agentic-ai-mani/opendevin
python test_langgraph_poc_api.py

# Terminal 3: Watch logs
docker compose logs -f app | grep -i langgraph
```

---

## Expected Output

When working correctly, you should see:

```
[LangGraphPOCController] Initializing controller
[LangGraphPOCController] Running task: Create a file named hello.py
[agent_node] Agent reasoning started
[agent_node] LLM response received
[agent_node] Agent requested 1 tool call(s)
[agent_node] Tool: file_write
[file_write] Writing to file: hello.py
[file_write] Success: hello.py
[agent_node] Agent reasoning started
[should_continue] Task completion detected, ending workflow
[LangGraphPOCController] Task complete
[LangGraphPOCController] Completed: True
```

---

## Next Steps

Once basic testing works:

1. **Test Complex Tasks**: Multi-step workflows
2. **Test Error Handling**: Invalid commands, missing files
3. **Test Browser Tool**: URL browsing
4. **Performance Testing**: Measure latency and token usage
5. **UI Polish**: Add LangGraph-specific UI elements

---

For more details, see:
- `AAIW-42_QUICK_START.md` - Basic usage guide
- `AAIW-42_IMPLEMENTATION_SUMMARY.md` - Implementation details
- `demo_langgraph_poc.py` - Standalone demo script
