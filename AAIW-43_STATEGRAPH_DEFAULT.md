# StateGraphController Now Default - Summary

**Date**: December 9, 2025
**Project**: AAIW-43 LangGraph Migration - Phase 5 Production Cutover
**Change**: StateGraphController is now the default agent controller

## Changes Made

### 1. Configuration Defaults Updated
**File**: `openhands/core/config/agent_config.py`

**Before**:
```python
use_stategraph_controller: bool = Field(default=False)
stategraph_controller_rollout_percentage: int = Field(default=0, ge=0, le=100)
```

**After**:
```python
use_stategraph_controller: bool = Field(default=True)
stategraph_controller_rollout_percentage: int = Field(default=100, ge=0, le=100)
```

### 2. Impact

#### Default Behavior
- **New installations**: Will use StateGraphController by default
- **Existing installations**: Need to rebuild/restart to pick up new defaults
- **No workflow configured**: Uses StateGraphController
- **With workflow configured**: Still uses LangGraphController (workflows take priority)

#### Controller Selection Priority
```
1. LangGraphController (if workflow_path is set)
   ↓
2. StateGraphController (if use_stategraph_controller=True, default)
   ↓
3. AgentController (if use_stategraph_controller=False)
```

## How to Use

### Option 1: Use Default (StateGraphController)
```bash
cd /Users/manichand/agentic-ai-mani/opendevin

# Remove workflow if set
unset WORKFLOW_PATH

# Rebuild and restart
docker compose build
docker compose restart
```

### Option 2: Opt-Out (Use AgentController)
```bash
# Set environment variable
export AGENT__USE_STATEGRAPH_CONTROLLER=false
docker compose restart
```

Or in `config.toml`:
```toml
[agent]
use_stategraph_controller = false
```

### Option 3: Use LangGraphController (SDLC Workflows)
```bash
# Set workflow path
export WORKFLOW_PATH="./workflows/sdlc.yaml"
docker compose restart
```

## Verification

### Check Which Controller is Running

```bash
# After restart, check logs
docker compose logs | tail -100 | grep -i "controller"

# Expected for StateGraphController:
# [ControllerFactory] Using StateGraphController for session...

# Expected for AgentController:
# [ControllerFactory] Using AgentController for session...

# Expected for LangGraphController:
# Using LangGraph controller with workflow: ./workflows/sdlc.yaml
```

## Rollback Plan

### Emergency Rollback to AgentController

If issues are discovered with StateGraphController:

```bash
cd /Users/manichand/agentic-ai-mani/opendevin

# Option 1: Environment variable (quick)
export AGENT__USE_STATEGRAPH_CONTROLLER=false
docker compose restart

# Option 2: Update config file (persistent)
# Edit config.toml:
# [agent]
# use_stategraph_controller = false

docker compose restart
```

### Gradual Rollback (A/B Testing)

Roll back to 50% StateGraphController, 50% AgentController:

```bash
export AGENT__USE_STATEGRAPH_CONTROLLER=true
export AGENT__STATEGRAPH_CONTROLLER_ROLLOUT_PERCENTAGE=50
docker compose restart
```

Roll back to 0% (all AgentController):

```bash
export AGENT__STATEGRAPH_CONTROLLER_ROLLOUT_PERCENTAGE=0
docker compose restart
```

## Testing Checklist

- [ ] StateGraphController works with simple tasks
- [ ] StateGraphController works with complex tasks
- [ ] Module integration working (reflection, fireact, stuck detection)
- [ ] Performance is acceptable
- [ ] No increase in error rates
- [ ] Rollback works instantly
- [ ] A/B testing works (50/50 split)

## Architecture

### Three Controllers in OpenHands

| Controller | Purpose | Priority | Default |
|------------|---------|----------|---------|
| **LangGraphController** | SDLC workflows (planning → implementation → testing) | 1st (if workflow_path set) | No |
| **StateGraphController** | Agent with modules (reflection, fireact, stuck detection) | 2nd | **Yes** ✅ |
| **AgentController** | Legacy imperative controller | 3rd (fallback) | No |

### StateGraphController Features

- ✅ 15-node LangGraph StateGraph architecture
- ✅ ReflectionModule integration
- ✅ FireActModule integration
- ✅ StuckDetector integration
- ✅ SecurityAnalyzer integration
- ✅ TrajectoryLogger integration
- ✅ Error recovery and fallback handling
- ✅ Performance monitoring
- ✅ Full AgentController interface compatibility

## Monitoring

### Performance Metrics

After running tasks with StateGraphController, generate comparison report:

```bash
python -c "from openhands.controller.controller_monitoring import get_controller_monitor; get_controller_monitor().print_comparison_report()"
```

### Key Metrics to Watch

- **Average Duration**: Should be similar to AgentController
- **Iteration Count**: May differ slightly due to different control flow
- **Error Count**: Should not increase
- **Success Rate**: Should match or exceed AgentController

## Documentation

- **Complete Guide**: AAIW-43_PHASE5_PRODUCTION_CUTOVER.md
- **Quick Start**: AAIW-43_PHASE5_QUICK_START.md
- **UI Testing**: AAIW-43_PHASE5_UI_TESTING_GUIDE.md
- **Controller Comparison**: AAIW-43_STATEGRAPH_VS_LANGGRAPH.md
- **Testing Checklist**: AAIW-43_UI_TEST_CHECKLIST.md

## Status

**🎉 StateGraphController is now the default controller for OpenHands!**

- ✅ Configuration updated
- ✅ Backward compatibility maintained
- ✅ Rollback mechanism available
- ✅ A/B testing supported
- ✅ Documentation complete

## Next Steps

1. **Build and restart** to use new defaults
2. **Test basic functionality** with simple tasks
3. **Monitor performance** with metrics collection
4. **Validate modules** (reflection, fireact, stuck detection)
5. **Compare with AgentController** using A/B testing if needed
6. **Report any issues** and use rollback if necessary

---

**Achievement**: AAIW-43 Phase 5 complete! 🚀

StateGraphController has moved from experimental to production default.
