# AAIW-20: Optimize Model Routing (LiteLLM) - Implementation Plan

**Jira Ticket**: https://developer-mani.atlassian.net/browse/AAIW-20  
**Status**: In Progress  
**Created**: 2025-12-07

## Overview

Implement cost-effective model routing using LiteLLM's existing infrastructure to intelligently route requests based on task complexity:
- **Planning tasks** → Claude Opus (claude-3-opus-20240229)
- **Code generation** → Claude Sonnet (claude-sonnet-4-20250514)
- **Simple queries** → GPT-4o-mini (gpt-4o-mini)

## Acceptance Criteria

1. ✅ LiteLLM configured (already integrated)
2. ⚠️ Routing logic: Plan→Opus, Code→Sonnet, Simple→GPT-4o-mini (needs implementation)
3. ⚠️ Cost tracking per task enabled (partially exists, needs enhancement)

## Current State Analysis

### What Already Exists

1. **LiteLLM Integration** ✅
   - Located in: `openhands/llm/llm.py`
   - Already using `litellm.completion` for all LLM calls
   - Support for multiple providers (OpenAI, Anthropic, Azure, etc.)

2. **Model Routing Framework** ✅
   - Base: `openhands/llm/router/base.py` - `RouterLLM` class
   - Existing implementation: `openhands/llm/router/rule_based/impl.py` - `MultimodalRouter`
   - Registry: `ROUTER_LLM_REGISTRY` for router registration
   - Configuration: `openhands/core/config/model_routing_config.py`

3. **Cost Tracking** ✅
   - Located in: `openhands/llm/metrics.py`
   - `Metrics` class tracks:
     - `accumulated_cost` (total spend)
     - `costs` (list of Cost objects with model, cost, timestamp)
     - `token_usages` (detailed token tracking per call)
     - `response_latencies` (timing per call)
   - Uses `litellm.completion_cost()` for calculating costs

4. **Configuration System** ✅
   - Config template: `config.template.toml`
   - LLM config: `openhands/core/config/llm_config.py`
   - Multiple LLM support with `for_routing` flag
   - Model routing config section

### What Needs to be Built

1. **Task Type Classifier** 🆕
   - Analyze messages/context to determine task type
   - Categories: PLANNING, CODE_GENERATION, SIMPLE_QUERY
   - Heuristics based on message content, action history

2. **Task-Based Router Implementation** 🆕
   - New router class: `TaskBasedRouter`
   - Extends `RouterLLM` base class
   - Implements `_select_llm()` with task classification logic

3. **Enhanced Cost Tracking** 🔧
   - Add task type metadata to cost entries
   - Per-task-type cost aggregation
   - Cost reporting by task type

4. **Configuration Updates** 🔧
   - Add default model configurations for three models
   - Update `config.template.toml` with routing examples
   - Document configuration options

## Implementation Plan

### Phase 1: Task Type Classification System

**File**: `openhands/llm/router/task_classifier.py` (new)

```python
from enum import Enum
from openhands.core.message import Message

class TaskType(Enum):
    PLANNING = "planning"
    CODE_GENERATION = "code_generation"
    SIMPLE_QUERY = "simple_query"

class TaskClassifier:
    """Classifies tasks based on message content and context."""
    
    @staticmethod
    def classify(messages: list[Message]) -> TaskType:
        """
        Analyze messages to determine task type.
        
        Classification heuristics:
        - PLANNING: Contains keywords like "plan", "design", "architecture", "approach"
        - CODE_GENERATION: Contains code blocks, file paths, mentions of "implement", "create", "write code"
        - SIMPLE_QUERY: Short messages, questions, simple requests
        """
        pass
```

**Key Features**:
- Keyword-based classification
- Message length analysis
- Code pattern detection
- Action history consideration

### Phase 2: Task-Based Router Implementation

**File**: `openhands/llm/router/rule_based/task_router.py` (new)

```python
from openhands.llm.router.base import RouterLLM, ROUTER_LLM_REGISTRY
from openhands.llm.router.task_classifier import TaskClassifier, TaskType

class TaskBasedRouter(RouterLLM):
    """Routes requests based on task complexity and type."""
    
    ROUTER_NAME = "task_based_router"
    
    # Model config names
    PLANNING_MODEL_NAME = "planning_model"      # Opus
    CODE_MODEL_NAME = "code_model"              # Sonnet  
    SIMPLE_MODEL_NAME = "simple_model"          # GPT-4o-mini
    
    def _select_llm(self, messages: list[Message]) -> str:
        """Select LLM based on task type."""
        task_type = TaskClassifier.classify(messages)
        
        if task_type == TaskType.PLANNING:
            return self.PLANNING_MODEL_NAME
        elif task_type == TaskType.CODE_GENERATION:
            return self.CODE_MODEL_NAME
        else:
            return self.SIMPLE_MODEL_NAME
```

**Register the router**:
```python
ROUTER_LLM_REGISTRY[TaskBasedRouter.ROUTER_NAME] = TaskBasedRouter
```

### Phase 3: Enhanced Cost Tracking

**File**: `openhands/llm/metrics.py` (modify)

1. Add task type to `Cost` model:
```python
class Cost(BaseModel):
    model: str
    cost: float
    timestamp: float = Field(default_factory=time.time)
    task_type: str | None = Field(default=None)  # NEW
```

2. Add task-type aggregation methods:
```python
class Metrics:
    def get_cost_by_task_type(self) -> dict[str, float]:
        """Return costs aggregated by task type."""
        pass
    
    def get_cost_breakdown(self) -> dict:
        """Return detailed cost breakdown including by task type."""
        pass
```

3. Update `add_cost()` to accept task_type parameter

### Phase 4: Configuration Updates

**File**: `config.template.toml` (modify)

Add task-based routing configuration example:

```toml
[llm]
model = "claude-sonnet-4-20250514"
api_key = "sk-ant-..."

# Planning model (most expensive, most capable)
[llm.planning_model]
model = "claude-3-opus-20240229"
api_key = "sk-ant-..."
for_routing = true

# Code generation model (balanced)
[llm.code_model]
model = "claude-sonnet-4-20250514"
api_key = "sk-ant-..."
for_routing = true

# Simple queries model (cheapest)
[llm.simple_model]
model = "gpt-4o-mini"
api_key = "sk-..."
for_routing = true

# Enable task-based routing
[model_routing]
router_name = "task_based_router"
```

### Phase 5: Integration & Testing

1. **Unit Tests**:
   - `tests/unit/llm/router/test_task_classifier.py`
   - `tests/unit/llm/router/test_task_router.py`
   - Test classification accuracy
   - Test routing decisions
   - Test cost tracking with task types

2. **Integration Tests**:
   - End-to-end routing with different message types
   - Cost accumulation across task types
   - Fallback behavior when routing models unavailable

3. **Documentation**:
   - Update `openhands/llm/router/README.md`
   - Add task-based router documentation
   - Include configuration examples
   - Document classification heuristics

### Phase 6: Monitoring & Reporting

**File**: `openhands/llm/router/reporting.py` (new)

```python
class RouterReporting:
    """Generate reports on routing decisions and costs."""
    
    @staticmethod
    def generate_cost_report(metrics: Metrics) -> dict:
        """
        Generate detailed cost report including:
        - Total cost
        - Cost by model
        - Cost by task type
        - Routing efficiency metrics
        """
        pass
```

## Technical Architecture

### Class Hierarchy

```
LLM (base class)
  └── RouterLLM (abstract base for routing)
      ├── MultimodalRouter (existing - routes based on images)
      └── TaskBasedRouter (NEW - routes based on task type)
```

### Data Flow

```
1. User message → Controller
2. Controller → RouterLLM.completion()
3. RouterLLM → TaskClassifier.classify(messages)
4. TaskClassifier → Returns TaskType
5. RouterLLM → _select_llm(task_type)
6. Selected LLM → Makes API call
7. Response → Metrics.add_cost(task_type=...)
8. Response → Returned to Controller
```

## Cost Analysis

### Expected Cost Savings

**Current State** (all Sonnet):
- Planning: $15/1M input tokens
- Code: $15/1M input tokens  
- Simple: $15/1M input tokens

**With Task Routing**:
- Planning: $15 (Opus) - More expensive but necessary
- Code: $15 (Sonnet) - Balanced performance
- Simple: $0.15 (GPT-4o-mini) - **100x cheaper!**

**Estimated Savings**: 30-50% reduction if 50% of queries are simple

### Cost Tracking Structure

```python
{
  "accumulated_cost": 2.45,
  "cost_by_model": {
    "claude-3-opus-20240229": 0.85,
    "claude-sonnet-4-20250514": 1.35,
    "gpt-4o-mini": 0.25
  },
  "cost_by_task_type": {
    "planning": 0.85,
    "code_generation": 1.35,
    "simple_query": 0.25
  },
  "routing_stats": {
    "total_calls": 150,
    "planning_calls": 15,
    "code_calls": 60,
    "simple_calls": 75
  }
}
```

## Implementation Checklist

### Phase 1: Task Classifier (2-3 hours)
- [ ] Create `openhands/llm/router/task_classifier.py`
- [ ] Implement `TaskType` enum
- [ ] Implement `TaskClassifier` class
- [ ] Add keyword-based classification logic
- [ ] Add code pattern detection
- [ ] Write unit tests

### Phase 2: Task Router (2-3 hours)
- [ ] Create `openhands/llm/router/rule_based/task_router.py`
- [ ] Implement `TaskBasedRouter` class
- [ ] Override `_select_llm()` method
- [ ] Register in `ROUTER_LLM_REGISTRY`
- [ ] Handle missing model configurations gracefully
- [ ] Write unit tests

### Phase 3: Enhanced Metrics (1-2 hours)
- [ ] Update `Cost` model with `task_type` field
- [ ] Add `get_cost_by_task_type()` method
- [ ] Add `get_cost_breakdown()` method
- [ ] Update cost logging to include task type
- [ ] Write unit tests

### Phase 4: Configuration (1 hour)
- [ ] Update `config.template.toml` with examples
- [ ] Add documentation comments
- [ ] Create example configuration for dev/prod
- [ ] Test configuration loading

### Phase 5: Testing (3-4 hours)
- [ ] Write classification unit tests
- [ ] Write routing unit tests
- [ ] Write cost tracking unit tests
- [ ] Write integration tests
- [ ] Manual testing with different scenarios
- [ ] Test fallback behavior

### Phase 6: Documentation (1-2 hours)
- [ ] Update `openhands/llm/router/README.md`
- [ ] Add task router documentation
- [ ] Document classification heuristics
- [ ] Add configuration examples
- [ ] Create troubleshooting guide

**Total Estimated Time**: 10-15 hours

## Risk Mitigation

### Risk 1: Misclassification
**Impact**: Wrong model used, either wasting money or poor quality  
**Mitigation**:
- Conservative classification (default to better models when uncertain)
- Add classification confidence scoring
- Log classification decisions for monitoring
- Allow manual override in configuration

### Risk 2: Model Availability
**Impact**: Routing model not configured or API unavailable  
**Mitigation**:
- Fallback to primary model if routing model unavailable
- Graceful degradation
- Clear error messages in logs
- Validation on router initialization

### Risk 3: Performance Overhead
**Impact**: Classification adds latency to every request  
**Mitigation**:
- Keep classification logic lightweight
- Cache classification results when possible
- Measure and monitor overhead
- Optimize hot paths

### Risk 4: Cost Tracking Accuracy
**Impact**: Incorrect cost attribution  
**Mitigation**:
- Use LiteLLM's built-in cost calculation
- Validate against actual API bills
- Log all cost calculations
- Add cost tracking tests

## Success Metrics

1. **Routing Accuracy**
   - Target: >90% correct classification for clear cases
   - Measure: Manual review of sample classifications

2. **Cost Reduction**
   - Target: 30-50% cost reduction overall
   - Measure: Compare costs before/after implementation

3. **Performance**
   - Target: <50ms overhead for classification
   - Measure: Timing metrics in logs

4. **Quality Maintenance**
   - Target: No degradation in output quality
   - Measure: User feedback, task completion rates

## Next Steps

1. Review and approve this implementation plan
2. Set up development branch: `feature/AAIW-20-task-routing`
3. Begin Phase 1 implementation
4. Incremental testing after each phase
5. Integration with main codebase
6. Monitor in production

## References

- **LiteLLM Docs**: https://docs.litellm.ai/
- **Existing Router**: `openhands/llm/router/rule_based/impl.py`
- **Cost Tracking**: `openhands/llm/metrics.py`
- **Model Pricing**: 
  - Opus: $15/$75 per 1M input/output tokens
  - Sonnet: $3/$15 per 1M input/output tokens  
  - GPT-4o-mini: $0.15/$0.60 per 1M input/output tokens

---

**Status**: Ready for implementation  
**Next Action**: Begin Phase 1 - Task Classifier implementation
