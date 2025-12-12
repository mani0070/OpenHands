# AAIW-43 Phase 5: Quick Reference Card

## Enable StateGraphController

### Method 1: Environment (Fastest)
```bash
export AGENT__USE_STATEGRAPH_CONTROLLER=true
export AGENT__STATEGRAPH_CONTROLLER_ROLLOUT_PERCENTAGE=100
docker compose restart
```

### Method 2: Config File
```toml
[agent]
use_stategraph_controller = true
stategraph_controller_rollout_percentage = 100
```

---

## Rollout Percentages

| % | Meaning |
|---|---------|
| 0 | Disabled (all use AgentController) |
| 5 | Testing (1 in 20 sessions) |
| 25 | Early adoption (1 in 4) |
| 50 | A/B split (50/50) |
| 75 | Majority rollout (3 in 4) |
| 100 | Full cutover (all sessions) |

---

## Monitor Performance

### View Report
```bash
python -c "
from openhands.controller.controller_monitoring import get_controller_monitor
get_controller_monitor().print_comparison_report()
"
```

### Save Report
```bash
python -c "
from openhands.controller.controller_monitoring import get_controller_monitor
get_controller_monitor().save_comparison_report('report.json')
"
```

---

## Verify Controller Type

### Check Logs
```bash
docker compose logs | grep -i "using.*controller"
# Should show: "Using StateGraphController" or "Using AgentController"
```

### Check Config
```bash
python -c "
from openhands.core.config import load_openhands_config
config = load_openhands_config()
agent = config.get_agent_config()
print(f'Enabled: {agent.use_stategraph_controller}')
print(f'Rollout: {agent.stategraph_controller_rollout_percentage}%')
"
```

---

## Emergency Rollback

### Immediate (< 1 min)
```bash
export AGENT__USE_STATEGRAPH_CONTROLLER=false
docker compose restart
```

### Gradual
```bash
# Reduce percentage step by step
export AGENT__STATEGRAPH_CONTROLLER_ROLLOUT_PERCENTAGE=50
sleep 3600  # Wait 1 hour
export AGENT__STATEGRAPH_CONTROLLER_ROLLOUT_PERCENTAGE=0
sleep 3600  # Wait 1 hour
export AGENT__USE_STATEGRAPH_CONTROLLER=false
```

---

## Troubleshooting

### Not Using StateGraphController?
1. Check `use_stategraph_controller = true`
2. Check `rollout_percentage > 0`
3. Look for "Using StateGraphController" in logs
4. Check for error/fallback messages

### Performance Issues?
1. Generate comparison report
2. Check metrics in `logs/controller_metrics/`
3. Review error logs
4. Consider reducing rollout percentage

### Errors?
1. Check logs: `docker compose logs | grep -i error`
2. Look for fallback: `grep "Falling back to AgentController"`
3. Generate metrics report
4. Rollback if critical

---

## Files Location

- **Factory**: `openhands/controller/controller_factory.py`
- **Monitoring**: `openhands/controller/controller_monitoring.py`
- **Controller**: `openhands/controller/stategraph_controller.py`
- **Config**: `openhands/core/config/agent_config.py`
- **Metrics**: `logs/controller_metrics/*.json`

---

## Documentation

- **Full Guide**: `AAIW-43_PHASE5_PRODUCTION_CUTOVER.md`
- **Quick Start**: `AAIW-43_PHASE5_QUICK_START.md`
- **Implementation**: `AAIW-43_PHASE5_IMPLEMENTATION_SUMMARY.md`
- **Project Status**: `AAIW-43_PROJECT_STATUS.md`
- **Final Summary**: `AAIW-43_FINAL_SUMMARY.md`

---

## Key Commands

```bash
# Enable at 5% (testing)
export AGENT__USE_STATEGRAPH_CONTROLLER=true
export AGENT__STATEGRAPH_CONTROLLER_ROLLOUT_PERCENTAGE=5

# Increase to 50% (A/B)
export AGENT__STATEGRAPH_CONTROLLER_ROLLOUT_PERCENTAGE=50

# Full rollout
export AGENT__STATEGRAPH_CONTROLLER_ROLLOUT_PERCENTAGE=100

# Disable
export AGENT__USE_STATEGRAPH_CONTROLLER=false

# View metrics
python -c "from openhands.controller.controller_monitoring import get_controller_monitor; get_controller_monitor().print_comparison_report()"

# Check logs
docker compose logs | grep -i stategraph
```

---

**Status**: ✅ Ready for Production
**Docs**: See full guides for details
