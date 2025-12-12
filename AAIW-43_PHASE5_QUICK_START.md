# AAIW-43 Phase 5: Production Rollout - Quick Start

**Goal**: Enable StateGraphController in production with gradual rollout

**Time**: 5 minutes to configure, 5 weeks for full rollout

---

## Quick Enable (100% StateGraphController)

### Method 1: Environment Variables (Fastest)
```bash
export AGENT__USE_STATEGRAPH_CONTROLLER=true
export AGENT__STATEGRAPH_CONTROLLER_ROLLOUT_PERCENTAGE=100

# Restart OpenHands
docker compose restart
```

### Method 2: Configuration File
```toml
# config.toml
[agent]
use_stategraph_controller = true
stategraph_controller_rollout_percentage = 100
```

### Method 3: Python Code
```python
from openhands.core.config import AgentConfig, OpenHandsConfig

config = OpenHandsConfig()
agent_config = AgentConfig(
    use_stategraph_controller=True,
    stategraph_controller_rollout_percentage=100
)
config.set_agent_config(agent_config)
```

---

## Gradual Rollout (Recommended)

### Week 1: Test (5%)
```bash
export AGENT__USE_STATEGRAPH_CONTROLLER=true
export AGENT__STATEGRAPH_CONTROLLER_ROLLOUT_PERCENTAGE=5
```

### Week 2: Early Adoption (25%)
```bash
export AGENT__STATEGRAPH_CONTROLLER_ROLLOUT_PERCENTAGE=25
```

### Week 3: Expanded (50%)
```bash
export AGENT__STATEGRAPH_CONTROLLER_ROLLOUT_PERCENTAGE=50
```

### Week 4: Majority (75%)
```bash
export AGENT__STATEGRAPH_CONTROLLER_ROLLOUT_PERCENTAGE=75
```

### Week 5: Full Rollout (100%)
```bash
export AGENT__STATEGRAPH_CONTROLLER_ROLLOUT_PERCENTAGE=100
```

---

## Monitoring

### View Performance Report
```bash
python -c "
from openhands.controller.controller_monitoring import get_controller_monitor
monitor = get_controller_monitor()
monitor.print_comparison_report()
"
```

### Save Report to File
```bash
python -c "
from openhands.controller.controller_monitoring import get_controller_monitor
monitor = get_controller_monitor()
monitor.save_comparison_report('report.json')
"
```

### Check Logs
```bash
# View metrics
ls -lh logs/controller_metrics/

# View trajectory logs
ls -lh logs/trajectories.db
```

---

## Verify It's Working

### Check Logs for Controller Type
```bash
# Should see "Using StateGraphController" in logs
docker compose logs | grep -i stategraph

# Example output:
# [ControllerFactory] Using StateGraphController for session abc123
# [StateGraph] Controller initialized for session abc123
```

### Test Both Controllers
```bash
# Test AgentController (0%)
export AGENT__STATEGRAPH_CONTROLLER_ROLLOUT_PERCENTAGE=0
python openhands/core/main.py --task "Hello world"

# Test StateGraphController (100%)
export AGENT__STATEGRAPH_CONTROLLER_ROLLOUT_PERCENTAGE=100
python openhands/core/main.py --task "Hello world"
```

---

## Rollback (Emergency)

### Immediate Rollback
```bash
export AGENT__USE_STATEGRAPH_CONTROLLER=false
docker compose restart
```

### Gradual Rollback
```bash
export AGENT__STATEGRAPH_CONTROLLER_ROLLOUT_PERCENTAGE=50  # Wait 1 hour
export AGENT__STATEGRAPH_CONTROLLER_ROLLOUT_PERCENTAGE=25  # Wait 1 hour
export AGENT__STATEGRAPH_CONTROLLER_ROLLOUT_PERCENTAGE=0   # Wait 1 hour
export AGENT__USE_STATEGRAPH_CONTROLLER=false              # Complete
```

---

## Troubleshooting

### Not Using StateGraphController?
```bash
# Check configuration
python -c "
from openhands.core.config import load_openhands_config
config = load_openhands_config()
agent_config = config.get_agent_config()
print(f'Enabled: {agent_config.use_stategraph_controller}')
print(f'Rollout: {agent_config.stategraph_controller_rollout_percentage}%')
"
```

### Errors in StateGraphController?
```bash
# Check error logs
docker compose logs | grep -i "stategraph.*error"

# Should see fallback message if errors:
# [ControllerFactory] Failed to create StateGraphController: <error>
# [ControllerFactory] Falling back to AgentController
```

### Performance Issues?
```bash
# Generate comparison report
python -c "
from openhands.controller.controller_monitoring import get_controller_monitor
monitor = get_controller_monitor()
report = monitor.get_comparison_report()
print(f'StateGraph speedup: {report.get(\"relative_speedup\", \"N/A\")}x')
"
```

---

## What's Different?

### StateGraphController Features:
- ✅ Declarative node-based architecture
- ✅ Automatic module integration (reflection, fireact, stuck detection)
- ✅ Built-in trajectory logging
- ✅ Better error handling
- ✅ Easier to extend and maintain

### Performance:
- ⚡ Similar or better performance than AgentController
- 📊 Comprehensive metrics tracking
- 🛡️ More robust error recovery

---

## Next Steps

1. **Enable at 5%**: Test in production with small traffic
2. **Monitor**: Check metrics daily
3. **Increase**: Gradually increase percentage weekly
4. **Compare**: Review performance reports
5. **Full Rollout**: 100% after 5 weeks of validation

---

## Documentation

- **Full Guide**: AAIW-43_PHASE5_PRODUCTION_CUTOVER.md
- **Project Status**: AAIW-43_PROJECT_STATUS.md
- **Architecture**: AAIW-43_ARCHITECTURE_DESIGN.md

---

## Support

**Questions?** Check the full documentation above
**Issues?** Generate metrics report and check logs
**Rollback?** Use emergency rollback commands

---

**Status**: ✅ Ready for Production 🚀
