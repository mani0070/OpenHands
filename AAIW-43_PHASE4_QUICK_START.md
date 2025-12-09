# AAIW-43 Phase 4: Testing & Validation - Quick Start Guide

## Overview
This guide explains how to run, write, and debug tests for the StateGraph implementation.

**Target Audience**: Developers working on AAIW-43 Phase 4  
**Prerequisites**: Phase 1-3 complete, Python environment configured  
**Estimated Time**: 15 minutes to get started

---

## Quick Start

### Running Tests

```bash
# Run all integration tests
cd opendevin
python -m pytest tests/unit/openhands/controller/test_stategraph_integration.py -v

# Run all error tests
python -m pytest tests/unit/openhands/controller/test_stategraph_errors.py -v

# Run all StateGraph tests
python -m pytest tests/unit/openhands/controller/test_stategraph*.py -v

# Run specific test
python -m pytest tests/unit/openhands/controller/test_stategraph_integration.py::TestEndToEndFlow::test_successful_single_iteration -v

# Run with coverage
python -m pytest tests/unit/openhands/controller/test_stategraph*.py --cov=openhands.controller.stategraph_controller --cov-report=html
```

### Test Organization

```
tests/unit/openhands/controller/
├── test_stategraph_nodes.py          # Phase 2 unit tests (30 tests)
├── test_stategraph_integration.py    # Phase 4 integration tests (34 tests)
├── test_stategraph_errors.py         # Phase 4 error handling tests (14 tests)
└── test_helpers.py                   # Test utilities and fixtures
```

---

## Writing New Tests

### Example 1: Basic Integration Test

```python
from tests.unit.openhands.controller.test_helpers import (
    create_test_state,
    create_test_context,
    assert_routing_to,
)
from openhands.controller.stategraph_controller import (
    start_node,
    action_node,
    router_node,
)

class TestMyFeature(unittest.IsolatedAsyncioTestCase):
    """Test my new feature."""
    
    def setUp(self):
        """Set up test fixtures."""
        self.context = create_test_context()
    
    async def test_my_feature(self):
        """Test that my feature works correctly."""
        # Create initial state with helpers
        state = create_test_state(
            session_id='test-001',
            error_count=0,
        )
        
        # Execute nodes
        state = await start_node(state, self.context)
        state = await action_node(state, self.context)
        state = await router_node(state)
        
        # Assert expectations
        assert_routing_to(state, 'action')
        self.assertEqual(state['iteration_flag']['current_value'], 1)
```

### Example 2: Testing with Async Mocks

```python
from tests.unit.openhands.controller.test_helpers import (
    create_test_state,
    create_async_reflection_mock,
)
from openhands.controller.stategraph_controller import reflection_node

async def test_reflection_with_mock(self):
    """Test reflection with mocked module."""
    # Create async reflection mock
    reflection_mock = create_async_reflection_mock()
    
    context = {
        'reflection_module': reflection_mock,
        'state': Mock(spec=State),
    }
    
    state = create_test_state(
        reflection_needed=True,
        reflection_count=0,
    )
    
    result = await reflection_node(state, context)
    
    # Verify async methods were called
    reflection_mock.analyze_failure.assert_called_once()
    reflection_mock.generate_self_critique.assert_called_once()
    
    # Verify state updates
    self.assertEqual(result['reflection_count'], 1)
    self.assertFalse(result['reflection_needed'])
```

### Example 3: Testing Error Recovery

```python
from tests.unit.openhands.controller.test_helpers import create_test_state
from openhands.controller.stategraph_controller import error_handling_node
from openhands.core.schema import AgentState

async def test_max_errors(self):
    """Test that 3 errors trigger termination."""
    state = create_test_state(
        error_count=3,
        last_error='Fatal error',
    )
    
    result = await error_handling_node(state, None)
    
    self.assertEqual(result['agent_state'], AgentState.ERROR.value)
    self.assertEqual(result['next_node'], 'finish')
    self.assertEqual(result['completion_reason'], 'too_many_errors')
```

---

## Test Helpers Reference

### State Creation

```python
# Create complete state with defaults
state = create_test_state()

# Override specific fields
state = create_test_state(
    session_id='custom-id',
    error_count=2,
    reflection_needed=True,
    iteration_flag={'current_value': 10, 'max_value': 100},
)
```

### Mock Creation

```python
# Async reflection module
reflection_mock = create_async_reflection_mock()

# Async FireAct module  
fireact_mock = create_async_fireact_mock()

# Stuck detector (not stuck)
stuck_detector = create_stuck_detector_mock(is_stuck=False)

# Stuck detector (stuck)
stuck_detector = create_stuck_detector_mock(is_stuck=True)

# Trajectory logger
trajectory_logger = create_trajectory_logger_mock()

# Security analyzer with risk level
security_analyzer = create_security_analyzer_mock(risk_level='HIGH')
```

### Context Creation

```python
# Complete context with all modules
context = create_test_context()

# Context with custom modules
context = create_test_context(
    reflection_module=my_custom_mock,
    stuck_detector=create_stuck_detector_mock(is_stuck=True),
)
```

### Assertions

```python
# Assert state has required fields
assert_state_has_fields(state, 'session_id', 'error_count', 'next_node')

# Assert routing
assert_routing_to(state, 'action')

# Standard assertions
self.assertEqual(state['error_count'], 1)
self.assertTrue(state['recovery_attempted'])
self.assertFalse(state['reflection_needed'])
```

---

## Common Testing Patterns

### Pattern 1: Complete Flow Test

```python
async def test_complete_flow(self):
    """Test complete execution flow."""
    context = create_test_context()
    state = create_test_state()
    
    # Start
    state = await start_node(state, context)
    self.assertEqual(state['agent_state'], AgentState.RUNNING.value)
    
    # Action
    state = await action_node(state, context)
    self.assertIsNotNone(state['pending_action'])
    
    # Observation
    state = await observation_node(state, context)
    
    # Router
    state = await router_node(state)
    assert_routing_to(state, 'action')
```

### Pattern 2: Module Coordination Test

```python
async def test_stuck_triggers_reflection(self):
    """Test stuck detection triggers reflection."""
    stuck_detector = create_stuck_detector_mock(is_stuck=True)
    reflection_mock = create_async_reflection_mock()
    
    context = create_test_context(
        stuck_detector=stuck_detector,
        reflection_module=reflection_mock,
    )
    
    state = create_test_state(stuck_detected=True)
    
    # Stuck detection
    state = await stuck_detection_node(state, context)
    self.assertTrue(state['reflection_needed'])
    
    # Reflection
    state = await reflection_node(state, context)
    self.assertEqual(state['reflection_count'], 1)
```

### Pattern 3: Error Recovery Test

```python
async def test_error_recovery_cycle(self):
    """Test error recovery with retries."""
    context = create_test_context()
    state = create_test_state(error_count=0)
    
    # Simulate 2 errors
    for i in range(2):
        state['error_count'] = i + 1
        state = await error_handling_node(state, context)
        self.assertEqual(state['next_node'], 'action')
    
    # 3rd error should terminate
    state['error_count'] = 3
    state = await error_handling_node(state, context)
    self.assertEqual(state['next_node'], 'finish')
```

---

## Debugging Tests

### Enable Verbose Logging

```python
import logging
logging.basicConfig(level=logging.DEBUG)
```

### Print State for Debugging

```python
async def test_debug_state(self):
    state = create_test_state()
    state = await action_node(state, self.context)
    
    # Print full state
    import pprint
    pprint.pprint(dict(state))
    
    # Print specific fields
    print(f"Error count: {state['error_count']}")
    print(f"Next node: {state['next_node']}")
```

### Use pytest Debug Flags

```bash
# Stop on first failure
pytest tests/unit/openhands/controller/test_stategraph_integration.py -x

# Show full diff on failures
pytest tests/unit/openhands/controller/test_stategraph_integration.py -vv

# Show captured output
pytest tests/unit/openhands/controller/test_stategraph_integration.py -s

# Run specific test with pdb
pytest tests/unit/openhands/controller/test_stategraph_integration.py::TestMyTest::test_my_method --pdb
```

---

## Common Issues and Solutions

### Issue 1: "TypeError: object Mock can't be used in 'await' expression"

**Cause**: Module methods are async but mock returns regular object

**Solution**: Use `AsyncMock`
```python
# Wrong
mock_module.method.return_value = result

# Right
from unittest.mock import AsyncMock
mock_module.method = AsyncMock(return_value=result)

# Or use helper
reflection_mock = create_async_reflection_mock()
```

### Issue 2: "KeyError: 'reflection_count'"

**Cause**: Test state missing required fields

**Solution**: Use `create_test_state()` helper
```python
# Wrong
state = {'session_id': 'test'}

# Right
state = create_test_state(session_id='test')
```

### Issue 3: "TypeError: router_node() takes 1 positional argument but 2 were given"

**Cause**: router_node doesn't accept context parameter

**Solution**: Call without context
```python
# Wrong
state = await router_node(state, context)

# Right
state = await router_node(state)
```

### Issue 4: "AssertionError: Expected routing to 'X', got 'Y'"

**Cause**: Router logic different from expectations

**Solution**: Check actual router logic in stategraph_controller.py
- Errors have highest priority → 'error_handling'
- Budget exceeded → 'finish'
- Max iterations → 'finish'
- Stuck detected → 'stuck_detection'
- Reflection needed → 'reflection'
- Default → 'action'

---

## Test Coverage Goals

### Phase 4 Targets
- **Integration tests**: >36 tests
- **Error tests**: >14 tests
- **Module-specific tests**: >36 tests (6 per module)
- **Total tests**: >100
- **Coverage**: >90% for stategraph_controller.py

### Checking Coverage

```bash
# Generate coverage report
pytest tests/unit/openhands/controller/test_stategraph*.py \
    --cov=openhands.controller.stategraph_controller \
    --cov-report=html

# Open report
open htmlcov/index.html
```

---

## Best Practices

### ✅ Do's
- Use test helpers (`create_test_state`, `create_test_context`)
- Use `AsyncMock` for async module methods
- Test with and without modules (fallback behavior)
- Use descriptive test names
- Add docstrings to test methods
- Test edge cases (0, 1, max values)
- Test error paths
- Use `IsolatedAsyncioTestCase` for async tests

### ❌ Don'ts
- Don't create incomplete states manually
- Don't use regular `Mock` for async methods
- Don't pass context to `router_node`
- Don't forget to await async calls
- Don't use `AgentState.INIT` (use `AgentState.LOADING`)
- Don't test implementation details
- Don't write tests without assertions

---

## Performance Testing

### Basic Benchmark

```python
import time

async def test_performance(self):
    """Benchmark node execution time."""
    context = create_test_context()
    state = create_test_state()
    
    start = time.time()
    for i in range(100):
        state = await action_node(state, context)
        state = await router_node(state)
    elapsed = time.time() - start
    
    # Should complete 100 iterations in < 5 seconds
    self.assertLess(elapsed, 5.0)
    print(f"100 iterations in {elapsed:.2f}s ({elapsed*10:.2f}ms per iteration)")
```

---

## Next Steps

1. **Run existing tests**: Verify setup is correct
2. **Fix failing tests**: Address async mock issues
3. **Add module-specific tests**: Create test files for each module
4. **Add performance tests**: Benchmark execution
5. **Measure coverage**: Ensure >90% coverage
6. **Update documentation**: Document findings

---

## Resources

- **Phase 4 Plan**: `AAIW-43_PHASE4_IMPLEMENTATION_PLAN.md`
- **Progress Summary**: `AAIW-43_PHASE4_PROGRESS_SUMMARY.md`
- **Test Helpers**: `tests/unit/openhands/controller/test_helpers.py`
- **StateGraph Controller**: `openhands/controller/stategraph_controller.py`
- **State Schema**: `openhands/controller/state/langgraph_state.py`

---

## Support

**Issues?** Check:
1. This quick start guide
2. Phase 4 progress summary for known issues
3. Test helpers source code for examples
4. Existing test files for patterns

**Questions?** Review:
- Phase 1-3 summaries for architecture context
- StateGraph controller implementation
- AgentGraphState schema definition

---

**Status**: Ready for use  
**Last Updated**: December 8, 2025 (Phase 4 Day 1)  
**Version**: 1.0
