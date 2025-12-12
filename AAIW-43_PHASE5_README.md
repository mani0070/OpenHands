# Phase 5: Production Cutover - README

## Overview

Phase 5 implements a production-ready rollout system for migrating from AgentController to StateGraphController using feature flags, A/B testing, and comprehensive monitoring.

---

## 📁 Files in This Phase

### Implementation Files

1. **`openhands/controller/controller_factory.py`** (220 lines)
   - Controller selection logic
   - A/B testing algorithm
   - Module initialization for StateGraphController
   - Automatic fallback on errors

2. **`openhands/controller/controller_monitoring.py`** (330 lines)
   - Performance metrics collection
   - Comparative analysis between controllers
   - JSON-based persistence
   - Report generation

3. **`openhands/core/config/agent_config.py`** (updated)
   - Feature flag: `use_stategraph_controller`
   - Rollout percentage: `stategraph_controller_rollout_percentage`

4. **`openhands/controller/stategraph_controller.py`** (updated)
   - AgentController-compatible interface
   - Production-ready initialization

5. **`openhands/server/session/agent_session.py`** (updated)
   - Uses controller_factory for automatic selection

---

### Documentation Files

1. **`AAIW-43_PHASE5_PRODUCTION_CUTOVER.md`** (~550 lines)
   - Complete production rollout guide
   - Configuration instructions
   - 5-week gradual rollout strategy
   - Monitoring and metrics
   - Troubleshooting
   - Rollback procedures

2. **`AAIW-43_PHASE5_QUICK_START.md`** (~150 lines)
   - Quick enable instructions
   - Common commands
   - Verification steps
   - Emergency rollback

3. **`AAIW-43_PHASE5_IMPLEMENTATION_SUMMARY.md`** (~350 lines)
   - Technical implementation details
   - Code changes
   - Testing procedures
   - Architecture

4. **`AAIW-43_PHASE5_QUICK_REFERENCE.md`** (~100 lines)
   - One-page reference card
   - Key commands
   - Quick troubleshooting

5. **`AAIW-43_FINAL_SUMMARY.md`** (~500 lines)
   - Complete project summary
   - All phases overview
   - Statistics and metrics
   - Success criteria

6. **`AAIW-43_PHASE5_README.md`** (this file)
   - Phase 5 file index
   - Quick navigation

---

## 🚀 Quick Start

### 1. Enable StateGraphController (100%)
```bash
export AGENT__USE_STATEGRAPH_CONTROLLER=true
export AGENT__STATEGRAPH_CONTROLLER_ROLLOUT_PERCENTAGE=100
docker compose restart
```

### 2. Verify It's Working
```bash
docker compose logs | grep -i "using.*controller"
# Should see: "Using StateGraphController for session..."
```

### 3. Monitor Performance
```bash
python -c "
from openhands.controller.controller_monitoring import get_controller_monitor
get_controller_monitor().print_comparison_report()
"
```

---

## 📖 Documentation Index

### For Quick Setup
- **Start Here**: `AAIW-43_PHASE5_QUICK_START.md`
- **Reference Card**: `AAIW-43_PHASE5_QUICK_REFERENCE.md`

### For Production Rollout
- **Complete Guide**: `AAIW-43_PHASE5_PRODUCTION_CUTOVER.md`
- **Strategy**: See "Gradual Rollout Strategy" section

### For Technical Details
- **Implementation**: `AAIW-43_PHASE5_IMPLEMENTATION_SUMMARY.md`
- **Architecture**: See "Technical Details" section

### For Project Overview
- **Final Summary**: `AAIW-43_FINAL_SUMMARY.md`
- **Project Status**: `AAIW-43_PROJECT_STATUS.md`

---

## 🔑 Key Features

### 1. Feature Flags
```toml
[agent]
use_stategraph_controller = true          # Master switch
stategraph_controller_rollout_percentage = 50  # 0-100%
```

### 2. A/B Testing
- Deterministic session assignment (same session → same controller)
- Hash-based distribution (MD5 of session_id)
- Configurable rollout percentage (0-100%)

### 3. Performance Monitoring
- Real-time metrics collection
- Comparative reports (StateGraph vs Agent)
- JSON-based persistence
- Aggregated statistics

### 4. Safe Rollout
- Gradual percentage increase (5% → 100%)
- Automatic fallback on errors
- Emergency rollback (< 1 minute)
- No breaking changes

---

## 📊 Rollout Strategy

### Recommended 5-Week Plan

| Week | % | Goal | Monitor |
|------|---|------|---------|
| 1 | 5% | Validate | Errors, completion rate |
| 2 | 25% | Compare | Performance, latency |
| 3 | 50% | Validate | Stability, metrics |
| 4 | 75% | Prepare | Final validation |
| 5 | 100% | Complete | Full cutover |

### Rollback Thresholds
- Error rate > 150% of baseline → Rollback
- Latency > 125% of baseline → Rollback
- Memory > 150% of baseline → Rollback
- Critical issues → Immediate rollback

---

## 🛠️ Common Tasks

### View Current Configuration
```bash
python -c "
from openhands.core.config import load_openhands_config
config = load_openhands_config()
agent = config.get_agent_config()
print(f'Enabled: {agent.use_stategraph_controller}')
print(f'Rollout: {agent.stategraph_controller_rollout_percentage}%')
"
```

### Generate Performance Report
```bash
python -c "
from openhands.controller.controller_monitoring import get_controller_monitor
monitor = get_controller_monitor()
monitor.print_comparison_report()
monitor.save_comparison_report('report.json')
"
```

### Check Which Controller Is Used
```bash
# Check logs
docker compose logs | grep "Using.*Controller"

# Count by type
docker compose logs | grep "Using.*Controller" | sort | uniq -c
```

### Test A/B Split
```bash
# Enable 50/50 split
export AGENT__STATEGRAPH_CONTROLLER_ROLLOUT_PERCENTAGE=50

# Run multiple sessions
for i in {1..20}; do
  python openhands/core/main.py --session-id "test-$i"
done

# Should see ~10 StateGraph, ~10 Agent
docker compose logs | grep "Using.*Controller" | sort | uniq -c
```

---

## 🚨 Troubleshooting

### Issue: Not Using StateGraphController

**Check**:
1. `use_stategraph_controller = true`?
2. `rollout_percentage > 0`?
3. Logs show "Using StateGraphController"?

**Fix**:
```bash
export AGENT__USE_STATEGRAPH_CONTROLLER=true
export AGENT__STATEGRAPH_CONTROLLER_ROLLOUT_PERCENTAGE=100
```

### Issue: Performance Degradation

**Check**:
```bash
python -c "
from openhands.controller.controller_monitoring import get_controller_monitor
report = get_controller_monitor().get_comparison_report()
print(f'Speedup: {report.get(\"relative_speedup\", \"N/A\")}')
"
```

**Fix**: Reduce rollout percentage or rollback

### Issue: Errors in StateGraphController

**Check**:
```bash
docker compose logs | grep -i "stategraph.*error"
```

**Fix**: Check for fallback messages, rollback if critical

---

## 📦 Dependencies

### No New Dependencies ✅
All required packages already present:
- `langgraph` (StateGraph)
- `pydantic` (config)
- Standard library (hashlib, json, time)

### Module Dependencies (All Existing)
- ReflectionModule
- FireActModule
- StuckDetector
- SecurityAnalyzer
- TrajectoryLogger

---

## ✅ Success Criteria

Phase 5 complete when:
- ✅ Feature flags implemented
- ✅ A/B testing working
- ✅ Monitoring operational
- ✅ StateGraphController compatible
- ✅ Integration complete
- ✅ Documentation comprehensive

**Status**: ✅ All criteria met

---

## 🎯 Next Steps

### Immediate
1. Enable at 5%
2. Monitor metrics
3. Increase weekly

### Short-Term (1-2 months)
1. Complete rollout to 100%
2. Run stable for 2 weeks
3. Deprecate AgentController

### Long-Term (3-6 months)
1. Optimize performance
2. Add advanced features
3. Remove feature flags

---

## 📞 Support

### Questions?
- Read: `AAIW-43_PHASE5_PRODUCTION_CUTOVER.md`
- Quick: `AAIW-43_PHASE5_QUICK_START.md`
- Reference: `AAIW-43_PHASE5_QUICK_REFERENCE.md`

### Issues?
1. Check logs
2. Generate metrics report
3. Review troubleshooting section
4. Rollback if critical

---

## 📈 Metrics Location

- **Metrics Files**: `logs/controller_metrics/*.json`
- **Trajectories**: `logs/trajectories.db`
- **Reports**: Generate on-demand or auto-saved

---

## 🏆 Achievement

**Phase 5 Status**: ✅ COMPLETE

**Deliverables**:
- ✅ 550+ lines of implementation code
- ✅ 1,050+ lines of documentation
- ✅ Production-ready rollout system
- ✅ Comprehensive monitoring
- ✅ Safe rollback procedures

**Ready for**: 🚀 Production Rollout

---

**Last Updated**: December 9, 2025
**Project**: AAIW-43 - LangGraph Migration
**Phase**: 5 of 5 ✅
