# AAIW-20: Optimize Model Routing - Quick Start Guide

## Overview

Implement cost-effective model routing to automatically route requests to the most appropriate model based on task complexity.

## Quick Reference

### Task Types
- **PLANNING** → Claude Opus (claude-3-opus-20240229) - $15/$75 per 1M tokens
- **CODE_GENERATION** → Claude Sonnet (claude-sonnet-4-20250514) - $3/$15 per 1M tokens
- **SIMPLE_QUERY** → GPT-4o-mini (gpt-4o-mini) - $0.15/$0.60 per 1M tokens

### Architecture

```
User Request
    ↓
RouterLLM.completion()
    ↓
TaskClassifier.classify() → TaskType
    ↓
_select_llm(task_type) → Model Selection
    ↓
LiteLLM API Call
    ↓
Metrics.add_cost(task_type=...)
```

## Implementation Steps

### Step 1: Create Task Classifier

**File**: `openhands/llm/router/task_classifier.py`

```python
from enum import Enum
from openhands.core.message import Message

class TaskType(Enum):
    PLANNING = "planning"
    CODE_GENERATION = "code_generation"
    SIMPLE_QUERY = "simple_query"

class TaskClassifier:
    PLANNING_KEYWORDS = ["plan", "design", "architect", "approach", "strategy"]
    CODE_KEYWORDS = ["implement", "write", "create", "code", "function", "class"]
    
    @staticmethod
    def classify(messages: list[Message]) -> TaskType:
        # Analyze last message
        if not messages:
            return TaskType.SIMPLE_QUERY
            
        last_msg = messages[-1]
        content = last_msg.content.lower() if hasattr(last_msg, 'content') else ""
        
        # Check for planning keywords
        if any(kw in content for kw in TaskClassifier.PLANNING_KEYWORDS):
            return TaskType.PLANNING
            
        # Check for code keywords or code blocks
        if any(kw in content for kw in TaskClassifier.CODE_KEYWORDS) or "```" in content:
            return TaskType.CODE_GENERATION
            
        return TaskType.SIMPLE_QUERY
```

### Step 2: Create Task-Based Router

**File**: `openhands/llm/router/rule_based/task_router.py`

```python
from openhands.core.config import AgentConfig
from openhands.core.logger import openhands_logger as logger
from openhands.core.message import Message
from openhands.llm.llm_registry import LLMRegistry
from openhands.llm.router.base import ROUTER_LLM_REGISTRY, RouterLLM
from openhands.llm.router.task_classifier import TaskClassifier, TaskType

class TaskBasedRouter(RouterLLM):
    ROUTER_NAME = "task_based_router"
    PLANNING_MODEL_NAME = "planning_model"
    CODE_MODEL_NAME = "code_model"
    SIMPLE_MODEL_NAME = "simple_model"
    
    def __init__(self, agent_config: AgentConfig, llm_registry: LLMRegistry, **kwargs):
        super().__init__(agent_config, llm_registry, **kwargs)
        self._validate_config()
    
    def _select_llm(self, messages: list[Message]) -> str:
        task_type = TaskClassifier.classify(messages)
        
        model_map = {
            TaskType.PLANNING: self.PLANNING_MODEL_NAME,
            TaskType.CODE_GENERATION: self.CODE_MODEL_NAME,
            TaskType.SIMPLE_QUERY: self.SIMPLE_MODEL_NAME
        }
        
        selected = model_map[task_type]
        logger.info(f"Task type: {task_type.value}, routing to: {selected}")
        return selected
    
    def _validate_config(self):
        required = [self.PLANNING_MODEL_NAME, self.CODE_MODEL_NAME, self.SIMPLE_MODEL_NAME]
        missing = [m for m in required if m not in self.available_llms]
        if missing:
            raise ValueError(f"Missing routing models: {missing}")

# Register
ROUTER_LLM_REGISTRY[TaskBasedRouter.ROUTER_NAME] = TaskBasedRouter
```

### Step 3: Update Configuration

**File**: `config.toml`

```toml
[llm]
model = "claude-sonnet-4-20250514"
api_key = "sk-ant-..."

[llm.planning_model]
model = "claude-3-opus-20240229"
api_key = "sk-ant-..."
for_routing = true

[llm.code_model]
model = "claude-sonnet-4-20250514"
api_key = "sk-ant-..."
for_routing = true

[llm.simple_model]
model = "gpt-4o-mini"
api_key = "sk-..."
for_routing = true

[model_routing]
router_name = "task_based_router"
```

### Step 4: Enhance Cost Tracking

**File**: `openhands/llm/metrics.py` (modify)

```python
# Update Cost model
class Cost(BaseModel):
    model: str
    cost: float
    timestamp: float = Field(default_factory=time.time)
    task_type: str | None = Field(default=None)  # ADD THIS

# Update Metrics class
class Metrics:
    def add_cost(self, value: float, task_type: str | None = None) -> None:
        if value < 0:
            raise ValueError('Added cost cannot be negative.')
        self._accumulated_cost += value
        self._costs.append(
            Cost(cost=value, model=self.model_name, task_type=task_type)
        )
    
    def get_cost_by_task_type(self) -> dict[str, float]:
        result = {}
        for cost in self._costs:
            if cost.task_type:
                result[cost.task_type] = result.get(cost.task_type, 0) + cost.cost
        return result
```

### Step 5: Test It

**File**: `tests/unit/llm/router/test_task_router.py`

```python
import pytest
from openhands.llm.router.task_classifier import TaskClassifier, TaskType
from openhands.core.message import Message

def test_planning_classification():
    msg = Message(role="user", content="Let's plan the architecture for this system")
    result = TaskClassifier.classify([msg])
    assert result == TaskType.PLANNING

def test_code_classification():
    msg = Message(role="user", content="Implement a function to sort the array")
    result = TaskClassifier.classify([msg])
    assert result == TaskType.CODE_GENERATION

def test_simple_classification():
    msg = Message(role="user", content="What is the current date?")
    result = TaskClassifier.classify([msg])
    assert result == TaskType.SIMPLE_QUERY
```

## Testing Locally

```bash
# 1. Activate environment
source .venv/bin/activate

# 2. Update config.toml with routing setup

# 3. Run tests
python -m pytest tests/unit/llm/router/test_task_router.py -v

# 4. Test manually
python -c "
from openhands.core.config.utils import load_openhands_config
from openhands.llm.llm_registry import LLMRegistry

config = load_openhands_config()
registry = LLMRegistry(config)
router = registry.get_llm_from_agent_config('agent', config.get_agent_config())
print(f'Router: {router}')
print(f'Available LLMs: {list(router.available_llms.keys())}')
"
```

## Monitoring Costs

```python
from openhands.llm.metrics import Metrics

metrics = Metrics()
# After some operations...
print(f"Total cost: ${metrics.accumulated_cost:.2f}")
print(f"Cost by task type: {metrics.get_cost_by_task_type()}")
```

## Common Issues

### Issue: Router not found
```
ValueError: Router LLM task_based_router not found.
```
**Fix**: Make sure `task_router.py` is imported and registered in `ROUTER_LLM_REGISTRY`

### Issue: Missing routing model
```
ValueError: Missing routing models: ['planning_model']
```
**Fix**: Add all three model configs to `config.toml` with `for_routing = true`

### Issue: Wrong model selected
**Fix**: Check classification logic in `TaskClassifier.classify()`, add more keywords or adjust thresholds

## Expected Results

### Before Routing
```
Total Cost: $10.50
All requests → Claude Sonnet ($3/$15 per 1M tokens)
```

### After Routing
```
Total Cost: $5.25 (50% savings!)
- Planning (10%): $1.50 (Opus)
- Code (40%): $3.50 (Sonnet)
- Simple (50%): $0.25 (GPT-4o-mini)
```

## Next Steps

1. ✅ Review implementation plan
2. ⬜ Create feature branch
3. ⬜ Implement Phase 1 (Task Classifier)
4. ⬜ Implement Phase 2 (Task Router)
5. ⬜ Implement Phase 3 (Enhanced Metrics)
6. ⬜ Test and validate
7. ⬜ Deploy and monitor

## Resources

- Full Plan: `AAIW-20_LITELLM_ROUTING_PLAN.md`
- Existing Router: `openhands/llm/router/rule_based/impl.py`
- Base Router: `openhands/llm/router/base.py`
- Metrics: `openhands/llm/metrics.py`
- LiteLLM Docs: https://docs.litellm.ai/
