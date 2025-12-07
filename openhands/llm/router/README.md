# Model Routing Module

**⚠️ Experimental Feature**: This module is experimental and under active development.

## Overview

Model routing enables OpenHands to switch between different LLM models during a conversation, optimizing for both cost and quality. This allows intelligent selection of the most appropriate model based on task requirements.

## Available Routers

- **`noop_router`** (default): No routing, always uses primary LLM
- **`multimodal_router`**: Routes based on multimodal content:
  - Primary model for images or when secondary model's context limit is exceeded
  - Secondary model for text-only requests within its context limit
- **`task_based_router`** (NEW): Routes based on task complexity and type:
  - Planning model for high-level design and architecture tasks
  - Code model for implementation and debugging tasks
  - Simple model for basic queries and information requests

## Task-Based Routing

The task-based router automatically classifies requests into three categories and routes them to the most appropriate model:

### Task Types

1. **PLANNING** - High-level planning, design, and architectural tasks
   - Keywords: plan, design, architect, approach, strategy, roadmap, etc.
   - Routed to: Most capable model (e.g., Claude Opus)
   - Example: "Plan the architecture for a microservices system"

2. **CODE_GENERATION** - Code implementation, debugging, and modification
   - Keywords: implement, write, create, debug, refactor, build, etc.
   - Code patterns: code blocks, function definitions, class declarations
   - Routed to: Balanced model (e.g., Claude Sonnet)
   - Example: "Implement a function to validate email addresses"

3. **SIMPLE_QUERY** - Simple questions and information requests
   - Short messages, basic questions, information retrieval
   - Routed to: Cost-effective model (e.g., GPT-4o-mini)
   - Example: "What is the current date?"

### Cost Optimization

Task-based routing can reduce costs by 30-50%:
- **GPT-4o-mini** ($0.15/$0.60 per 1M tokens) - 100x cheaper than premium models
- **Claude Sonnet** ($3/$15 per 1M tokens) - Balanced cost/performance
- **Claude Opus** ($15/$75 per 1M tokens) - Maximum capability when needed

### Configuration

Add to your `config.toml`:

```toml
# Main LLM (primary model - used as fallback)
[llm]
model = "claude-sonnet-4-20250514"
api_key = "your-anthropic-api-key"

# Planning model (most capable)
[llm.planning_model]
model = "claude-3-opus-20240229"
api_key = "your-anthropic-api-key"
for_routing = true

# Code generation model (balanced)
[llm.code_model]
model = "claude-sonnet-4-20250514"
api_key = "your-anthropic-api-key"
for_routing = true

# Simple queries model (cost-effective)
[llm.simple_model]
model = "gpt-4o-mini"
api_key = "your-openai-api-key"
for_routing = true

# Enable task-based routing
[model_routing]
router_name = "task_based_router"
```

### Monitoring

The task-based router tracks routing statistics:

```python
from openhands.llm.router import TaskBasedRouter

# Access routing stats
stats = router.get_routing_stats()
# Returns: {'planning': 10, 'code_generation': 45, 'simple_query': 85}

# Reset statistics
router.reset_routing_stats()
```

### Cost Tracking

Enhanced cost tracking includes task type metadata:

```python
from openhands.llm.metrics import Metrics

metrics = Metrics()
# ... after some operations ...

# Get cost breakdown by task type
breakdown = metrics.get_cost_breakdown()
print(breakdown)
# {
#   'total_cost': 2.45,
#   'cost_by_model': {...},
#   'cost_by_task_type': {
#     'planning': 0.85,
#     'code_generation': 1.35,
#     'simple_query': 0.25
#   }
# }

# Get costs by task type only
task_costs = metrics.get_cost_by_task_type()
```

## Multimodal Routing

For image-based routing:

```toml
[llm]
model = "claude-sonnet-4"
api_key = "your-api-key"

[llm.secondary_model]
model = "kimi-k2"
api_key = "your-api-key"
for_routing = true

[model_routing]
router_name = "multimodal_router"
```

## Extending

Create custom routers by:

1. Inherit from `RouterLLM` base class
2. Implement `_select_llm(messages)` method
3. Register in `ROUTER_LLM_REGISTRY`

Example:

```python
from openhands.llm.router.base import RouterLLM, ROUTER_LLM_REGISTRY

class CustomRouter(RouterLLM):
    ROUTER_NAME = "custom_router"
    
    def _select_llm(self, messages):
        # Your routing logic here
        if some_condition:
            return "model_config_name"
        return "primary"

# Register the router
ROUTER_LLM_REGISTRY[CustomRouter.ROUTER_NAME] = CustomRouter
```

## Troubleshooting

### Router not found
```
ValueError: Router LLM task_based_router not found.
```
**Solution**: Ensure the router module is imported and registered in `ROUTER_LLM_REGISTRY`

### Missing routing model
```
ValueError: Missing routing models: ['planning_model']
```
**Solution**: Add all required model configurations to `config.toml` with `for_routing = true`

### Classification issues
- Review classification logic in `openhands/llm/router/task_classifier.py`
- Check keyword lists and patterns
- Adjust MIN_COMPLEX_LENGTH threshold if needed
- Classification logs are available at INFO level

## See Also

- Task Classifier: `openhands/llm/router/task_classifier.py`
- Router Base: `openhands/llm/router/base.py`
- Metrics Tracking: `openhands/llm/metrics.py`
- Configuration: `config.template.toml`
