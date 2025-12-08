# AAIW-43 Phase 3: Quick Start Guide

## Overview
Phase 3 integrates existing OpenHands modules (ReflectionModule, FireActModule, StuckDetector, SecurityAnalyzer, TrajectoryLogger) into the StateGraph architecture.

## What Changed

### StateGraphController Now Accepts Module Instances

```python
from openhands.controller.stategraph_controller import StateGraphController

# Create controller with modules
controller = StateGraphController(
    agent=agent,                              # Agent for action generation
    reflection_module=reflection_module,      # Self-critique after failures
    fireact_module=fireact_module,           # Failure-driven exploration
    stuck_detector=stuck_detector,           # Loop detection
    security_analyzer=security_analyzer,     # Risk assessment
    trajectory_logger=trajectory_logger,     # Execution recording
    sid=session_id,
    event_stream=event_stream,
    config=config,
)
```

### All Modules Are Optional

```python
# Minimal setup (only agent required)
controller = StateGraphController(
    agent=agent,
    sid=session_id,
    event_stream=event_stream,
    config=config,
)

# Nodes will detect missing modules and use fallback behavior
```

## Key Features Enabled

### 1. Self-Reflection After Failures
```python
# ReflectionModule automatically triggered when:
# - stuck_detection_node detects loops
# - error_count >= 2
# - explicit reflection_needed flag set

# Provides:
# - Failure analysis
# - Self-critique with root cause
# - Strategy adjustments
# - Reflection history tracking
```

### 2. Failure-Driven Exploration
```python
# FireActModule handles complex failures by:
# - Analyzing failure patterns
# - Generating exploration candidates
# - Using CoT reasoning for complexity assessment
# - Tracking exploration memory to avoid repeated attempts
```

### 3. Loop Detection
```python
# StuckDetector monitors for 10+ stuck scenarios:
# - Repeating action-observation pairs
# - Syntax error loops
# - Monologue loops (agent talking to itself)
# - File edit loops
# - Bash command loops
# - History condensation loops

# Automatically triggers reflection for recovery
```

### 4. Security Risk Assessment
```python
# SecurityAnalyzer checks actions for risk:
# - HIGH risk → requires user confirmation
# - MEDIUM/LOW risk → proceeds automatically
# - UNKNOWN → depends on confirmation_mode setting
```

### 5. Execution Trajectory Recording
```python
# TrajectoryLogger records to SQLite database:
# - Trajectories (task metadata)
# - Steps (iteration snapshots)
# - Actions (what agent did)
# - Observations (environment feedback)
# - State snapshots (full state at key points)

# Query later for analysis:
logger.get_trajectory(trajectory_id)
logger.get_actions_for_step(step_id)
```

## Node Integration Examples

### action_node - Action Generation
```python
# Calls agent.step(state) to generate action
# Handles errors automatically
# Logs to trajectory_logger if available
# Increments iteration counter

# State updates:
{
    'iteration_flag': {'current_value': iteration + 1},
    'pending_action': action_dict,
    'events': [..., action_dict],
    'next_node': 'observation',
}
```

### observation_node - Observation Processing
```python
# Processes observation from runtime
# Detects errors automatically
# Triggers reflection after 2+ errors
# Logs to trajectory_logger if available

# State updates:
{
    'last_observation': observation_dict,
    'error_count': error_count + 1,  # if error
    'reflection_needed': True,       # if error_count >= 2
    'next_node': 'router',
}
```

### reflection_node - Self-Critique
```python
# Analyzes failure using ReflectionModule
# Generates self-critique with:
# - critique_text: Natural language reflection
# - root_cause: Why failure occurred
# - mistakes: What went wrong
# - alternatives: Better approaches
# - adjustments: Strategy changes

# Adds ReflectionObservation to events
# Increments reflection_count (max 3)

# State updates:
{
    'reflection_count': reflection_count + 1,
    'reflection_needed': False,
    'events': [..., reflection_observation],
    'next_node': 'action',  # retry with new strategy
}
```

### stuck_detection_node - Loop Detection
```python
# Checks if agent is stuck using StuckDetector
# Detects 10+ loop scenarios
# Provides loop analysis:
# - loop_type: Type of loop detected
# - loop_repeat_times: Number of repetitions
# - loop_start_idx: Starting index in history

# State updates if stuck:
{
    'stuck_detected': True,
    'reflection_needed': True,  # trigger recovery
    'next_node': 'reflection',
}
```

### fireact_exploration_node - Failure Exploration
```python
# Handles complex failures using FireActModule
# Generates exploration candidates:
# - description: What to try
# - rationale: Why this might work
# - expected_outcome: What success looks like

# Uses CoT reasoning for complexity assessment
# Tracks exploration_memory

# State updates:
{
    'fireact_exploration_needed': False,
    'current_fireact_candidate': candidate_dict,
    'next_node': 'action',
}
```

### trajectory_logging_node - Execution Recording
```python
# Logs execution steps to SQLite database
# Records:
# - Step number and global iteration
# - Agent state at this point
# - Full state snapshot (optional)

# Called periodically during execution
# No state updates (logs to database only)
```

## Testing Your Integration

### 1. Create Test Controller
```python
import pytest
from unittest.mock import Mock
from openhands.controller.stategraph_controller import StateGraphController

@pytest.fixture
def controller_with_modules():
    # Mock modules
    agent = Mock()
    reflection_module = Mock()
    fireact_module = Mock()
    stuck_detector = Mock()
    security_analyzer = Mock()
    trajectory_logger = Mock()
    
    # Create controller
    controller = StateGraphController(
        agent=agent,
        reflection_module=reflection_module,
        fireact_module=fireact_module,
        stuck_detector=stuck_detector,
        security_analyzer=security_analyzer,
        trajectory_logger=trajectory_logger,
        sid='test-session',
        event_stream=Mock(),
        config=Mock(),
    )
    
    return controller
```

### 2. Test Module Integration
```python
def test_reflection_triggered_after_errors(controller_with_modules):
    # Setup: Create state with 2 errors
    state = {
        'error_count': 2,
        'reflection_needed': True,
        'events': [
            {'_type': 'ErrorObservation', 'content': 'Error 1'},
            {'_type': 'ErrorObservation', 'content': 'Error 2'},
        ],
    }
    
    # Mock reflection module
    controller_with_modules.reflection_module.analyze_failure.return_value = Mock()
    controller_with_modules.reflection_module.generate_self_critique.return_value = Mock(
        critique_text='I made a mistake...',
        root_cause='Did not check input',
    )
    
    # Run reflection node
    result = await reflection_node(state, controller_with_modules._module_context)
    
    # Verify
    assert result['reflection_needed'] == False
    assert result['reflection_count'] == 1
    assert any(e.get('_type') == 'ReflectionObservation' for e in result['events'])
```

### 3. Test Without Modules (Fallback Behavior)
```python
def test_reflection_without_module():
    # Create state without module context
    state = {
        'error_count': 2,
        'reflection_needed': True,
    }
    
    # Run node without context
    result = await reflection_node(state, context=None)
    
    # Verify fallback behavior
    assert result['reflection_needed'] == False
    assert result['reflection_count'] == 1
    assert result['next_node'] == 'action'
```

## Debugging Module Integration

### 1. Enable Debug Logging
```python
import logging

# Set StateGraph logger to debug
logging.getLogger('openhands.controller.stategraph_controller').setLevel(logging.DEBUG)

# You'll see messages like:
# [StateGraph] Action node - iteration 5
# [StateGraph] Reflection node
# [StateGraph] Stuck detection: loop detected (3 repetitions)
```

### 2. Check Module Context
```python
# In StateGraphController, inspect _module_context
print(controller._module_context.keys())
# Should see: ['agent', 'reflection_module', 'fireact_module', ...]

# Check if specific module available
if 'reflection_module' in controller._module_context:
    print("Reflection module available")
```

### 3. Trace Node Execution
```python
# Add logging to your nodes
async def my_custom_node(state: AgentGraphState, context: dict | None = None) -> AgentGraphState:
    module = context.get('my_module') if context else None
    
    if not module:
        print("WARNING: Module not available!")
        return {'next_node': 'fallback'}
    
    print(f"Calling module method with state: {state}")
    result = module.method(state)
    print(f"Module returned: {result}")
    
    return {'module_result': result, 'next_node': 'next'}
```

## Common Issues

### Issue 1: Module Not Called
**Symptom**: Node runs but module method not invoked

**Debug**:
```python
# Check context in node
print(f"Context keys: {context.keys() if context else 'No context'}")
print(f"Module value: {context.get('my_module') if context else None}")
```

**Solution**: Verify module passed to StateGraphController.__init__()

### Issue 2: Circular Import Errors
**Symptom**: ImportError when importing modules

**Solution**: Use TYPE_CHECKING pattern:
```python
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from openhands.module.my_module import MyModule

# Access module via context at runtime, not import
```

### Issue 3: State Not Updated
**Symptom**: Module called but state doesn't change

**Debug**:
```python
# Log state updates
result = module.method(state)
print(f"Returning state update: {result}")
return result
```

**Solution**: Ensure node returns dict with state updates

## Performance Tips

### 1. Lazy Module Loading
```python
# Only create modules you need
controller = StateGraphController(
    agent=agent,
    reflection_module=reflection_module if enable_reflection else None,
    fireact_module=fireact_module if enable_fireact else None,
    # ...
)
```

### 2. Disable Trajectory Logging for Speed
```python
# Trajectory logging has SQLite write overhead
# Disable for performance-critical tasks
controller = StateGraphController(
    agent=agent,
    trajectory_logger=None,  # Disable logging
    # ...
)
```

### 3. Limit Reflection Depth
```python
# ReflectionModule has max_reflections limit
reflection_module = ReflectionModule(
    llm=llm,
    max_reflections=2,  # Reduce from default 3
)
```

## Next Steps

1. **Run Existing Tests**:
   ```bash
   cd opendevin
   pytest openhands/controller/test/test_stategraph_nodes.py -v
   ```

2. **Add Module Tests**:
   - Create test_stategraph_integration.py
   - Test module interactions
   - Test error recovery flows

3. **Profile Performance**:
   ```bash
   python -m cProfile -o profile.stats your_script.py
   python -m pstats profile.stats
   ```

4. **Read Detailed Summary**:
   - See AAIW-43_PHASE3_MODULE_INTEGRATION_SUMMARY.md
   - Understand module integration patterns
   - Learn about state schema updates

## Resources

- **Phase 1 Summary**: AAIW-43_PHASE1_SUMMARY.md (State schema migration)
- **Phase 2 Summary**: AAIW-43_PHASE2_SUMMARY.md (Node implementation)
- **Phase 3 Summary**: AAIW-43_PHASE3_MODULE_INTEGRATION_SUMMARY.md (This phase)
- **Module Documentation**:
  - openhands/reflection/reflection_module.py
  - openhands/fireact/fireact_module.py
  - openhands/controller/stuck.py
  - openhands/security/analyzer.py
  - openhands/logging/trajectory_logger.py

## Status

✅ Phase 3 Complete - Module Integration
- All 15 nodes updated with context parameter
- 6 modules integrated (ReflectionModule, FireActModule, StuckDetector, SecurityAnalyzer, TrajectoryLogger, Agent)
- Context injection via closures working
- Defensive error handling with fallbacks
- Ready for testing phase

**Next**: Phase 4 - Comprehensive testing and validation 🎯
